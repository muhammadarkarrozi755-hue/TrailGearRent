"""Sistem role TrailGear berbasis Django Groups.

Tiga role utama: Customer, Cashier, Admin.

Sengaja TIDAK memakai flag boolean (is_customer/is_cashier/is_admin) pada
model User supaya:
- role tetap satu mekanisme dengan permission Django (groups + permissions);
- user bisa punya permission tambahan tanpa mengubah skema;
- penambahan role baru tidak butuh migration.

Satu user normalnya punya satu role utama; `primary_role()` memilih role
dengan prioritas Admin > Cashier > Customer.
"""

from django.contrib.auth.models import Group
from django.db.models import Q

ROLE_CUSTOMER = "Customer"
ROLE_CASHIER = "Cashier"
ROLE_ADMIN = "Admin"

ALL_ROLES = (ROLE_CUSTOMER, ROLE_CASHIER, ROLE_ADMIN)

# Prioritas saat user punya lebih dari satu group.
_ROLE_PRIORITY = {ROLE_ADMIN: 0, ROLE_CASHIER: 1, ROLE_CUSTOMER: 2}

# Whitelist least-privilege untuk group Admin di Django Admin (AUD-C02).
# Tidak menyertakan auth (group/permission), delete_user, maupun mutasi log audit.
ADMIN_ALLOWED_PERMISSIONS = (
    ("accounts", "view_user"),
    ("accounts", "add_user"),
    ("accounts", "change_user"),
    ("accounts", "view_securityevent"),
    ("catalog", "view_category"),
    ("catalog", "add_category"),
    ("catalog", "change_category"),
    ("catalog", "view_product"),
    ("catalog", "add_product"),
    ("catalog", "change_product"),
    ("catalog", "view_inventorylog"),
    ("rentals", "view_rentalorder"),
    ("rentals", "add_rentalorder"),
    ("rentals", "change_rentalorder"),
    ("rentals", "view_rentalorderitem"),
    ("rentals", "add_rentalorderitem"),
    ("rentals", "change_rentalorderitem"),
    ("rentals", "view_cart"),
    ("rentals", "add_cart"),
    ("rentals", "change_cart"),
    ("rentals", "view_cartitem"),
    ("rentals", "add_cartitem"),
    ("rentals", "change_cartitem"),
)


def _sync_admin_group_permissions(admin_group):
    """Berikan permission least-privilege ke group Admin (tanpa auth/delete/audit write)."""
    try:
        from django.contrib.auth.models import Permission

        perm_q = Q()
        for app_label, codename in ADMIN_ALLOWED_PERMISSIONS:
            perm_q |= Q(content_type__app_label=app_label, codename=codename)
        perms = Permission.objects.filter(perm_q)
        if perms.exists():
            admin_group.permissions.set(perms)
    except Exception:
        pass


def ensure_roles():
    """Buat group role bila belum ada (idempotent). Dipakai migration & command."""
    groups = {}
    for name in ALL_ROLES:
        groups[name], _ = Group.objects.get_or_create(name=name)
    _sync_admin_group_permissions(groups[ROLE_ADMIN])
    return groups


def set_role(user, role_name, exclusive=True):
    """Set role utama SEKALIGUS menegakkan invariant privilege (temuan C3).

    ``assign_role()`` hanya menyentuh tabel group; kolom ``is_staff`` /
    ``is_superuser`` tidak pernah ikut diturunkan. Akibatnya admin yang
    diturunkan ke Customer tetap bisa masuk Django Admin (bukti runtime:
    siti tetap is_staff=True, is_superuser=True setelah downgrade).
    Invarian yang ditegakkan di sini:
      - ``is_staff``  == (role utama == Admin)
      - ``is_superuser`` hanya boleh hidup selama role utama == Admin
        (dicabut otomatis saat penurunan; menaikkan superuser tetap lewat
        `manage.py createsuperuser` / shell, bukan lewat UI penurunan role)
    """
    group = assign_role(user, role_name, exclusive=exclusive)
    want_staff = role_name == ROLE_ADMIN

    update_fields = []
    if user.is_staff != want_staff:
        user.is_staff = want_staff
        update_fields.append("is_staff")
    if user.is_superuser and not want_staff:
        user.is_superuser = False
        update_fields.append("is_superuser")

    if update_fields:
        user.save(update_fields=update_fields)
    return group


def user_role_names(user):
    if not user or not user.is_authenticated:
        return set()
    return set(user.groups.values_list("name", flat=True)) & set(ALL_ROLES)


def primary_role(user):
    """Nama role utama user, atau None bila belum punya role."""
    names = user_role_names(user)
    if not names:
        return None
    return sorted(names, key=lambda n: _ROLE_PRIORITY.get(n, 99))[0]


def has_role(user, *roles):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return bool(user_role_names(user) & set(roles))


def assign_role(user, role_name, exclusive=True):
    """Set role utama user, kelola is_staff, & cabut sesi saat demosi privilege (AUD-M05/M06)."""
    if role_name not in ALL_ROLES:
        raise ValueError(f"Role tidak dikenal: {role_name!r}")

    was_admin = user.groups.filter(name=ROLE_ADMIN).exists()
    was_cashier = user.groups.filter(name=ROLE_CASHIER).exists()
    had_staff = bool(user.is_staff)
    group, _ = Group.objects.get_or_create(name=role_name)
    if exclusive:
        user.groups.remove(*Group.objects.filter(name__in=ALL_ROLES).exclude(pk=group.pk))
    user.groups.add(group)
    if role_name == ROLE_ADMIN:
        _sync_admin_group_permissions(group)
        if not user.is_staff:
            user.is_staff = True
            user.save(update_fields=["is_staff"])
    elif exclusive and not user.is_superuser:
        changed = []
        if user.is_staff:
            user.is_staff = False
            changed.append("is_staff")
        is_demotion = was_admin or had_staff or (was_cashier and role_name == ROLE_CUSTOMER)
        if is_demotion and hasattr(user, "rotate_session_nonce"):
            user.rotate_session_nonce(save=False)
            changed.append("session_nonce")
        if changed:
            user.save(update_fields=changed)
    return group
