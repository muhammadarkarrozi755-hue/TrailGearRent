"""Admin Django untuk Modul Keranjang & Pemesanan Sewa (TrailGear)."""

from django import forms
from django.contrib import admin

from catalog.models import Product

from .models import Cart, CartItem, RentalOrder, RentalOrderItem


class RentalOrderItemFormSet(forms.BaseInlineFormSet):
    """Validasi agregat stok untuk baris pesanan yang diedit lewat admin.

    Temuan H2: inline ini bisa menambah/mengubah `RentalOrderItem` tanpa cek
    stok, padahal jalur web melewati `cart_is_valid()` yang menghitung AGREGAT
    per produk. Pemeriksaan hanya dijalankan saat stok belum dipotong
    (`stock_deducted=False`); setelah potongan, `available_stock` sudah
    berkurang sehingga ulang-cek di sini akan salah menolak baris yang sah.
    """

    def clean(self):
        super().clean()
        if self.errors or getattr(self.instance, "stock_deducted", False):  # type: ignore[attr-defined]
            return

        totals = {}
        for form in list(getattr(self, "forms", [])):
            data = getattr(form, "cleaned_data", None)
            if not data or data.get("DELETE"):
                continue
            product = data.get("product")
            quantity = data.get("quantity")
            if product is None or not quantity:
                continue
            totals[product.pk] = totals.get(product.pk, 0) + int(quantity)

        for product in Product.objects.filter(pk__in=list(totals)).order_by("pk"):  # type: ignore[attr-defined]
            need = totals[product.pk]
            if need > product.available_stock:
                raise forms.ValidationError(
                    f"Total unit {product.name} di pesanan ini ({need}) "
                    f"melebihi stok tersedia ({product.available_stock})."
                )


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    autocomplete_fields = ["product"]


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "session_key", "updated_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "session_key")
    inlines = [CartItemInline]


class RentalOrderItemInline(admin.TabularInline):
    model = RentalOrderItem
    extra = 0
    readonly_fields = ("subtotal",)
    autocomplete_fields = ["product"]
    formset = RentalOrderItemFormSet


@admin.register(RentalOrder)
class RentalOrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_code",
        "full_name",
        "user",
        "status",
        "payment_method",
        "proof_status",
        "pickup_plan_date",
        "return_plan_date",
        "grand_total",
        "created_at",
    )
    list_filter = ("status", "payment_method", "id_card_type", "pickup_plan_date")
    search_fields = ("order_code", "full_name", "phone_number", "id_card_number")
    date_hierarchy = "created_at"
    readonly_fields = (
        "order_code",
        "total_rental_fee",
        "grand_total",
        "stock_deducted",
        "payment_proof_uploaded_at",
        "created_at",
        "updated_at",
    )
    inlines = [RentalOrderItemInline]

    @admin.display(description="Bukti Bayar", boolean=True)
    def proof_status(self, obj):
        return obj.has_payment_proof()
