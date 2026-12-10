# Sistem Peminjaman & Pengembalian Barang HMJ Administrasi Bisnis

Aplikasi berbasis **Streamlit + SQLite** untuk mengelola inventaris, peminjaman,
pengembalian, kompensasi kerusakan/kehilangan, kas, dan audit trail HMJ
Administrasi Bisnis Politeknik Negeri Semarang.

Aplikasi mendukung **3 role operasional** (Admin/Pengurus, Petugas Inventaris,
Peminjam) ditambah **3 role pemegang keputusan bisnis** (Ketua HMAB, Koordinator
Inventaris, Bendahara HMAB) dengan dashboard KPI masing-masing. Alur persetujuan
pengajuan dan dashboard 4 KPI diterapkan sesuai hak akses. Seluruh pembatasan
role diterapkan di **backend** (`db.py`) dan juga di tampilan (`app.py`), bukan
hanya menyembunyikan menu.

## Role dan Hak Akses

### Role operasional

| Role | Cakupan utama |
|---|---|
| **Admin / Pengurus HMJ** | Akses penuh: kelola akun & role, barang, peminjam, menyetujui/menolak pengajuan, menyetujui kompensasi, kas, laporan, dan audit trail. |
| **Petugas Inventaris** | Kelola barang & stok, data peminjam, mencatat peminjaman atas nama peminjam, memeriksa dan menyetujui/menolak pengajuan sesuai penugasan, mencatat penyerahan/pengembalian, mencatat kerusakan, kas masuk/keluar, riwayat, dan laporan. Tidak dapat mengelola akun atau melihat audit. |
| **Peminjam / Mahasiswa AB** | Melihat barang tersedia, mengajukan peminjaman untuk dirinya sendiri, memantau status pengajuan, melaporkan kerusakan/kehilangan, dan melihat riwayat miliknya. |

### Role pemegang keputusan bisnis (read-only)

| Role | Fokus keputusan | Akses |
|---|---|---|
| **Ketua HMAB** | Kebijakan inventaris, prioritas pengadaan, pemerataan pemanfaatan, evaluasi layanan. | Dashboard KPI strategis (read-only). |
| **Koordinator Inventaris** | Pengendalian stok, keluar-masuk barang, pemeriksaan kondisi, pemeliharaan. | Dashboard KPI operasional (read-only). |
| **Bendahara HMAB** | Arus kas inventaris, kompensasi, pengendalian biaya. | Dashboard KPI keuangan (read-only). |

### 22 Tindakan Utama dan Matriks Hak Akses

| No | Tindakan | Admin | Petugas | Peminjam |
|---|---|---|---|---|
| 1 | Login dan logout | ✓ | ✓ | ✓ |
| 2 | Melihat dashboard sesuai hak akses | ✓ | ✓ | ✓ |
| 3 | Mengelola akun pengguna dan role | ✓ | – | – |
| 4 | Menambah data barang | ✓ | ✓ | – |
| 5 | Mengubah data barang | ✓ | ✓ | – |
| 6 | Melihat data dan ketersediaan barang | ✓ | ✓ | ✓ |
| 7 | Memperbarui jumlah stok | ✓ | ✓ | – |
| 8 | Mencatat peminjaman atas nama peminjam | ✓ | ✓ | – |
| 9 | Mengajukan peminjaman untuk diri sendiri | – | – | ✓ |
| 10 | Melihat status pengajuan | ✓ | ✓ | ✓ |
| 11 | Memeriksa pengajuan peminjaman | ✓ | ✓ | – |
| 12 | Menyetujui atau menolak pengajuan | ✓ | ✓ (sesuai penugasan) | – |
| 13 | Mencatat penyerahan barang | ✓ | ✓ | – |
| 14 | Mencatat pengembalian barang | ✓ | ✓ | – |
| 15 | Memeriksa dan memperbarui kondisi barang | ✓ | ✓ | – |
| 16 | Mencatat keterlambatan pengembalian | ✓ | ✓ | – |
| 17 | Mencatat kerusakan atau kehilangan | ✓ | ✓ | ✓ (melaporkan) |
| 18 | Menentukan dan menyetujui kompensasi | ✓ | – | – |
| 19 | Mencatat pembayaran kompensasi atau kas masuk | ✓ | ✓ | – |
| 20 | Mencatat biaya perbaikan atau pembelian pengganti | ✓ | ✓ | – |
| 21 | Melihat riwayat transaksi | ✓ | ✓ | ✓ (milik sendiri) |
| 22 | Melihat dan mencetak laporan inventaris serta keuangan | ✓ | ✓ | – |
| 23 | Melihat audit trail / riwayat aktivitas internal | ✓ | – | – |
| 24 | Mengajukan pengembalian barang | – | – | ✓ |

Matriks ini juga dapat dilihat langsung di aplikasi pada menu
**🔐 Akun & Role → 🧭 Matriks Hak Akses**.

### Batas Kewenangan Pengguna

| No | Tindakan | Admin | Petugas | Peminjam |
|---|---|---|---|---|
| 1 | Menghapus atau mengubah data inventaris | Boleh | Sesuai kewenangan | Tidak boleh |
| 2 | Mengubah jumlah stok barang | Boleh | Boleh sesuai tugas | Tidak boleh |
| 3 | Menyetujui pengajuan peminjaman | Boleh | Boleh sesuai penugasan | Tidak boleh |
| 4 | Menentukan kompensasi kerusakan | Boleh | Memeriksa dan memberi usulan | Tidak boleh |
| 5 | Mengelola kas masuk dan keluar | Boleh | Sesuai kewenangan | Tidak boleh |
| 6 | Melihat laporan keuangan | Boleh | Sesuai kewenangan | Tidak boleh |
| 7 | Melihat audit trail | Boleh | Tidak boleh | Tidak boleh |
| 8 | Mengajukan peminjaman | Tidak untuk fungsi admin | Tidak untuk fungsi petugas | Boleh |
| 9 | Melihat riwayat peminjaman | Semua transaksi | Sesuai tugas | Milik sendiri |
| 10 | Melaporkan kerusakan barang | Boleh | Boleh | Boleh |
| 11 | Mengajukan pengembalian barang | Tidak untuk fungsi admin | Tidak untuk fungsi petugas | Boleh |

## Fitur

- **Login 6 role** (3 operasional + 3 pemegang keputusan) dengan password
  di-hash PBKDF2 + salt, session per pengguna, dan logout yang tercatat di audit.
- **Dashboard Admin/Petugas** dengan urutan bernomor agar mudah dipahami:
  1. **Ringkasan Utama** — 4 KPI: peminjaman dalam proses, omzet & laba bersih
     bulan ini, kerugian barang rusak, dan kerugian barang hilang.
  2. **Perlu Tindakan** — pengajuan menunggu persetujuan, transaksi terlambat,
     dan transaksi yang mendekati batas (≤ 3 hari), lengkap dengan tab rincian.
  3. **Aktivitas Peminjaman** — grafik 30 hari terakhir dan transaksi terbaru.
  4. **Kondisi & Stok Inventaris** — ringkasan kondisi dan stok barang tersedia.
  5. **Keuangan Bulan Ini** — kas masuk, kas keluar, dan selisih bersih.
- **Dashboard khusus peminjam** juga bernomor: 1) Ringkasan Saya,
  2) Peminjaman Aktif Saya, 3) Status Pengajuan Terbaru, 4) Barang Tersedia.
  Pada bagian **Peminjaman Aktif Saya** tersedia tombol **Ajukan Pengembalian**
  untuk setiap transaksi yang belum diminta kembali.
- **Dashboard KPI per role pemegang keputusan** dengan pilihan periode
  mingguan/bulanan/tahunan, dihitung dari data nyata aplikasi:
  - **Ketua HMAB** — tingkat pemanfaatan inventaris, ringkasan status
    peminjaman, tingkat kerusakan & kehilangan, ringkasan kondisi inventaris.
  - **Koordinator Inventaris** — ketersediaan barang, barang paling sering
    dipinjam, pengembalian terlambat, status pemeriksaan barang.
  - **Bendahara HMAB** — total kas masuk, total kas keluar, kompensasi belum
    dibayar, ringkasan saldo kas.
- **Inventaris**: kode, nama, kategori, stok total/tersedia, kondisi, lokasi,
  harga barang baru, dan estimasi biaya perbaikan.
- **Akun login otomatis per peminjam**: saat Admin menambah data peminjam,
  aplikasi langsung membuat akun Peminjam dengan **username = NIM** dan password
  yang diisi Admin (bawaan `peminjam123`). Username ikut berubah bila NIM
  diperbarui, dan password dapat diganti pada tab **Ubah / Hapus**.
- **Alur pengajuan berjenjang**:
  Peminjam **mengajukan**, atau Admin/Petugas **mencatat peminjaman** atas nama
  peminjam → Admin/Pengurus atau Petugas menyetujui atau menolak → Petugas
  menyerahkan (stok berkurang) → Peminjam dapat **mengajukan pengembalian**
  (menu **Ajukan Pengembalian** atau tombol di dashboard) → Petugas memproses
  pengembalian beserta kondisi barang. Permintaan pengembalian ditandai
  **📤 diminta kembali** pada halaman Pengembalian Petugas.
- **Stok otomatis**: berkurang saat barang diserahkan; bertambah saat kembali
  layak. Barang rusak/hilang berstatus sendiri dan **tidak** dihitung sebagai
  stok tersedia.
- **Kondisi & kerusakan**: Baik, Rusak Ringan, Rusak Sedang, Rusak Berat, Rusak
  Tidak Dapat Diperbaiki, dan Hilang. Laporan memuat identitas peminjam, barang,
  jenis kerusakan, bukti, estimasi biaya, nilai kompensasi, dan status
  penyelesaian.
- **Kompensasi otomatis**: nominal langsung dihitung dari data barang (harga
  barang baru dan biaya perbaikan) saat barang rusak/hilang dicatat, tanpa perlu
  mengisi nominal manual. Admin/Pengurus tetap wajib menyetujui sebelum dibayar.
  Pembayaran baru dicatat sebagai **kas masuk** saat benar-benar diterima.
- **Kas** mencatat tanggal, nominal, keterangan, petugas, dan bukti. Rumus:
  `Selisih Bersih Kas = Total Kas Masuk - Total Kas Keluar`.
- **Audit trail** mencatat login/logout, perubahan barang & stok, peminjaman,
  pengembalian, kondisi, kerusakan/hilang, kompensasi, kas, dan status transaksi.
  Audit hanya bisa ditambah dan dibaca, tidak memiliki fitur hapus/ubah.
- **Riwayat & laporan** dengan filter dan unduh CSV: inventaris, **barang masih
  dipinjam**, transaksi terlambat, riwayat peminjaman, arus kas, dan kerusakan.
  Laporan transaksi, kas, dan kerusakan dapat difilter per periode
  **Mingguan/Bulanan/Tahunan**.
- **Pemisahan kewenangan pencatatan**: Admin/Petugas **mencatat peminjaman atas
  nama peminjam**, sedangkan Peminjam **mengajukan peminjaman untuk dirinya
  sendiri**. Pemisahan ini diperiksa di backend, bukan hanya label menu.
- **Pengelolaan akun & role** oleh Admin, termasuk menghubungkan akun peminjam ke
  data peminjam.

## KPI Dashboard per Role Pemegang Keputusan

Setiap role pemegang keputusan hanya melihat dashboard KPI (read-only) dan dapat
memilih periode **Mingguan**, **Bulanan**, atau **Tahunan**. Semua angka dihitung
dari data inventaris, pengajuan, peminjaman, pengembalian, kerusakan, dan kas
yang benar-benar tercatat.

| Role | 4 Card KPI |
|---|---|
| **Ketua HMAB** | Tingkat Pemanfaatan Inventaris · Ringkasan Status Peminjaman · Tingkat Kerusakan & Kehilangan · Ringkasan Kondisi Inventaris |
| **Koordinator Inventaris** | Ketersediaan Barang · Barang Paling Sering Dipinjam · Pengembalian Terlambat · Status Pemeriksaan Barang |
| **Bendahara HMAB** | Total Kas Masuk · Total Kas Keluar · Kompensasi Belum Dibayar · Ringkasan Saldo Kas |

Penjelasan singkat:
- **Tingkat Pemanfaatan Inventaris** = unit yang dipinjam pada periode ÷ total
  unit inventaris × 100%.
- **Ringkasan Status Peminjaman** = jumlah menunggu, disetujui, sedang dipinjam,
  selesai, dan ditolak.
- **Tingkat Kerusakan & Kehilangan** = jumlah kasus rusak/hilang pada periode ÷
  total unit inventaris × 100%.
- **Status Pemeriksaan Barang** = rincian barang yang sudah dan belum diperiksa
  setelah pengembalian.
- **Kompensasi Belum Dibayar** = sisa kewajiban kompensasi yang belum dibayar.
- **Ringkasan Saldo Kas** = total kas masuk − total kas keluar pada periode.

## Aturan Kompensasi Otomatis

Nominal kompensasi **langsung muncul otomatis** ketika barang rusak atau hilang
dicatat. Perhitungan memakai data yang sudah tersimpan pada barang, lalu
dikalikan jumlah unit yang terdampak.

| Jenis Kerusakan | Rumus Otomatis | Pencatatan |
|---|---|---|
| Rusak Ringan | Biaya perbaikan | Menunggu persetujuan Admin |
| Rusak Sedang | 1,5 × biaya perbaikan (servis + komponen) | Menunggu persetujuan Admin |
| Rusak Berat | 2 × biaya perbaikan, maksimal harga barang baru | Menunggu persetujuan Admin |
| Rusak Tidak Dapat Diperbaiki | Harga barang baru | Menunggu persetujuan Admin |
| Hilang | Harga barang baru | Menunggu persetujuan Admin |

`Total kompensasi = nilai per unit × jumlah unit terdampak`

Jika harga barang atau biaya perbaikan masih `Rp 0`, lengkapi dulu data barang
di menu **Data Barang** agar nominal otomatis terisi. Admin/Pengurus hanya
menyetujui atau menolak nominal tersebut; tidak perlu mengetik ulang.

Nilai kerugian **tidak otomatis** menjadi kas keluar. Kas keluar hanya dicatat
jika HMJ benar-benar mengeluarkan uang untuk servis, pembelian pengganti,
komponen, atau perawatan.

## Akun Contoh

Akun dibuat otomatis saat database pertama kali dijalankan.

| Role | Username | Password |
|---|---|---|
| Admin/Pengurus | `admin` | `admin123` |
| Petugas Inventaris | `petugas` | `petugas123` |
| Peminjam | `3.51.25.1.01`, `3.51.25.1.06`, `3.51.25.1.13`, atau `peminjam` | `peminjam123` |
| Ketua HMAB | `ketua` | `ketua123` |
| Koordinator Inventaris | `koordinator` | `koordinator123` |
| Bendahara HMAB | `bendahara` | `bendahara123` |

Akun Admin dapat diganti melalui **Streamlit Secrets** (`ADMIN_USERNAME` /
`ADMIN_PASSWORD`). Akun peminjam otomatis dibuat untuk setiap data peminjam,
dengan username = NIM.

> Untuk deployment publik, ganti password bawaan melalui Streamlit Secrets
> sebelum aplikasi pertama kali dijalankan.

## Cara Menjalankan

Virtual environment sudah dibuat di folder `.venv`.

```powershell
# 1. Aktifkan virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Instal dependensi (jika belum)
pip install -r requirements.txt

# 3. Jalankan aplikasi
streamlit run app.py
```

Tanpa mengaktifkan venv:

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

Aplikasi akan terbuka di `http://localhost:8501`.

## Alur Penggunaan Singkat

1. **Peminjam** login → menu **Ajukan Peminjaman** → pilih barang, tanggal, dan
   tujuan → kirim pengajuan (status `Menunggu`). Admin/Petugas juga dapat
   memakai menu **Catat Peminjaman** untuk mencatat peminjaman atas nama
   peminjam.
2. **Admin/Pengurus atau Petugas (sesuai penugasan)** login → menu
   **Pengajuan** → periksa → setujui/tolak.
3. **Petugas** login → menu **Penyerahan** → serahkan barang (stok berkurang).
4. **Peminjam** dapat membuka menu **Ajukan Pengembalian** (atau tombol pada
   dashboard) untuk memberi tahu Petugas bahwa barang siap dikembalikan.
   Permintaan ini belum mengubah stok; stok baru kembali saat Petugas memproses.
5. **Petugas** membuka menu **Pengembalian** (transaksi yang diminta tampil dengan
   tanda **📤 diminta kembali**) → mencatat pengembalian beserta kondisi barang.
   Jika rusak/hilang, laporan kompensasi dibuat dengan status `Menunggu Persetujuan`.
6. **Admin/Pengurus** membuka menu **Kompensasi** → nominal otomatis sudah
   terisi dari data barang → setujui → catat pembayaran (masuk sebagai kas masuk).
7. **Petugas/Admin** mencatat biaya perbaikan/pembelian di menu **Keuangan**
   sebagai kas keluar bila uang benar-benar dikeluarkan.
8. **Admin** memantau seluruh aktivitas di **Audit Trail**.

## Struktur File

| File | Keterangan |
|---|---|
| `app.py` | Tampilan Streamlit, login, navigasi per role, dan semua halaman |
| `db.py` | Skema SQLite, migrasi aman, hak akses backend, alur transaksi, kas, audit |
| `data_hmj.db` | Database (dibuat otomatis / dimigrasi saat aplikasi dijalankan) |
| `requirements.txt` | Dependensi Python (`streamlit`, `pandas`) |
| `runtime.txt` | Versi Python untuk deployment |
| `.streamlit/secrets.toml.example` | Contoh secrets akun admin |

## Migrasi Database Lama

`db.init_db()` berjalan otomatis saat aplikasi dimulai. Fungsi ini:

- membuat tabel baru bila belum ada (`kerusakan`, `audit`, dll.);
- menambah kolom baru pada tabel lama tanpa menghapus data;
- mengisi akun Admin/Petugas/Peminjam serta akun demo Ketua, Koordinator, dan
  Bendahara bila belum ada;
- menjaga data barang, peminjam, dan transaksi yang sudah ada.

Database lama tetap dapat digunakan. Tetap disarankan mencadangkan
`data_hmj.db` sebelum menjalankan versi baru.

## Deploy ke Streamlit Community Cloud

1. Buat repository di GitHub, lalu unggah folder ini (tanpa `.venv` dan
   `data_hmj.db`, keduanya sudah masuk `.gitignore`).
2. Buka [share.streamlit.io](https://share.streamlit.io), login dengan GitHub,
   lalu klik **Create app**.
3. Pilih repository, branch `main`, dan **Main file path**: `app.py`.
4. (Disarankan) Buka **Advanced settings → Secrets**, lalu isi:

   ```toml
   ADMIN_USERNAME = "admin"
   ADMIN_PASSWORD = "password-baru-yang-kuat"
   ```

   Salin contohnya dari `.streamlit/secrets.toml.example`.
5. Klik **Deploy**. Setelah selesai, aplikasi mendapat URL publik
   `https://nama-app.streamlit.app`.

### Penting: penyimpanan data

Streamlit Community Cloud memakai filesystem sementara. File `data_hmj.db` bisa
kembali ke data awal ketika aplikasi tidur, restart, atau di-redeploy. Untuk
demo/tugas ini biasanya cukup. Jika data harus permanen, gunakan database
eksternal (misalnya Supabase/PostgreSQL) atau platform dengan persistent disk.

## Catatan

- Database otomatis dibuat dan diisi contoh barang/peminjam saat aplikasi
  pertama kali dijalankan.
- Untuk mengulang dari data kosong, hentikan aplikasi lalu hapus
  `data_hmj.db` (akun akan dibuat ulang).
- Barang/peminjam yang sudah dipakai dalam transaksi tidak dapat dihapus agar
  riwayat tetap utuh.
- Audit trail tidak menyediakan fungsi hapus/ubah, termasuk bagi Admin.
