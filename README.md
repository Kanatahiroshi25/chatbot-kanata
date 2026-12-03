# Chatbot AI — Flask + Google Gemini

> Update: pertanyaan cuaca (mis. "cuaca hari ini di Jombang") dijawab dari
> data real-time Open-Meteo (gratis, tanpa API key), bukan oleh Gemini —
> model AI tidak punya data cuaca terkini. Jawaban Gemini juga kini
> dirender Markdown-nya (**tebal** tampil tebal, bukan bintang mentah).

Aplikasi web chatbot sederhana sesuai panduan dosen:
- Backend: Python Flask
- AI: Google Gemini API, model `gemini-3.5-flash-lite` (paket `google-genai`)
- Frontend: HTML, CSS, JavaScript (Fetch API, tanpa reload halaman)
- API key disimpan di file `.env` sebagai `GEMINI_API_KEY`
- Deploy: Gunicorn + systemd + Nginx di VPS Ubuntu/Debian

## Struktur folder

```
chatbot-kanata/
├── app.py              # backend Flask (route "/" dan POST "/chat")
├── wsgi.py             # entry point untuk Gunicorn (wsgi:app)
├── requirements.txt    # flask, google-genai, python-dotenv, gunicorn
├── .env.example        # contoh isi .env
├── .gitignore
├── templates/
│   └── index.html      # tampilan chat
└── deploy/
    ├── chatbot.service # contoh systemd service
    └── nginx-chatbot   # contoh konfigurasi Nginx
```

Catatan: panduan deploy dosen menjalankan Gunicorn dengan `wsgi:app`
dan menginstall dari `requirements.txt`, tetapi kedua file itu tidak
diberikan di panduan tutorial — keduanya sudah dibuat di proyek ini.

## 1. Dapatkan API Key

1. Buka Google AI Studio: https://aistudio.google.com/apikey
2. Login dengan akun Google, klik "Create API key".
3. Salin key-nya (jangan dibagikan ke siapa pun, jangan di-commit ke GitHub).

## 2. Jalankan di komputer lokal

```bash
pip install -r requirements.txt
cp .env.example .env   # lalu isi GEMINI_API_KEY di .env
python app.py
```

Buka http://localhost:5000 di browser.

Di Windows, buat file `.env` manual dengan isi:
`GEMINI_API_KEY=isi_api_key_anda_disini`

## 3. Upload ke GitHub

Buat repository baru di GitHub (contoh nama: `chatbot-kanata`), lalu:

```bash
git init
git add .
git commit -m "commit awal"
git branch -M main
git remote add origin https://github.com/Kanatahiroshi25/chatbot-kanata.git
git push -u origin main
```

File `.env` TIDAK ikut ter-upload karena sudah ada di `.gitignore`. Itu disengaja.

## 4. Deploy ke VPS

Penting: sambungkan VPN dulu — tanpa VPN server tidak bisa diakses.
Login SSH ke server dari panduan dosen, lalu:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip nginx git

sudo mkdir -p /opt/chatbot-kanata
sudo chown -R $USER:$USER /opt/chatbot-kanata
cd /opt/chatbot-kanata
git clone https://github.com/Kanatahiroshi25/chatbot-kanata.git .

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

nano .env
# isi: GEMINI_API_KEY=isi_api_key_anda_disini
```

Buat service systemd — salin isi `deploy/chatbot.service` ke:

```bash
sudo nano /etc/systemd/system/chatbot.service
sudo systemctl daemon-reload
sudo systemctl enable chatbot
sudo systemctl start chatbot
sudo systemctl status chatbot
ls -l /opt/chatbot-kanata/app.sock   # kalau file ini muncul, Gunicorn jalan
```

Atur Nginx — salin isi `deploy/nginx-chatbot` ke:

```bash
sudo nano /etc/nginx/sites-available/chatbot
sudo ln -s /etc/nginx/sites-available/chatbot /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

Setelah itu aplikasi bisa diakses lewat browser dari alamat IP server
yang ada di panduan dosen (melalui VPN bila diperlukan).

## 5. Update setelah ada perubahan kode

```bash
git add .
git commit -m "pesan commit"
git push
```

Di VPS:

```bash
cd /opt/chatbot-kanata
git pull
sudo systemctl restart chatbot
```

## Perhatian soal VPS bersama

Konfigurasi Nginx di panduan memakai `listen 80 default_server`.
Kalau satu VPS dipakai bersama satu kelas, konfigurasi default_server
hanya boleh ada SATU — deploy mahasiswa terakhir bisa menimpa yang lain.
Kalau itu terjadi, koordinasikan dengan dosen / teman sekelas sebelum deploy.
