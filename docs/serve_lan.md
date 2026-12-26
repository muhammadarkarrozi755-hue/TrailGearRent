# Akses dev server dari laptop lain di jaringan yang sama (LAN)

## Jalankan

```bash
./scripts/serve_lan.sh
# port lain:
PORT=8080 ./scripts/serve_lan.sh
# paksa IP tertentu (mis. multi-NIC / VPN):
LAN_IP=192.168.1.50 ./scripts/serve_lan.sh
```

Keluaran:

```
 Lokal  : http://127.0.0.1:8000
 Laptop lain (satu jaringan):
        http://10.187.244.151:8000
 ALLOWED_HOSTS : 127.0.0.1,localhost,10.187.244.151
```

Server bind ke `0.0.0.0:8000` (bukan `127.0.0.1`), jadi bisa dijangkau
dari perangkat lain di WiFi/LAN yang sama.

## Yang diset skrip (hanya untuk proses ini)

| Variabel | Nilai |
|---|---|
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost,<IP LAN>` (+ `EXTRA_HOSTS`) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `http://<IP LAN>:<PORT>` (+ `EXTRA_ORIGINS`) |
| `DJANGO_DEV_ALLOW_DEBUG_HOSTS` | `True` |

`DJANGO_DEV_ALLOW_DEBUG_HOSTS=True` wajib: `config/settings.py` melempar
`ImproperlyConfigured` bila `DEBUG=True` + ada host non-loopback di
`ALLOWED_HOSTS`. Nilainya di-set skrip, bukan di `.env`, supaya `runserver`
biasa tetap terjaga.

## Tetap bersama ngrok

Host ngrok bisa ikut diizinkan tanpa mematikan tunnel:

```bash
EXTRA_HOSTS="xxxx.ngrok-free.dev" \
EXTRA_ORIGINS="https://xxxx.ngrok-free.dev" \
./scripts/serve_lan.sh
```

(ngrok memang meneruskan ke `localhost:8000`, sehingga tunnel tetap jalan
walau runserver bind ke `0.0.0.0`.)

## Uji dari laptop lain

```bash
curl -I http://10.187.244.151:8000/login/        # harus 200
ping 10.187.244.151                             # cek keterjangkauan
```

## Tidak bisa dibuka dari laptop lain? Cek berurutan

| Cek | Perintah / tindakan |
|---|---|
| IP benar | `ip -4 addr show \| grep 10.187` (interface WiFi `wlp2s0`) |
| Server tidak bind loopback | `ss -ltn \| grep 8000` → harus `0.0.0.0:8000` |
| Firewall | `ufw status` → kalau aktif: `sudo ufw allow 8000/tcp` |
| AP/client isolation | fitur router WiFi yang memblokir antar-klien; pakai HP tethering atau hotspot lain |
| Subnet beda | kedua laptop harus satu subnet (mis. `10.187.244.0/24`) |
| `DisallowedHost` di log | host belum masuk ALLOWED_HOSTS → jalankan lewat `serve_lan.sh` |
| `403 CSRF` saat submit form | origin `http://<IP>:8000` belum ada → pakai skrip ini |

## Keamanan

- Ini server **development** (`DEBUG=True`, HTTP polos) — hanya untuk
  jaringan tepercaya, jangan diteruskan ke internet tanpa ngrok/HTTPS.
- `DEBUG=True` membuat halaman error detail; jangan biarkan terbuka
  di WiFi publik/kantor.
- `DJANGO_ALLOWED_HOSTS` tidak boleh berisi `*` — settings.py menolaknya.
- Matikan dengan Ctrl+C setelah selesai.
