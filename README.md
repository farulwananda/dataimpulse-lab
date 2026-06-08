# DataImpulse Proxy Credential Test

Script ini dipakai untuk mengetes apakah credential proxy DataImpulse bisa dipakai untuk request keluar.

## 1. Isi credential

Contoh environment variable:

```bash
export DATAIMPULSE_PROXY_SCHEME=http
export DATAIMPULSE_PROXY_HOST=gw.dataimpulse.com
export DATAIMPULSE_PROXY_PORT=823
export DATAIMPULSE_PROXY_USERNAME="username_kamu"
export DATAIMPULSE_PROXY_PASSWORD="password_kamu"
```

Atau copy `.env.example` jadi `.env`, lalu isi sesuai credential kamu. Script akan membaca `.env` otomatis.

## 2. Jalankan test

```bash
python3 test_dataimpulse_proxy.py
```

Kalau mau pakai URL test sendiri:

```bash
python3 test_dataimpulse_proxy.py --url https://httpbin.org/ip
```

Kalau Python kamu kena error SSL certificate verify failed, ada 3 opsi:

```bash
/Applications/Python\ 3.12/Install\ Certificates.command
```

Atau pakai CA bundle sendiri:

```bash
python3 test_dataimpulse_proxy.py --ca-file /path/to/cert.pem
```

Atau untuk troubleshooting sementara saja:

```bash
python3 test_dataimpulse_proxy.py --insecure
```

## 3. Hasil

Kalau berhasil, script akan menampilkan:

- status HTTP
- waktu respons
- body response
- pesan `SUCCESS`

Kalau gagal, script akan menampilkan error jaringan, timeout, atau HTTP error dari proxy/target URL.
