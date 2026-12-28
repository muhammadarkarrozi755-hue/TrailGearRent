# Graph Report - TrailGearRent  (2026-12-29)

## Corpus Check
- 206 files · ~146,116 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: (none) 3, .example 2, .woff2 2)

## Summary
- 2808 nodes · 5784 edges · 183 communities (93 shown, 90 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 393 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `3f5d631d`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- poc_tambahan.py
- ClientIpWithoutTrustedProxyTests
- accounts/forms.py
- TestCase
- accounts/validators.py
- Langkah 11. Korelasi Serangan Berantai, Analisis 3 Sumber Log & Pembersihan Pasca-Praktikum
- main.js
- composer.json
- InventoryLog
- django_db
- login_view
- services.py
- RentalOrder
- matchers.py
- MiddlewareTests
- BAB III. LANGKAH PRAKTIKUM DAN HASIL
- scan
- crypto.py
- catalog/views.py
- accounts/views.py
- CatalogViewTests
- RegistrationTests
- rentals/views.py
- bump
- .make_order
- PaymentProofTests
- RoleSystemTests
- ProductForm
- url_prefixes.py
- ip_status
- api_compat.py
- ReturnInspectionTests
- BaseAuthTest
- StealthRoleAccessTests
- _annotate_detections
- PatchVerificationBase
- build
- StaffOrderLookupTests
- PasswordChangeForm
- CartItem
- ConcurrencyGuardMiddleware
- catalog/forms.py
- login_bump
- User
- AccountLockoutTests
- ProductController.php
- RentalOrderAdmin
- PermissionsPolicyMiddleware
- 3. Query SQL untuk Semua Tabel Penting
- accounts/models.py
- LoginTests
- EncryptedCharField
- add_item_to_cart
- Source
- backends.py
- .make_user
- DeploymentReadinessTests
- BAB III LANGKAH PRAKTIKUM DAN HASIL
- assign_role
- Envelope
- CheckoutForm
- CustomerSelfCancelTests
- Argon2AndAccountPiiEncryptionTests
- UserAdmin
- log_tail.py
- sniff_pg.py
- showToast
- loader.js
- RegistrationForm
- Envelope
- SecurityTests
- test_request_events.py
- scan-lookup.js
- CartItem
- ev
- auth-forms.js
- Ringkasan Praktikum Modul VI — Konfigurasi Password Policy & Authentication (PostgreSQL Lokal)
- console.js
- tests_security_hardening.py
- accounts/tests.py
- ._record
- Ringkasan Praktikum Modul VII — Least Privilege, Maker-Checker, Audit Log & User Access Review (PostgreSQL & Django)
- build_linux_auto.py
- catalog.js
- _AdminRolePermissionMixin
- LogTailSource
- env
- upload_payment_proof
- serve_lan.sh
- HttpEventsSource
- test_purge.py
- OrderTransitionError
- Product
- primary_role
- manage.py
- ratelimit.py
- 0009_enforce_maker_checker_db_trigger.py
- SafeErrorIntegrationTests
- security.yml
- tests
- tests_safe_errors.py
- backup.sh
- return-inspection.js
- django_apps
- AdminAreaPagesTest
- ConsolePageTests
- SecurityEvent
- steps
- accounts/models.py
- taxonomy.py
- Command
- beacon_server.py
- RentalTestBase
- admin_dashboard
- Patch 6 Temuan TrailGearRent — Bukti Perubahan (Sesudah Patch)
- on
- default_registry
- rentals/admin.py
- Security Console (`secops`)
- settings.py
- BAB V ANALISIS KEAMANAN & KESIMPULAN
- config/middleware.py
- 1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)
- 2025_11_20_000001_create_users_table.php
- re
- PasswordExpiryMiddleware
- catalog/admin.py
- Jebakan "Laravel decoy" — cara pasang di laptop teman
- ngrok_dev.sh
- MaximumLengthValidator
- identity_hash
- Langkah 1. Persiapan Lingkungan & Audit Kondisi Awal (*Baseline*)
- Langkah 2. Aktivasi Audit Logging Database pada PostgreSQL 18 (Menutup Gap G1)
- User
- Langkah 8. Simulasi Attacker D — *Business Logic Abuse* & Verifikasi Audit Admin
- UsernameFormatValidator
- 0006_user_password_changed_at.py
- AdminUserManageAndRateLimitResetTests
- _req_event
- PasswordVisibilityToggleTests
- .fingerprint
- pentest_sim.sh
- install_traps.sh
- laravel_site/README.md
- simulate.sh
- P1Base
- LowercaseValidator
- UppercaseValidator
- Langkah 10. Simulasi Attacker F — Aktivitas Normal & Mencurigakan pada DBMS PostgreSQL
- Langkah 5. Simulasi Attacker A — *Reconnaissance & Authentication Abuse*
- Langkah 7. Simulasi Attacker C — *Input Attack* (SQL Injection & XSS)
- Command
- P0PiiCryptoRegressionTests
- Ringkasan Bukti Praktikum Modul VIII — Audit Trail & Logging Database (TrailGear)
- by_id
- SymbolValidator
- StockAdjustmentForm
- StealthCommonMiddleware
- Langkah 3. Verifikasi & Penjelasan Implementasi Audit Aplikasi (Menutup Gap G2 & G6)
- 2. C3 — Downgrade role menegakkan invariant privilege (KRITIS)

## God Nodes (most connected - your core abstractions)
1. `RentalOrder` - 107 edges
2. `SecurityEvent` - 70 edges
3. `assign_role()` - 66 edges
4. `log_event()` - 62 edges
5. `Envelope` - 52 edges
6. `Product` - 50 edges
7. `add_item_to_cart()` - 47 edges
8. `Cart` - 42 edges
9. `build()` - 38 edges
10. `scan()` - 37 edges

## Surprising Connections (you probably didn't know these)
- `6.1 Linimasa Rekonstruksi Lintas-Lapisan (Aplikasi + DBMS)` --references--> `SecurityEvent`  [INFERRED]
  docs/laporan-praktikum-modul8-audit-trail.md → accounts/models.py
- `7.2 Evaluasi Keamanan Spesifik TrailGear (Berdasarkan Bukti Aktual)` --references--> `SecurityEvent`  [INFERRED]
  docs/laporan-praktikum-modul8-audit-trail.md → accounts/models.py
- `Pengujian Tambahan 7 — Verifikasi Integrasi di Dashboard Admin Security TrailGear (Memakai Akun `admin1` Eksisting)` --references--> `SecurityEvent`  [INFERRED]
  docs/panduan-laporan-modul10-hardening-db.md → accounts/models.py
- `Mekanisme sebelumnya` --references--> `SecurityEvent`  [INFERRED]
  trailgear-verifikasi/README.md → accounts/models.py
- `Yang dipasang` --references--> `login_view()`  [INFERRED]
  trailgear-verifikasi/README.md → accounts/views.py

## Import Cycles
- None detected.

## Communities (183 total, 90 thin omitted)

### Community 0 - "poc_tambahan.py"
Cohesion: 0.21
Nodes (19): authed(), clear_rate_limit(), csrf_from(), curl(), django_setup(), fresh_login(), get(), login() (+11 more)

### Community 3 - "TestCase"
Cohesion: 0.06
Nodes (5): AdminDashboardComprehensiveSecurityTests, CashierCustomersPageTests, PiiAccessLogDedupTests, TemplateInlineScriptAuditTests, UserAccessReviewTests

### Community 5 - "Langkah 11. Korelasi Serangan Berantai, Analisis 3 Sumber Log & Pembersihan Pasca-Praktikum"
Cohesion: 0.25
Nodes (8): 11.1 Jalankan Skenario Serangan Berantai 6 Tahap dari IP Khusus (`198.51.100.77`), 11.2 Rekonstruksi Linimasa Serangan Berantai via Query SQL di `accounts_securityevent`, 11.3 Pemeriksaan Sumber Log 1 — Dashboard Keamanan Admin (Browser), 11.4 Pemeriksaan Sumber Log 2 — Filter Aktivitas Mencurigakan pada `logs/security.log`, 11.5 Pemeriksaan Sumber Log 3 — Baca & Filter Log Audit PostgreSQL 18, 11.6 Rekap Agregasi Tabel `accounts_securityevent`, 11.7 Pembersihan Data Uji & Penyesuaian Produksi Pasca-Praktikum, Langkah 11. Korelasi Serangan Berantai, Analisis 3 Sumber Log & Pembersihan Pasca-Praktikum

### Community 6 - "main.js"
Cohesion: 0.07
Nodes (35): BULAN, BULAN_FULL, calcReturnDate(), calDaysGrid, calendarPopup, calMonthYear, calNext, calPrev (+27 more)

### Community 7 - "composer.json"
Cohesion: 0.07
Nodes (29): autoload, psr-4, config, optimize-autoloader, preferred-install, sort-packages, description, keywords (+21 more)

### Community 8 - "InventoryLog"
Cohesion: 0.19
Nodes (7): cancel_order_by_customer(), _deduct_stock(), _order_quantities(), _restore_stock(), _schedule_proof_cleanup(), OrderStockAggregationAndLockOrderTests, Yang dipasang

### Community 9 - "django_db"
Cohesion: 0.02
Nodes (36): Migration, Migration, Migration, Migration, Migration, Migration, Migration, Migration (+28 more)

### Community 10 - "login_view"
Cohesion: 0.09
Nodes (13): LoginForm, ProfileForm, Meta, admin_login_redirect(), _apply_password_change(), dashboard(), _is_safe_next(), login_view() (+5 more)

### Community 11 - "services.py"
Cohesion: 0.06
Nodes (26): cart_summary(), Cart, Meta, calculate_overdue(), cart_is_valid(), CartError, create_order_from_cart(), _enforce_cart_limits() (+18 more)

### Community 12 - "RentalOrder"
Cohesion: 0.05
Nodes (8): RentalOrder, FinePaymentStatus, IdCardType, Meta, PaymentMethod, Status, pickup_window(), _whatsapp_link()

### Community 13 - "matchers.py"
Cohesion: 0.13
Nodes (7): _any(), _compile(), normalize(), severity_of(), structural_score(), _variants(), NormalizeTests

### Community 15 - "BAB III. LANGKAH PRAKTIKUM DAN HASIL"
Cohesion: 0.07
Nodes (57): 1. Tujuan Praktikum, 1A. Uji Login dengan Password Salah / Tanpa Kredensial Sah (`scram-sha-256`), 1B. Verifikasi Port `5432` Tidak Mendengarkan di IP Jaringan Luar (`0.0.0.0`), 2. Pemetaan Ruang Lingkup & Status Kondisi Saat Ini (*Baseline Nyata*), 3A. Uji `passwordcheck.dll` di PostgreSQL (`psql`), 3B. Uji Password Policy pada Halaman Register Web TrailGear, 5.0.1 Cek daftar role, parameter konfigurasi, dan aturan `pg_hba.conf` awal, 5.0.2 Cek kondisi awal aplikasi & jumlah data eksisting (+49 more)

### Community 16 - "scan"
Cohesion: 0.10
Nodes (6): scan(), RceTests, SqliTests, SsrfTests, TraversalTests, XssTests

### Community 17 - "crypto.py"
Cohesion: 0.13
Nodes (10): _allow_legacy_plaintext_pii(), _build_v2_aad(), _compile_keyring(), _compile_pepper_bytes(), decrypt_value(), DecryptionError, encrypt_value(), get_encryption_keyring() (+2 more)

### Community 18 - "catalog/views.py"
Cohesion: 0.09
Nodes (9): home(), info_page(), _parse_schedule(), product_detail(), product_list(), product_media_file(), _schedule_querystring(), site_info() (+1 more)

### Community 19 - "accounts/views.py"
Cohesion: 0.07
Nodes (35): role_required(), log_event(), admin_categories(), _admin_counts(), admin_inventory_logs(), admin_payments(), admin_product_form(), admin_product_stock() (+27 more)

### Community 20 - "CatalogViewTests"
Cohesion: 0.10
Nodes (3): CatalogViewTests, FrontendAssetAndMetadataTests, SiteInfoAndFooterPagesTests

### Community 22 - "rentals/views.py"
Cohesion: 0.07
Nodes (3): Migration, RequestEvent, Meta

### Community 24 - ".make_order"
Cohesion: 0.11
Nodes (6): complete_return(), set_order_status(), P2AppProofAndPrivacyTests, PiiEncryptionAndMaskingTests, StaffActionTests, StockMutationTests

### Community 27 - "ProductForm"
Cohesion: 0.10
Nodes (10): ProductForm, Meta, validate_product_image(), validate_static_image_filename(), Migration, _extension(), _matches_magic_bytes(), payment_proof_upload_path() (+2 more)

### Community 28 - "url_prefixes.py"
Cohesion: 0.17
Nodes (8): get_secops_api_prefix(), get_staff_portal_prefix(), is_admin_or_secops_path(), is_legacy_staff_or_secops_path(), is_staff_or_secops_path(), _matches_prefix(), _matches_section(), normalize_url_prefix()

### Community 29 - "ip_status"
Cohesion: 0.22
Nodes (3): ip_status(), reset_ip(), P7ResetIpNoFullTableScanTests

### Community 30 - "api_compat.py"
Cohesion: 0.09
Nodes (22): _app_key(), _append_log(), artisan(), backup_index(), beacon(), _clean(), composer_json(), composer_lock() (+14 more)

### Community 34 - "_annotate_detections"
Cohesion: 0.17
Nodes (3): _annotate_detections(), _looks_like_ip(), DetectionLabelTests

### Community 35 - "PatchVerificationBase"
Cohesion: 0.05
Nodes (10): P13PiiAuditOnDetailTests, P16ProxySslHeaderTests, P17PaymentProofReuseTests, P19DatabaseTlsTests, P4DebugDefaultTests, P5OpenRedirectTests, P6AddToCartPostOnlyTests, PatchVerificationBase (+2 more)

### Community 36 - "build"
Cohesion: 0.08
Nodes (10): Actor, build(), ensure_utc(), Network, _attrs_from_description(), DbEventsSource, _role_of(), ReviewRegressionDetectTests (+2 more)

### Community 39 - "CartItem"
Cohesion: 0.14
Nodes (4): RentalOrderItem, Condition, Meta, rupiah()

### Community 41 - "catalog/forms.py"
Cohesion: 0.25
Nodes (3): CategoryForm, Meta, _unique_slug()

### Community 42 - "login_bump"
Cohesion: 0.18
Nodes (6): TrailGearAdminSite, login_blocked(), login_bump(), login_reset(), login_user_key(), Yang dipasang

### Community 45 - "ProductController.php"
Cohesion: 0.08
Nodes (6): ProductController, Controller, Product, {closure#1}(), {closure#2}(), GET /user()

### Community 48 - "3. Query SQL untuk Semua Tabel Penting"
Cohesion: 0.14
Nodes (13): 1. Lokasi & Perintah Cek Semua Log, 2. Cara Masuk `psql` (Interaktif & Cepat), 3.1 Daftar Semua Tabel & Jumlah Baris, 3.2 Tabel User & Role Aplikasi (`accounts_user`, `auth_group`), 3.3 Log Keamanan & Serangan Honeypot (`accounts_securityevent`), 3.4 Pesanan Sewa, Pembayaran, & Detail Barang (`rentals_rental_order`, `rentals_rental_order_item`), 3.5 Katalog Produk, Kategori, & Log Perubahan Stok (`catalog_product`, `catalog_category`, `catalog_inventory_log`), 3.6 Audit Role DBMS, Koneksi Aktif, & Sesi SSL (`pg_roles`, `pg_stat_activity`, `pg_stat_ssl`) (+5 more)

### Community 51 - "EncryptedCharField"
Cohesion: 0.12
Nodes (4): Migration, EncryptedCharField, EncryptedTextField, Migration

### Community 52 - "add_item_to_cart"
Cohesion: 0.07
Nodes (5): add_item_to_cart(), AddToCartViewTests, CartDoSLimitsTests, CartPageTests, CheckoutTests

### Community 55 - ".make_user"
Cohesion: 0.09
Nodes (4): P1AuthRateLimitTests, P1LockoutAndArgonDosTests, P1PreMergeLowFixesTests, P2AppAuthAndSessionHardeningTests

### Community 57 - "BAB III LANGKAH PRAKTIKUM DAN HASIL"
Cohesion: 0.25
Nodes (8): 4.1 Buat akun uji dan pesanan uji sementara melalui Django, 6.1 Skenario B1 & B2 — Customer (`m8_attacker`) Mengakses Langsung URL Kasir & Admin di Browser, 6.2 Skenario B3 — Cashier (`kasir1`) Mengakses Langsung URL & Aksi Admin, 9.1 Skenario E1, E2, dan E3 — Post-Logout Access, Session Replay, dan Forged Session Cookie, BAB III LANGKAH PRAKTIKUM DAN HASIL, Langkah 4. Persiapan Akun & Data Uji Terisolasi (Aman untuk Data Produksi), Langkah 6. Simulasi Attacker B — *Privilege Abuse* (Akses Langsung via URL), Langkah 9. Simulasi Attacker E — *Session Abuse*

### Community 58 - "assign_role"
Cohesion: 0.12
Nodes (7): assign_role(), ensure_roles(), set_role(), _sync_admin_group_permissions(), P1UnifiedAdminLoginTests, EventFeedLabelTests, _FakeSource

### Community 59 - "Envelope"
Cohesion: 0.14
Nodes (4): SourceRegistry, _env(), _FakeSource, RegistryTests

### Community 63 - "UserAdmin"
Cohesion: 0.07
Nodes (22): SecurityEventAdmin, UserAdmin, SecurityEventAppendOnlyTests, 1.1 Lapisan Pencatatan yang Sudah Tersedia di TrailGear, 1.2 Pemetaan Kondisi Awal terhadap Indikator Modul VIII, 1. Audit Kondisi Awal (*Baseline Assessment*), 2. Gap Analysis, 3.1 Tahap 1 — Aktivasi Audit Logging DBMS PostgreSQL 18 (Menutup Gap G1) (+14 more)

### Community 64 - "log_tail.py"
Cohesion: 0.10
Nodes (8): _clip(), LogParser, _parse_ts(), _zone(), LogParserTests, _bar(), _iter_forward(), main()

### Community 65 - "sniff_pg.py"
Cohesion: 0.20
Nodes (5): _is_sensitive_route(), _should_skip_path(), main(), pipe(), to_ascii_dump()

### Community 66 - "showToast"
Cohesion: 0.39
Nodes (6): createIconSvg(), ensureToastContainer(), safeRelativeUrl(), showToast(), dismiss(), startTimer()

### Community 67 - "loader.js"
Cohesion: 0.36
Nodes (5): hideAll(), makeMiniCompassSvg(), restoreButtons(), setButtonLoading(), showOverlay()

### Community 69 - "Envelope"
Cohesion: 0.11
Nodes (19): _actor(), _burst(), _burst_distinct(), _clusters(), Detection, _effective_path_prefixes(), _eligible(), _field() (+11 more)

### Community 71 - "test_request_events.py"
Cohesion: 0.17
Nodes (4): mask_pii(), normalize(), _django_ready(), MaskingTests

### Community 72 - "scan-lookup.js"
Cohesion: 0.43
Nodes (5): createMetaItem(), createPostActionForm(), getCsrfToken(), renderResult(), safePath()

### Community 73 - "CartItem"
Cohesion: 0.16
Nodes (3): CartItem, Meta, CartCalculationTests

### Community 74 - "ev"
Cohesion: 0.12
Nodes (9): collapse_duplicates(), AccessRules, AuthRules, DuplicateCollapseTests, ev(), IntegrityRules, PrivacyRules, rule_ids() (+1 more)

### Community 75 - "auth-forms.js"
Cohesion: 0.43
Nodes (4): hasAllowedSymbol(), isNotCommonOrSimilar(), setReqState(), updatePasswordFeedback()

### Community 76 - "Ringkasan Praktikum Modul VI — Konfigurasi Password Policy & Authentication (PostgreSQL Lokal)"
Cohesion: 0.33
Nodes (5): Catatan Penjelasan Teknis Berdasarkan Output Nyata, Daftar Screenshot yang Perlu Anda Ambil (Sesuai Urutan Langkah), Parameter Praktikum, Ringkasan Praktikum Modul VI — Konfigurasi Password Policy & Authentication (PostgreSQL Lokal), Tabel Hasil Pelaksanaan per Langkah

### Community 77 - "console.js"
Cohesion: 0.18
Nodes (24): actorLabel(), actorShort(), addEvent(), applyTheme(), clockText(), el(), escapeHtml(), fetchEvents() (+16 more)

### Community 79 - "accounts/tests.py"
Cohesion: 0.07
Nodes (8): BaseAuthTest, ContentSecurityPolicyHeaderTests, P0SecurityHardeningTests, P2AppCsvAuditAndJsRedirectTests, P2LegacyHashUpgradeTests, PasswordChangeTests, SessionAndCookieTests, StealthStaffPortalPrefixTests

### Community 81 - "Ringkasan Praktikum Modul VII — Least Privilege, Maker-Checker, Audit Log & User Access Review (PostgreSQL & Django)"
Cohesion: 0.50
Nodes (3): Parameter Praktikum, Ringkasan Praktikum Modul VII — Least Privilege, Maker-Checker, Audit Log & User Access Review (PostgreSQL & Django), Tabel Hasil Pelaksanaan per Langkah

### Community 82 - "build_linux_auto.py"
Cohesion: 0.25
Nodes (7): b64(), _bcrypt(), build_items(), build_orders(), build_users(), main(), make_lnk()

### Community 93 - "LogTailSource"
Cohesion: 0.18
Nodes (3): _iter_lines_reverse(), LogTailSource, LogTailSourceTests

### Community 94 - "env"
Cohesion: 0.11
Nodes (23): DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_SSLMODE, DB_USER, DJANGO_ALLOWED_HOSTS, DJANGO_BEHIND_PROXY (+15 more)

### Community 95 - "upload_payment_proof"
Cohesion: 0.08
Nodes (16): log_pii_access(), PaymentProofUploadForm, Meta, _is_staff_viewer(), _mask_phone(), order_detail(), _order_detail_context(), order_history() (+8 more)

### Community 96 - "serve_lan.sh"
Cohesion: 0.40
Nodes (5): detect_ip(), DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS, DJANGO_DEV_ALLOW_DEBUG_HOSTS, serve_lan.sh script

### Community 99 - "OrderTransitionError"
Cohesion: 0.10
Nodes (13): ReturnInspectionForm, MakerCheckerViolationError, OrderTransitionError, reject_payment_proof(), ReturnValidationError, settle_fine(), P2AppRentalsHardeningTests, customer_cancel_order() (+5 more)

### Community 100 - "Product"
Cohesion: 0.05
Nodes (13): nav_categories(), Command, Category, Meta, InventoryLog, Action, Meta, Product (+5 more)

### Community 101 - "primary_role"
Cohesion: 0.18
Nodes (7): roles(), decorator(), _wrapped(), primary_role(), _build_user_access_review(), cashier_customers(), build_phone_lookup_q()

### Community 103 - "ratelimit.py"
Cohesion: 0.18
Nodes (22): attempt_count(), bump(), _get_epoch(), _global_epoch(), _ip_epoch(), _ip_epoch_key(), is_blocked(), login_id_key() (+14 more)

### Community 107 - "security.yml"
Cohesion: 0.17
Nodes (11): concurrency, cancel-in-progress, group, name, runs-on, jobs, deploy-checks, supply-chain (+3 more)

### Community 108 - "tests"
Cohesion: 0.17
Nodes (12): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, tests, env, image, options, ports (+4 more)

### Community 109 - "tests_safe_errors.py"
Cohesion: 0.15
Nodes (7): _dev_close_connections(), SafeErrorMiddleware, _boom(), _db_down(), _db_interface_error(), _not_found(), SafeErrorMiddlewareTests

### Community 112 - "django_apps"
Cohesion: 0.15
Nodes (3): CatalogConfig, RentalsConfig, SecopsConfig

### Community 116 - "SecurityEvent"
Cohesion: 0.15
Nodes (10): Command, SecurityEvent, Meta, 4 & 5. Hasil Eksekusi Skenario Simulasi Attacker & Matriks Analisis, 4.1 Matriks Hasil Eksekusi 20 Skenario Pengujian, 4.2 Rekonstruksi Korelasi Serangan Berantai 6 Tahap (`IP = 198.51.100.77`), BAB IV MATRIKS HASIL PENGUJIAN & KORELASI SERANGAN, 3. C1b — Audit `SecurityEvent` untuk login admin (TINGGI) (+2 more)

### Community 117 - "steps"
Cohesion: 0.33
Nodes (10): steps, name, run, uses, with, steps, steps, cache (+2 more)

### Community 118 - "accounts/models.py"
Cohesion: 0.14
Nodes (11): Command, _rotate_all(), backfill_user_pii(), Migration, blind_index(), extract_last4(), mask_nik(), normalize_nik() (+3 more)

### Community 119 - "taxonomy.py"
Cohesion: 0.16
Nodes (4): classify(), label_of(), severity_of(), LabelCoverageTests

### Community 122 - "beacon_server.py"
Cohesion: 0.15
Nodes (3): allow(), H, main()

### Community 123 - "RentalTestBase"
Cohesion: 0.07
Nodes (6): DbConstraintsAndProofSha256Tests, FloatingToastAjaxTests, MakerCheckerSeparationTests, P1ErrorAndFrontendRegressionTests, P2DbHardeningTests, RentalTestBase

### Community 124 - "admin_dashboard"
Cohesion: 0.20
Nodes (6): admin_dashboard(), cashier_dashboard(), open_orders_for_dashboard(), recent_orders(), staff_order_list(), staff_stats()

### Community 125 - "Patch 6 Temuan TrailGearRent — Bukti Perubahan (Sesudah Patch)"
Cohesion: 0.18
Nodes (10): 4. H5 — `Cache-Control` penyaji bukti bayar (TINGGI), 5. H2 — Validasi stok agregat (TINGGI), Bukti, Bukti (uji fungsional, bukan hanya baca kode), Cara menyalakan ulang, Patch 6 Temuan TrailGearRent — Bukti Perubahan (Sesudah Patch), Ringkasan patch, State yang ditinggalkan (+2 more)

### Community 126 - "on"
Cohesion: 0.29
Nodes (7): on, pull_request, push, schedule, workflow_dispatch, branches, cron

### Community 127 - "default_registry"
Cohesion: 0.08
Nodes (19): has_role(), user_role_names(), admin_required(), _wrapped(), build_registry(), cfg_enabled(), detections(), events() (+11 more)

### Community 128 - "rentals/admin.py"
Cohesion: 0.20
Nodes (4): build_nik_lookup_q(), CartAdmin, CartItemInline, RentalOrderItemInline

### Community 129 - "Security Console (`secops`)"
Cohesion: 0.25
Nodes (7): Konfigurasi (`settings.SECOPS`), Menjalankan test, Permukaan, Retensi telemetri, Security Console (`secops`), Struktur, Tiga keadaan `signals`

### Community 130 - "settings.py"
Cohesion: 0.13
Nodes (5): _decode_b64_key(), load_field_hash_pepper(), parse_field_encryption_keys(), _file_sha256(), _sha()

### Community 131 - "BAB V ANALISIS KEAMANAN & KESIMPULAN"
Cohesion: 0.25
Nodes (7): 5.1 Jawaban Pertanyaan Analisis Keamanan Modul VIII, 5.2 Analisis Keamanan Spesifik TrailGear, 5.3 Ringkasan Penyesuaian MySQL ke PostgreSQL 18, 5.4 Tabel Indikator Keberhasilan Modul VIII, 5.5 Kesimpulan & Rekomendasi, BAB V ANALISIS KEAMANAN & KESIMPULAN, Panduan Eksekusi Mandiri & Draf Laporan Praktikum Modul VIII: Konfigurasi Audit Trail dan Logging Database — TrailGear (Django + PostgreSQL 18)

### Community 132 - "config/middleware.py"
Cohesion: 0.17
Nodes (9): _error_ref(), _guarded_close_old_connections(), _record_last_exception(), _error_ref(), _render(), safe_404(), safe_500(), safe_503() (+1 more)

### Community 133 - "1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)"
Cohesion: 0.11
Nodes (9): TrailGearAuthenticationForm, AccountsConfig, warn_dev_profile_on_network(), 1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS), Bukti, Catatan implementasi, Mekanisme sebelumnya, Penemuan turunan saat verifikasi runtime (penting!) (+1 more)

### Community 134 - "2025_11_20_000001_create_users_table.php"
Cohesion: 0.31
Nodes (3): {closure#1}(), {closure#2}(), {closure#3}()

### Community 135 - "re"
Cohesion: 0.12
Nodes (20): auth_msg(), main(), _base(), beacon(), dump_db(), _dump_html(), find_db_cfgs(), find_webroots() (+12 more)

### Community 138 - "Jebakan "Laravel decoy" — cara pasang di laptop teman"
Cohesion: 0.20
Nodes (9): 1. Ekstrak ke root repo, 2. Pasang, 3. Jalankan layanan, 4. Uji, 5. Setelah korban kena, 5b. Yang dikunci: WEBSITE lawan, bukan folder home, 5c. Pakai ngrok (1 tunnel cukup, tidak perlu 8081), Isi paket (+1 more)

### Community 144 - "ngrok_dev.sh"
Cohesion: 0.33
Nodes (4): DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS, DJANGO_DEV_ALLOW_DEBUG_HOSTS, ngrok_dev.sh script

### Community 147 - "Langkah 1. Persiapan Lingkungan & Audit Kondisi Awal (*Baseline*)"
Cohesion: 0.40
Nodes (5): 1.1 Masuk ke folder proyek dan jalankan pemeriksaan kesehatan Django, 1.2 Cek kondisi awal parameter logging PostgreSQL 18, 1.3 Cek jumlah baris awal tabel audit aplikasi, 1.4 Jalankan server pengembangan Django di jendela PowerShell terpisah, Langkah 1. Persiapan Lingkungan & Audit Kondisi Awal (*Baseline*)

### Community 148 - "Langkah 2. Aktivasi Audit Logging Database pada PostgreSQL 18 (Menutup Gap G1)"
Cohesion: 0.40
Nodes (5): 2.1 Jalankan perintah `ALTER SYSTEM` untuk mengaktifkan parameter audit logging, 2.2 Restart PostgreSQL agar `logging_collector = 'on'` aktif sepenuhnya, 2.3 Verifikasi seluruh parameter audit logging aktif dan cek lokasi file log aktif, 2.4 Verifikasi tampilan status DBMS Audit di Dashboard Keamanan Admin (Browser), Langkah 2. Aktivasi Audit Logging Database pada PostgreSQL 18 (Menutup Gap G1)

### Community 150 - "Langkah 8. Simulasi Attacker D — *Business Logic Abuse* & Verifikasi Audit Admin"
Cohesion: 0.40
Nodes (5): 8.1 Skenario D1 & D2 — IDOR Read & IDOR Write ke Pesanan Milik `m8_victim`, 8.2 Skenario D3 — Unauthorized Status Change & Pelanggaran Maker–Checker (*Self-Approval*), 8.3 Skenario D4 — Akses Tanpa Hak ke Manajemen Produk/Stok Admin, 8.4 Verifikasi Penutupan Gap G2 (`G2-VERIFY`) — Aksi Sensitif Admin Kini Tercatat, Langkah 8. Simulasi Attacker D — *Business Logic Abuse* & Verifikasi Audit Admin

### Community 170 - "Langkah 10. Simulasi Attacker F — Aktivitas Normal & Mencurigakan pada DBMS PostgreSQL"
Cohesion: 0.50
Nodes (4): 10.1 Skenario F1 — Aktivitas Data Normal (`CREATE`, `INSERT`, `SELECT`), 10.2 Skenario F2 — Aktivitas Destruktif Aman (`DROP TABLE` Dummy & Percobaan `DELETE` Tabel Audit), 10.3 Skenario F3 — Login Gagal Langsung ke Database PostgreSQL, Langkah 10. Simulasi Attacker F — Aktivitas Normal & Mencurigakan pada DBMS PostgreSQL

### Community 171 - "Langkah 5. Simulasi Attacker A — *Reconnaissance & Authentication Abuse*"
Cohesion: 0.50
Nodes (4): 5.1 Skenario A1 — Brute-Force Login (6× dari IP sama -> `429`, lalu 5× dari IP berbeda -> `ACCOUNT_LOCKED`), 5.2 Skenario A2 — *User Enumeration* (Akun Ada vs Akun Tidak Ada) di Browser, 5.3 Skenario A3 — Login ke Akun Nonaktif (`m8_disabled`) & Akun Terkunci (`m8_victim`), Langkah 5. Simulasi Attacker A — *Reconnaissance & Authentication Abuse*

### Community 172 - "Langkah 7. Simulasi Attacker C — *Input Attack* (SQL Injection & XSS)"
Cohesion: 0.50
Nodes (4): 7.1 Skenario C1 — SQL Injection pada Form Login, 7.2 Skenario C2 — SQL Injection pada Pencarian Katalog, 7.3 Skenario C3 — Reflected XSS & Stored XSS, Langkah 7. Simulasi Attacker C — *Input Attack* (SQL Injection & XSS)

### Community 181 - "Langkah 3. Verifikasi & Penjelasan Implementasi Audit Aplikasi (Menutup Gap G2 & G6)"
Cohesion: 0.67
Nodes (3): 3.2 Jalankan unit test verifikasi audit Admin & *User Access Review*, 3.3 Verifikasi pencatatan kegagalan CSRF ke `logs/security.log`, Langkah 3. Verifikasi & Penjelasan Implementasi Audit Aplikasi (Menutup Gap G2 & G6)

### Community 182 - "2. C3 — Downgrade role menegakkan invariant privilege (KRITIS)"
Cohesion: 0.67
Nodes (3): 2. C3 — Downgrade role menegakkan invariant privilege (KRITIS), Bukti, Mekanisme sebelumnya

## Knowledge Gaps
- **7 isolated node(s):** `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_DEV_ALLOW_DEBUG_HOSTS`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` (+2 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1160 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **90 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `SecurityEvent` connect `SecurityEvent` to `poc_tambahan.py`, `1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)`, `catalog/admin.py`, `BAB III. LANGKAH PRAKTIKUM DAN HASIL`, `identity_hash`, `accounts/views.py`, `rentals/views.py`, `.make_order`, `PaymentProofTests`, `ReturnInspectionTests`, `PatchVerificationBase`, `build`, `login_bump`, `accounts/models.py`, `assign_role`, `CustomerSelfCancelTests`, `UserAdmin`, `accounts/tests.py`, `upload_payment_proof`, `test_purge.py`, `OrderTransitionError`, `RentalTestBase`, `default_registry`?**
  _High betweenness centrality (0.100) - this node is a cross-community bridge._
- **Are the 55 inferred relationships involving `RentalOrder` (e.g. with `_rotate_all()` and `P1Base`) actually correct?**
  _`RentalOrder` has 55 INFERRED edges - model-reasoned connections that need verification._
- **What connects `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_DEV_ALLOW_DEBUG_HOSTS` to the rest of the system?**
  _7 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `TestCase` be split into smaller, more focused modules?**
  _Cohesion score 0.06451612903225806 - nodes in this community are weakly interconnected._
- **Why does `log_event()` connect `accounts/views.py` to `poc_tambahan.py`, `OrderTransitionError`, `primary_role`, `catalog/admin.py`, `login_bump`, `login_view`, `accounts/tests.py`, `accounts/models.py`, `SecurityEvent`, `Langkah 3. Verifikasi & Penjelasan Implementasi Audit Aplikasi (Menutup Gap G2 & G6)`, `rentals/views.py`, `DeploymentReadinessTests`, `assign_role`, `default_registry`, `upload_payment_proof`, `UserAdmin`?**
  _High betweenness centrality (0.073) - this node is a cross-community bridge._
- **Are the 48 inferred relationships involving `SecurityEvent` (e.g. with `TrailGearAdminSite` and `UserAdmin`) actually correct?**
  _`SecurityEvent` has 48 INFERRED edges - model-reasoned connections that need verification._
- **Should `main.js` be split into smaller, more focused modules?**
  _Cohesion score 0.06970128022759602 - nodes in this community are weakly interconnected._