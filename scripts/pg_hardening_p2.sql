-- TrailGear Rent — P2 PostgreSQL Database Hardening (AUD-H12, AUD-H13, AUD-M20)
-- Idempoten & aman dijalankan berulang sebagai superuser `postgres`.
-- Catatan: `ALTER SYSTEM` tidak boleh berada di dalam transaksi sehingga dijalankan terpisah
-- dalam mode autocommit.

CREATE OR REPLACE FUNCTION public.enforce_maker_checker_order()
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

DROP TRIGGER IF EXISTS trg_enforce_maker_checker_order ON public.rentals_rental_order;

CREATE TRIGGER trg_enforce_maker_checker_order
BEFORE INSERT OR UPDATE ON public.rentals_rental_order
FOR EACH ROW
EXECUTE FUNCTION public.enforce_maker_checker_order();

DO $$
DECLARE
    v_db text := current_database();
    rec record;
    v_tbl text;
    v_seq text;
BEGIN
    -- 1. Cabut akses database dari PUBLIC; berikan CONNECT/TEMP khusus kepada tg_user (AUD-M20).
    EXECUTE format('REVOKE ALL ON DATABASE %I FROM PUBLIC', v_db);
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tg_user') THEN
        EXECUTE format('GRANT CONNECT, TEMP ON DATABASE %I TO tg_user', v_db);
    END IF;

    -- 2. Kunci schema public agar PUBLIC maupun tg_user tidak bisa membuat tabel/fungsi liar (AUD-H13).
    REVOKE ALL ON SCHEMA public FROM PUBLIC;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tg_user') THEN
        REVOKE CREATE ON SCHEMA public FROM tg_user;
        GRANT USAGE ON SCHEMA public TO tg_user;
    END IF;

    -- 3. Pindahkan kepemilikan seluruh tabel, sequence, dan fungsi trigger di schema public ke postgres (AUD-H13).
    -- Paksa deferred constraint trigger yang masih pending dieksekusi lebih dulu:
    -- Django membuat FK DEFERRABLE INITIALLY DEFERRED sehingga insert di transaksi
    -- yang sama meninggalkan pending trigger events, dan ALTER TABLE ... OWNER TO
    -- akan ditolak ("because it has pending trigger events").
    SET CONSTRAINTS ALL IMMEDIATE;

    ALTER FUNCTION public.enforce_maker_checker_order() OWNER TO postgres;

    FOR rec IN
        SELECT c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_roles r ON r.oid = c.relowner
        WHERE n.nspname = 'public'
          AND c.relkind IN ('r', 'p')
          AND r.rolname <> 'postgres'
    LOOP
        EXECUTE format('ALTER TABLE public.%I OWNER TO postgres', rec.relname);
    END LOOP;

    FOR rec IN
        SELECT c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_roles r ON r.oid = c.relowner
        WHERE n.nspname = 'public'
          AND c.relkind = 'S'
          AND r.rolname <> 'postgres'
    LOOP
        EXECUTE format('ALTER SEQUENCE public.%I OWNER TO postgres', rec.relname);
    END LOOP;

    -- 4. Bersihkan hak bawaan PUBLIC & default privileges pada tabel, sequence, dan fungsi.
    REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;
    REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC;
    REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;

    ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM PUBLIC;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM PUBLIC;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM PUBLIC;

    -- 5. Terapkan hak least-privilege untuk runtime role tg_user.
    --    PENTING: grant DML operasional sebelum REVOKE tabel audit karena tabel ber-relacl NULL
    --    langsung menolak tg_user begitu owner dipindahkan ke postgres.
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tg_user') THEN
        REVOKE ALL ON ALL TABLES IN SCHEMA public FROM tg_user;
        REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM tg_user;

        GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO tg_user;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO tg_user;
        GRANT EXECUTE ON FUNCTION public.enforce_maker_checker_order() TO tg_user;

        -- 6. Paksa seluruh tabel log/audit bersifat append-only (SELECT, INSERT saja) (AUD-H13).
        FOREACH v_tbl IN ARRAY ARRAY[
            'accounts_securityevent',
            'catalog_inventory_log',
            'django_admin_log'
        ]
        LOOP
            IF to_regclass('public.' || v_tbl) IS NOT NULL THEN
                EXECUTE format('REVOKE ALL ON TABLE public.%I FROM tg_user, PUBLIC', v_tbl);
                EXECUTE format('GRANT SELECT, INSERT ON TABLE public.%I TO tg_user', v_tbl);
            END IF;
            v_seq := pg_get_serial_sequence('public.' || v_tbl, 'id');
            IF v_seq IS NOT NULL THEN
                EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM tg_user, PUBLIC', v_seq);
                EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO tg_user', v_seq);
            END IF;
        END LOOP;
    END IF;
END
$$;
