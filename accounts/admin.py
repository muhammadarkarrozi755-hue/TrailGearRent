"""Django Admin untuk accounts.

User biasa: is_staff=False, is_superuser=False (tidak bisa masuk /admin/).
Administrator memakai is_staff / is_superuser / groups / permissions.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from config.crypto import build_phone_lookup_q

from .models import SecurityEvent, User
from .roles import ROLE_ADMIN, has_role
from .security import log_event


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    def _is_trailgear_admin(self, request):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_superuser or has_role(request.user, ROLE_ADMIN))
        )

    def has_module_permission(self, request):
        return self._is_trailgear_admin(request) or super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        return self._is_trailgear_admin(request) or super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return self._is_trailgear_admin(request) or super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        return self._is_trailgear_admin(request) or super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if not (request.user and request.user.is_authenticated and request.user.is_superuser):
            return False
        if obj is not None and obj.pk == request.user.pk:
            return False
        return True

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not (request.user and request.user.is_superuser):
            actions.pop("delete_selected", None)
        return actions

    def get_readonly_fields(self, request, obj=None):
        ro = list(super().get_readonly_fields(request, obj))
        if not (request.user and request.user.is_superuser):
            for fld in ("is_superuser", "is_staff", "groups", "user_permissions"):
                if fld not in ro:
                    ro.append(fld)
        return tuple(ro)

    def save_model(self, request, obj, form, change):
        changed = set(getattr(form, "changed_data", []) or [])
        if not (request.user and request.user.is_superuser):
            if change and obj.pk:
                orig = User.objects.only("is_superuser", "is_staff").get(pk=obj.pk)
                obj.is_superuser = orig.is_superuser
                obj.is_staff = orig.is_staff
            else:
                obj.is_superuser = False
                obj.is_staff = False
        if change and obj.pk and (changed & {"is_active", "is_staff", "is_superuser", "groups", "user_permissions"}):
            obj.rotate_session_nonce(save=False)
        super().save_model(request, obj, form, change)
        log_event(
            request,
            SecurityEvent.ADMIN_USER_UPDATED,
            SecurityEvent.STATUS_SUCCESS,
            user=request.user,
            description=(
                f"action={'django_admin_user_change' if change else 'django_admin_user_add'} "
                f"target_user={obj.pk} fields={','.join(sorted(changed))}"
            ),
        )

    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "phone_number",
        "is_staff",
        "is_active",
        "failed_login_attempts",
        "locked_until",
        "date_joined",
    )
    list_filter = ("is_staff", "is_superuser", "is_active", "groups")
    search_fields = ("username", "email", "first_name", "last_name", "phone_last4")
    ordering = ("-date_joined",)

    def get_search_results(self, request, queryset, search_term):
        qs, may_have_duplicates = super().get_search_results(request, queryset, search_term)
        term = (search_term or "").strip()
        if term:
            extra = queryset.filter(build_phone_lookup_q(term))
            qs = (qs | extra).distinct()
            may_have_duplicates = True
        return qs, may_have_duplicates

    fieldsets = BaseUserAdmin.fieldsets + (
        ("Data TrailGear", {"fields": ("phone_number", "address")}),
        (
            "Keamanan (account lockout)",
            {
                "fields": ("failed_login_attempts", "locked_until"),
                "description": (
                    "Dikelola otomatis oleh proses login (read-only). "
                    "Untuk membuka kunci akun, gunakan Dashboard Admin -> Kelola Akun atau Keamanan."
                ),
            },
        ),
    )
    readonly_fields = ("failed_login_attempts", "locked_until")
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Data TrailGear", {"fields": ("email", "first_name", "last_name", "phone_number", "address")}),
    )


@admin.register(SecurityEvent)
class SecurityEventAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "event_type", "status", "user", "ip_address")
    list_filter = ("event_type", "status")
    search_fields = ("ip_address", "description", "user__username")
    date_hierarchy = "timestamp"
    readonly_fields = (
        "user",
        "event_type",
        "status",
        "ip_address",
        "user_agent",
        "description",
        "timestamp",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
