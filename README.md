# Sistem Peminjaman & Pengembalian Barang HMJ Administrasi Bisnis

Aplikasi **Streamlit + SQLite** untuk mengelola inventaris, peminjaman,
pengembalian, kompensasi kerusakan/kehilangan, kas, dan audit trail HMJ
Administrasi Bisnis Politeknik Negeri Semarang.

Versi ini mengikuti dokumen **Revisi Role Pengguna, Hak Akses, dan KPI
Dashboard**:

- hanya tiga role yang dapat login: **Ketua/Admin HMAB**,
  **Kepala Inventaris**, dan **Staff Inventaris**;
- **Peminjam** hanya data transaksi, bukan akun login;
- alur peminjaman **langsung dicatat tanpa tahap menyetujui/menolak**;
- kompensasi dan denda keterlambatan **terisi otomatis** dari data barang;
- empat KPI utama tetap dipertahankan;
- pembatasan hak akses diterapkan di **backend** (`db.py`) dan tampilan
  (`app.py`), bukan hanya menyembunyikan menu.

## Role dan Pemetaan Akun Lama

| Role revisi | Fokus utama | Akun login |
|---|---|---|
| **Ketua/Admin HMAB** | Pengawasan penuh, ringkasan menyeluruh, keputusan akhir kompensasi, audit penuh. | `admin` |
| **Kepala Inventaris** | Mengawasi transaksi & stok, memeriksa/menvalidasi kondisi, mengusulkan kompensasi dan tindak lanjut. | `koordinator` |
| **Staff Inventaris** | Input operasional harian: barang, peminjam, transaksi, serah terima, pengembalian, stok, kondisi, dan kas. | `petugas` |

Fungsi `db.normalisasi_role()` tetap memetakan role lama ke role revisi agar
data lama tidak rusak, tetapi akun lama `ketua`, `bendahara`, dan `peminjam`
sudah dihapus/ditolak login. Role yang bisa dibuat hanya ketiga role di atas
(`db.ROLES_LOGIN`).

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

Tanda `✓` = memiliki akses, `–` = tidak memiliki akses. Karena Peminjam tidak
memiliki akun login, pencatatan peminjaman/pengembalian dilakukan oleh Staff
atas nama peminjam yang bersangkutan.

| No | Tindakan/Fitur | Ketua HMAB | Koordinator | Staff Inventaris |
|---|---|---|---|---|
| 1 | Login ke aplikasi | ✓ | ✓ | ✓ |
| 2 | Melihat dashboard sesuai role | ✓ Ringkasan menyeluruh | ✓ Ringkasan operasional | ✓ Ringkasan tugas/transaksi |
| 3 | Melihat data barang dan ketersediaan stok | ✓ | ✓ | ✓ |
| 4 | Menambah data barang/inventaris | ✓ | ✓ sesuai kewenangan | ✓ input baru; perlu verifikasi |
| 5 | Mengubah data barang/inventaris | ✓ | ✓ sesuai kewenangan | ✓ data operasional; tercatat |
| 6 | Menghapus data barang/inventaris | ✓ dengan audit | ✓ dengan alasan & audit | – |
| 7 | Mengelola data peminjam | ✓ | ✓ | ✓ input & pembaruan |
| 8 | Mencatat permintaan peminjaman peminjam | ✓ | ✓ | ✓ input langsung |
| 9 | Mencatat transaksi peminjaman | ✓ pengawasan | ✓ memantau & mengoreksi | ✓ input langsung |
| 10 | Mencatat barang keluar/serah terima | ✓ pengawasan | ✓ memantau | ✓ |
| 11 | Mencatat pengembalian barang | ✓ pengawasan | ✓ memantau & memeriksa | ✓ |
| 12 | Memperbarui status transaksi | ✓ pengawasan | ✓ | ✓ sesuai kejadian |
| 13 | Memantau ketersediaan dan status barang | ✓ | ✓ | ✓ |
| 14 | Memantau keterlambatan pengembalian | ✓ | ✓ | ✓ transaksi yang ditangani |
| 15 | Melaporkan kerusakan/kehilangan | ✓ | ✓ | ✓ laporan awal |
| 16 | Memeriksa kondisi barang setelah kembali | ✓ pengawasan | ✓ pemeriksaan/validasi | ✓ pemeriksaan awal & dokumentasi |
| 17 | Menentukan tindak lanjut kerusakan/kehilangan | ✓ keputusan akhir | ✓ memeriksa & mengusulkan | ✓ mencatat temuan; bukan keputusan |
| 18 | Mengelola harga beli/harga penggantian | ✓ menyetujui kebijakan | ✓ memperbarui data | ✓ input data; perlu validasi |
| 19 | Mencatat estimasi/biaya perbaikan | ✓ pengawasan | ✓ memeriksa & memvalidasi | ✓ input estimasi/tagihan |
| 20 | Menetapkan kompensasi/denda per barang | ✓ keputusan akhir | ✓ mengusulkan nominal | – |
| 21 | Mencatat pembayaran kompensasi/uang masuk | ✓ pengawasan | ✓ memeriksa catatan | ✓ input pembayaran |
| 22 | Mencatat pengeluaran pembelian/perbaikan/operasional | ✓ pengawasan | ✓ validasi sesuai penugasan | ✓ input pengeluaran |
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
   kondisi barang. Ketik `rusak ringan`, `rusak berat`, atau `hilang` pada
   catatan agar kondisi, kompensasi, dan denda muncul otomatis.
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
| **Total omzet bulan ini** | Pendapatan operasional dari kategori **Layanan Peminjaman/Peminjaman** yang diterima pada bulan berjalan. Kompensasi ditampilkan terpisah. | Total omzet. | Rincian pendapatan layanan/peminjaman. | Input penerimaan; tanpa ringkasan menyeluruh. |
| **Laba bersih bulan ini** | Omzet dikurangi beban terkait pada periode sama. Pembelian aset baru (`Pembelian Barang`) tidak otomatis jadi beban bulan itu. | Nilai laba bersih. | Rincian biaya perbaikan/pemeliharaan/operasional inventaris. | Input pengeluaran; tanpa ringkasan laba organisasi. |
| **Kerugian barang rusak dan hilang** | Rusak: biaya perbaikan yang disetujui/nilai penurunan. Hilang/tidak dapat diperbaiki: nilai penggantian barang setara. Kompensasi yang diterima ditampilkan terpisah. | Total, tren, dan keputusan tindak lanjut. | Daftar barang, status, hasil pemeriksaan, estimasi biaya, usulan kompensasi. | Input laporan awal, kondisi, dan status barang. |

Dashboard menyediakan card ringkasan **dan** rincian/drill-down sesuai hak
akses. Jika HMAB belum menetapkan tarif peminjaman, aturan kompensasi, atau
klasifikasi biaya, kolom dan alur pencatatan sudah disediakan; nilai KPI akan
terisi setelah data tersedia.

## Fitur Utama

- **Login per role** dengan password di-hash PBKDF2 + salt, sesi per pengguna,
  dan logout tercatat di audit.
- **Dashboard per role**: Ketua & Kepala Inventaris menampilkan empat KPI utama
  plus indikator tambahan; Staff menampilkan ringkasan tugas/transaksi tanpa
  ringkasan keuangan menyeluruh.
- **Inventaris**: kode, nama, kategori, stok total/tersedia, kondisi, lokasi,
  harga barang baru, biaya perbaikan minimal, dan biaya perbaikan maksimal.
- **Tanpa akun Peminjam**: data peminjam tetap dipakai sebagai identitas
  transaksi; seluruh input dilakukan oleh Staff/Kepala/Ketua.
- **Pencatatan peminjaman langsung** dengan validasi stok sebelum transaksi
  disimpan. Stok dipotong saat transaksi dicatat; serah terima langsung
  tercatat tanpa menu terpisah.
- **Pengembalian dengan deteksi otomatis**: cukup mengetik `rusak ringan`,
  `rusak berat`, atau `hilang` pada kolom catatan. Kondisi, kompensasi, denda
  keterlambatan, dan total tagihan langsung muncul sebelum disimpan.
- **Tanpa input bukti dokumentasi**: field bukti pada pengembalian, laporan
  kerusakan, pembayaran, dan kas sudah dihilangkan dari antarmuka. Kolom
  database tetap dipertahankan untuk data lama.
- **Kompensasi otomatis** dari harga barang baru dan biaya perbaikan. Ketua
  menyetujui/menolak nominal sebelum dibayar. Setiap kompensasi memiliki
  **jangka waktu pembayaran (jatuh tempo)** dan status **Lunas/Belum Lunas**;
  pembayaran (termasuk bertahap) otomatis tercatat sebagai kas masuk kategori
  `Kompensasi`, dan status pada detail transaksi ikut berubah menjadi
  `Selesai` saat lunas.
- **Denda keterlambatan**: denda **otomatis masuk Uang Masuk Kas** kategori
  `Denda` begitu pengembalian diproses (tanggal sesuai tanggal pengembalian),
  tanpa menunggu pembayaran. Tab **⏰ Denda Keterlambatan** di menu
  **💸 Kompensasi** menampilkan jatuh tempo, status **Lunas/Belum Lunas**, dan
  mencatat pembayaran; mencatat pembayaran hanya memperbarui status dan
  **tidak menambah kas lagi** sehingga tidak terjadi pencatatan ganda. Data
  lama yang sudah punya denda tetapi belum tercatat di kas otomatis diisi saat
  aplikasi/`db.init_db()` dijalankan. Semua alur ini memakai data yang sama
  sehingga dashboard Ketua, Kepala Inventaris, dan Staff Inventaris langsung
  terhubung.
- **Kas** dengan kategori penerimaan: `Layanan Peminjaman`,
  `Peminjaman`, `Kompensasi`, `Denda`, `Donasi`, `Lainnya`.
- **Audit trail** hanya bisa ditambah dan dibaca, tidak memiliki fitur
  hapus/ubah.
- **Riwayat & laporan** dengan filter dan unduh CSV: inventaris, barang masih
  dipinjam, transaksi terlambat, riwayat peminjaman, arus kas, dan kerusakan.

## Aturan Kompensasi & Denda Otomatis

Saat petugas mengetik kata kunci pada kolom **Tindak lanjut / catatan**, sistem
mendeteksi kondisi dan langsung menampilkan nominal. Nominal dihitung ulang di
backend dari data barang, bukan dari angka yang diketik manual.

| Kata kunci yang diketik | Kondisi terdeteksi | Kompensasi per unit |
|---|---|---|
| `rusak ringan` | Rusak Ringan | Biaya perbaikan **minimal** |
| `rusak sedang` | Rusak Sedang | Titik tengah biaya perbaikan minimum–maksimum |
| `rusak berat` | Rusak Berat | Biaya perbaikan **maksimum**, maksimal harga barang baru |
| `tidak dapat diperbaiki` | Rusak Tidak Dapat Diperbaiki | Harga barang baru |
| `hilang` / `kehilangan` | Hilang | Harga barang baru |

`Total kompensasi = nilai per unit × jumlah unit terdampak`

Denda keterlambatan dihitung otomatis:

```
hari terlambat = tanggal kembali - batas kembali   (minimal 0)
denda = hari terlambat × Rp 5.000
```

Tarif dapat diubah lewat konstanta `db.DENDA_TERLAMBAT_PER_HARI`. Denda dan
kompensasi tampil sebagai **Total tagihan otomatis**, tersimpan pada detail
pengembalian/laporan kerusakan, dan ikut laporan serta dashboard. Denda
keterlambatan langsung tercatat di **Keuangan & Kas** sebagai **Uang Masuk**
kategori `Denda` (satu baris per transaksi; pengembalian bertahap memperbarui
baris yang sama, bukan menduplikasi). Barang rusak atau hilang tidak
dikembalikan ke stok tersedia.

Alur tersambung antarhalaman:

1. **Pengembalian** dengan kerusakan/kehilangan otomatis membuat laporan di
   menu **Kerusakan & Hilang** (nominal, keterangan, dan jatuh tempo terisi).
2. Laporan tersebut muncul di menu **Kompensasi**; Ketua menyetujui nominal dan
   dapat menentukan jangka waktu pembayaran (default 7 hari).
3. Kompensasi yang disetujui muncul di tab **Siap Dibayar** dengan status
   **Belum Lunas**; setiap pembayaran dicatat sebagai kas masuk `Kompensasi`
   sampai status berubah menjadi **Lunas**.
4. Denda keterlambatan dari pengembalian **otomatis masuk Uang Masuk Kas**
   kategori `Denda` saat pengembalian diproses dan muncul di tab **Denda
   Keterlambatan**; mencatat pembayaran di tab tersebut memperbarui status
   menjadi **Lunas** tanpa menambah kas lagi.
5. Semua perubahan langsung memengaruhi **Riwayat Transaksi**, **Keuangan &
   Kas** (termasuk rincian Kompensasi dan Denda), **Laporan**, serta dashboard
   Ketua, Kepala Inventaris, dan Staff Inventaris.

Harga awal barang bawaan mengikuti tabel simulasi `Pemograman.docx` untuk
Proyektor, Speaker, Mikrofon, Kabel HDMI, dan Tripod. Barang lain memakai
estimasi yang dapat diubah di menu **📦 Barang**. Jika harga masih `Rp 0`,
lengkapi dulu data barang agar nominal otomatis terisi. Nilai kerugian tidak
otomatis menjadi kas keluar; kas keluar hanya dicatat saat HMJ benar-benar
mengeluarkan uang.

## Akun Contoh

| Role revisi | Username | Password |
|---|---|---|
| Ketua/Admin HMAB | `admin` | `admin123` |
| Kepala Inventaris | `koordinator` | `koordinator123` |
| Staff Inventaris | `petugas` | `petugas123` |

Akun `ketua`, `bendahara`, `peminjam`, dan username berbasis NIM **ditolak
login**. Password admin dapat diganti melalui **Streamlit Secrets**
(`ADMIN_USERNAME` / `ADMIN_PASSWORD`).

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

- membuat tabel/kolom baru bila belum ada tanpa menghapus data (termasuk
  `harga_perbaikan_maks`, `denda_terlambat`, `tanggal_jatuh_tempo`,
  `denda_dibayar`, `tanggal_bayar_denda`, `jatuh_tempo_denda`,
  `kas.peminjaman_id`, dan kolom kompensasi);
- menjaga data barang, peminjam, transaksi, dan akun yang sudah ada;
- menambah akun contoh bila belum ada;
- menghapus akun lama `ketua`, `bendahara`, dan `peminjam`;
- memetakan role lama ke role revisi lewat `db.normalisasi_role()`;
- menjalankan `db.reparasi_data_lama()` untuk mengisi kompensasi/denda pada
  transaksi lama yang masih bernilai Rp 0, melengkapi jatuh tempo data lama
  yang belum terisi, serta memasukkan denda keterlambatan lama ke **kas masuk
  kategori `Denda`** satu kali per transaksi (idempoten, tanpa dobel dengan
  baris pembayaran versi lama).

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
