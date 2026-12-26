"""Views Modul Keranjang & Pemesanan Sewa (rentals)."""

import hashlib
import os
from datetime import date, datetime, timedelta
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from accounts import ratelimit
from accounts.models import SecurityEvent
from accounts.permissions import role_required
from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, has_role
from accounts.security import log_event, log_pii_access
from catalog.models import Product
from config.crypto import blind_index, build_nik_lookup_q, build_phone_lookup_q

from . import services
from .constants import BANK_ACCOUNTS, PAYMENT_INSTRUCTIONS, WHATSAPP_NUMBER
from .forms import CheckoutForm, PaymentProofUploadForm, ReturnInspectionForm
from .models import RentalOrder
from .services import (
    CartError,
    MakerCheckerViolationError,
    OrderTransitionError,
    ReturnValidationError,
    StockError,
)


def _mask_phone(value: str | None) -> str:
    """Samarkan nomor telepon sebelum masuk ke log audit PII."""
    s = "".join(ch for ch in str(value or "").strip() if not ch.isspace())
    if not s:
        return "-"
    if len(s) >= 8:
        return f"{s[:4]}{'*' * (len(s) - 7)}{s[-3:]}"
    return "****"


def _wants_json(request) -> bool:
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return True
    if request.GET.get("format") == "json":
        return True
    return "application/json" in (request.headers.get("accept") or "")


def _safe_next(request, fallback: str) -> str:
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return fallback


def _cart_count(request) -> int:
    cart = services.get_cart(request, create=False)
    if cart is None:
        return 0
    return sum(item.quantity for item in cart.items.all())


def _parse_date(raw):
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Keranjang
# ---------------------------------------------------------------------------
@require_POST
def add_to_cart(request, slug):
    """Tambah produk ke keranjang (wajib POST + CSRF).

    Parameter POST: tgl (YYYY-MM-DD), durasi (hari), qty (unit).
    Mengembalikan JSON bila diminta AJAX, selain itu redirect.
    """
    product = get_object_or_404(
        Product.objects.select_related("category"),
        slug=slug,
        is_active=True,
    )
    source = request.POST
    product_url = reverse("catalog:product_detail", kwargs={"slug": product.slug})

    start_date = _parse_date(source.get("tgl"))
    duration = source.get("durasi") or 1
    quantity = source.get("qty") or 1

    try:
        if start_date is None:
            raise CartError("Silakan pilih tanggal pengambilan terlebih dahulu.")
        cart = services.get_cart(request)
        item = services.add_item_to_cart(
            cart,
            product,
            start_date=start_date,
            duration_days=duration,
            quantity=quantity,
        )
    except CartError as exc:
        if _wants_json(request):
            return JsonResponse({"ok": False, "message": str(exc)}, status=400)
        messages.error(request, str(exc))
        return redirect(_safe_next(request, product_url))

    if _wants_json(request):
        return JsonResponse(
            {
                "ok": True,
                "message": f"{product.name} ditambahkan ke keranjang.",
                "product_name": product.name,
                "quantity": item.quantity,
                "duration_days": item.duration_days,
                "cart_items_count": _cart_count(request),
                "cart_url": reverse("rentals:cart_detail"),
                "item_subtotal": item.subtotal,
            }
        )

    messages.success(
        request,
        f"{product.name} ({item.quantity} unit, {item.duration_days} hari) "
        "ditambahkan ke keranjang.",
    )
    return redirect(_safe_next(request, product_url))


def cart_detail(request):
    """Halaman /cart/ — rincian isi keranjang + kontrol jadwal terpusat."""
    cart = services.get_cart(request, create=False)
    items = (
        cart.items.select_related("product", "product__category").all()
        if cart
        else []
    )
    problems = services.cart_is_valid(cart) if cart else []

    items = list(items)
    schedule_start = min((i.start_date for i in items), default=None)
    schedule_duration = items[0].duration_days if items else 1
    schedule_return = (
        schedule_start + timedelta(days=schedule_duration + 1)
        if schedule_start
        else None
    )

    return render(
        request,
        "rentals/cart.html",
        {
            "cart": cart,
            "items": items,
            "cart_problems": problems,
            "can_checkout": bool(items) and not problems,
            "schedule_start": schedule_start,
            "schedule_duration": schedule_duration,
            "schedule_return": schedule_return,
            "duration_choices": range(services.MIN_DURATION, services.MAX_DURATION + 1),
        },
    )


@require_POST
def update_cart_schedule(request):
    """Sinkronkan tanggal ambil & durasi untuk seluruh item di keranjang."""
    cart = services.get_cart(request, create=False)
    if cart is None:
        messages.warning(request, "Keranjang masih kosong.")
        return redirect("rentals:cart_detail")

    start_date = _parse_date(request.POST.get("tgl"))
    durasi = request.POST.get("durasi")
    try:
        services.update_cart_schedule(cart, start_date, durasi)
        formatted_start = start_date.strftime("%d %b %Y") if start_date else ""
        messages.success(
            request,
            f"Jadwal sewa berhasil disinkronkan: Ambil {formatted_start}, durasi {durasi} hari. Tanggal kembali seluruh barang telah diseragamkan.",
        )
    except CartError as exc:
        messages.error(request, str(exc))
    return redirect("rentals:cart_detail")


@require_POST
def update_cart_item(request, item_id):
    cart = services.get_cart(request, create=False)
    item = get_object_or_404(cart.items, pk=item_id) if cart else None
    if item is None:
        messages.error(request, "Item keranjang tidak ditemukan.")
        return redirect("rentals:cart_detail")

    if request.POST.get("action") == "remove":
        item.delete()
        messages.success(request, "Item dihapus dari keranjang.")
        return redirect("rentals:cart_detail")

    try:
        services.update_item_quantity(item, request.POST.get("quantity"))
        messages.success(request, "Jumlah item diperbarui.")
    except CartError as exc:
        messages.error(request, str(exc))
    return redirect("rentals:cart_detail")


@require_POST
def remove_from_cart(request, item_id):
    cart = services.get_cart(request, create=False)
    item = get_object_or_404(cart.items, pk=item_id) if cart else None
    if item is None:
        messages.error(request, "Item keranjang tidak ditemukan.")
    else:
        name = item.product.name
        item.delete()
        messages.success(request, f"{name} dihapus dari keranjang.")
    return redirect("rentals:cart_detail")


# ---------------------------------------------------------------------------
# Checkout & pesanan
# ---------------------------------------------------------------------------
@login_required
@never_cache
def checkout(request):
    cart = services.get_cart(request, create=False)
    items = list(cart.items.select_related("product")) if cart else []

    if not cart or not items:
        messages.warning(request, "Keranjang masih kosong. Pilih peralatan dulu, ya.")
        return redirect("rentals:cart_detail")

    problems = services.cart_is_valid(cart)

    derived_pickup = min(item.start_date for item in items)
    derived_return = max(item.return_date for item in items)

    if request.method == "POST":
        form = CheckoutForm(request.POST, cart=cart)
        if not problems and form.is_valid():
            try:
                order = services.create_order_from_cart(
                    cart, request.user, form.cleaned_data
                )
            except CartError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(
                    request,
                    f"Pesanan {order.order_code} berhasil dibuat. "
                    "Silakan selesaikan pembayaran di kasir.",
                )
                return redirect("rentals:order_detail", order_code=order.order_code)
    else:
        form = CheckoutForm(
            cart=cart,
            initial={
                "full_name": request.user.display_name,
                "phone_number": getattr(request.user, "phone_number", "") or "",
            },
        )

    return render(
        request,
        "rentals/checkout.html",
        {
            "cart": cart,
            "items": items,
            "form": form,
            "derived_pickup": derived_pickup,
            "derived_return": derived_return,
            "cart_problems": problems,
            "total_rental_fee": sum(item.rental_price_total for item in items),
            "grand_total": sum(item.subtotal for item in items),
        },
    )


def _proof_size(order: RentalOrder) -> int:
    """Ukuran berkas bukti; 0 bila belum ada (hindari ValueError FieldFile)."""
    if not order.payment_proof:
        return 0
    try:
        return order.payment_proof.size
    except (ValueError, OSError):
        return 0


def _is_staff_viewer(user) -> bool:
    return bool(
        user.is_superuser
        or user.groups.filter(name__in=[ROLE_ADMIN, ROLE_CASHIER]).exists()
    )


def _whatsapp_link(order: RentalOrder) -> str:
    """Tautan konfirmasi WhatsApp berisi ringkasan pesanan (URL-encoded)."""
    text = (
        "Halo TrailGear Rent, saya ingin konfirmasi pembayaran sewa.\n"
        f"Kode Booking: {order.order_code}\n"
        f"Nama Penyewa: {order.full_name}\n"
        f"Tanggal Ambil: {order.pickup_plan_date:%d-%m-%Y}\n"
        f"Durasi: {order.duration_days} hari\n"
        f"Rencana Kembali: {order.return_plan_date:%d-%m-%Y}\n"
        f"Metode Bayar: {order.formatted_payment_method}\n"
        f"Total Tagihan: {order.formatted_grand_total}"
    )
    return f"https://wa.me/{WHATSAPP_NUMBER}?text={quote(text)}"


def _order_detail_context(request, order: RentalOrder, proof_form=None) -> dict:
    can_upload = order.can_upload_payment_proof()
    if can_upload and proof_form is None:
        proof_form = PaymentProofUploadForm(
            instance=order,
            initial={"payment_method": order.payment_method},
        )
    return {
        "order": order,
        "is_staff_viewer": _is_staff_viewer(request.user),
        "proof_form": proof_form if can_upload else None,
        "can_upload_proof": can_upload,
        "banks": BANK_ACCOUNTS,
        "payment_instructions": PAYMENT_INSTRUCTIONS,
        "wa_link": _whatsapp_link(order),
    }


@login_required
@never_cache
def order_detail(request, order_code):
    order = get_object_or_404(
        RentalOrder.objects.select_related("user").prefetch_related(
            "items__product__category"
        ),
        order_code=order_code,
    )
    is_staff_viewer = _is_staff_viewer(request.user)
    if order.user_id != request.user.pk and not is_staff_viewer:
        log_event(
            request,
            SecurityEvent.ACCESS_DENIED,
            SecurityEvent.STATUS_BLOCKED,
            user=request.user,
            description=f"order_detail ditolak order={order.order_code}",
        )
        raise PermissionDenied("Anda tidak berhak melihat pesanan ini.")

    if is_staff_viewer and order.user_id != request.user.pk:
        log_pii_access(
            request,
            order_code=order.order_code,
            nik_masked=order.masked_id_card_number,
            phone_masked=_mask_phone(order.phone_number),
            jalur="order_detail",
            user=request.user,
        )

    return render(
        request,
        "rentals/order_detail.html",
        _order_detail_context(request, order),
    )


def _safe_delete_storage(storage, name: str) -> None:
    if not name:
        return
    try:
        storage.delete(name)
    except Exception:  # pragma: no cover - berkas lama sudah hilang
        pass


def _file_sha256(uploaded_file) -> str:
    digest = hashlib.sha256()
    try:
        uploaded_file.seek(0)
        for chunk in uploaded_file.chunks():
            digest.update(chunk)
    finally:
        uploaded_file.seek(0)
    return digest.hexdigest()


@login_required
@require_POST
def upload_payment_proof(request, order_code):
    """Unggah / ganti bukti transfer secara atomik dengan select_for_update & on_commit (AUD-H09)."""
    ip = ratelimit.client_ip(request)
    if ratelimit.upload_proof_blocked(request.user.pk, ip):
        log_event(
            request,
            SecurityEvent.PAYMENT_PROOF_REJECTED,
            SecurityEvent.STATUS_BLOCKED,
            user=request.user,
            description=f"order={order_code} reason=rate_limit",
        )
        return HttpResponse(
            "Terlalu banyak percobaan unggah bukti pembayaran. Coba lagi nanti.",
            status=429,
        )
    ratelimit.upload_proof_bump(request.user.pk, ip)

    denied_order_code = None
    uploaded_file_present = False
    with transaction.atomic():
        order = get_object_or_404(
            RentalOrder.objects.select_for_update(), order_code=order_code
        )

        # 1) Otorisasi kepemilikan (anti-IDOR) — raise di luar atomic agar audit log tidak rollback.
        if order.user_id != request.user.pk:
            denied_order_code = order.order_code
        else:
            # 2) Status harus masih menunggu pembayaran.
            if not order.can_upload_payment_proof():
                messages.error(
                    request,
                    "Bukti pembayaran tidak dapat diunggah karena pesanan sudah "
                    f"{order.get_status_display()}.",
                )
                return redirect("rentals:order_detail", order_code=order.order_code)

            # 3) COD tidak memakai bukti transfer.
            if order.payment_method == RentalOrder.PaymentMethod.CASH:
                messages.info(
                    request,
                    "Pesanan ini memakai pembayaran tunai (COD) di kasir toko, "
                    "jadi tidak perlu unggah bukti transfer.",
                )
                return redirect("rentals:order_detail", order_code=order.order_code)

            old_name = order.payment_proof.name if order.payment_proof else ""
            form = PaymentProofUploadForm(request.POST, request.FILES, instance=order)

            if not form.is_valid():
                file_errors = form.errors.get("payment_proof")
                if file_errors:
                    log_event(
                        request,
                        SecurityEvent.PAYMENT_PROOF_REJECTED,
                        SecurityEvent.STATUS_BLOCKED,
                        user=request.user,
                        description=(
                            f"order={order.order_code} alasan=validasi berkas"
                        ),
                    )
                return render(
                    request,
                    "rentals/order_detail.html",
                    _order_detail_context(request, order, proof_form=form),
                    status=400,
                )

            uploaded_new_file = bool(request.FILES.get("payment_proof"))
            proof_sha256 = ""
            if uploaded_new_file:
                proof_sha256 = _file_sha256(request.FILES["payment_proof"])
                duplicate_exists = (
                    RentalOrder.objects.exclude(pk=order.pk)
                    .exclude(status=RentalOrder.Status.DIBATALKAN)
                    .filter(payment_proof_sha256=proof_sha256)
                    .exists()
                )
                if duplicate_exists:
                    log_event(
                        request,
                        SecurityEvent.PAYMENT_PROOF_REJECTED,
                        SecurityEvent.STATUS_BLOCKED,
                        user=request.user,
                        description=(
                            f"order={order.order_code} alasan=duplikat "
                            f"sha256={proof_sha256[:16]}"
                        ),
                    )
                    form.add_error(
                        "payment_proof",
                        "Berkas bukti pembayaran ini sudah pernah digunakan pada pesanan lain.",
                    )
                    return render(
                        request,
                        "rentals/order_detail.html",
                        _order_detail_context(request, order, proof_form=form),
                        status=400,
                    )

            order = form.save(commit=False)
            update_fields = ["payment_method", "updated_at"]
            if uploaded_new_file:
                order.payment_proof_uploaded_at = timezone.now()
                order.payment_proof_sha256 = proof_sha256
                update_fields.extend(
                    ["payment_proof", "payment_proof_uploaded_at", "payment_proof_sha256"]
                )
            try:
                order.save(update_fields=update_fields)
                new_name = order.payment_proof.name if order.payment_proof else ""
                storage = order.payment_proof.storage if order.payment_proof else None
                new_size = _proof_size(order)
                uploaded_file_present = bool(uploaded_new_file and new_name and new_size > 0)
                if uploaded_file_present:
                    log_event(
                        request,
                        SecurityEvent.PAYMENT_PROOF_UPLOADED,
                        SecurityEvent.STATUS_SUCCESS,
                        user=request.user,
                        description=(
                            f"order={order.order_code} method={order.payment_method} "
                            f"ext={order.payment_proof_ext} size={new_size}"
                        ),
                    )
            except IntegrityError:
                current_proof = order.payment_proof
                current_name = current_proof.name if current_proof else ""
                current_storage = current_proof.storage if current_proof else None
                if (
                    current_storage
                    and getattr(current_proof, "_committed", False)
                    and current_name
                    and current_name != old_name
                ):
                    _safe_delete_storage(current_storage, current_name)
                log_event(
                    request,
                    SecurityEvent.PAYMENT_PROOF_REJECTED,
                    SecurityEvent.STATUS_BLOCKED,
                    user=request.user,
                    description=(
                        f"order={order.order_code} alasan=duplikat "
                        f"sha256={proof_sha256[:16]}"
                    ),
                )
                form.add_error(
                    "payment_proof",
                    "Berkas bukti pembayaran ini sudah pernah digunakan pada pesanan lain.",
                )
                return render(
                    request,
                    "rentals/order_detail.html",
                    _order_detail_context(request, order, proof_form=form),
                    status=400,
                )
            except Exception:
                current_proof = order.payment_proof
                current_name = current_proof.name if current_proof else ""
                current_storage = current_proof.storage if current_proof else None
                if (
                    current_storage
                    and getattr(current_proof, "_committed", False)
                    and current_name
                    and current_name != old_name
                ):
                    _safe_delete_storage(current_storage, current_name)
                raise

            # Hapus berkas lama HANYA setelah transaksi commit (mencegah kehilangan bukti saat rollback).
            if storage and old_name and old_name != new_name:
                transaction.on_commit(
                    lambda st=storage, fn=old_name: _safe_delete_storage(st, fn)
                )

    if denied_order_code is not None:
        log_event(
            request,
            SecurityEvent.ACCESS_DENIED,
            SecurityEvent.STATUS_BLOCKED,
            user=request.user,
            description=f"upload_proof IDOR order={denied_order_code}",
        )
        raise PermissionDenied("Anda tidak berhak mengunggah bukti untuk pesanan ini.")

    if uploaded_file_present:
        messages.success(
            request,
            "Bukti pembayaran berhasil diunggah. Menunggu verifikasi kasir.",
        )
    elif order.payment_method == RentalOrder.PaymentMethod.CASH:
        messages.info(
            request,
            "Metode pembayaran diperbarui menjadi Tunai di Kasir.",
        )
    else:
        messages.success(
            request,
            "Metode pembayaran berhasil diperbarui.",
        )
    return redirect("rentals:order_detail", order_code=order.order_code)


@login_required
@never_cache
def payment_proof_file(request, order_code):
    """Sajikan berkas bukti bayar secara terotorisasi (bukan URL media publik)."""
    order = get_object_or_404(RentalOrder, order_code=order_code)
    if order.user_id != request.user.pk and not _is_staff_viewer(request.user):
        log_event(
            request,
            SecurityEvent.ACCESS_DENIED,
            SecurityEvent.STATUS_BLOCKED,
            user=request.user,
            description=f"proof_file ditolak order={order.order_code}",
        )
        raise PermissionDenied("Anda tidak berhak mengakses berkas ini.")

    if not order.payment_proof:
        raise Http404("Belum ada bukti pembayaran.")

    try:
        path = order.payment_proof.path
    except (ValueError, NotImplementedError):
        raise Http404("Berkas tidak tersedia.")

    media_root = os.path.realpath(str(settings.MEDIA_ROOT))
    real_path = os.path.realpath(path)
    try:
        if os.path.commonpath([media_root, real_path]) != media_root:
            raise Http404("Berkas tidak valid.")
    except ValueError:
        raise Http404("Berkas tidak valid.")

    if not os.path.isfile(real_path):
        raise Http404("Berkas tidak ditemukan.")

    content_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".pdf": "application/pdf",
    }
    ext = order.payment_proof_ext
    response = FileResponse(
        open(real_path, "rb"),
        content_type=content_types.get(ext, "application/octet-stream"),
        as_attachment=(ext == ".pdf"),
        filename=f"bukti-{order.order_code}{ext}",
    )
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
def order_history(request):
    """Riwayat booking pelanggan terhubung ke halaman /transaction/."""
    return redirect("accounts:transaction_list")


@login_required
@require_POST
def customer_cancel_order(request, order_code):
    """Batalkan pesanan mandiri oleh pelanggan saat masih Menunggu Pembayaran."""
    order = get_object_or_404(RentalOrder, order_code=order_code)
    if order.user_id != request.user.pk:
        log_event(
            request,
            SecurityEvent.ACCESS_DENIED,
            SecurityEvent.STATUS_BLOCKED,
            user=request.user,
            description=f"customer_cancel IDOR order={order.order_code}",
        )
        raise PermissionDenied("Anda tidak berhak membatalkan pesanan ini.")

    try:
        order = services.cancel_order_by_customer(order, request.user)
    except OrderTransitionError as exc:
        messages.error(request, str(exc))
    else:
        log_event(
            request,
            SecurityEvent.ORDER_CANCELLED,
            SecurityEvent.STATUS_SUCCESS,
            user=request.user,
            description=f"order={order.order_code} user={request.user.pk}",
        )
        messages.success(
            request,
            f"Pesanan {order.order_code} telah berhasil dibatalkan.",
        )

    return redirect(
        _safe_next(
            request,
            reverse("rentals:order_detail", kwargs={"order_code": order.order_code}),
        )
    )


# ---------------------------------------------------------------------------
# Dashboard staff: daftar & aksi pesanan
# ---------------------------------------------------------------------------
@role_required(ROLE_CASHIER, ROLE_ADMIN)
def staff_order_list(request):
    selected_status = request.GET.get("status") or ""
    valid = {choice for choice, _ in RentalOrder.Status.choices}
    orders = RentalOrder.objects.select_related("user").prefetch_related(
        "items__product"
    )
    if selected_status in valid:
        orders = orders.filter(status=selected_status)
    else:
        selected_status = ""
        orders = orders.exclude(
            status__in=[RentalOrder.Status.KEMBALI, RentalOrder.Status.DIBATALKAN]
        )

    return render(
        request,
        "rentals/staff_orders.html",
        {
            "orders": orders.order_by("-created_at")[:100],
            "selected_status": selected_status,
            "statuses": RentalOrder.Status.choices,
            "stats": staff_stats(),
        },
    )


@role_required(ROLE_CASHIER, ROLE_ADMIN)
@require_POST
@never_cache
def staff_order_lookup(request):
    """Pencarian cepat / scan kode booking & NIK untuk Kasir/Admin (POST + CSRF)."""
    import re

    raw_q = (request.POST.get("q") or "").strip()[:120]
    if not raw_q:
        if _wants_json(request):
            return JsonResponse(
                {"ok": False, "message": "Masukkan kode booking atau NIK KTP."},
                status=400,
            )
        messages.warning(request, "Masukkan kode booking atau NIK KTP.")
        return redirect(_safe_next(request, reverse("accounts:cashier_dashboard")))

    # Ekstrak pola TG-YYYYMMDD-XXXX jika input berasal dari scan URL QR Code penuh.
    code_match = re.search(r"TG-\d{8}-[A-Z0-9]{4}", raw_q.upper())
    candidate_code = code_match.group(0) if code_match else raw_q.upper()

    base_qs = RentalOrder.objects.select_related("user").prefetch_related(
        "items__product"
    )
    order = base_qs.filter(order_code__iexact=candidate_code).first()
    if order is None and re.fullmatch(r"\d{16}", raw_q):
        order = base_qs.filter(id_card_hash=blind_index("nik", raw_q)).order_by("-created_at").first()
    if order is None:
        order = (
            base_qs.filter(order_code__icontains=raw_q)
            .order_by("-created_at")
            .first()
        )

    if order is None:
        if _wants_json(request):
            return JsonResponse(
                {
                    "ok": False,
                    "message": f"Pesanan dengan kode/NIK '{raw_q}' tidak ditemukan.",
                },
                status=404,
            )
        messages.error(
            request, f"Pesanan dengan kode/NIK '{raw_q}' tidak ditemukan."
        )
        return redirect(_safe_next(request, reverse("accounts:cashier_dashboard")))

    log_pii_access(
        request,
        order_code=order.order_code,
        nik_masked=order.masked_id_card_number,
        phone_masked=_mask_phone(order.phone_number),
        jalur="staff_order_lookup",
        user=request.user,
    )

    if _wants_json(request):
        return JsonResponse(
            {
                "ok": True,
                "order_code": order.order_code,
                "full_name": order.full_name,
                "id_card_number": order.masked_id_card_number,
                "phone_number": order.phone_number,
                "status": order.status,
                "status_display": order.get_status_display(),
                "badge_class": order.badge_class,
                "items_summary": order.items_summary,
                "total_units": order.total_units,
                "formatted_grand_total": order.formatted_grand_total,
                "pickup_plan_date": order.pickup_plan_date.strftime("%d %b %Y"),
                "return_plan_date": order.return_plan_date.strftime("%d %b %Y"),
                "can_confirm": order.can_confirm,
                "can_pickup": order.can_pickup,
                "can_return": order.can_return,
                "detail_url": reverse(
                    "rentals:order_detail", kwargs={"order_code": order.order_code}
                ),
                "confirm_url": reverse(
                    "rentals:staff_order_action",
                    kwargs={"order_code": order.order_code, "action": "confirm"},
                ),
                "pickup_url": reverse(
                    "rentals:staff_order_action",
                    kwargs={"order_code": order.order_code, "action": "pickup"},
                ),
                "inspection_url": reverse(
                    "rentals:return_inspection",
                    kwargs={"order_code": order.order_code},
                ),
            }
        )

    return redirect("rentals:order_detail", order_code=order.order_code)


@role_required(ROLE_CASHIER, ROLE_ADMIN)
@require_POST
def staff_order_action(request, order_code, action):
    """Aksi cepat: confirm / pickup / return / cancel (POST + CSRF)."""
    order = get_object_or_404(RentalOrder, order_code=order_code)
    if action == "return":
        # Pengembalian wajib lewat pemeriksaan fisik, bukan POST instan.
        return redirect("rentals:return_inspection", order_code=order.order_code)

    new_status = services.ACTION_STATUS_MAP.get(action)
    if new_status is None:
        messages.error(request, "Aksi tidak dikenal.")
        return redirect("rentals:staff_order_list")

    try:
        order = services.set_order_status(order, new_status, actor=request.user)
    except MakerCheckerViolationError as exc:
        log_event(
            request,
            SecurityEvent.MAKER_CHECKER_VIOLATION,
            SecurityEvent.STATUS_BLOCKED,
            user=request.user,
            description=(
                f"order={order.order_code} maker={order.user_id} "
                f"checker={request.user.pk} action={action}"
            ),
        )
        messages.error(request, str(exc))
    except OrderTransitionError as exc:
        messages.error(request, str(exc))
    except StockError as exc:
        messages.error(request, f"Gagal memproses: {exc}")
    else:
        log_event(
            request,
            SecurityEvent.ORDER_APPROVED,
            SecurityEvent.STATUS_SUCCESS,
            user=request.user,
            description=(
                f"order={order.order_code} maker={order.user_id} "
                f"checker={request.user.pk} action={action} status={new_status}"
            ),
        )
        messages.success(
            request,
            f"Pesanan {order.order_code} kini berstatus "
            f"{order.get_status_display()}.",
        )
    return redirect(_safe_next(request, reverse("rentals:staff_order_list")))


@role_required(ROLE_CASHIER, ROLE_ADMIN)
def return_inspection(request, order_code):
    """Halaman pemeriksaan fisik & serah terima pengembalian alat."""
    order = get_object_or_404(
        RentalOrder.objects.select_related("user").prefetch_related(
            "items__product"
        ),
        order_code=order_code,
    )
    if order.status != RentalOrder.Status.DIAMBIL:
        messages.error(
            request,
            "Pemeriksaan pengembalian hanya untuk pesanan berstatus "
            "Berjalan (Diambil).",
        )
        return redirect("rentals:staff_order_list")

    if order.user_id != request.user.pk:
        log_pii_access(
            request,
            order_code=order.order_code,
            nik_masked=order.masked_id_card_number,
            phone_masked=_mask_phone(order.phone_number),
            jalur="return_inspection",
            user=request.user,
        )

    form = ReturnInspectionForm(
        request.POST or None,
        order=order,
        initial={"actual_return_date": date.today()},
    )
    rows = [
        {
            "item": item,
            "condition_field": form[f"condition_{item.pk}"],
            "damage_field": form[f"damage_{item.pk}"],
        }
        for item in order.items.select_related("product")
    ]

    if request.method == "POST" and form.is_valid():
        try:
            order = services.complete_return(
                order,
                request.user,
                actual_return_date=form.cleaned_data["actual_return_date"],
                item_conditions=form.item_conditions(),
                return_notes=form.cleaned_data.get("return_notes") or "",
                fine_payment_method=form.cleaned_data.get("fine_payment_method")
                or "CASH",
            )
        except MakerCheckerViolationError as exc:
            log_event(
                request,
                SecurityEvent.MAKER_CHECKER_VIOLATION,
                SecurityEvent.STATUS_BLOCKED,
                user=request.user,
                description=(
                    f"order={order.order_code} maker={order.user_id} "
                    f"checker={request.user.pk} action=return_inspection"
                ),
            )
            messages.error(request, str(exc))
        except (ReturnValidationError, OrderTransitionError) as exc:
            messages.error(request, str(exc))
        else:
            log_event(
                request,
                SecurityEvent.RETURN_COMPLETED,
                SecurityEvent.STATUS_SUCCESS,
                user=request.user,
                description=(
                    f"order={order.order_code} actor={request.user.pk} "
                    f"overdue_days={order.overdue_days} "
                    f"total_fine={order.total_fine} "
                    f"status={order.fine_payment_status}"
                ),
            )
            messages.success(
                request,
                f"Pengembalian {order.order_code} selesai. "
                f"Total denda: {order.formatted_total_fine}.",
            )
            return redirect("rentals:order_detail", order_code=order.order_code)

    preview_date = _parse_date(request.POST.get("actual_return_date")) or date.today()
    preview_days, preview_fine = services.calculate_overdue(order, preview_date)

    return render(
        request,
        "rentals/return_inspection.html",
        {
            "order": order,
            "form": form,
            "rows": rows,
            "today": date.today(),
            "preview_date": preview_date,
            "preview_days": preview_days,
            "preview_fine": preview_fine,
            "daily_rate": services.LATE_FEE_PER_DAY,
        },
    )


@role_required(ROLE_CASHIER, ROLE_ADMIN)
@require_POST
def settle_fine(request, order_code):
    """Tandai denda pengembalian sudah lunas (audit FINE_PAID)."""
    order = get_object_or_404(RentalOrder, order_code=order_code)
    try:
        order = services.settle_fine(order, request.user)
    except MakerCheckerViolationError as exc:
        log_event(
            request,
            SecurityEvent.MAKER_CHECKER_VIOLATION,
            SecurityEvent.STATUS_BLOCKED,
            user=request.user,
            description=(
                f"order={order.order_code} maker={order.user_id} "
                f"checker={request.user.pk} action=settle_fine"
            ),
        )
        messages.error(request, str(exc))
    except (ReturnValidationError, OrderTransitionError) as exc:
        messages.error(request, str(exc))
    else:
        log_event(
            request,
            SecurityEvent.FINE_PAID,
            SecurityEvent.STATUS_SUCCESS,
            user=request.user,
            description=(
                f"order={order.order_code} actor={request.user.pk} "
                f"total_fine={order.total_fine}"
            ),
        )
        messages.success(
            request,
            f"Denda {order.order_code} ditandai lunas "
            f"({order.formatted_total_fine}).",
        )
    return redirect(
        _safe_next(
            request,
            reverse("rentals:order_detail", kwargs={"order_code": order.order_code}),
        )
    )


@role_required(ROLE_CASHIER, ROLE_ADMIN)
@require_POST
def staff_reject_proof(request, order_code):
    """Tolak berkas bukti pembayaran agar pelanggan mengunggah ulang struk yang valid."""
    order = get_object_or_404(RentalOrder, order_code=order_code)
    reason = (request.POST.get("reason") or "").replace("\r", " ").replace("\n", " ").strip()[:160]
    try:
        order = services.reject_payment_proof(order, request.user, reason=reason)
    except MakerCheckerViolationError as exc:
        log_event(
            request,
            SecurityEvent.MAKER_CHECKER_VIOLATION,
            SecurityEvent.STATUS_BLOCKED,
            user=request.user,
            description=(
                f"order={order.order_code} maker={order.user_id} "
                f"checker={request.user.pk} action=reject_proof"
            ),
        )
        messages.error(request, str(exc))
    except OrderTransitionError as exc:
        messages.error(request, str(exc))
    else:
        log_event(
            request,
            SecurityEvent.PAYMENT_PROOF_REJECTED,
            SecurityEvent.STATUS_SUCCESS,
            user=request.user,
            description=(
                f"order={order.order_code} rejected_by={request.user.pk}"
                + (f" reason={reason!r}" if reason else "")
            ),
        )
        messages.success(
            request,
            f"Bukti pembayaran untuk pesanan {order.order_code} telah ditolak. "
            "Pelanggan dapat mengunggah ulang bukti baru.",
        )

    default_back = (
        reverse("accounts:admin_payments")
        if has_role(request.user, ROLE_ADMIN)
        else reverse("rentals:staff_order_list")
    )
    return redirect(_safe_next(request, default_back))


def staff_stats() -> dict:
    """Ringkasan operasional untuk dashboard staf."""
    today = date.today()
    qs = RentalOrder.objects.all()
    return {
        "pending_payment": qs.filter(
            status=RentalOrder.Status.MENUNGGU_PEMBAYARAN
        ).count(),
        "active_rentals": qs.filter(status=RentalOrder.Status.DIAMBIL).count(),
        "pickup_today": qs.filter(
            status=RentalOrder.Status.DIKONFIRMASI, pickup_plan_date=today
        ).count(),
        "return_today": qs.filter(
            status=RentalOrder.Status.DIAMBIL, return_plan_date=today
        ).count(),
    }


def recent_orders(limit=6):
    """Pesanan terbaru (semua status) untuk panel dashboard."""
    return (
        RentalOrder.objects.select_related("user")
        .prefetch_related("items__product")
        .order_by("-created_at")[:limit]
    )


def open_orders_for_dashboard(limit=15):
    """Pesanan yang menunggu tindakan staf (dipakai dashboard admin/kasir)."""
    return (
        RentalOrder.objects.exclude(
            status__in=[RentalOrder.Status.KEMBALI, RentalOrder.Status.DIBATALKAN]
        )
        .select_related("user")
        .prefetch_related("items__product")
        .annotate(item_count=Count("items"))
        .order_by("created_at")[:limit]
    )
