# Sistem Peminjaman & Pengembalian Barang HMJ Administrasi Bisnis

Aplikasi **Streamlit + SQLite** untuk mengelola inventaris, peminjaman,
pengembalian, kompensasi kerusakan/kehilangan, kas, dan audit trail HMJ
Administrasi Bisnis Politeknik Negeri Semarang.

Versi ini mengikuti dokumen **Revisi Role Pengguna, Hak Akses, dan KPI
Dashboard**:

- role utama: **Ketua HMAB**, **Koordinator/Kepala Inventaris**, dan
  **Admin/Staff Inventaris**;
- **Peminjam** memakai akun peminjam tersendiri (username = NIM);
- alur peminjaman **langsung dicatat tanpa tahap menyetujui/menolak**;
- empat KPI utama tetap dipertahankan;
- pembatasan hak akses diterapkan di **backend** (`db.py`) dan tampilan
  (`app.py`), bukan hanya menyembunyikan menu.

## Role dan Pemetaan Akun Lama

| Role revisi | Fokus utama | Akun lama yang dipetakan |
|---|---|---|
| **Ketua HMAB** | Pengawasan penuh, ringkasan menyeluruh, keputusan akhir kompensasi, audit penuh. | `admin` |
| **Koordinator/Kepala Inventaris** | Mengawasi transaksi & stok, memeriksa/menvalidasi kondisi, mengusulkan kompensasi dan tindak lanjut. | `bendahara` |
| **Admin/Staff Inventaris** | Input operasional harian: barang, peminjam, transaksi, serah terima, pengembalian, stok, kondisi, bukti kas. | `petugas` |
| **Peminjam** | Mengajukan peminjaman/pengembalian melalui akun peminjam dan melihat data milik sendiri. | `peminjam` / NIM |

Fungsi `db.normalisasi_role()` memetakan role lama ke role revisi sehingga akun
dan data lama tetap bisa login tanpa migrasi merusak. Role lama juga masih
diterima saat mengelola akun, lalu disimpan dalam bentuk role revisi.

### Batas Kewenangan Penting

- **Staff** boleh menambah/memperbarui data operasional dan mencatat transaksi,
  tetapi **tidak boleh** menghapus data utama, menetapkan kompensasi,
  menentukan keputusan akhir kerusakan/kehilangan, atau melihat ringkasan
  keuangan menyeluruh.
- **Koordinator** memeriksa, memvalidasi, dan mengusulkan nominal kompensasi,
  bukan menetapkan keputusan akhir.
- **Ketua** memiliki akses pengawasan penuh dan menetapkan keputusan akhir.
- Setiap aktivitas penting tercatat di audit trail. Ketua melihat seluruh audit;
  Staff hanya melihat aktivitasnya sendiri.

## 28 Tindakan/Fitur dan Hak Akses

Tanda `✓` = memiliki akses, `–` = tidak memiliki akses. Untuk baris
**Mengajukan peminjaman**, akses dijalankan **melalui akun peminjam**, bukan
melalui akun pengelola.

| No | Tindakan/Fitur | Ketua HMAB | Koordinator | Staff Inventaris |
|---|---|---|---|---|
| 1 | Login ke aplikasi | ✓ | ✓ | ✓ |
| 2 | Melihat dashboard sesuai role | ✓ Ringkasan menyeluruh | ✓ Ringkasan operasional | ✓ Ringkasan tugas/transaksi |
| 3 | Melihat data barang dan ketersediaan stok | ✓ | ✓ | ✓ |
| 4 | Menambah data barang/inventaris | ✓ | ✓ sesuai kewenangan | ✓ input baru; perlu verifikasi |
| 5 | Mengubah data barang/inventaris | ✓ | ✓ sesuai kewenangan | ✓ data operasional; tercatat |
| 6 | Menghapus data barang/inventaris | ✓ dengan audit | ✓ dengan alasan & audit | – |
| 7 | Mengelola data peminjam | ✓ | ✓ | ✓ input & pembaruan |
| 8 | Mengajukan peminjaman sebagai peminjam | ✓ via akun peminjam | ✓ via akun peminjam | ✓ via akun peminjam |
| 9 | Mencatat transaksi peminjaman | ✓ pengawasan | ✓ memantau & mengoreksi | ✓ input langsung |
| 10 | Mencatat barang keluar/serah terima | ✓ pengawasan | ✓ memantau | ✓ |
| 11 | Mencatat pengembalian barang | ✓ pengawasan | ✓ memantau & memeriksa | ✓ |
| 12 | Memperbarui status transaksi | ✓ pengawasan | ✓ | ✓ sesuai kejadian |
| 13 | Memantau ketersediaan dan status barang | ✓ | ✓ | ✓ |
| 14 | Memantau keterlambatan pengembalian | ✓ | ✓ | ✓ transaksi yang ditangani |
| 15 | Melaporkan kerusakan/kehilangan | ✓ | ✓ | ✓ laporan awal & bukti |
| 16 | Memeriksa kondisi barang setelah kembali | ✓ pengawasan | ✓ pemeriksaan/validasi | ✓ pemeriksaan awal & dokumentasi |
| 17 | Menentukan tindak lanjut kerusakan/kehilangan | ✓ keputusan akhir | ✓ memeriksa & mengusulkan | ✓ mencatat temuan; bukan keputusan |
| 18 | Mengelola harga beli/harga penggantian | ✓ menyetujui kebijakan | ✓ memperbarui dengan bukti | ✓ input bukti; perlu validasi |
| 19 | Mencatat estimasi/biaya perbaikan | ✓ pengawasan | ✓ memeriksa & memvalidasi | ✓ input estimasi/tagihan & bukti |
| 20 | Menetapkan kompensasi/denda per barang | ✓ keputusan akhir | ✓ mengusulkan nominal | – |
| 21 | Mencatat pembayaran kompensasi/uang masuk | ✓ pengawasan | ✓ memeriksa catatan | ✓ input pembayaran & bukti |
| 22 | Mencatat pengeluaran pembelian/perbaikan/operasional | ✓ pengawasan | ✓ validasi sesuai penugasan | ✓ input pengeluaran & bukti |
| 23 | Melihat riwayat transaksi | ✓ seluruh transaksi | ✓ transaksi inventaris | ✓ transaksi operasional yang diperlukan |
| 24 | Melihat laporan inventaris dan peminjaman | ✓ | ✓ | ✓ laporan operasional |
| 25 | Melihat laporan kas masuk dan kas keluar | ✓ | ✓ rincian terkait inventaris | ✓ transaksi yang ditangani |
| 26 | Melihat ringkasan omzet, laba bersih, dan kerugian | ✓ | ✓ sesuai kewenangan | – tidak melihat ringkasan menyeluruh |
| 27 | Melihat audit trail/riwayat perubahan data | ✓ penuh | ✓ sesuai kebutuhan tugas | ✓ aktivitas sendiri |
| 28 | Mengubah jumlah/status stok | ✓ pengawasan/koreksi | ✓ validasi & koreksi | ✓ saat barang masuk/keluar/kembali/rusak/hilang |

Matriks yang sama juga tersedia di aplikasi pada menu
**🔐 Akun & Role → 🧭 Matriks Hak Akses**.

## Alur Kerja Tanpa Persetujuan

1. **Permintaan peminjaman** — Peminjam menyampaikan identitas, barang, jumlah,
   dan tanggal pinjam/kembali kepada Staff atau kanal yang ditentukan HMAB.
2. **Pemeriksaan ketersediaan** — Staff mengecek stok siap pakai. Sistem menolak
   jumlah yang melebihi stok tersedia.
3. **Input transaksi langsung** — Jika stok tersedia, Staff langsung mencatat
   transaksi. Tidak ada tahap menyetujui/menolak oleh Ketua/Koordinator.
4. **Serah terima barang** — Transaksi dicatat aktif, barang keluar, jumlah,
   tanggal serah terima, identitas peminjam, dan kondisi awal tersimpan. Stok
   siap pakai berkurang otomatis.
5. **Pemantauan peminjaman** — Staff memantau jatuh tempo dan status;
   Koordinator mengawasi transaksi aktif/keterlambatan; Ketua melihat ringkasan.
6. **Pengembalian barang** — Staff mencatat tanggal kembali, jumlah, dan
   kondisi barang, lalu memperbarui status transaksi.
7. **Pemeriksaan kondisi** — Staff melakukan pemeriksaan awal dan dokumentasi.
   Koordinator melakukan validasi lanjutan bila ada kerusakan/kehilangan/selisih.
8. **Pembaruan stok dan status** — Barang layak pakai kembali ke stok tersedia;
   barang rusak berstatus dalam perbaikan/rusak; barang hilang dikeluarkan dari
   stok tersedia.
9. **Tindak lanjut dan pelaporan** — Koordinator mengusulkan perbaikan/penggantian
   dan kompensasi; Ketua menetapkan keputusan akhir. Seluruh transaksi dan
   perubahan tersimpan di audit trail.

Status operasional yang dipakai: **Berjalan**, **Sebagian**, **Terlambat**,
**Selesai**, dan **Ditolak** (khusus data lama). Status `Menunggu` hanya
dipertahankan untuk data lama agar riwayat tidak hilang.

## Empat KPI Utama

Keempat KPI ini dipertahankan sesuai rancangan kelompok. Angka dihitung dari
transaksi yang tersimpan di aplikasi, bukan input manual pada card dashboard.
Periode bulanan memakai tanggal 1 sampai akhir bulan kalender dan konsisten di
seluruh card.

| KPI | Dasar perhitungan | Ketua HMAB | Koordinator | Staff Inventaris |
|---|---|---|---|---|
| **Peminjaman dalam proses** | Transaksi yang sudah dicatat dan belum selesai dikembalikan pada tanggal dashboard. | Total dan ringkasan aktif. | Daftar transaksi, peminjam, barang, tanggal pinjam, jatuh tempo, keterlambatan. | Transaksi yang diinput/ditangani, jatuh tempo, status pengembalian. |
| **Total omzet bulan ini** | Pendapatan operasional dari kategori **Layanan Peminjaman/Peminjaman** yang diterima pada bulan berjalan. Kompensasi ditampilkan terpisah. | Total omzet. | Rincian pendapatan layanan/peminjaman. | Input penerimaan & bukti; tanpa ringkasan menyeluruh. |
| **Laba bersih bulan ini** | Omzet dikurangi beban terkait pada periode sama. Pembelian aset baru (`Pembelian Barang`) tidak otomatis jadi beban bulan itu. | Nilai laba bersih. | Rincian biaya perbaikan/pemeliharaan/operasional inventaris. | Input pengeluaran & bukti; tanpa ringkasan laba organisasi. |
| **Kerugian barang rusak dan hilang** | Rusak: biaya perbaikan yang disetujui/nilai penurunan. Hilang/tidak dapat diperbaiki: nilai penggantian barang setara. Kompensasi yang diterima ditampilkan terpisah. | Total, tren, dan keputusan tindak lanjut. | Daftar barang, status, hasil pemeriksaan, estimasi biaya, usulan kompensasi. | Input laporan awal, bukti, kondisi, dan status barang. |

Dashboard menyediakan card ringkasan **dan** rincian/drill-down sesuai hak
akses. Jika HMAB belum menetapkan tarif peminjaman, aturan kompensasi, atau
klasifikasi biaya, kolom dan alur pencatatan sudah disediakan; nilai KPI akan
terisi setelah data tersedia.

## Fitur Utama

- **Login per role** dengan password di-hash PBKDF2 + salt, sesi per pengguna,
  dan logout tercatat di audit.
- **Dashboard per role**: Ketua & Koordinator menampilkan empat KPI utama plus
  indikator tambahan; Staff menampilkan ringkasan tugas/transaksi tanpa
  ringkasan keuangan menyeluruh; Peminjam menampilkan ringkasan sendiri.
- **Inventaris**: kode, nama, kategori, stok total/tersedia, kondisi, lokasi,
  harga barang baru, dan estimasi biaya perbaikan.
- **Akun peminjam otomatis**: username = NIM, password bawaan `peminjam123`,
  username ikut berubah saat NIM diperbarui.
- **Pencatatan peminjaman langsung** dengan validasi stok sebelum transaksi
  disimpan. Stok dipotong saat transaksi dicatat; serah terima langsung
  tercatat tanpa menu terpisah.
- **Ajukan Pengembalian** oleh Peminjam (menu khusus atau tombol di dashboard),
  ditandai **📤 diminta kembali** pada halaman Pengembalian Staff.
- **Kompensasi otomatis** dari harga barang baru dan biaya perbaikan. Ketua
  menyetujui/menolak nominal sebelum dibayar; pembayaran dicatat sebagai kas
  masuk.
- **Kas** dengan kategori penerimaan baru: `Layanan Peminjaman`,
  `Peminjaman`, `Kompensasi`, `Denda`, `Donasi`, `Lainnya`.
- **Audit trail** hanya bisa ditambah dan dibaca, tidak memiliki fitur
  hapus/ubah.
- **Riwayat & laporan** dengan filter dan unduh CSV: inventaris, barang masih
  dipinjam, transaksi terlambat, riwayat peminjaman, arus kas, dan kerusakan.

## Aturan Kompensasi Otomatis

| Jenis Kerusakan | Rumus Otomatis |
|---|---|
| Rusak Ringan | Biaya perbaikan |
| Rusak Sedang | 1,5 × biaya perbaikan |
| Rusak Berat | 2 × biaya perbaikan, maksimal harga barang baru |
| Rusak Tidak Dapat Diperbaiki | Harga barang baru |
| Hilang | Harga barang baru |

`Total kompensasi = nilai per unit × jumlah unit terdampak`

Jika harga barang atau biaya perbaikan masih `Rp 0`, lengkapi dulu data barang
agar nominal otomatis terisi. Nilai kerugian tidak otomatis menjadi kas keluar;
kas keluar hanya dicatat saat HMJ benar-benar mengeluarkan uang.

## Akun Contoh

| Role revisi | Username | Password |
|---|---|---|
| Ketua HMAB | `admin` atau `ketua` | `admin123` / `ketua123` |
| Koordinator Inventaris | `koordinator` atau `bendahara` | `koordinator123` / `bendahara123` |
| Admin/Staff Inventaris | `petugas` | `petugas123` |
| Peminjam | `3.51.25.1.01`, `3.51.25.1.06`, `3.51.25.1.13`, atau `peminjam` | `peminjam123` |

Akun admin dapat diganti melalui **Streamlit Secrets** (`ADMIN_USERNAME` /
`ADMIN_PASSWORD`).

## Cara Menjalankan

Virtual environment sudah dibuat di folder `.venv`.

```powershell
.\.venv\Scripts\streamlit.exe run app.py --server.port 8501 --server.headless true
```

Atau aktifkan venv lebih dulu:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

Aplikasi terbuka di `http://localhost:8501`.

## Migrasi Database Lama

`db.init_db()` berjalan otomatis saat aplikasi dimulai. Fungsi ini:

- membuat tabel/kolom baru bila belum ada tanpa menghapus data;
- menjaga data barang, peminjam, transaksi, dan akun yang sudah ada;
- menambah akun contoh bila belum ada;
- memetakan role lama ke role revisi lewat `db.normalisasi_role()`.

Transaksi lama berstatus `Menunggu`/`Disetujui` tetap tersimpan dan bisa
dilihat lewat menu **🗂️ Riwayat Transaksi** (serta **📥 Pengajuan** bila
ditampilkan untuk penugasan tertentu); datanya tidak dihapus. Menu
**📦 Penyerahan** sudah dihilangkan dari antarmuka karena serah terima
langsung tercatat saat transaksi dibuat. Fungsi backend
`db.catat_penyerahan()` tetap dipertahankan dan bersifat idempoten — tidak
memotong stok dua kali — untuk kompatibilitas data dan skrip lama.

## Deploy ke Streamlit Community Cloud

1. Unggah folder ini (tanpa `.venv` dan `data_hmj.db`) ke repository GitHub.
2. Di [share.streamlit.io](https://share.streamlit.io), buat app dari branch
   `main` dengan **Main file path**: `app.py`.
3. Isi Secrets bila perlu:

   ```toml
   ADMIN_USERNAME = "admin"
   ADMIN_PASSWORD = "password-baru-yang-kuat"
   ```

4. Klik **Deploy**.

> Streamlit Community Cloud memakai filesystem sementara. `data_hmj.db` bisa
> kembali ke data awal saat aplikasi tidur/restart. Untuk data permanen, pakai
> database eksternal atau platform dengan persistent disk.

## Catatan

- Database dibuat dan diisi contoh saat aplikasi pertama kali dijalankan.
- Untuk mengulang dari data kosong, hentikan aplikasi lalu hapus
  `data_hmj.db` (akun akan dibuat ulang).
- Barang/peminjam yang sudah dipakai transaksi tidak dapat dihapus agar riwayat
  tetap utuh.
- Audit trail tidak menyediakan fungsi hapus/ubah, termasuk bagi Ketua HMAB.
