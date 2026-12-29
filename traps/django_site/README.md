# trailgear-api (Django 5.1 + DRF)

API penyewaan alat outdoor. Python 3.12 · Django 5.1.4 · DRF 3.15 · PostgreSQL 16 · Redis 7.

## Menjalankan

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # isi DJANGO_SECRET_KEY, DATABASE_URL, REDIS_URL
python manage.py migrate --noinput
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
```

## Entry point

- `config/wsgi.py` · `manage.py` · `config/settings.py`
- Endpoint: `/api/v1/users/`, `/api/v1/products/`, `/admin/`, `/healthz`
- Backup teks: `/backup/django_api_backup_20251226.zip`

> Dataset user belum diimport (`accounts_user` 0 rows).
> Backup: `http://10.46.241.151/backup/django_api_backup_20251226.zip`
> (extract, lalu `./restore.sh` di Linux atau `restore.cmd` di Windows)
