# ngrok untuk TrailGearRent (development)

Tunnel HTTPS publik ke dev server Django lokal — berguna untuk uji:
callback pembayaran, buka dari HP, webhook, atau demo ke orang lain.

## 1. Prasyarat (sudah dipasang di mesin ini)

```bash
ngrok version          # → ngrok version 3.39.17
which ngrok            # → /usr/local/bin/ngrok  (symlink ke ~/.local/bin/ngrok)
```

Pasang ulang bila perlu:

```bash
# Debian/Ubuntu + apt (repo resmi ngrok) ATAU unduh langsung:
curl -sSL https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-linux-amd64.tgz \
  | sudo tar -xz -C /usr/local/bin
```

## 2. Authtoken (wajib, gratis)

1. Daftar: <https://dashboard.ngrok.com/signup>
2. Salin token: <https://dashboard.ngrok.com/get-started/your-authtoken>
3. Isi di `.env` (file ini di-gitignore, jangan di-commit):

```env
NGROK_AUTHTOKEN=TOKEN_ANDA
```

Alternatif di luar `.env` (tanpa menyimpan token di disk proyek):

```bash
export NGROK_AUTHTOKEN=TOKEN_ANDA     # sekali per shell
```

## 3. Jalankan

```bash
./scripts/ngrok_dev.sh                # default port 8000
PORT=8080 ./scripts/ngrok_dev.sh      # port lain
```

Keluaran:

```
→ ngrok http 8000 (log: logs/ngrok.log)
✓ authtoken ngrok terdaftar
──────────────────────────────────────────────
 Lokal  : http://127.0.0.1:8000
 Publik : https://xxxx-xx-xx-xx.ngrok-free.app
 Status : http://127.0.0.1:4040/status
 Stop   : Ctrl+C
──────────────────────────────────────────────
```

Ctrl+C mematikan runserver **dan** ngrok (trap di skrip).

## 4. Yang dilakukan skrip pada env Django (hanya untuk proses itu)

| Variabel | Nilai |
|---|---|
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost,xxxx.ngrok-free.app` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://xxxx.ngrok-free.app` |
| `DJANGO_DEV_ALLOW_DEBUG_HOSTS` | `True` |

`DJANGO_DEV_ALLOW_DEBUG_HOSTS=True` **wajib** saat `DJANGO_DEBUG=True`:
`config/settings.py` menolak start bila `DEBUG=True` + host non-loopback
(`ImproperlyConfigured`). Karena itu nilainya di-set di dalam skrip, bukan
di `.env` — supaya `runserver` biasa tetap terjaga.

## 5. Cek cepat

```bash
curl -s http://127.0.0.1:4040/api/tunnels        # daftar tunnel aktif
curl -sI https://xxxx.ngrok-free.app/login | head -1
```

## 6. Troubleshooting

| Gejala | Penyebab / solusi |
|---|---|
| `ERR_NGROK_4018` / tunnel ditolak | authtoken belum diset → isi `NGROK_AUTHTOKEN` di `.env` |
| `DisallowedHost at /` | host ngrok belum masuk `ALLOWED_HOSTS` → jalankan lewat `scripts/ngrok_dev.sh`, bukan `runserver` manual |
| `403 CSRF verification failed` | origin belum dipercaya → pastikan pakai `https://` (skrip sudah menambahkannya) |
| `ImproperlyConfigured: DEBUG=True tidak boleh ...` | `DJANGO_DEV_ALLOW_DEBUG_HOSTS` belum `True` → pakai skrip |
| `failed to start tunnel: ... 4040` | ngrok lain masih jalan → `pkill -f "ngrok http"` lalu ulangi |
| URL berubah tiap start | domain gratis acak; pakai domain statis bila punya akun berbayar: `ngrok http 8000 --domain=xxx.ngrok-free.app` |
| Halaman "You are about to visit..." | interstitial ngrok; tambahkan header `ngrok-skip-browser-warning: 1` saat testing API |

## 7. Keamanan (penting)

- Tunnel ini **membuka aplikasi dev ke internet**. Setelah selesai, matikan
  (Ctrl+C) — jangan biarkan semalam.
- Jangan pernah `DJANGO_ALLOWED_HOSTS=*`; settings.py memang menolaknya.
- Jangan commit `NGROK_AUTHTOKEN`. `.env` sudah di-gitignore; `.env.example`
  hanya berisi nilai kosong.
- Untuk produksi tidak dipakai ngrok: pakai reverse proxy (nginx) + HTTPS.

## 8. Tanpa skrip (manual, bila perlu)

```bash
ngrok http 8000 &
# salin URL dari http://127.0.0.1:4040, lalu:
DJANGO_ALLOWED_HOSTS="127.0.0.1,localhost,<host>.ngrok-free.app" \
DJANGO_CSRF_TRUSTED_ORIGINS="https://<host>.ngrok-free.app" \
DJANGO_DEV_ALLOW_DEBUG_HOSTS=True \
.venv/bin/python manage.py runserver 127.0.0.1:8000
```
