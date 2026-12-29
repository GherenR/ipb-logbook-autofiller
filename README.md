# 🤖 IPB Logbook Auto-Filler (OMB, 7 Habits & Convert MPKMB PJK)

> Isi **Logbook Aktivitas Kampus Merdeka (OMB / MPKMB 62, 7 Habits, & Mode Convert MPKMB 63 x AGSN 2026 untuk PJK)** di [studentportal.ipb.ac.id](https://studentportal.ipb.ac.id/) secara otomatis — cepat, aman, **kompatibel di semua laptop (Windows, macOS Intel/M1–M4, Linux)**, dan langsung siap pakai tanpa perlu setup Google Cloud API.

---

## ⚡ Cara Pakai Super Singkat (Buat yang Buru-buru)

1. Pastikan sudah install **[Google Chrome](https://www.google.com/chrome/)** dan **[Python 3.10+](https://www.python.org/downloads/)** *(di Windows, wajib centang **"Add python.exe to PATH"** saat install!)*.
2. Klik tombol hijau **`<> Code`** di atas → **`Download ZIP`** → ekstrak foldernya.
3. Jalankan sesuai laptop kamu:
   - **Windows**: klik 2x file **`run.bat`**
   - **macOS**: buka Terminal di folder hasil ekstrak → ketik `chmod +x run.command && ./run.command`
   - **Linux**: buka Terminal di folder hasil ekstrak → ketik `chmod +x run.sh && ./run.sh`
4. Ikuti pertanyaan singkat di layar (**Username Student Portal IPB** tanpa `@apps.ipb.ac.id` — **bukan NIM**, password, pilih OMB / 7 Habits) → **Chrome terbuka & mengisi otomatis sampai selesai!**

> 💡 **Belum bikin aktivitas OMB / 7 Habits di portal?** Tenang — bot otomatis mengisi seluruh form Tambah Aktivitas dalam ~2 detik sebagai **Draft (tidak pernah otomatis Finalisasi)**, menyorot kolom **File Sertifikat** agar kamu bisa pilih file sertifikatmu sendiri di Chrome → tekan **ENTER** *(atau ketik `auto` jika belum punya sertifikatnya)* → lalu bot otomatis menyimpan Draft dan langsung mengisi semua logbooknya!

> 🧩 **Mau tanpa install Python (langsung di Chrome Side Panel)?** Gunakan **Chrome Extension v2.0.0** di folder **`chrome-extension/`** (atau download ZIP **`Ekstensi-Logbook-IPB-63.zip`**) → buka `chrome://extensions` → aktifkan **Developer mode** → **Load unpacked** → pilih folder yang berisi **`manifest.json`**. Mendukung 2 mode langsung di Side Panel:
> - **7 Habits Co-Fasil** (9 entri / 45 jam / 1 SKS, pilih Unit 1–5 + foto pribadi)
> - **Convert MPKMB 63 x AGSN 2026 (PJK)** (31 entri / 180 jam / 4 SKS, 31 PDF Notulen Rapat sudah otomatis terpasang)

---

## ✨ Fitur Utama

- **Siap Pakai Langsung (OMB, 7 Habits & Convert MPKMB PJK)**: Data logbook lengkap (`data/omb.csv` = 16 entri, `data/7habits.csv` = 12 entri, `data/mpkmb_pjk.csv` = 31 entri) beserta foto dokumentasi OMB/7 Habits dan **31 PDF Notulen Rapat resmi Divisi PJK** sudah tersedia di dalam repo.
- **Mode Khusus PJK (Convert MPKMB 63 x AGSN 2026)**: Karena auto-convert dari panitia sudah tidak aktif, pilih opsi **`[4]`** di Wizard (atau jalankan `--activity pjk`) untuk mengisi aktivitas & 31 entri logbook PJK lengkap dengan lampiran PDF Notulen, dukungan override **Dosen Pembimbing IPB** & **Jabatan** (`Anggota`, `Ketua`, `Pengurus`, `Panitia`, dll.), serta pencocokan tabel sadar-jabatan agar tidak tertukar dengan aktivitas Peserta.
- **Auto-Buat Aktivitas Baru (< 15 detik)**: Jika di akun kamu aktivitas **MPKMB IPB University 2025** atau **7 Habits** belum ditambahkan, bot otomatis membuatkannya di halaman `Tambah Non-Kompetisi` lengkap dengan validasi field & fallback aman jika portal meminta perbaikan.
- **Anti-Duplikat Otomatis**: Entri yang tanggal & jamnya sudah terisi di portal otomatis dilewati (aman dijalankan ulang berkali-kali).
- **Anti-Gagal & Auto-Retry**: Setiap field wajib (`Lokasi`, `Keterangan`, `Tanggal`, `Waktu`, `Tipe Penyelenggaraan`) diverifikasi sebelum klik simpan dan otomatis diulang jika terjadi gangguan sementara.
- **Setup Interaktif (Wizard) + 1-Klik**: Cukup klik 2x `run.bat` (Windows) atau `run.command` (macOS) — tanpa ribet edit JSON atau setup terminal manual.
- **Multi-User Paralel**: Bisa mengisi 1 sampai 5 akun sekaligus di jendela Chrome masing-masing.
- **Super Ringan**: Hanya butuh 2 library Python (`selenium` & `colorama`), proses instalasi pertama kali selesai dalam ±5–10 detik.

---

## 📋 Persyaratan (Cuma 2 Hal)

1. **Google Chrome** sudah terinstall ([download di sini](https://www.google.com/chrome/)).
2. **Python 3.10 atau lebih baru** ([download di sini](https://www.python.org/downloads/)).
   > **Khusus Windows:** Saat install Python, **WAJIB centang** kotak **"Add python.exe to PATH"** di bagian bawah jendela installer!

---

## 🚀 Cara Pakai Paling Cepat (3 Langkah)

### 1. Download Program
- Klik tombol hijau **`<> Code`** di halaman GitHub ini → pilih **`Download ZIP`** → ekstrak foldernya (misal ke Desktop atau Documents).
- *(Atau via terminal: `git clone https://github.com/GherenR/ipb-logbook-autofiller.git`)*

### 2. Jalankan Launcher Sesuai Laptop Kamu

#### 🪟 Windows
Klik 2x file **`run.bat`**.

#### 🍎 macOS (Intel & Apple Silicon M1/M2/M3/M4)
Buka **Terminal**, masuk ke folder hasil ekstrak, lalu jalankan sekali:
```bash
chmod +x run.command run.sh
./run.command
```
*(Setelah diberi izin `chmod +x` sekali, besok-besok cukup klik 2x file **`run.command`** dari Finder!)*

#### 🐧 Linux
Buka Terminal di folder hasil ekstrak, lalu jalankan:
```bash
chmod +x run.sh
./run.sh
```
*(Khusus Ubuntu/Debian: jika muncul pesan error `venv`, install dulu sekali: `sudo apt install python3-venv`)*

### 3. Ikuti Panduan Singkat di Layar (Wizard)
Saat pertama kali dijalankan, bot akan menanyakan:
1. **Username Student Portal IPB** *(bagian depan sebelum `@apps.ipb.ac.id`, **BUKAN NIM** — contoh: `budi123`)* & **Password** *(saat mengetik password, layar memang terlihat kosong/tanpa bintang demi keamanan — langsung ketik lalu tekan Enter)*.
2. **Paket / Aktivitas yang ingin diisi**:
   - `[1]` Peserta: **OMB + 7 Habits** *(default)*
   - `[2]` Peserta: **OMB (MPKMB 62) saja**
   - `[3]` Peserta: **7 Habits saja**
   - `[4]` PJK: **Convert MPKMB 63 x AGSN 2026** *(31 logbook + 31 PDF Notulen Rapat)*
   - `[5]` **Kustom** *(pilih kombinasi aktivitas sendiri)*
3. **Dosen Pembimbing IPB & Jabatan**: untuk **OMB/MPKMB** otomatis selalu **Pak Muh. Faturokhman**; khusus **7 Habits** dan **MPKMB PJK**, kamu bisa pilih `[1]` Pak Muh. Faturokhman *(tekan Enter langsung)* atau `[2]` ketik nama dosen/PJK sendiri. Untuk **MPKMB PJK**, kamu juga bisa memakai jabatan default `[1] Anggota` *(Enter langsung)* atau ketik jabatan lain sesuai portal (`Ketua`, `Pengurus`, `Panitia`, dll.).
4. **Lampiran Sertifikat** *(jika aktivitas belum ada di portal)*: pilih **`[1]` Upload manual di Chrome** *(Default — bot isi semua field lain, sorot kotak File sertifikat di Chrome, lalu tunggu kamu pilih file & tekan ENTER)* atau **`[2]` Otomatis pakai foto dokumentasi sementara** *(bisa diganti nanti lewat tombol Ubah sebelum Finalisasi)*.
5. **Sumber Data**: tekan **Enter** untuk langsung memakai data bawaan (`OMB` & `7 Habits`), atau masukkan link Google Sheet publik milikmu sendiri.
6. **Mode**: pilih `LIVE` untuk langsung simpan (**Draft saja, tidak otomatis Finalisasi**), atau `DRY RUN` jika ingin simulasi dulu.

Setelah itu Chrome akan terbuka otomatis, login, membuat aktivitas jika belum ada, lalu mengisi semua logbook sampai selesai!
Setelah **Laporan Akhir** tampil, jendela Chrome tetap terbuka agar kamu bisa cek hasil (Quality Check). Tekan **ENTER** di terminal untuk menutup browser.

> 💡 **Saat menjalankan ke-2 kali dan seterusnya**, bot menampilkan **Menu Cepat**: cukup tekan **ENTER** untuk langsung jalan lagi, atau pilih `[2]` Dry Run, `[3]` ganti akun/password/aktivitas, atau `[4]` tambah akun baru untuk Multi-User!

---

## ✏️ Kustomisasi Data, Foto, & Multi-User

### 1. Edit Data Logbook (Jika Nama Kelompok / Jadwal Berbeda)
Data bawaan ada di:
- **`data/omb.csv`** — 16 baris kegiatan OMB / MPKMB 62
- **`data/7habits.csv`** — 12 baris kegiatan 7 Habits
- **`data/mpkmb_pjk.csv`** — 31 baris kegiatan PJK MPKMB 63 x AGSN 2026

Kamu bisa membuka & mengedit file `.csv` tersebut langsung dengan **Microsoft Excel**, **Notepad**, atau **VS Code**. *(Format CSV bertanda pemisah koma `,` maupun titik koma `;` dari Excel Indonesia keduanya didukung otomatis!)*

### 2. Pakai Google Sheet Sendiri (Tanpa API Key / `credentials.json`)
Kalau kelompokmu punya Google Sheet sendiri:
1. Di Google Sheets, klik **Share (Bagikan)** → ubah akses menjadi **"Anyone with the link" (Siapa saja yang memiliki link — Viewer)**.
2. Copy link Google Sheet tersebut.
3. Pilih opsi **Google Sheet publik** saat Wizard, **atau** jalankan dengan flag:
   ```bash
   python main.py --sheet-url "https://docs.google.com/spreadsheets/d/ID_SHEET_KAMU/edit"
   ```
   *(Pastikan nama tab-nya `OMB` dan/atau `7 Habits`, dan ada kolom `Tanggal`, `Jam Mulai`, `Jam Selesai`, `Jenis Kegiatan`, `Deskripsi Kegiatan`, `Tempat Pelaksanaan`, `Dokumentasi`.)*

### 3. Ganti / Tambah Foto Dokumentasi
- **OMB**: 15 foto kegiatan sudah siap di folder **`docs/OMB/`** dan cocok otomatis 1-ke-1 dengan `data/omb.csv`.
  - Khusus baris **Talent Mapping** (`talent_mapping`), karena merupakan screenshot akun pribadi masing-masing, silakan taruh screenshot kamu di `docs/OMB/` dengan nama **`talent_mapping.png`** (atau `.jpg`). Jika tidak ditaruh, bot tetap jalan normal tanpa error.
- **MPKMB PJK**: 31 PDF Notulen Rapat resmi Divisi PJK sudah siap di folder **`docs/MPKMB_PJK/`** dan cocok otomatis 1-ke-1 dengan `data/mpkmb_pjk.csv`. Saat aktivitas PJK belum ada di portal, bot akan berhenti sebentar agar kamu meng-upload **Sertifikat / SK Kepanitiaan** kamu sendiri di Chrome (mode manual default).
- **7 Habits**: Secara default upload foto 7 Habits dimatikan agar super cepat (portal mengizinkan tanpa foto). Jika kamu ingin otomatis meng-upload bukti 7 Habits juga, taruh foto di **`docs/7Habits/`** sesuai panduan di `docs/7Habits/README.txt`, lalu ubah `"upload_docs": true` pada bagian `"7Habits"` di `config/activities.json`.

### 4. Isi Banyak Akun Sekaligus (Multi-User 1–5 Akun)
1. Salin `config/users.example.json` menjadi **`config/users.json`**.
2. Tambahkan akun-akun di dalam array JSON:
   ```json
   [
     {
       "username": "username_ipb_1",
       "password": "password_1",
       "display_name": "Nama 1",
       "activities": ["OMB", "7Habits"],
       "pembimbing_ipb_by_activity": {
         "OMB": "Faturokhman",
         "7Habits": "Faturokhman"
       }
     },
     {
       "username": "username_ipb_2",
       "password": "password_2",
       "display_name": "Nama 2",
       "activities": ["OMB", "7Habits"],
       "pembimbing_ipb_by_activity": {
         "OMB": "Faturokhman",
         "7Habits": "Nama Dosen 7 Habits Lain"
       }
     }
   ]
   ```
3. Jalankan `run.bat` / `./run.command` / `./run.sh` — setiap akun akan berjalan paralel di jendela Chrome masing-masing!

---

## 🛠️ Opsi Perintah Lanjutan (CLI Flags)

Bisa dijalankan langsung setelah `run.bat` / `./run.sh` atau via Python di `.venv`:

| Perintah | Fungsi |
|----------|--------|
| `run.bat --wizard` | Buka ulang panduan setup interaktif |
| `run.bat --dry-run` | Simulasi isi form tanpa klik simpan |
| `run.bat --live` | Isi dan langsung simpan ke portal |
| `run.bat --activity OMB` | Hanya proses OMB (atau `--activity 7Habits`) |
| `run.bat --activity pjk` | Jalankan Mode PJK **Convert MPKMB 63 x AGSN 2026** (alias: `mpkmb-pjk`, `MPKMB_PJK`, `convert-mpkmb`) |
| `run.bat --user "Nama"` | Hanya jalankan 1 akun tertentu dari `config/users.json` |
| `run.bat --slow` | Mode lebih pelan (cocok jika internet kampus/WiFi lambat) |
| `run.bat --no-docs` | Lewati semua upload foto dokumentasi logbook |
| `run.bat --auto-cert` | Otomatis pakai foto sementara untuk sertifikat aktivitas baru (tanpa pause) |
| `run.bat --auto-close` | Langsung tutup Chrome setelah selesai tanpa menunggu ENTER |
| `run.bat --sheet-url "URL"` | Ambil data dari link Google Sheet publik sekali jalan |

*(Di macOS/Linux ganti `run.bat` dengan `./run.command` atau `./run.sh`.)*

---

## 📁 Struktur Proyek

```text
logbook-otomasi/
├── run.bat                  ← Launcher 1-klik Windows
├── run.command              ← Launcher 1-klik macOS
├── run.sh                   ← Launcher Linux / macOS Terminal
├── main.py                  ← Program utama
├── requirements.txt         ← Hanya 2 library ringan (selenium, colorama)
├── bot/
│   ├── browser.py           ← Controller Chrome lintas OS (Selenium 4 Manager)
│   ├── data_loader.py       ← Pembaca CSV lokal & Google Sheet publik
│   ├── navigator.py         ← Login, navigasi, cek & buat aktivitas otomatis
│   ├── form_filler.py       ← Pengisi form cepat + validasi & auto-retry
│   └── wizard.py            ← Setup interaktif untuk pemula
├── config/
│   ├── activities.json      ← Data konfigurasi aktivitas OMB & 7 Habits
│   ├── settings.json        ← Pengaturan global (mode, kecepatan, dll.)
│   └── users.example.json   ← Template akun (salin jadi users.json)
├── data/
│   ├── omb.csv              ← 16 baris data logbook OMB siap pakai
│   ├── 7habits.csv          ← 12 baris data logbook 7 Habits siap pakai
│   └── mpkmb_pjk.csv        ← 31 baris data logbook PJK MPKMB 63 x AGSN 2026
├── docs/
│   ├── OMB/                 ← 15 foto dokumentasi OMB terkompresi
│   ├── 7Habits/             ← Folder opsional dokumentasi 7 Habits
│   └── MPKMB_PJK/           ← 31 PDF Notulen Rapat resmi Divisi PJK
└── tests/
    └── test_core.py         ← Unit test otomatis
```

---

## 🔧 Troubleshooting

| Masalah | Solusi |
|---------|--------|
| **Python tidak ditemukan** (Windows) | Install ulang Python 3.10+ dari [python.org](https://www.python.org/downloads/) dan **centang "Add python.exe to PATH"**. |
| **Gagal membuka Chrome** | Pastikan Google Chrome versi terbaru sudah terinstall di laptop kamu. |
| **Muncul CAPTCHA / gagal login otomatis** | Jangan panik — login manual langsung di jendela Chrome yang terbuka, lalu kembali ke terminal dan tekan **ENTER**. |
| **Aktivitas sudah tersimpan (Draft) tapi logbook belum sempat terisi / terhenti** | Cukup pastikan aktivitasnya sudah diklik **Simpan Draft** di portal, lalu **jalankan ulang program** (`run.bat` → tekan **ENTER** di Menu Cepat). Bot otomatis mendeteksi aktivitas yang sudah tersimpan (tidak bikin dobel) dan langsung masuk mengisi semua logbook yang belum terisi! |
| **Form Tambah Aktivitas ditolak portal** | Bot akan menampilkan alasan error dari portal dan menjeda proses. Lengkapi field merah di Chrome → klik **Simpan Draft** → tekan **ENTER** di terminal (atau jalankan ulang program), bot akan otomatis melanjutkan isi semua logbook! |
| **Internet lambat / sering timeout** | Jalankan dengan mode pelan: `run.bat --slow` (atau `./run.sh --slow`). |
| **macOS memblokir `run.command`** | Jalankan di Terminal: `chmod +x run.command && ./run.command`. |
| **Detail error & screenshot** | Semua log tersimpan di `logs/logbook_bot.log` dan screenshot error ada di `logs/errors/`. |

---

## ❓ Pertanyaan yang Sering Ditanyakan (FAQ)

<details>
<summary><b>Kalau saya belum menambahkan aktivitas OMB / 7 Habits di portal gimana?</b></summary>

Aman! Bot akan otomatis mendeteksi bahwa aktivitas belum ada, membuka halaman `Tambah Non-Kompetisi`, mengisi semua field wajib (termasuk Soft Skills, Kota/Kabupaten, dan Pembimbing IPB) dalam beberapa detik, menyimpannya, lalu langsung mengisi seluruh entri logbooknya.
</details>

<details>
<summary><b>Kalau bot berhenti di tengah jalan (misal baru bikin aktivitas atau logbook baru terisi sebagian), harus gimana?</b></summary>

Cukup pastikan aktivitas di Chrome sudah diklik **Simpan Draft**, lalu **jalankan ulang program** (`run.bat` / `./run.command` / `./run.sh` → tekan **ENTER** di Menu Cepat). Bot otomatis membaca aktivitas yang sudah tersimpan dan melewati (`[Skip]`) entri logbook yang sudah ada, lalu melanjutkan sisanya tanpa bikin dobel!
</details>

<details>
<summary><b>Apakah bot otomatis klik Finalisasi?</b></summary>

**Tidak pernah.** Bot hanya menyimpan sebagai **Draft** dan menahan Chrome tetap terbuka di akhir (mode QC) agar kamu bisa cek ulang semua isi & lampiran sertifikat, lalu klik **Finalisasi** manual sendiri kalau sudah yakin.
</details>

<details>
<summary><b>Kalau sebagian logbook sudah saya isi manual, apakah bakal jadi dobel?</b></summary>

Tidak. Sebelum mengisi, bot membaca semua entri yang sudah ada di portal dan otomatis melewati (`[Skip]`) tanggal & jam yang sudah terisi.
</details>

<details>
<summary><b>Apakah aman memasukkan password Student Portal IPB di program ini?</b></summary>

Ya. Program ini 100% berjalan lokal di laptop kamu dan bersifat *open-source* (seluruh kode bisa kamu baca langsung di folder `bot/` dan `main.py`). Kredensial hanya dipakai oleh Chrome lokal untuk login ke `studentportal.ipb.ac.id` dan tidak pernah dikirim ke server pihak ketiga. Saat Wizard, kamu juga bisa memilih **`n`** agar password tidak disimpan ke file apa pun.
</details>

<details>
<summary><b>Bisa jalan di MacBook (M1/M2/M3/M4) atau Linux?</b></summary>

Bisa! Program ini menggunakan Selenium 4 Manager bawaan yang otomatis menyesuaikan ChromeDriver untuk Windows, macOS (Intel & Apple Silicon), maupun Linux tanpa perlu install driver manual.
</details>

<details>
<summary><b>Mau coba simulasi dulu tanpa beneran klik Simpan?</b></summary>

Jalankan dengan flag `--dry-run` (contoh: `run.bat --dry-run` di Windows atau `./run.sh --dry-run` di Mac/Linux), atau pilih mode **DRY RUN** saat Wizard.
</details>

---

## 🔒 Privasi & Keamanan

- Username & password kamu **hanya digunakan lokal di laptopmu** untuk login ke `https://studentportal.ipb.ac.id/` dan **tidak pernah dikirim** ke server pihak ketiga mana pun.
- Jika kamu memilih menyimpan akun di `config/users.json`, file tersebut sudah masuk `.gitignore` sehingga aman tidak ter-upload jika kamu melakukan `git push`.
- Jika menjalankan di laptop pinjaman/umum, pilih **`n`** saat Wizard bertanya apakah ingin menyimpan akun ke `config/users.json` (mode sekali jalan tanpa menyimpan password ke disk).
