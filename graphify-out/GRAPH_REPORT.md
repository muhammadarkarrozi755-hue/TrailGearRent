# Graph Report - TrailGearRent  (2026-12-29)

## Corpus Check
- 220 files · ~146,116 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 6 file(s) not represented in the graph (top: .example 2, (none) 2, .woff2 2)

## Summary
- 2788 nodes · 5774 edges · 164 communities (87 shown, 77 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 399 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `11565548`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- poc_tambahan.py
- ClientIpWithoutTrustedProxyTests
- register
- TestCase
- accounts/validators.py
- BAB III LANGKAH PRAKTIKUM DAN HASIL
- main.js
- django_site/accounts/views.py
- assign_role
- django_db
- PasswordChangeForm
- services.py
- RentalOrder
- .make_order
- secops/middleware.py
- BAB III. LANGKAH PRAKTIKUM DAN HASIL
- scan
- crypto.py
- catalog/views.py
- accounts/views.py
- CatalogViewTests
- RegistrationTests
- django_conf
- bump
- PiiEncryptionAndMaskingTests
- PaymentProofTests
- RoleSystemTests
- rentals/validators.py
- url_prefixes.py
- ip_status
- api_compat.py
- ReturnInspectionTests
- BaseAuthTest
- StealthRoleAccessTests
- _annotate_detections
- PatchVerificationBase
- build
- Cart
- SecurityTests
- CartItem
- ConcurrencyGuardMiddleware
- catalog/forms.py
- login_bump
- User
- AccountLockoutTests
- ProductForm
- PermissionsPolicyMiddleware
- 3. Query SQL untuk Semua Tabel Penting
- log_event
- LoginTests
- EncryptedCharField
- add_item_to_cart
- catalog/validators.py
- P1UnifiedAdminLoginTests
- .make_user
- DeploymentReadinessTests
- CashierCustomersPageTests
- ensure_roles
- Envelope
- rentals/forms.py
- CustomerSelfCancelTests
- default_registry
- UserAdmin
- log_tail.py
- config/middleware.py
- showToast
- loader.js
- sniff_pg.py
- Envelope
- DbConstraintsAndProofSha256Tests
- ContentSecurityPolicyHeaderTests
- scan-lookup.js
- Yang dipasang
- ev
- auth-forms.js
- Ringkasan Praktikum Modul VI — Konfigurasi Password Policy & Authentication (PostgreSQL Lokal)
- console.js
- tests_security_hardening.py
- accounts/tests.py
- MakerCheckerSeparationTests
- Ringkasan Praktikum Modul VII — Least Privilege, Maker-Checker, Audit Log & User Access Review (PostgreSQL & Django)
- secops/middleware.py
- catalog.js
- _AdminRolePermissionMixin
- LogTailSource
- env
- rentals/views.py
- serve_lan.sh
- test_purge.py
- set_order_status
- Product
- django_conf
- P0PiiCryptoRegressionTests
- ratelimit.py
- os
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
- 0003_create_roles.py
- .__call__
- beacon_server.py
- rentals/tests.py
- primary_role
- Patch 6 Temuan TrailGearRent — Bukti Perubahan (Sesudah Patch)
- on
- api.py
- RequestEvent
- Security Console (`secops`)
- BAB V ANALISIS KEAMANAN & KESIMPULAN
- config/views.py
- 1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)
- 0016_security_event_append_only.py
- re
- 1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)
- 0021_drop_sec_events_no_delete_rule.py
- Jebakan "Laravel decoy" — cara pasang di laptop teman
- ngrok_dev.sh
- trailgear-api (Django 5.1 + DRF)
- Command
- 0006_user_password_changed_at.py
- SecopsConfig
- django_site/rentals/models.py
- Command
- django_site/catalog/apps.py
- db_backup.sh
- AdminUserManageAndRateLimitResetTests
- django_site/rentals/apps.py
- pentest_sim.sh
- install_traps.sh
- simulate.sh

## God Nodes (most connected - your core abstractions)
1. `RentalOrder` - 107 edges
2. `SecurityEvent` - 70 edges
3. `assign_role()` - 66 edges
4. `log_event()` - 62 edges
5. `Product` - 52 edges
6. `Envelope` - 52 edges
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
- `1.2 Pemetaan Kondisi Awal terhadap Indikator Modul VIII` --references--> `InventoryLog`  [INFERRED]
  docs/laporan-praktikum-modul8-audit-trail.md → catalog/models.py

## Import Cycles
- None detected.

## Communities (164 total, 77 thin omitted)

### Community 0 - "poc_tambahan.py"
Cohesion: 0.21
Nodes (19): authed(), clear_rate_limit(), csrf_from(), curl(), django_setup(), fresh_login(), get(), login() (+11 more)

### Community 2 - "register"
Cohesion: 0.09
Nodes (7): LoginForm, ProfileForm, Meta, RegistrationForm, Meta, validate_phone_number(), admin_user_add()

### Community 3 - "TestCase"
Cohesion: 0.07
Nodes (5): AdminDashboardComprehensiveSecurityTests, PasswordVisibilityToggleTests, PiiAccessLogDedupTests, TemplateInlineScriptAuditTests, UserAccessReviewTests

### Community 4 - "accounts/validators.py"
Cohesion: 0.07
Nodes (6): DigitValidator, LowercaseValidator, MaximumLengthValidator, SymbolValidator, UppercaseValidator, UsernameFormatValidator

### Community 5 - "BAB III LANGKAH PRAKTIKUM DAN HASIL"
Cohesion: 0.05
Nodes (43): 10.1 Skenario F1 — Aktivitas Data Normal (`CREATE`, `INSERT`, `SELECT`), 10.2 Skenario F2 — Aktivitas Destruktif Aman (`DROP TABLE` Dummy & Percobaan `DELETE` Tabel Audit), 10.3 Skenario F3 — Login Gagal Langsung ke Database PostgreSQL, 11.1 Jalankan Skenario Serangan Berantai 6 Tahap dari IP Khusus (`198.51.100.77`), 11.2 Rekonstruksi Linimasa Serangan Berantai via Query SQL di `accounts_securityevent`, 11.3 Pemeriksaan Sumber Log 1 — Dashboard Keamanan Admin (Browser), 11.4 Pemeriksaan Sumber Log 2 — Filter Aktivitas Mencurigakan pada `logs/security.log`, 11.5 Pemeriksaan Sumber Log 3 — Baca & Filter Log Audit PostgreSQL 18 (+35 more)

### Community 6 - "main.js"
Cohesion: 0.07
Nodes (35): BULAN, BULAN_FULL, calcReturnDate(), calDaysGrid, calendarPopup, calMonthYear, calNext, calPrev (+27 more)

### Community 7 - "django_site/accounts/views.py"
Cohesion: 0.14
Nodes (10): User, Role, UserSerializer, Meta, UserViewSet, Product, Meta, ProductSerializer (+2 more)

### Community 8 - "assign_role"
Cohesion: 0.14
Nodes (4): assign_role(), set_role(), P1UnifiedAdminLoginTests, P2AppAuthAndSessionHardeningTests

### Community 9 - "django_db"
Cohesion: 0.03
Nodes (28): Migration, Migration, Migration, Migration, Migration, Migration, Migration, Migration (+20 more)

### Community 10 - "PasswordChangeForm"
Cohesion: 0.09
Nodes (13): PasswordChangeForm, admin_login_redirect(), admin_product_stock(), admin_profile_settings(), _apply_password_change(), dashboard(), _first_error_message(), _is_safe_next() (+5 more)

### Community 11 - "services.py"
Cohesion: 0.07
Nodes (20): InventoryLog, Action, Meta, CartError, _deduct_stock(), _enforce_cart_limits(), _ensure_session_key(), _merge_cart() (+12 more)

### Community 12 - "RentalOrder"
Cohesion: 0.06
Nodes (7): RentalOrder, FinePaymentStatus, IdCardType, Meta, PaymentMethod, Status, _whatsapp_link()

### Community 14 - "secops/middleware.py"
Cohesion: 0.06
Nodes (10): mask_pii(), normalize(), RequestTelemetryMiddleware, _under_test(), HttpEventsSource, _django_ready(), HttpSourceTests, MaskingTests (+2 more)

### Community 15 - "BAB III. LANGKAH PRAKTIKUM DAN HASIL"
Cohesion: 0.07
Nodes (57): 1. Tujuan Praktikum, 1A. Uji Login dengan Password Salah / Tanpa Kredensial Sah (`scram-sha-256`), 1B. Verifikasi Port `5432` Tidak Mendengarkan di IP Jaringan Luar (`0.0.0.0`), 2. Pemetaan Ruang Lingkup & Status Kondisi Saat Ini (*Baseline Nyata*), 3A. Uji `passwordcheck.dll` di PostgreSQL (`psql`), 3B. Uji Password Policy pada Halaman Register Web TrailGear, 5.0.1 Cek daftar role, parameter konfigurasi, dan aturan `pg_hba.conf` awal, 5.0.2 Cek kondisi awal aplikasi & jumlah data eksisting (+49 more)

### Community 16 - "scan"
Cohesion: 0.06
Nodes (13): _any(), _compile(), normalize(), scan(), severity_of(), structural_score(), _variants(), NormalizeTests (+5 more)

### Community 17 - "crypto.py"
Cohesion: 0.09
Nodes (14): P2AppCryptoSettingsAndDocsTests, _allow_legacy_plaintext_pii(), _build_v2_aad(), _compile_keyring(), _compile_pepper_bytes(), _decode_b64_key(), decrypt_value(), DecryptionError (+6 more)

### Community 18 - "catalog/views.py"
Cohesion: 0.09
Nodes (9): home(), info_page(), _parse_schedule(), product_detail(), product_list(), product_media_file(), _schedule_querystring(), site_info() (+1 more)

### Community 19 - "accounts/views.py"
Cohesion: 0.07
Nodes (23): role_required(), decorator(), admin_categories(), _admin_counts(), admin_dashboard(), admin_inventory_logs(), admin_payments(), admin_product_form() (+15 more)

### Community 20 - "CatalogViewTests"
Cohesion: 0.10
Nodes (3): CatalogViewTests, FrontendAssetAndMetadataTests, SiteInfoAndFooterPagesTests

### Community 22 - "django_conf"
Cohesion: 0.07
Nodes (5): Migration, nav_categories(), Category, Meta, generate_order_code()

### Community 23 - "bump"
Cohesion: 0.25
Nodes (3): attempt_count(), bump(), P2AppRateLimitTests

### Community 27 - "rentals/validators.py"
Cohesion: 0.32
Nodes (3): Migration, _extension(), payment_proof_upload_path()

### Community 28 - "url_prefixes.py"
Cohesion: 0.25
Nodes (8): get_secops_api_prefix(), get_staff_portal_prefix(), is_admin_or_secops_path(), is_legacy_staff_or_secops_path(), is_staff_or_secops_path(), _matches_prefix(), _matches_section(), normalize_url_prefix()

### Community 29 - "ip_status"
Cohesion: 0.22
Nodes (6): ip_status(), login_ip_key(), register_blocked(), register_bump(), register_key(), P7ResetIpNoFullTableScanTests

### Community 30 - "api_compat.py"
Cohesion: 0.09
Nodes (22): _append_log(), backup_index(), beacon(), _clean(), _decoy_secret_key(), _django(), django_csrftoken(), django_log() (+14 more)

### Community 33 - "StealthRoleAccessTests"
Cohesion: 0.10
Nodes (4): HoneypotTrapTests, StealthRoleAccessTests, _is_sensitive_route(), _should_skip_path()

### Community 34 - "_annotate_detections"
Cohesion: 0.17
Nodes (3): _annotate_detections(), _looks_like_ip(), DetectionLabelTests

### Community 35 - "PatchVerificationBase"
Cohesion: 0.05
Nodes (8): P11IdentifierHashLogTests, P16ProxySslHeaderTests, P19DatabaseTlsTests, P4DebugDefaultTests, P5OpenRedirectTests, P6AddToCartPostOnlyTests, PatchVerificationBase, R3DatabaseConstraintTests

### Community 36 - "build"
Cohesion: 0.07
Nodes (10): Actor, build(), ensure_utc(), Network, _attrs_from_description(), DbEventsSource, _role_of(), ReviewRegressionDetectTests (+2 more)

### Community 37 - "Cart"
Cohesion: 0.06
Nodes (10): P1Base, P13PiiAuditOnDetailTests, P17PaymentProofReuseTests, R2UploadAndCartLimitsTests, Cart, Meta, calculate_overdue(), cart_is_valid() (+2 more)

### Community 39 - "CartItem"
Cohesion: 0.07
Nodes (9): CartAdmin, CartItemInline, RentalOrderItemInline, CartItem, Meta, RentalOrderItem, Condition, Meta (+1 more)

### Community 41 - "catalog/forms.py"
Cohesion: 0.18
Nodes (3): CategoryForm, Meta, _unique_slug()

### Community 42 - "login_bump"
Cohesion: 0.15
Nodes (9): TrailGearAdminSite, identity_hash(), login_blocked(), login_bump(), login_id_key(), login_keys(), login_reset(), login_user_key() (+1 more)

### Community 46 - "ProductForm"
Cohesion: 0.18
Nodes (3): ProductForm, Meta, validate_static_image_filename()

### Community 48 - "3. Query SQL untuk Semua Tabel Penting"
Cohesion: 0.14
Nodes (13): 1. Lokasi & Perintah Cek Semua Log, 2. Cara Masuk `psql` (Interaktif & Cepat), 3.1 Daftar Semua Tabel & Jumlah Baris, 3.2 Tabel User & Role Aplikasi (`accounts_user`, `auth_group`), 3.3 Log Keamanan & Serangan Honeypot (`accounts_securityevent`), 3.4 Pesanan Sewa, Pembayaran, & Detail Barang (`rentals_rental_order`, `rentals_rental_order_item`), 3.5 Katalog Produk, Kategori, & Log Perubahan Stok (`catalog_product`, `catalog_category`, `catalog_inventory_log`), 3.6 Audit Role DBMS, Koneksi Aktif, & Sesi SSL (`pg_roles`, `pg_stat_activity`, `pg_stat_ssl`) (+5 more)

### Community 49 - "log_event"
Cohesion: 0.10
Nodes (21): admin_reset_ratelimit(), admin_user_manage(), admin_user_toggle(), _deny_superuser_target(), logout_view(), 3.2 Tahap 2 — Penguatan Audit Trail Aplikasi & CSRF File Logging (Menutup Gap G2 & G6), B. Belum Tersedia tetapi Relevan -> Masuk Rencana Implementasi / Rekomendasi, 1. Kondisi Audit Trail TrailGear Sebelum Aktivasi DBMS Logging (+13 more)

### Community 51 - "EncryptedCharField"
Cohesion: 0.12
Nodes (4): Migration, EncryptedCharField, EncryptedTextField, Migration

### Community 52 - "add_item_to_cart"
Cohesion: 0.08
Nodes (4): add_item_to_cart(), AddToCartViewTests, CartPageTests, CheckoutTests

### Community 53 - "catalog/validators.py"
Cohesion: 0.24
Nodes (4): validate_product_image(), _matches_magic_bytes(), validate_original_name(), validate_payment_proof()

### Community 55 - ".make_user"
Cohesion: 0.11
Nodes (3): Argon2AndAccountPiiEncryptionTests, P1AuthRateLimitTests, P1LockoutAndArgonDosTests

### Community 56 - "DeploymentReadinessTests"
Cohesion: 0.15
Nodes (3): PasswordExpiryMiddleware, DeploymentReadinessTests, FriendHardeningPortTests

### Community 58 - "ensure_roles"
Cohesion: 0.19
Nodes (4): ensure_roles(), _sync_admin_group_permissions(), EventFeedLabelTests, _FakeSource

### Community 59 - "Envelope"
Cohesion: 0.09
Nodes (5): SourceRegistry, Source, _env(), _FakeSource, RegistryTests

### Community 63 - "UserAdmin"
Cohesion: 0.07
Nodes (22): SecurityEventAdmin, UserAdmin, SecurityEventAppendOnlyTests, 1.1 Lapisan Pencatatan yang Sudah Tersedia di TrailGear, 1.2 Pemetaan Kondisi Awal terhadap Indikator Modul VIII, 1. Audit Kondisi Awal (*Baseline Assessment*), 2. Gap Analysis, 3.1 Tahap 1 — Aktivasi Audit Logging DBMS PostgreSQL 18 (Menutup Gap G1) (+14 more)

### Community 64 - "log_tail.py"
Cohesion: 0.10
Nodes (8): _clip(), LogParser, _parse_ts(), _zone(), LogParserTests, _bar(), _iter_forward(), main()

### Community 65 - "config/middleware.py"
Cohesion: 0.11
Nodes (4): _guarded_close_old_connections(), _record_last_exception(), StealthCommonMiddleware, main()

### Community 66 - "showToast"
Cohesion: 0.39
Nodes (6): createIconSvg(), ensureToastContainer(), safeRelativeUrl(), showToast(), dismiss(), startTimer()

### Community 67 - "loader.js"
Cohesion: 0.36
Nodes (5): hideAll(), makeMiniCompassSvg(), restoreButtons(), setButtonLoading(), showOverlay()

### Community 68 - "sniff_pg.py"
Cohesion: 0.39
Nodes (3): main(), pipe(), to_ascii_dump()

### Community 69 - "Envelope"
Cohesion: 0.08
Nodes (22): _actor(), _burst(), _burst_distinct(), _clusters(), Detection, _effective_path_prefixes(), _eligible(), _field() (+14 more)

### Community 72 - "scan-lookup.js"
Cohesion: 0.43
Nodes (5): createMetaItem(), createPostActionForm(), getCsrfToken(), renderResult(), safePath()

### Community 74 - "ev"
Cohesion: 0.10
Nodes (11): collapse_duplicates(), by_id(), AccessRules, AuthRules, DuplicateCollapseTests, ev(), IntegrityRules, PrivacyRules (+3 more)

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
Cohesion: 0.09
Nodes (8): BaseAuthTest, P0SecurityHardeningTests, P1PreMergeLowFixesTests, P2AppCsvAuditAndJsRedirectTests, P2LegacyHashUpgradeTests, PasswordChangeTests, SessionAndCookieTests, StealthStaffPortalPrefixTests

### Community 81 - "Ringkasan Praktikum Modul VII — Least Privilege, Maker-Checker, Audit Log & User Access Review (PostgreSQL & Django)"
Cohesion: 0.50
Nodes (3): Parameter Praktikum, Ringkasan Praktikum Modul VII — Least Privilege, Maker-Checker, Audit Log & User Access Review (PostgreSQL & Django), Tabel Hasil Pelaksanaan per Langkah

### Community 93 - "LogTailSource"
Cohesion: 0.18
Nodes (3): _iter_lines_reverse(), LogTailSource, LogTailSourceTests

### Community 94 - "env"
Cohesion: 0.11
Nodes (23): DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_SSLMODE, DB_USER, DJANGO_ALLOWED_HOSTS, DJANGO_BEHIND_PROXY (+15 more)

### Community 95 - "rentals/views.py"
Cohesion: 0.06
Nodes (37): PaymentProofUploadForm, Meta, cancel_order_by_customer(), complete_return(), get_cart(), MakerCheckerViolationError, OrderTransitionError, reject_payment_proof() (+29 more)

### Community 96 - "serve_lan.sh"
Cohesion: 0.40
Nodes (5): detect_ip(), DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS, DJANGO_DEV_ALLOW_DEBUG_HOSTS, serve_lan.sh script

### Community 100 - "Product"
Cohesion: 0.08
Nodes (7): Command, Product, Condition, Meta, PriceType, CatalogModelTests, P1CatalogAdminAndSafeImageTests

### Community 101 - "django_conf"
Cohesion: 0.14
Nodes (6): Migration, Migration, Migration, Migration, Migration, Migration

### Community 103 - "ratelimit.py"
Cohesion: 0.23
Nodes (16): _get_epoch(), _global_epoch(), _ip_epoch(), _ip_epoch_key(), is_blocked(), password_change_blocked(), password_change_bump(), password_change_ip_key() (+8 more)

### Community 104 - "os"
Cohesion: 0.11
Nodes (5): b64(), main(), make_lnk(), main(), main()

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
Cohesion: 0.17
Nodes (3): CatalogConfig, RentalsConfig, AccountsConfig

### Community 116 - "SecurityEvent"
Cohesion: 0.05
Nodes (24): Command, SecurityEvent, Meta, client_ip(), log_event(), log_pii_access(), _safe_text(), admin_security() (+16 more)

### Community 117 - "steps"
Cohesion: 0.33
Nodes (10): steps, name, run, uses, with, steps, steps, cache (+2 more)

### Community 118 - "accounts/models.py"
Cohesion: 0.10
Nodes (12): Command, _rotate_all(), backfill_user_pii(), Migration, blind_index(), build_nik_lookup_q(), extract_last4(), mask_nik() (+4 more)

### Community 119 - "taxonomy.py"
Cohesion: 0.16
Nodes (4): classify(), label_of(), severity_of(), LabelCoverageTests

### Community 123 - "rentals/tests.py"
Cohesion: 0.06
Nodes (9): cart_summary(), ReturnInspectionForm, CartCalculationTests, FloatingToastAjaxTests, P1ErrorAndFrontendRegressionTests, P2AppProofAndPrivacyTests, P2AppRentalsHardeningTests, RentalTestBase (+1 more)

### Community 124 - "primary_role"
Cohesion: 0.13
Nodes (5): roles(), _wrapped(), primary_role(), user_role_names(), _build_user_access_review()

### Community 125 - "Patch 6 Temuan TrailGearRent — Bukti Perubahan (Sesudah Patch)"
Cohesion: 0.15
Nodes (12): 4. H5 — `Cache-Control` penyaji bukti bayar (TINGGI), 5. H2 — Validasi stok agregat (TINGGI), 6. M7 — Lookup kasir: prefix ditolak, NIK dimasking, audit baca (SEDANG), Bukti, Bukti, Bukti (uji fungsional, bukan hanya baca kode), Cara menyalakan ulang, Patch 6 Temuan TrailGearRent — Bukti Perubahan (Sesudah Patch) (+4 more)

### Community 126 - "on"
Cohesion: 0.29
Nodes (7): on, pull_request, push, schedule, workflow_dispatch, branches, cron

### Community 127 - "api.py"
Cohesion: 0.12
Nodes (14): has_role(), admin_required(), _wrapped(), build_registry(), cfg_enabled(), detections(), events(), health() (+6 more)

### Community 129 - "Security Console (`secops`)"
Cohesion: 0.25
Nodes (7): Konfigurasi (`settings.SECOPS`), Menjalankan test, Permukaan, Retensi telemetri, Security Console (`secops`), Struktur, Tiga keadaan `signals`

### Community 131 - "BAB V ANALISIS KEAMANAN & KESIMPULAN"
Cohesion: 0.33
Nodes (6): 5.1 Jawaban Pertanyaan Analisis Keamanan Modul VIII, 5.2 Analisis Keamanan Spesifik TrailGear, 5.3 Ringkasan Penyesuaian MySQL ke PostgreSQL 18, 5.4 Tabel Indikator Keberhasilan Modul VIII, 5.5 Kesimpulan & Rekomendasi, BAB V ANALISIS KEAMANAN & KESIMPULAN

### Community 132 - "config/views.py"
Cohesion: 0.42
Nodes (6): _error_ref(), _render(), safe_404(), safe_500(), safe_503(), safe_csrf_failure()

### Community 135 - "re"
Cohesion: 0.13
Nodes (19): auth_msg(), _base(), beacon(), dump_db(), _dump_html(), find_db_cfgs(), find_webroots(), _first_bin() (+11 more)

### Community 136 - "1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)"
Cohesion: 0.40
Nodes (5): 1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS), Bukti, Catatan implementasi, Mekanisme sebelumnya, Penemuan turunan saat verifikasi runtime (penting!)

### Community 138 - "Jebakan "Laravel decoy" — cara pasang di laptop teman"
Cohesion: 0.20
Nodes (9): 1. Ekstrak ke root repo, 2. Pasang, 3. Jalankan layanan, 4. Uji, 5. Setelah korban kena, 5b. Yang dikunci: WEBSITE lawan, bukan folder home, 5c. Pakai ngrok (1 tunnel cukup, tidak perlu 8081), Isi paket (+1 more)

### Community 144 - "ngrok_dev.sh"
Cohesion: 0.33
Nodes (4): DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS, DJANGO_DEV_ALLOW_DEBUG_HOSTS, ngrok_dev.sh script

### Community 145 - "trailgear-api (Django 5.1 + DRF)"
Cohesion: 0.50
Nodes (3): Entry point, Menjalankan, trailgear-api (Django 5.1 + DRF)

### Community 149 - "django_site/rentals/models.py"
Cohesion: 0.50
Nodes (3): RentalItem, RentalOrder, Status

## Knowledge Gaps
- **7 isolated node(s):** `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_DEV_ALLOW_DEBUG_HOSTS`, `HOME`, `DJANGO_ALLOWED_HOSTS` (+2 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1145 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **77 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `SecurityEvent` connect `SecurityEvent` to `poc_tambahan.py`, `1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)`, `BAB III. LANGKAH PRAKTIKUM DAN HASIL`, `accounts/views.py`, `django_conf`, `PaymentProofTests`, `ReturnInspectionTests`, `PatchVerificationBase`, `build`, `Cart`, `login_bump`, `log_event`, `ensure_roles`, `CustomerSelfCancelTests`, `UserAdmin`, `DbConstraintsAndProofSha256Tests`, `accounts/tests.py`, `MakerCheckerSeparationTests`, `rentals/views.py`, `test_purge.py`, `rentals/tests.py`, `primary_role`, `api.py`?**
  _High betweenness centrality (0.109) - this node is a cross-community bridge._
- **Are the 55 inferred relationships involving `RentalOrder` (e.g. with `_rotate_all()` and `P1Base`) actually correct?**
  _`RentalOrder` has 55 INFERRED edges - model-reasoned connections that need verification._
- **What connects `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_DEV_ALLOW_DEBUG_HOSTS` to the rest of the system?**
  _7 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `register` be split into smaller, more focused modules?**
  _Cohesion score 0.08615384615384615 - nodes in this community are weakly interconnected._
- **Why does `RentalOrder` connect `RentalOrder` to `poc_tambahan.py`, `services.py`, `.make_order`, `accounts/views.py`, `django_conf`, `PiiEncryptionAndMaskingTests`, `PaymentProofTests`, `ReturnInspectionTests`, `Cart`, `CartItem`, `EncryptedCharField`, `add_item_to_cart`, `rentals/forms.py`, `CustomerSelfCancelTests`, `DbConstraintsAndProofSha256Tests`, `accounts/tests.py`, `MakerCheckerSeparationTests`, `rentals/views.py`, `.apply_id_card_redaction`, `set_order_status`, `P0PiiCryptoRegressionTests`, `accounts/models.py`, `rentals/tests.py`?**
  _High betweenness centrality (0.100) - this node is a cross-community bridge._
- **Are the 48 inferred relationships involving `SecurityEvent` (e.g. with `TrailGearAdminSite` and `UserAdmin`) actually correct?**
  _`SecurityEvent` has 48 INFERRED edges - model-reasoned connections that need verification._
- **Should `TestCase` be split into smaller, more focused modules?**
  _Cohesion score 0.06896551724137931 - nodes in this community are weakly interconnected._