"""Admin Django untuk Modul Keranjang & Pemesanan Sewa."""

from django.contrib import admin

from config.crypto import build_nik_lookup_q, build_phone_lookup_q

from .models import Cart, CartItem, RentalOrder, RentalOrderItem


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
    max_num = 0
    can_delete = False
    readonly_fields = ("product", "unit_price", "quantity", "duration_days", "subtotal")

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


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
    search_fields = ("order_code", "full_name", "phone_last4", "id_card_last4")
    date_hierarchy = "created_at"
    # Kunci seluruh field status, jadwal, finansial, denda, identitas & bukti (AUD-H08).
    # Mutasi operasional pesanan wajib melalui Dashboard Kasir/Admin agar SoD, stok & redaksi NIK berjalan.
    readonly_fields = (
        "order_code",
        "user",
        "status",
        "pickup_plan_date",
        "return_plan_date",
        "id_card_type",
        "id_card_number",
        "id_card_masked_at",
        "payment_method",
        "payment_proof",
        "payment_proof_uploaded_at",
        "total_rental_fee",
        "grand_total",
        "stock_deducted",
        "actual_return_date",
        "overdue_days",
        "overdue_fine",
        "damage_fine",
        "total_fine",
        "fine_payment_status",
        "returned_by_staff",
        "created_at",
        "updated_at",
    )
    inlines = [RentalOrderItemInline]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    def get_search_results(self, request, queryset, search_term):
        qs, may_have_duplicates = super().get_search_results(request, queryset, search_term)
        term = (search_term or "").strip()
        if term:
            extra = queryset.filter(
                build_phone_lookup_q(term) | build_nik_lookup_q(term)
            )
            qs = (qs | extra).distinct()
            may_have_duplicates = True
        return qs, may_have_duplicates

    @admin.display(description="Bukti Bayar", boolean=True)
    def proof_status(self, obj):
        return obj.has_payment_proof()
