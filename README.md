# Kasir Sederhana — Aplikasi Desktop Kasir (Python + Tkinter + MySQL XAMPP)

**Kasir Sederhana** adalah aplikasi kasir (Point of Sale) desktop native Windows yang dibangun menggunakan **Python**, **Tkinter / ttk**, dan **MySQL/MariaDB (XAMPP)**. Aplikasi ini berjalan 100% sebagai program desktop lokal tanpa browser, tanpa server web, dan tanpa framework web.

---

## Fitur Utama

- **Dashboard:** Menampilkan total transaksi hari ini, total pendapatan hari ini, jumlah produk, total stok produk, daftar produk dengan stok menipis (`<= 5`), dan 5 transaksi terbaru langsung dari MySQL.
- **Kasir (POS):** Pencarian produk berdasarkan nama/kode (dukung `Enter` untuk tambah cepat kode produk), filter kategori, keranjang belanja (`+1`, `-1`, ubah qty, hapus item, kosongkan), perhitungan subtotal/total/kembalian berbasis `Decimal`, tombol nominal tunai cepat (`Uang Pas`, `+10rb`, `+20rb`, `+50rb`, `+100rb`), validasi stok dan pembayaran di backend, serta pemrosesan transaksi ACID (`START TRANSACTION`, `SELECT ... FOR UPDATE`, `COMMIT`, `ROLLBACK`).
- **Struk Pembelian:** Preview struk thermal **58 mm** dan **80 mm**, cetak via printer Windows (dengan fallback aman jika printer tidak tersedia), dan ekspor ke **PDF** menggunakan ReportLab.
- **Manajemen Produk:** Tambah, lihat, cari, filter kategori, edit, dan hapus produk dengan validasi kode produk unik, nama wajib, serta harga & stok non-negatif.
- **Riwayat Transaksi:** Daftar seluruh transaksi, cari nomor invoice, filter rentang tanggal (`YYYY-MM-DD`), total pendapatan sesuai filter, dan modal detail rincian item (menggunakan snapshot nama & harga produk; transaksi selesai tidak dapat dihapus).
- **Pengaturan Toko & DB:** Ubah nama toko, alamat, nomor telepon, dan footer struk langsung ke database, serta dialog pengaturan koneksi MySQL (`db_config.json`).

---

## 1. Persyaratan Sistem

- **Sistem Operasi:** Windows 10 / Windows 11 (64-bit)
- **Python:** Python 3.11 atau lebih baru (untuk menjalankan dari source code atau build EXE)
- **Database:** XAMPP (MySQL / MariaDB)
- **Hak Akses:** Folder aplikasi / `%LOCALAPPDATA%\Kasir_Sederhana` dapat ditulis untuk menyimpan `logs/`, `receipts/`, dan `db_config.json`.

---

## 2. Instalasi Python

1. Unduh installer Python 3.11+ (Windows 64-bit) dari situs resmi: https://www.python.org/downloads/windows/
2. Saat instalasi, centang **Add python.exe to PATH**.
3. Pastikan modul `tkinter` ikut terpasang (aktif secara default pada installer resmi Windows).
4. Verifikasi melalui Command Prompt / PowerShell:
   ```powershell
   python --version
   python -c "import tkinter; print(tkinter.TkVersion)"
   ```

---

## 3. Instalasi XAMPP

1. Unduh XAMPP untuk Windows dari https://www.apachefriends.org/
2. Jalankan installer dan pastikan komponen **MySQL** (dan **phpMyAdmin** jika ingin impor lewat GUI) terpilih.
3. Selesaikan instalasi (lokasi default umumnya `C:\xampp`).

---

## 4. Cara Menjalankan MySQL

1. Buka **XAMPP Control Panel**.
2. Pada baris **MySQL**, klik tombol **Start**.
3. Pastikan status MySQL berubah menjadi hijau dan nomor port (default `3306`) muncul.
   *(Jika ingin menggunakan phpMyAdmin, jalankan juga modul **Apache**.)*

---

## 5. Cara Membuat Database

Anda dapat membuat database melalui phpMyAdmin atau MySQL CLI:

- **Melalui phpMyAdmin:**
  1. Buka `http://localhost/phpmyadmin` di browser untuk administrasi database.
  2. Klik tab **SQL** atau menu **New**, lalu buat database `kasir_sederhana` (atau langsung impor file SQL karena skrip sudah menyertakan `CREATE DATABASE IF NOT EXISTS kasir_sederhana`).
- **Melalui MySQL CLI XAMPP:**
  ```powershell
  C:\xampp\mysql\bin\mysql.exe -u root -e "CREATE DATABASE IF NOT EXISTS kasir_sederhana CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
  ```

---

## 6. Cara Mengimpor `kasir_sederhana.sql`

File SQL tersedia di [`database/kasir_sederhana.sql`](database/kasir_sederhana.sql).

- **Melalui phpMyAdmin:**
  1. Klik tab **Import**.
  2. Pilih file `database/kasir_sederhana.sql`.
  3. Klik **Import / Go**.
- **Melalui PowerShell (XAMPP MySQL CLI):**
  ```powershell
  Get-Content .\database\kasir_sederhana.sql -Raw | C:\xampp\mysql\bin\mysql.exe -u root
  ```

Skrip ini akan membuat tabel `products`, `transactions`, `transaction_details`, dan `settings`, serta mengisi pengaturan toko awal dan 12 produk contoh (tanpa transaksi palsu).

---

## 7. Cara Mengatur Koneksi Database

Secara default, aplikasi menggunakan konfigurasi standar XAMPP:
- **Host:** `localhost`
- **Port:** `3306`
- **Database:** `kasir_sederhana`
- **Username:** `root`
- **Password:** *(kosong)*

Anda dapat mengubah pengaturan koneksi tanpa mengedit source code melalui salah satu cara berikut:
1. **Melalui UI Aplikasi:** Klik tombol **Konfigurasi DB** di pojok kiri bawah sidebar atau pada halaman **Pengaturan**, uji koneksi, lalu simpan (tersimpan ke `db_config.json`).
2. **Melalui File `db_config.json`:** Salin `db_config.example.json` menjadi `db_config.json` di folder aplikasi dan sesuaikan nilainya.
3. **Melalui Environment Variables:** `KASIR_DB_HOST`, `KASIR_DB_PORT`, `KASIR_DB_NAME`, `KASIR_DB_USER`, `KASIR_DB_PASSWORD`.

---

## 8. Cara Menginstal Dependencies

Masuk ke folder proyek `kasir_sederhana`, buat virtual environment, dan instal seluruh package dari `requirements.txt`:

```powershell
cd kasir_sederhana
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Daftar library pada `requirements.txt`:
- `mysql-connector-python` (koneksi MySQL pure-Python)
- `reportlab` (pembuatan struk PDF 58mm / 80mm)
- `Pillow` (pembuatan dan pemuatan ikon aplikasi)
- `pyinstaller` (packaging menjadi `.exe`)
- `pytest` (pengujian otomatis)

---

## 9. Cara Menjalankan Aplikasi

Pastikan MySQL XAMPP sudah berjalan, lalu jalankan:

```powershell
.\.venv\Scripts\python.exe main.py
```

Pintasan keyboard di dalam aplikasi:
- `F1`: Dashboard
- `F2`: Kasir
- `F3`: Produk
- `F4`: Riwayat Transaksi
- `F5`: Refresh halaman aktif
- `F9`: Proses Checkout (saat di halaman Kasir)

---

## 10. Cara Menjalankan Testing

Pastikan MySQL XAMPP aktif dan database `kasir_sederhana` sudah diimpor. Jika MySQL XAMPP berjalan di port selain `3306` (misalnya `3307`), atur `KASIR_DB_PORT`:

```powershell
# Default port 3306:
.\.venv\Scripts\pytest.exe -v tests

# Jika MySQL XAMPP menggunakan port 3307:
$env:KASIR_DB_PORT="3307"
.\.venv\Scripts\pytest.exe -v tests
```

Pengujian mencakup:
- `tests/test_unit_logic.py`: validasi input, format Rupiah, kalkulasi `Decimal` keranjang/kembalian, preview struk 58mm/80mm, ekspor PDF ReportLab, dan fallback printer.
- `tests/test_db_integration.py`: koneksi MySQL, penanganan error koneksi tanpa membocorkan password, CRUD produk, kode duplikat, checkout atomik, pengurangan stok, immutabilitas snapshot, rollback saat gagal di tengah transaksi, riwayat transaksi, dan pengaturan toko.
- `tests/test_ui_smoke.py`: verifikasi render seluruh 5 layar Tkinter dan alur keranjang kasir.

---

## 11. Cara Membuat Executable (`Kasir_Sederhana.exe`)

Gunakan file konfigurasi `Kasir_Sederhana.spec` yang sudah disiapkan (menyertakan `assets/` dan submodule `mysql.connector`):

```powershell
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean Kasir_Sederhana.spec
```

Atau perintah langsung:
```powershell
.\.venv\Scripts\pyinstaller.exe --noconfirm --windowed --onefile --name Kasir_Sederhana --icon assets\app_icon.ico --add-data "assets;assets" --collect-submodules mysql.connector --hidden-import mysql.connector.locales.eng.client_error main.py
```

Hasil build akan berada di `dist\Kasir_Sederhana.exe`.
> **Catatan Penting:** Executable tidak menanamkan server MySQL di dalamnya. Layanan **MySQL dari XAMPP** tetap harus tersedia dan berjalan sebelum membuka `Kasir_Sederhana.exe`.

---

## 12. Troubleshooting

| Masalah | Penyebab | Solusi |
| --- | --- | --- |
| Pesan *"Tidak dapat terhubung ke server MySQL"* | Layanan MySQL di XAMPP belum dijalankan atau port berbeda | Buka XAMPP Control Panel dan klik **Start** pada MySQL. Jika port bukan `3306`, ubah melalui tombol **Konfigurasi DB**. |
| Port `3306` bentrok saat Start MySQL di XAMPP | Ada instalasi MySQL lain (mis. service `MySQL96`) yang sudah memakai port `3306` | Hentikan service MySQL lain melalui `services.msc`, atau ubah port MySQL XAMPP di `C:\xampp\mysql\bin\my.ini` (mis. ke `3307`) lalu sesuaikan port di **Konfigurasi DB** aplikasi. |
| Pesan *"Database 'kasir_sederhana' belum tersedia"* | Database belum dibuat / SQL belum diimpor | Impor `database/kasir_sederhana.sql` via phpMyAdmin atau CLI. |
| Pesan *"Akses database ditolak"* | Username / password berbeda dari default XAMPP (`root` / kosong) | Klik **Konfigurasi DB** dan masukkan username & password yang sesuai. |
| Struk tidak tercetak otomatis | Tidak ada printer terpasang atau tidak ada PDF viewer default yang mendukung print verb | Aplikasi otomatis menyimpan struk ke folder `receipts/` dalam format PDF; klik **Buka PDF** untuk mencetak manual. |
| Aplikasi terasa bermasalah / perlu cek error teknis | Detail error teknis disimpan terpisah agar UI tetap bersih | Periksa file log di folder `logs\app.log` (atau `%LOCALAPPDATA%\Kasir_Sederhana\logs\app.log`). |
