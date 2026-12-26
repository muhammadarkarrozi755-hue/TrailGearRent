"""Migration (AUD-H12): trigger database PostgreSQL untuk menegakkan Maker-Checker pada pengembalian."""

from django.db import migrations

MAKER_CHECKER_FUNCTION_SQL = """
CREATE OR REPLACE FUNCTION enforce_maker_checker_order()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
    IF NEW.returned_by_staff_id IS NOT NULL
       AND NEW.user_id IS NOT NULL
       AND NEW.returned_by_staff_id = NEW.user_id THEN
        RAISE EXCEPTION
            'Maker-Checker Violation: Staf tidak boleh memverifikasi atau memproses pesanan sewa miliknya sendiri (user_id=%).',
            NEW.user_id
            USING ERRCODE = '42501';
    END IF;
    RETURN NEW;
END;
$$;
""".strip()

MAKER_CHECKER_DROP_TRIGGER_SQL = (
    "DROP TRIGGER IF EXISTS trg_enforce_maker_checker_order ON rentals_rental_order;"
)

MAKER_CHECKER_CREATE_TRIGGER_SQL = """
CREATE TRIGGER trg_enforce_maker_checker_order
BEFORE INSERT OR UPDATE ON rentals_rental_order
FOR EACH ROW
EXECUTE FUNCTION enforce_maker_checker_order();
""".strip()

MAKER_CHECKER_TRIGGER_SQL = "\n\n".join(
    [
        MAKER_CHECKER_FUNCTION_SQL,
        MAKER_CHECKER_DROP_TRIGGER_SQL,
        MAKER_CHECKER_CREATE_TRIGGER_SQL,
    ]
)

MAKER_CHECKER_DROP_SQL = "\n".join(
    [
        MAKER_CHECKER_DROP_TRIGGER_SQL,
        "DROP FUNCTION IF EXISTS enforce_maker_checker_order();",
    ]
)


def apply_maker_checker_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(MAKER_CHECKER_FUNCTION_SQL)
        cursor.execute(MAKER_CHECKER_DROP_TRIGGER_SQL)
        cursor.execute(MAKER_CHECKER_CREATE_TRIGGER_SQL)


def drop_maker_checker_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(MAKER_CHECKER_DROP_TRIGGER_SQL)
        cursor.execute("DROP FUNCTION IF EXISTS enforce_maker_checker_order();")


class Migration(migrations.Migration):

    dependencies = [
        ("rentals", "0008_reencrypt_order_pii_v2"),
    ]

    operations = [
        migrations.RunPython(apply_maker_checker_trigger, drop_maker_checker_trigger),
    ]
