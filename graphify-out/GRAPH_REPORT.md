# Graph Report - TrailGearRent  (2026-12-24)

## Corpus Check
- 164 files · ~164,645 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: .woff2 2, .example 1, (none) 1)

## Summary
- 2368 nodes · 4764 edges · 163 communities (85 shown, 78 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 355 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `42389419`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- poc_tambahan.py
- ClientIpFromTrustedProxyTests
- accounts/views.py
- AdminUserManageAndRateLimitResetTests
- RegistrationForm
- Langkah 11. Korelasi Serangan Berantai, Analisis 3 Sumber Log & Pembersihan Pasca-Praktikum
- main.js
- accounts/forms.py
- services.py
- django_db
- add_item_to_cart
- rentals/views.py
- RentalOrder
- Laporan Praktikum Modul VIII: Konfigurasi Audit Trail dan Logging Database — TrailGear (Django + PostgreSQL 18)
- Category
- BAB III. LANGKAH PRAKTIKUM DAN HASIL
- scan
- envelope.py
- catalog/views.py
- rentals/admin.py
- accounts/tests.py
- RegistrationTests
- RequestEvent
- hit
- rentals/tests.py
- PaymentProofTests
- RoleSystemTests
- catalog/forms.py
- ip_status
- demo_ss_modul10.ps1
- ReturnInspectionTests
- BaseAuthTest
- PasswordExpiryTests
- register
- PatchVerificationBase
- build
- test_request_events.py
- _KeyLock
- RentalOrderItem
- ConcurrencyGuardMiddleware
- Patch 6 Temuan TrailGearRent — Bukti Perubahan (Sesudah Patch)
- login_bump
- assign_role
- AccountLockoutTests
- catalog/migrations/0001_initial.py
- .make_user
- RequestTelemetryMiddleware
- 3. Query SQL untuk Semua Tabel Penting
- SecurityEvent
- LoginTests
- SecurityTests
- services.py
- accounts/apps.py
- backends.py
- R2LockoutViaAuthenticateTests
- 1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)
- SafeErrorMiddleware
- Envelope
- CheckoutForm
- CustomerSelfCancelTests
- MiddlewareTests
- UserAdmin
- log_tail.py
- sniff_pg.py
- showToast
- loader.js
- P1RegistrationEnumTests
- detect.py
- P6AddToCartPostOnlyTests
- R3DatabaseConstraintTests
- P15SecurityHeadersTests
- P17PaymentProofReuseTests
- ev
- R5CachePruningTests
- Ringkasan Praktikum Modul VI — Konfigurasi Password Policy & Authentication (PostgreSQL Lokal)
- console.js
- ensure_utc
- SessionAndCookieTests
- Command
- Ringkasan Praktikum Modul VII — Least Privilege, Maker-Checker, Audit Log & User Access Review (PostgreSQL & Django)
- config/middleware.py
- catalog.js
- LogTailSource
- env
- _annotate_detections
- SettingsProfileSubprocessTests
- test_detect.py
- test_purge.py
- run
- Product
- CartItem
- api.py
- ratelimit.py
- .make_order
- tests_p1_delta.py
- SafeErrorIntegrationTests
- security.yml
- tests
- SafeErrorMiddlewareTests
- default_registry
- SecurityEventAdmin
- accounts/middleware.py
- AdminAreaPagesTest
- ConsolePageTests
- PaymentProofAccessTests
- BAB III LANGKAH PRAKTIKUM DAN HASIL
- steps
- rentals/models.py
- label_of
- preview.py
- DbEventsSource
- generation
- config/views.py
- api.py
- AdminDashboardComprehensiveSecurityTests
- on
- accounts/migrations/0001_initial.py
- ReturnInspectionForm
- Security Console (`secops`)
- P18RateLimitAtomicityTests
- BAB V ANALISIS KEAMANAN & KESIMPULAN
- rentals/validators.py
- secops/apps.py
- taxonomy.py
- 0003_create_roles.py
- 0016_security_event_append_only.py
- 0002_requestevent_signals_tristate.py
- _whatsapp_link
- ngrok_dev.sh
- checks.py
- identity_hash
- P14SessionRevokedOnPrivilegeChangeTests
- Langkah 1. Persiapan Lingkungan & Audit Kondisi Awal (*Baseline*)
- Langkah 2. Aktivasi Audit Logging Database pada PostgreSQL 18 (Menutup Gap G1)
- Langkah 8. Simulasi Attacker D — *Business Logic Abuse* & Verifikasi Audit Admin
- 0006_user_password_changed_at.py
- Langkah 10. Simulasi Attacker F — Aktivitas Normal & Mencurigakan pada DBMS PostgreSQL
- Langkah 5. Simulasi Attacker A — *Reconnaissance & Authentication Abuse*
- Langkah 7. Simulasi Attacker C — *Input Attack* (SQL Injection & XSS)
- Langkah 6. Simulasi Attacker B — *Privilege Abuse* (Akses Langsung via URL)
- Ringkasan Bukti Praktikum Modul VIII — Audit Trail & Logging Database (TrailGear)
- 0002_user_address.py
- 0004_alter_securityevent_event_type.py
- 0015_alter_securityevent_event_type.py
- 0003_product_ck_product_stock_nonneg_and_more.py
- 0005_alter_rentalorderitem_condition_at_return.py
- 0006_payment_proof_sha256.py

## God Nodes (most connected - your core abstractions)
1. `SecurityEvent` - 95 edges
2. `RentalOrder` - 79 edges
3. `Envelope` - 55 edges
4. `log_event()` - 52 edges
5. `Product` - 46 edges
6. `assign_role()` - 44 edges
7. `scan()` - 37 edges
8. `add_item_to_cart()` - 35 edges
9. `role_required()` - 35 edges
10. `Cart` - 34 edges

## Surprising Connections (you probably didn't know these)
- `A. Sudah Tersedia -> Digunakan & Diuji Langsung` --references--> `SecurityEventAdmin`  [INFERRED]
  docs/laporan-praktikum-modul8-audit-trail.md → accounts/admin.py
- `6.1 Linimasa Rekonstruksi Lintas-Lapisan (Aplikasi + DBMS)` --references--> `SecurityEvent`  [INFERRED]
  docs/laporan-praktikum-modul8-audit-trail.md → accounts/models.py
- `7.2 Evaluasi Keamanan Spesifik TrailGear (Berdasarkan Bukti Aktual)` --references--> `SecurityEvent`  [INFERRED]
  docs/laporan-praktikum-modul8-audit-trail.md → accounts/models.py
- `Pengujian Tambahan 7 — Verifikasi Integrasi di Dashboard Admin Security TrailGear (Memakai Akun `admin1` Eksisting)` --references--> `SecurityEvent`  [INFERRED]
  docs/panduan-laporan-modul10-hardening-db.md → accounts/models.py
- `Mekanisme sebelumnya` --references--> `SecurityEvent`  [INFERRED]
  trailgear-verifikasi/README.md → accounts/models.py

## Import Cycles
- None detected.

## Communities (163 total, 78 thin omitted)

### Community 0 - "poc_tambahan.py"
Cohesion: 0.05
Nodes (26): User, Meta, env_bool(), env_csv(), _parse_trusted_proxies(), _validate_production(), main(), authed() (+18 more)

### Community 1 - "ClientIpFromTrustedProxyTests"
Cohesion: 0.09
Nodes (3): ClientIpFromTrustedProxyTests, ClientIpWithoutTrustedProxyTests, _nets()

### Community 2 - "accounts/views.py"
Cohesion: 0.06
Nodes (31): role_required(), admin_categories(), _admin_counts(), admin_dashboard(), admin_inventory_logs(), admin_payments(), admin_product_form(), admin_product_stock() (+23 more)

### Community 3 - "AdminUserManageAndRateLimitResetTests"
Cohesion: 0.09
Nodes (3): CashierCustomersPageTests, PasswordVisibilityToggleTests, UserAccessReviewTests

### Community 4 - "RegistrationForm"
Cohesion: 0.08
Nodes (6): DigitValidator, LowercaseValidator, MaximumLengthValidator, SymbolValidator, UppercaseValidator, UsernameFormatValidator

### Community 5 - "Langkah 11. Korelasi Serangan Berantai, Analisis 3 Sumber Log & Pembersihan Pasca-Praktikum"
Cohesion: 0.25
Nodes (8): 11.1 Jalankan Skenario Serangan Berantai 6 Tahap dari IP Khusus (`198.51.100.77`), 11.2 Rekonstruksi Linimasa Serangan Berantai via Query SQL di `accounts_securityevent`, 11.3 Pemeriksaan Sumber Log 1 — Dashboard Keamanan Admin (Browser), 11.4 Pemeriksaan Sumber Log 2 — Filter Aktivitas Mencurigakan pada `logs/security.log`, 11.5 Pemeriksaan Sumber Log 3 — Baca & Filter Log Audit PostgreSQL 18, 11.6 Rekap Agregasi Tabel `accounts_securityevent`, 11.7 Pembersihan Data Uji & Penyesuaian Produksi Pasca-Praktikum, Langkah 11. Korelasi Serangan Berantai, Analisis 3 Sumber Log & Pembersihan Pasca-Praktikum

### Community 6 - "main.js"
Cohesion: 0.06
Nodes (38): BULAN, BULAN_FULL, calcReturnDate(), calDaysGrid, calendarPopup, calMonthYear, calNext, calPrev (+30 more)

### Community 7 - "accounts/forms.py"
Cohesion: 0.06
Nodes (17): LoginForm, PasswordChangeForm, ProfileForm, Meta, RegistrationForm, Meta, validate_phone_number(), admin_profile_settings() (+9 more)

### Community 8 - "services.py"
Cohesion: 0.11
Nodes (11): calculate_overdue(), cancel_order_by_customer(), complete_return(), MakerCheckerViolationError, OrderTransitionError, reject_payment_proof(), _restore_stock(), ReturnValidationError (+3 more)

### Community 9 - "django_db"
Cohesion: 0.08
Nodes (12): Migration, Migration, Migration, Migration, Migration, Migration, Migration, Migration (+4 more)

### Community 10 - "add_item_to_cart"
Cohesion: 0.09
Nodes (4): add_item_to_cart(), AddToCartViewTests, CartPageTests, CheckoutTests

### Community 11 - "rentals/views.py"
Cohesion: 0.07
Nodes (33): log_pii_access(), cart_summary(), PaymentProofUploadForm, Meta, get_cart(), add_to_cart(), _cart_count(), cart_detail() (+25 more)

### Community 12 - "RentalOrder"
Cohesion: 0.06
Nodes (6): RentalOrder, FinePaymentStatus, IdCardType, Meta, PaymentMethod, Status

### Community 13 - "Laporan Praktikum Modul VIII: Konfigurasi Audit Trail dan Logging Database — TrailGear (Django + PostgreSQL 18)"
Cohesion: 0.10
Nodes (19): 1.1 Lapisan Pencatatan yang Sudah Tersedia di TrailGear, 1.2 Pemetaan Kondisi Awal terhadap Indikator Modul VIII, 1. Audit Kondisi Awal (*Baseline Assessment*), 2. Gap Analysis, 3.1 Tahap 1 — Aktivasi Audit Logging DBMS PostgreSQL 18 (Menutup Gap G1), 3. Implementasi yang Dikerjakan, 6.1 Linimasa Rekonstruksi Lintas-Lapisan (Aplikasi + DBMS), 6. Korelasi Serangan Berantai (*Multi-Stage Attack Chain & Incident Reconstruction*) (+11 more)

### Community 14 - "Category"
Cohesion: 0.06
Nodes (13): nav_categories(), CategoryForm, Meta, ProductForm, Meta, StockAdjustmentForm, _unique_slug(), Command (+5 more)

### Community 15 - "BAB III. LANGKAH PRAKTIKUM DAN HASIL"
Cohesion: 0.06
Nodes (31): 1. Tujuan Praktikum, 1A. Uji Login dengan Password Salah / Tanpa Kredensial Sah (`scram-sha-256`), 1B. Verifikasi Port `5432` Tidak Mendengarkan di IP Jaringan Luar (`0.0.0.0`), 2. Pemetaan Ruang Lingkup & Status Kondisi Saat Ini (*Baseline Nyata*), 3A. Uji `passwordcheck.dll` di PostgreSQL (`psql`), 3B. Uji Password Policy pada Halaman Register Web TrailGear, 5.0.1 Cek daftar role, parameter konfigurasi, dan aturan `pg_hba.conf` awal, 5.0.2 Cek kondisi awal aplikasi & jumlah data eksisting (+23 more)

### Community 16 - "scan"
Cohesion: 0.06
Nodes (13): _any(), _compile(), normalize(), scan(), severity_of(), structural_score(), _variants(), NormalizeTests (+5 more)

### Community 18 - "catalog/views.py"
Cohesion: 0.10
Nodes (9): home(), info_page(), _parse_schedule(), product_detail(), product_list(), product_media_file(), _schedule_querystring(), site_info() (+1 more)

### Community 19 - "rentals/admin.py"
Cohesion: 0.23
Nodes (4): _AdminRolePermissionMixin, CartAdmin, CartItemInline, RentalOrderItemInline

### Community 20 - "accounts/tests.py"
Cohesion: 0.06
Nodes (12): roles(), Command, decorator(), _wrapped(), ensure_roles(), has_role(), primary_role(), set_role() (+4 more)

### Community 22 - "RequestEvent"
Cohesion: 0.25
Nodes (3): Command, RequestEvent, Meta

### Community 23 - "hit"
Cohesion: 0.18
Nodes (5): attempt_count(), hit(), is_blocked(), _prune(), R4SlidingWindowTests

### Community 24 - "rentals/tests.py"
Cohesion: 0.08
Nodes (6): CartCalculationTests, FloatingToastAjaxTests, MakerCheckerSeparationTests, RentalTestBase, StaffActionTests, StaffOrderLookupTests

### Community 27 - "catalog/forms.py"
Cohesion: 0.25
Nodes (4): validate_product_image(), _matches_magic_bytes(), validate_original_name(), validate_payment_proof()

### Community 29 - "ip_status"
Cohesion: 0.18
Nodes (7): ip_status(), register_blocked(), register_bump(), register_key(), reset_all(), reset_ip(), P7ResetIpNoFullTableScanTests

### Community 30 - "demo_ss_modul10.ps1"
Cohesion: 0.21
Nodes (26): Add-Line(), Get-PgSettingValue(), Invoke-PsqlStep(), Invoke-PsStep(), Save-GambarSection(), Show-Gambar1(), Show-Gambar10(), Show-Gambar11() (+18 more)

### Community 34 - "register"
Cohesion: 0.19
Nodes (4): _AdminRolePermissionMixin, CategoryAdmin, InventoryLogAdmin, ProductAdmin

### Community 35 - "PatchVerificationBase"
Cohesion: 0.08
Nodes (9): P11IdentifierHashLogTests, P12ShowParamAllowlistTests, P16ProxySslHeaderTests, P19DatabaseTlsTests, P4DebugDefaultTests, PatchVerificationBase, R2UploadAndCartLimitsTests, _build_user_access_review() (+1 more)

### Community 36 - "build"
Cohesion: 0.11
Nodes (8): Actor, build(), ensure_utc(), Network, _attrs_from_description(), _role_of(), EnvelopeContractTests, make()

### Community 37 - "test_request_events.py"
Cohesion: 0.16
Nodes (4): mask_pii(), normalize(), _django_ready(), MaskingTests

### Community 38 - "_KeyLock"
Cohesion: 0.20
Nodes (3): bump(), _KeyLock, worker()

### Community 39 - "RentalOrderItem"
Cohesion: 0.14
Nodes (4): RentalOrderItem, Condition, Meta, rupiah()

### Community 41 - "Patch 6 Temuan TrailGearRent — Bukti Perubahan (Sesudah Patch)"
Cohesion: 0.12
Nodes (15): 2. C3 — Downgrade role menegakkan invariant privilege (KRITIS), 4. H5 — `Cache-Control` penyaji bukti bayar (TINGGI), 5. H2 — Validasi stok agregat (TINGGI), 6. M7 — Lookup kasir: prefix ditolak, NIK dimasking, audit baca (SEDANG), Bukti, Bukti, Bukti, Bukti (uji fungsional, bukan hanya baca kode) (+7 more)

### Community 42 - "login_bump"
Cohesion: 0.24
Nodes (6): TrailGearAdminSite, login_blocked(), login_bump(), login_reset(), login_view(), Yang dipasang

### Community 43 - "assign_role"
Cohesion: 0.11
Nodes (4): assign_role(), P10UARCacheTests, P13PiiAuditOnDetailTests, P5OpenRedirectTests

### Community 45 - "catalog/migrations/0001_initial.py"
Cohesion: 0.29
Nodes (3): Migration, Migration, Migration

### Community 46 - ".make_user"
Cohesion: 0.13
Nodes (4): P2LockoutMessageUniformTests, P3SessionTerminationTests, P9RentalsAdminMixinTests, RentalOrderAdmin

### Community 47 - "RequestTelemetryMiddleware"
Cohesion: 0.25
Nodes (3): RequestTelemetryMiddleware, _sha(), _under_test()

### Community 48 - "3. Query SQL untuk Semua Tabel Penting"
Cohesion: 0.14
Nodes (13): 1. Lokasi & Perintah Cek Semua Log, 2. Cara Masuk `psql` (Interaktif & Cepat), 3.1 Daftar Semua Tabel & Jumlah Baris, 3.2 Tabel User & Role Aplikasi (`accounts_user`, `auth_group`), 3.3 Log Keamanan & Serangan Honeypot (`accounts_securityevent`), 3.4 Pesanan Sewa, Pembayaran, & Detail Barang (`rentals_rental_order`, `rentals_rental_order_item`), 3.5 Katalog Produk, Kategori, & Log Perubahan Stok (`catalog_product`, `catalog_category`, `catalog_inventory_log`), 3.6 Audit Role DBMS, Koneksi Aktif, & Sesi SSL (`pg_roles`, `pg_stat_activity`, `pg_stat_ssl`) (+5 more)

### Community 49 - "SecurityEvent"
Cohesion: 0.08
Nodes (18): SecurityEvent, Meta, client_ip(), log_event(), _safe_text(), admin_reports(), admin_security(), _csv_safe() (+10 more)

### Community 50 - "LoginTests"
Cohesion: 0.11
Nodes (3): BaseAuthTest, LoginTests, PasswordChangeTests

### Community 52 - "services.py"
Cohesion: 0.09
Nodes (16): Cart, Meta, cart_is_valid(), CartError, create_order_from_cart(), _deduct_stock(), _enforce_cart_limits(), _ensure_session_key() (+8 more)

### Community 53 - "accounts/apps.py"
Cohesion: 0.18
Nodes (3): AccountsConfig, CatalogConfig, RentalsConfig

### Community 54 - "backends.py"
Cohesion: 0.20
Nodes (3): EmailOrUsernameBackend, _lock_check(), LockingModelBackend

### Community 57 - "1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)"
Cohesion: 0.20
Nodes (7): TrailGearAuthenticationForm, 1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS), Bukti, Catatan implementasi, Mekanisme sebelumnya, Penemuan turunan saat verifikasi runtime (penting!), Yang dipasang

### Community 59 - "Envelope"
Cohesion: 0.16
Nodes (5): Envelope, SourceRegistry, _env(), _FakeSource, RegistryTests

### Community 64 - "log_tail.py"
Cohesion: 0.14
Nodes (5): _clip(), LogParser, _parse_ts(), _zone(), LogParserTests

### Community 65 - "sniff_pg.py"
Cohesion: 0.39
Nodes (3): main(), pipe(), to_ascii_dump()

### Community 66 - "showToast"
Cohesion: 0.39
Nodes (6): createIconSvg(), ensureToastContainer(), safeRelativeUrl(), showToast(), dismiss(), startTimer()

### Community 67 - "loader.js"
Cohesion: 0.36
Nodes (5): hideAll(), makeMiniCompassSvg(), restoreButtons(), setButtonLoading(), showOverlay()

### Community 69 - "detect.py"
Cohesion: 0.11
Nodes (15): _actor(), _burst(), _burst_distinct(), _clusters(), Detection, _eligible(), _field(), _identifier() (+7 more)

### Community 74 - "ev"
Cohesion: 0.17
Nodes (6): AccessRules, AuthRules, ev(), IntegrityRules, PrivacyRules, rule_ids()

### Community 76 - "Ringkasan Praktikum Modul VI — Konfigurasi Password Policy & Authentication (PostgreSQL Lokal)"
Cohesion: 0.33
Nodes (5): Catatan Penjelasan Teknis Berdasarkan Output Nyata, Daftar Screenshot yang Perlu Anda Ambil (Sesuai Urutan Langkah), Parameter Praktikum, Ringkasan Praktikum Modul VI — Konfigurasi Password Policy & Authentication (PostgreSQL Lokal), Tabel Hasil Pelaksanaan per Langkah

### Community 77 - "console.js"
Cohesion: 0.18
Nodes (23): actorLabel(), actorShort(), addEvent(), applyTheme(), clockText(), el(), fetchEvents(), fetchHealth() (+15 more)

### Community 81 - "Ringkasan Praktikum Modul VII — Least Privilege, Maker-Checker, Audit Log & User Access Review (PostgreSQL & Django)"
Cohesion: 0.50
Nodes (3): Parameter Praktikum, Ringkasan Praktikum Modul VII — Least Privilege, Maker-Checker, Audit Log & User Access Review (PostgreSQL & Django), Tabel Hasil Pelaksanaan per Langkah

### Community 93 - "LogTailSource"
Cohesion: 0.18
Nodes (3): _iter_lines_reverse(), LogTailSource, LogTailSourceTests

### Community 94 - "env"
Cohesion: 0.12
Nodes (19): DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_SSLMODE, DB_USER, DJANGO_ADMIN_URL, DJANGO_ALLOWED_HOSTS (+11 more)

### Community 95 - "_annotate_detections"
Cohesion: 0.13
Nodes (5): _annotate_detections(), _looks_like_ip(), DetectionLabelTests, EventFeedLabelTests, _FakeSource

### Community 97 - "test_detect.py"
Cohesion: 0.17
Nodes (4): collapse_duplicates(), by_id(), DuplicateCollapseTests, RuleCatalogTests

### Community 99 - "run"
Cohesion: 0.23
Nodes (5): _post_success(), run(), ScoringTests, _req_event(), SignalRuleTests

### Community 100 - "Product"
Cohesion: 0.06
Nodes (8): Product, Condition, Meta, PriceType, CatalogModelTests, CatalogViewTests, SiteInfoAndFooterPagesTests, RentalOrderItemFormSet

### Community 102 - "api.py"
Cohesion: 0.32
Nodes (4): build_registry(), cfg_enabled(), log_path(), log_tz()

### Community 103 - "ratelimit.py"
Cohesion: 0.20
Nodes (5): count(), _in_networks(), _parse_ip(), pii_status(), _trusted_networks()

### Community 105 - "tests_p1_delta.py"
Cohesion: 0.22
Nodes (3): OrderDetailRateLimitTests, P1Base, SecurityEventExportAuditTests

### Community 107 - "security.yml"
Cohesion: 0.17
Nodes (11): concurrency, cancel-in-progress, group, name, runs-on, jobs, deploy-checks, supply-chain (+3 more)

### Community 108 - "tests"
Cohesion: 0.17
Nodes (12): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, tests, env, image, options, ports (+4 more)

### Community 109 - "SafeErrorMiddlewareTests"
Cohesion: 0.22
Nodes (4): _boom(), _db_down(), _not_found(), SafeErrorMiddlewareTests

### Community 116 - "BAB III LANGKAH PRAKTIKUM DAN HASIL"
Cohesion: 0.25
Nodes (8): 3.2 Jalankan unit test verifikasi audit Admin & *User Access Review*, 3.3 Verifikasi pencatatan kegagalan CSRF ke `logs/security.log`, 4.1 Buat akun uji dan pesanan uji sementara melalui Django, 9.1 Skenario E1, E2, dan E3 — Post-Logout Access, Session Replay, dan Forged Session Cookie, BAB III LANGKAH PRAKTIKUM DAN HASIL, Langkah 3. Verifikasi & Penjelasan Implementasi Audit Aplikasi (Menutup Gap G2 & G6), Langkah 4. Persiapan Akun & Data Uji Terisolasi (Aman untuk Data Produksi), Langkah 9. Simulasi Attacker E — *Session Abuse*

### Community 117 - "steps"
Cohesion: 0.33
Nodes (10): steps, name, run, uses, with, steps, steps, cache (+2 more)

### Community 120 - "preview.py"
Cohesion: 0.31
Nodes (3): _bar(), _iter_forward(), main()

### Community 122 - "generation"
Cohesion: 0.25
Nodes (4): generation(), login_keys(), pii_hit(), P8ResetAllNamespaceTests

### Community 123 - "config/views.py"
Cohesion: 0.43
Nodes (4): _render(), safe_404(), safe_500(), safe_503()

### Community 124 - "api.py"
Cohesion: 0.16
Nodes (11): admin_required(), _wrapped(), detections(), events(), health(), summary(), _summary_cached(), _trim_facets() (+3 more)

### Community 126 - "on"
Cohesion: 0.29
Nodes (7): on, pull_request, push, schedule, workflow_dispatch, branches, cron

### Community 129 - "Security Console (`secops`)"
Cohesion: 0.29
Nodes (6): Konfigurasi (`settings.SECOPS`), Menjalankan test, Retensi telemetri, Security Console (`secops`), Struktur, Tiga keadaan `signals`

### Community 131 - "BAB V ANALISIS KEAMANAN & KESIMPULAN"
Cohesion: 0.20
Nodes (9): 1. Kondisi Audit Trail TrailGear Sebelum Aktivasi DBMS Logging, 5.1 Jawaban Pertanyaan Analisis Keamanan Modul VIII, 5.2 Analisis Keamanan Spesifik TrailGear, 5.3 Ringkasan Penyesuaian MySQL ke PostgreSQL 18, 5.4 Tabel Indikator Keberhasilan Modul VIII, 5.5 Kesimpulan & Rekomendasi, AUDIT KONDISI AWAL (*BASELINE ASSESSMENT*) & GAP ANALYSIS, BAB V ANALISIS KEAMANAN & KESIMPULAN (+1 more)

### Community 132 - "rentals/validators.py"
Cohesion: 0.24
Nodes (3): Migration, _extension(), payment_proof_upload_path()

### Community 144 - "ngrok_dev.sh"
Cohesion: 0.33
Nodes (4): DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS, DJANGO_DEV_ALLOW_DEBUG_HOSTS, ngrok_dev.sh script

### Community 148 - "Langkah 1. Persiapan Lingkungan & Audit Kondisi Awal (*Baseline*)"
Cohesion: 0.40
Nodes (5): 1.1 Masuk ke folder proyek dan jalankan pemeriksaan kesehatan Django, 1.2 Cek kondisi awal parameter logging PostgreSQL 18, 1.3 Cek jumlah baris awal tabel audit aplikasi, 1.4 Jalankan server pengembangan Django di jendela PowerShell terpisah, Langkah 1. Persiapan Lingkungan & Audit Kondisi Awal (*Baseline*)

### Community 149 - "Langkah 2. Aktivasi Audit Logging Database pada PostgreSQL 18 (Menutup Gap G1)"
Cohesion: 0.40
Nodes (5): 2.1 Jalankan perintah `ALTER SYSTEM` untuk mengaktifkan parameter audit logging, 2.2 Restart PostgreSQL agar `logging_collector = 'on'` aktif sepenuhnya, 2.3 Verifikasi seluruh parameter audit logging aktif dan cek lokasi file log aktif, 2.4 Verifikasi tampilan status DBMS Audit di Dashboard Keamanan Admin (Browser), Langkah 2. Aktivasi Audit Logging Database pada PostgreSQL 18 (Menutup Gap G1)

### Community 150 - "Langkah 8. Simulasi Attacker D — *Business Logic Abuse* & Verifikasi Audit Admin"
Cohesion: 0.40
Nodes (5): 8.1 Skenario D1 & D2 — IDOR Read & IDOR Write ke Pesanan Milik `m8_victim`, 8.2 Skenario D3 — Unauthorized Status Change & Pelanggaran Maker–Checker (*Self-Approval*), 8.3 Skenario D4 — Akses Tanpa Hak ke Manajemen Produk/Stok Admin, 8.4 Verifikasi Penutupan Gap G2 (`G2-VERIFY`) — Aksi Sensitif Admin Kini Tercatat, Langkah 8. Simulasi Attacker D — *Business Logic Abuse* & Verifikasi Audit Admin

### Community 152 - "Langkah 10. Simulasi Attacker F — Aktivitas Normal & Mencurigakan pada DBMS PostgreSQL"
Cohesion: 0.50
Nodes (4): 10.1 Skenario F1 — Aktivitas Data Normal (`CREATE`, `INSERT`, `SELECT`), 10.2 Skenario F2 — Aktivitas Destruktif Aman (`DROP TABLE` Dummy & Percobaan `DELETE` Tabel Audit), 10.3 Skenario F3 — Login Gagal Langsung ke Database PostgreSQL, Langkah 10. Simulasi Attacker F — Aktivitas Normal & Mencurigakan pada DBMS PostgreSQL

### Community 153 - "Langkah 5. Simulasi Attacker A — *Reconnaissance & Authentication Abuse*"
Cohesion: 0.50
Nodes (4): 5.1 Skenario A1 — Brute-Force Login (6× dari IP sama -> `429`, lalu 5× dari IP berbeda -> `ACCOUNT_LOCKED`), 5.2 Skenario A2 — *User Enumeration* (Akun Ada vs Akun Tidak Ada) di Browser, 5.3 Skenario A3 — Login ke Akun Nonaktif (`m8_disabled`) & Akun Terkunci (`m8_victim`), Langkah 5. Simulasi Attacker A — *Reconnaissance & Authentication Abuse*

### Community 154 - "Langkah 7. Simulasi Attacker C — *Input Attack* (SQL Injection & XSS)"
Cohesion: 0.50
Nodes (4): 7.1 Skenario C1 — SQL Injection pada Form Login, 7.2 Skenario C2 — SQL Injection pada Pencarian Katalog, 7.3 Skenario C3 — Reflected XSS & Stored XSS, Langkah 7. Simulasi Attacker C — *Input Attack* (SQL Injection & XSS)

### Community 155 - "Langkah 6. Simulasi Attacker B — *Privilege Abuse* (Akses Langsung via URL)"
Cohesion: 0.67
Nodes (3): 6.1 Skenario B1 & B2 — Customer (`m8_attacker`) Mengakses Langsung URL Kasir & Admin di Browser, 6.2 Skenario B3 — Cashier (`kasir1`) Mengakses Langsung URL & Aksi Admin, Langkah 6. Simulasi Attacker B — *Privilege Abuse* (Akses Langsung via URL)

## Knowledge Gaps
- **3 isolated node(s):** `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_DEV_ALLOW_DEBUG_HOSTS`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 975 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **78 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `SecurityEvent` connect `SecurityEvent` to `poc_tambahan.py`, `accounts/views.py`, `accounts/forms.py`, `rentals/views.py`, `Laporan Praktikum Modul VIII: Konfigurasi Audit Trail dan Logging Database — TrailGear (Django + PostgreSQL 18)`, `BAB III. LANGKAH PRAKTIKUM DAN HASIL`, `envelope.py`, `accounts/tests.py`, `RegistrationTests`, `rentals/tests.py`, `PaymentProofTests`, `RoleSystemTests`, `ReturnInspectionTests`, `PasswordExpiryTests`, `register`, `PatchVerificationBase`, `login_bump`, `assign_role`, `AccountLockoutTests`, `.make_user`, `LoginTests`, `SecurityTests`, `1. C2 — Account lockout + rate limit menutup jalur admin (KRITIS)`, `CustomerSelfCancelTests`, `test_purge.py`, `.make_order`, `tests_p1_delta.py`, `SecurityEventAdmin`, `PaymentProofAccessTests`, `DbEventsSource`, `AdminDashboardComprehensiveSecurityTests`?**
  _High betweenness centrality (0.219) - this node is a cross-community bridge._
- **Are the 76 inferred relationships involving `SecurityEvent` (e.g. with `TrailGearAdminSite` and `role_required()`) actually correct?**
  _`SecurityEvent` has 76 INFERRED edges - model-reasoned connections that need verification._
- **What connects `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_DEV_ALLOW_DEBUG_HOSTS` to the rest of the system?**
  _3 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `poc_tambahan.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05441400304414003 - nodes in this community are weakly interconnected._
- **Why does `RentalOrder` connect `RentalOrder` to `poc_tambahan.py`, `accounts/views.py`, `AdminUserManageAndRateLimitResetTests`, `services.py`, `_whatsapp_link`, `rentals/views.py`, `add_item_to_cart`, `rentals/admin.py`, `accounts/tests.py`, `rentals/tests.py`, `PaymentProofTests`, `ReturnInspectionTests`, `PatchVerificationBase`, `RentalOrderItem`, `assign_role`, `.make_user`, `services.py`, `CheckoutForm`, `CustomerSelfCancelTests`, `P17PaymentProofReuseTests`, `tests_p1_delta.py`, `rentals/models.py`, `AdminDashboardComprehensiveSecurityTests`?**
  _High betweenness centrality (0.067) - this node is a cross-community bridge._
- **Are the 30 inferred relationships involving `RentalOrder` (e.g. with `AdminDashboardComprehensiveSecurityTests` and `CashierCustomersPageTests`) actually correct?**
  _`RentalOrder` has 30 INFERRED edges - model-reasoned connections that need verification._
- **Should `ClientIpFromTrustedProxyTests` be split into smaller, more focused modules?**
  _Cohesion score 0.0928030303030303 - nodes in this community are weakly interconnected._