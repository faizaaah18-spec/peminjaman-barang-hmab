"""Database SQLite dan logika sistem peminjaman barang HMJ Administrasi Bisnis.

Semua aturan hak akses (role) diterapkan di lapisan ini, bukan hanya di
tampilan Streamlit. Setiap fungsi yang mengubah data menerima parameter
``pengguna`` (dict/row berisi id, username, nama, role, peminjam_id) dan
memanggil :func:`pastikan` sebelum melakukan perubahan.
"""

import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "data_hmj.db"

# ---------------------------------------------------------------------------
# Konstanta role dan tindakan
# ---------------------------------------------------------------------------

ROLE_KETUA = "Ketua HMAB"
ROLE_KOORDINATOR = "Koordinator Inventaris"
ROLE_STAFF = "Admin/Staff Inventaris"
ROLE_PEMINJAM = "Peminjam"
# Alias role lama agar akun/data lama tetap bisa login dan dipetakan aman.
ROLE_ADMIN = "Admin"  # legacy -> diperlakukan sebagai Ketua HMAB
ROLE_PETUGAS = "Petugas"  # legacy -> diperlakukan sebagai Admin/Staff Inventaris
ROLE_BENDAHARA = "Bendahara HMAB"  # legacy -> diperlakukan sebagai Koordinator

ROLES = [ROLE_KETUA, ROLE_KOORDINATOR, ROLE_STAFF, ROLE_PEMINJAM]
# Dokumen revisi: hanya 3 role yang dapat login/mengakses aplikasi.
ROLES_LOGIN = [ROLE_KETUA, ROLE_KOORDINATOR, ROLE_STAFF]
ROLES_ALIAS = {
    ROLE_ADMIN: ROLE_KETUA,
    ROLE_PETUGAS: ROLE_STAFF,
    ROLE_BENDAHARA: ROLE_KOORDINATOR,
    "Ketua": ROLE_KETUA,
    "Koordinator/Kepala Inventaris": ROLE_KOORDINATOR,
    "Admin/Staff": ROLE_STAFF,
}
ROLE_KEPUTUSAN = [ROLE_KETUA, ROLE_KOORDINATOR]


def normalisasi_role(role):
    role = str(role or "").strip()
    if role in ROLES:
        return role
    return ROLES_ALIAS.get(role, role)


# 28 tindakan utama sesuai dokumen revisi role & KPI.
AKSI_UTAMA = [
    ("login", "Login ke aplikasi"),
    ("lihat_dashboard", "Melihat dashboard sesuai role"),
    ("lihat_barang", "Melihat data barang dan ketersediaan stok"),
    ("tambah_barang", "Menambah data barang/inventaris"),
    ("ubah_barang", "Mengubah data barang/inventaris"),
    ("hapus_barang", "Menghapus data barang/inventaris"),
    ("kelola_peminjam", "Mengelola data peminjam"),
    ("ajukan_peminjaman", "Mengajukan peminjaman sebagai peminjam"),
    ("catat_peminjaman", "Mencatat transaksi peminjaman"),
    ("catat_penyerahan", "Mencatat barang keluar/serah terima"),
    ("catat_pengembalian", "Mencatat pengembalian barang"),
    ("update_status_transaksi", "Memperbarui status transaksi peminjaman"),
    ("pantau_ketersediaan", "Memantau ketersediaan dan status barang"),
    ("pantau_keterlambatan", "Memantau keterlambatan pengembalian"),
    ("catat_kerusakan", "Melaporkan kerusakan/kehilangan"),
    ("periksa_kondisi", "Memeriksa kondisi barang setelah kembali"),
    ("tindak_lanjut_kerusakan", "Menentukan tindak lanjut kerusakan/kehilangan"),
    ("kelola_harga_barang", "Mengelola harga beli/harga penggantian"),
    ("catat_biaya_perbaikan", "Mencatat estimasi/biaya perbaikan"),
    ("kelola_kompensasi", "Menetapkan kompensasi/denda per barang"),
    ("kas_masuk", "Mencatat pembayaran kompensasi/uang masuk"),
    ("kas_keluar", "Mencatat pengeluaran pembelian/perbaikan/operasional"),
    ("lihat_riwayat", "Melihat riwayat transaksi"),
    ("lihat_laporan", "Melihat laporan inventaris dan peminjaman"),
    ("lihat_laporan_keuangan", "Melihat laporan kas masuk dan kas keluar"),
    ("lihat_ringkasan_keuangan", "Melihat ringkasan omzet, laba bersih, dan kerugian"),
    ("lihat_audit", "Melihat audit trail/riwayat perubahan data"),
    ("update_stok", "Mengubah jumlah/status stok"),
]

# Tindakan tambahan (kompatibilitas internal / fitur lama yang masih dipakai).
AKSI_TAMBAHAN = [
    ("logout", "Logout"),
    ("kelola_akses", "Mengelola akun pengguna dan role"),
    ("lihat_peminjam", "Melihat data peminjam"),
    ("hapus_peminjam", "Menghapus data peminjam"),
    ("lihat_status", "Melihat status pengajuan/peminjaman"),
    ("periksa_pengajuan", "Memeriksa pengajuan peminjaman"),
    ("setujui_pengajuan", "Menyetujui atau menolak pengajuan"),
    ("ajukan_pengembalian", "Mengajukan pengembalian barang"),
    ("catat_keterlambatan", "Mencatat keterlambatan pengembalian"),
]

AKSI = dict(AKSI_UTAMA + AKSI_TAMBAHAN)

HAK_AKSES = {
    # Ketua HMAB: pengawasan penuh, keputusan akhir, audit penuh.
    ROLE_KETUA: {
        "login", "logout", "lihat_dashboard", "kelola_akses",
        "lihat_barang", "tambah_barang", "ubah_barang", "hapus_barang",
        "lihat_peminjam", "kelola_peminjam", "hapus_peminjam",
        "catat_peminjaman", "lihat_status",
        "periksa_pengajuan", "setujui_pengajuan",
        "catat_penyerahan", "catat_pengembalian",
        "update_status_transaksi", "pantau_ketersediaan", "pantau_keterlambatan",
        "catat_kerusakan", "periksa_kondisi", "catat_keterlambatan",
        "tindak_lanjut_kerusakan", "kelola_harga_barang", "catat_biaya_perbaikan",
        "kelola_kompensasi", "kas_masuk", "kas_keluar",
        "lihat_riwayat", "lihat_laporan", "lihat_laporan_keuangan",
        "lihat_ringkasan_keuangan", "lihat_audit", "update_stok",
    },
    # Koordinator: operasional + validasi + usulan; tanpa hapus barang & tanpa keputusan akhir kompensasi.
    ROLE_KOORDINATOR: {
        "login", "logout", "lihat_dashboard",
        "lihat_barang", "tambah_barang", "ubah_barang",
        "lihat_peminjam", "kelola_peminjam",
        "catat_peminjaman", "lihat_status",
        "periksa_pengajuan", "setujui_pengajuan",
        "catat_penyerahan", "catat_pengembalian",
        "update_status_transaksi", "pantau_ketersediaan", "pantau_keterlambatan",
        "catat_kerusakan", "periksa_kondisi", "catat_keterlambatan",
        "tindak_lanjut_kerusakan", "kelola_harga_barang", "catat_biaya_perbaikan",
        "kas_masuk", "kas_keluar",
        "lihat_riwayat", "lihat_laporan", "lihat_laporan_keuangan",
        "lihat_ringkasan_keuangan", "lihat_audit", "update_stok",
    },
    # Admin/Staff Inventaris: input operasional harian; tanpa hapus data utama,
    # tanpa keputusan kompensasi, tanpa ringkasan keuangan menyeluruh, audit aktivitas sendiri.
    ROLE_STAFF: {
        "login", "logout", "lihat_dashboard",
        "lihat_barang", "tambah_barang", "ubah_barang",
        "lihat_peminjam", "kelola_peminjam",
        "catat_peminjaman", "lihat_status",
        "catat_penyerahan", "catat_pengembalian",
        "update_status_transaksi", "pantau_ketersediaan", "pantau_keterlambatan",
        "catat_kerusakan", "periksa_kondisi", "catat_keterlambatan",
        "kelola_harga_barang", "catat_biaya_perbaikan",
        "kas_masuk", "kas_keluar",
        "lihat_riwayat", "lihat_laporan", "lihat_laporan_keuangan",
        "lihat_audit", "update_stok",
    },
    # Peminjam: akun mahasiswa untuk mengajukan peminjaman/pengembalian & melihat miliknya.
    ROLE_PEMINJAM: {
        "login", "logout", "lihat_dashboard",
        "lihat_barang", "ajukan_peminjaman", "lihat_status",
        "ajukan_pengembalian",
        "catat_kerusakan", "lihat_riwayat",
    },
}

KONDISI_BARANG = [
    "Baik",
    "Rusak Ringan",
    "Rusak Sedang",
    "Rusak Berat",
    "Rusak Tidak Dapat Diperbaiki",
]
KONDISI_KEMBALI = KONDISI_BARANG + ["Hilang"]
JENIS_KERUSAKAN = KONDISI_KEMBALI
STATUS = ["Menunggu", "Disetujui", "Berjalan", "Sebagian", "Selesai", "Ditolak"]
STATUS_PENGAJUAN = ["Menunggu", "Disetujui", "Ditolak"]
STATUS_KERUSAKAN = [
    "Menunggu Persetujuan", "Disetujui", "Ditolak",
    "Dibayar Sebagian", "Selesai",
]

# Harga beli barang baru, batas bawah dan batas atas biaya perbaikan (rupiah).
# Nilai Proyektor, Speaker, Mikrofon, Kabel HDMI, dan Tripod mengikuti tabel
# simulasi pada Pemograman.docx. Barang lain memakai estimasi yang disimpan
# sebagai data awal dan dapat diubah petugas melalui menu Barang.
HARGA_BARANG = {
    "BRG-001": (6000000, 500000, 2000000),
    "BRG-002": (150000, 150000, 150000),
    "BRG-003": (350000, 100000, 200000),
    "BRG-004": (1000000, 150000, 500000),
    "BRG-005": (6500000, 800000, 2000000),
    "BRG-006": (300000, 50000, 150000),
    "BRG-007": (350000, 100000, 250000),
    "BRG-008": (1500000, 300000, 750000),
    "BRG-009": (200000, 50000, 100000),
    "BRG-010": (2200000, 400000, 1000000),
}

JENIS_KAS = ["Masuk", "Keluar"]
KATEGORI_MASUK = [
    "Layanan Peminjaman", "Peminjaman", "Kompensasi", "Denda", "Donasi",
    "Lainnya",
]
KATEGORI_KELUAR = [
    "Perbaikan Barang", "Pembelian Barang", "Pembelian Komponen",
    "Perawatan Inventaris", "Lainnya",
]
KATEGORI_KAS = sorted(set(KATEGORI_MASUK + KATEGORI_KELUAR))

USERNAME_DEFAULT = "admin"
PASSWORD_DEFAULT = "admin123"
PETUGAS_USERNAME = "petugas"
PETUGAS_PASSWORD = "petugas123"
PEMINJAM_PASSWORD = "peminjam123"
# Akun demo: satu akun untuk setiap role revisi yang dapat login.
AKUN_KEPUTUSAN = [
    (ROLE_KOORDINATOR, "koordinator", "koordinator123",
     "Koordinator/Kepala Inventaris"),
]

# ---------------------------------------------------------------------------
# Koneksi dan util
# ---------------------------------------------------------------------------


def hash_password(password, salt=None):
    """Membuat hash PBKDF2 dengan salt acak: 'salt$hash'."""
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000
    ).hex()
    return f"{salt}${digest}"


@contextmanager
def koneksi():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ambil(pengguna, kunci, default=None):
    """Ambil nilai dari dict maupun sqlite3.Row."""
    if pengguna is None:
        return default
    if isinstance(pengguna, dict):
        return pengguna.get(kunci, default)
    try:
        return pengguna[kunci]
    except (KeyError, IndexError, TypeError):
        return getattr(pengguna, kunci, default)


def bisa(pengguna, aksi):
    """True jika pengguna memiliki hak untuk melakukan aksi."""
    role = normalisasi_role(_ambil(pengguna, "role"))
    return role in HAK_AKSES and aksi in HAK_AKSES[role]


def pastikan(pengguna, aksi):
    """Lempar PermissionError jika pengguna tidak berhak."""
    if not bisa(pengguna, aksi):
        role = normalisasi_role(_ambil(pengguna, "role")) or "Tamu"
        nama = AKSI.get(aksi, aksi)
        raise PermissionError(
            f"Akses ditolak. Role {role} tidak berhak melakukan: {nama}."
        )


def _nama_pengguna(pengguna):
    return _ambil(pengguna, "nama") or _ambil(pengguna, "username") or "Sistem"


def _role_pengguna(pengguna):
    return normalisasi_role(_ambil(pengguna, "role") or ROLE_KETUA)


def _tulis_audit(conn, pengguna, aksi, keterangan="", detail=""):
    """Simpan jejak audit. Tabel audit tidak memiliki fungsi hapus/ubah."""
    if isinstance(detail, (dict, list)):
        detail = json.dumps(detail, ensure_ascii=False)
    conn.execute(
        """INSERT INTO audit (waktu, pengguna, role, aksi, keterangan, detail)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            _nama_pengguna(pengguna),
            _role_pengguna(pengguna),
            aksi,
            keterangan.strip(),
            str(detail or "").strip(),
        ),
    )


def catat_audit(pengguna, aksi, keterangan="", detail=""):
    with koneksi() as conn:
        _tulis_audit(conn, pengguna, aksi, keterangan, detail)


def catat_logout(pengguna):
    if pengguna is None:
        return
    catat_audit(pengguna, "logout", f"{_nama_pengguna(pengguna)} keluar dari sistem.")


# ---------------------------------------------------------------------------
# Inisialisasi database dan migrasi aman
# ---------------------------------------------------------------------------


def init_db(admin_username=USERNAME_DEFAULT, admin_password=PASSWORD_DEFAULT):
    with koneksi() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS barang (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kode TEXT NOT NULL UNIQUE,
                nama TEXT NOT NULL,
                kategori TEXT NOT NULL,
                jumlah_total INTEGER NOT NULL DEFAULT 0 CHECK (jumlah_total >= 0),
                jumlah_tersedia INTEGER NOT NULL DEFAULT 0 CHECK (jumlah_tersedia >= 0),
                kondisi TEXT NOT NULL DEFAULT 'Baik',
                lokasi TEXT NOT NULL DEFAULT '-',
                harga_beli INTEGER NOT NULL DEFAULT 0,
                harga_perbaikan INTEGER NOT NULL DEFAULT 0,
                harga_perbaikan_maks INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Tersedia'
            );

            CREATE TABLE IF NOT EXISTS peminjam (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama TEXT NOT NULL,
                nim TEXT NOT NULL UNIQUE,
                kelas TEXT NOT NULL,
                kontak TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS peminjaman (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                peminjam_id INTEGER NOT NULL REFERENCES peminjam(id),
                tujuan TEXT NOT NULL,
                tanggal_pinjam TEXT NOT NULL,
                batas_kembali TEXT NOT NULL,
                petugas TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Menunggu',
                catatan TEXT NOT NULL DEFAULT '',
                status_pengajuan TEXT NOT NULL DEFAULT 'Disetujui',
                status_penyerahan TEXT NOT NULL DEFAULT '',
                tanggal_penyerahan TEXT NOT NULL DEFAULT '',
                petugas_serah TEXT NOT NULL DEFAULT '',
                catatan_keterlambatan TEXT NOT NULL DEFAULT '',
                tanggal_keterlambatan TEXT NOT NULL DEFAULT '',
                denda_terlambat INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS detail_peminjaman (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                peminjaman_id INTEGER NOT NULL
                    REFERENCES peminjaman(id) ON DELETE CASCADE,
                barang_id INTEGER NOT NULL REFERENCES barang(id),
                jumlah INTEGER NOT NULL CHECK (jumlah > 0),
                jumlah_kembali INTEGER NOT NULL DEFAULT 0,
                kondisi_awal TEXT NOT NULL DEFAULT '',
                kondisi_kembali TEXT NOT NULL DEFAULT '',
                tindak_lanjut TEXT NOT NULL DEFAULT '',
                denda INTEGER NOT NULL DEFAULT 0,
                tanggal_kembali TEXT NOT NULL DEFAULT '',
                bukti TEXT NOT NULL DEFAULT '',
                status_penyelesaian TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS kas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tanggal TEXT NOT NULL,
                jenis TEXT NOT NULL CHECK (jenis IN ('Masuk', 'Keluar')),
                kategori TEXT NOT NULL,
                jumlah INTEGER NOT NULL CHECK (jumlah >= 0),
                keterangan TEXT NOT NULL DEFAULT '',
                detail_id INTEGER REFERENCES detail_peminjaman(id),
                barang_id INTEGER REFERENCES barang(id),
                petugas TEXT NOT NULL DEFAULT '',
                bukti TEXT NOT NULL DEFAULT '',
                kerusakan_id INTEGER,
                peminjaman_id INTEGER REFERENCES peminjaman(id)
            );

            CREATE TABLE IF NOT EXISTS petugas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                nama TEXT NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'Petugas',
                peminjam_id INTEGER
            );

            CREATE TABLE IF NOT EXISTS kerusakan (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                peminjaman_id INTEGER REFERENCES peminjaman(id),
                detail_id INTEGER REFERENCES detail_peminjaman(id),
                peminjam_id INTEGER NOT NULL REFERENCES peminjam(id),
                barang_id INTEGER NOT NULL REFERENCES barang(id),
                jenis TEXT NOT NULL,
                bukti TEXT NOT NULL DEFAULT '',
                estimasi_biaya INTEGER NOT NULL DEFAULT 0,
                nilai_kompensasi INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Menunggu Persetujuan',
                keterangan TEXT NOT NULL DEFAULT '',
                tanggal TEXT NOT NULL,
                disetujui_oleh TEXT NOT NULL DEFAULT '',
                tanggal_persetujuan TEXT NOT NULL DEFAULT '',
                dibayar INTEGER NOT NULL DEFAULT 0,
                tanggal_bayar TEXT NOT NULL DEFAULT '',
                petugas_bayar TEXT NOT NULL DEFAULT '',
                tanggal_jatuh_tempo TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                waktu TEXT NOT NULL,
                pengguna TEXT NOT NULL,
                role TEXT NOT NULL,
                aksi TEXT NOT NULL,
                keterangan TEXT NOT NULL DEFAULT '',
                detail TEXT NOT NULL DEFAULT ''
            );
            """
        )

        # Migrasi untuk database versi sebelumnya: tambah kolom yang belum ada.
        def tambah_kolom(tabel, kolom, definisi):
            sudah_ada = {
                baris["name"]
                for baris in conn.execute(f"PRAGMA table_info({tabel})")
            }
            if kolom not in sudah_ada:
                conn.execute(f"ALTER TABLE {tabel} ADD COLUMN {kolom} {definisi}")

        tambah_kolom("barang", "harga_beli", "INTEGER NOT NULL DEFAULT 0")
        tambah_kolom("barang", "harga_perbaikan", "INTEGER NOT NULL DEFAULT 0")
        tambah_kolom(
            "barang", "harga_perbaikan_maks", "INTEGER NOT NULL DEFAULT 0"
        )
        tambah_kolom("barang", "status", "TEXT NOT NULL DEFAULT 'Tersedia'")
        tambah_kolom("detail_peminjaman", "denda", "INTEGER NOT NULL DEFAULT 0")
        tambah_kolom("detail_peminjaman", "bukti", "TEXT NOT NULL DEFAULT ''")
        tambah_kolom(
            "detail_peminjaman", "status_penyelesaian",
            "TEXT NOT NULL DEFAULT ''",
        )
        tambah_kolom("kas", "petugas", "TEXT NOT NULL DEFAULT ''")
        tambah_kolom("kas", "bukti", "TEXT NOT NULL DEFAULT ''")
        tambah_kolom("kas", "kerusakan_id", "INTEGER")
        tambah_kolom("kas", "peminjaman_id", "INTEGER")
        tambah_kolom("kerusakan", "tanggal_jatuh_tempo", "TEXT NOT NULL DEFAULT ''")
        tambah_kolom("peminjaman", "denda_dibayar", "INTEGER NOT NULL DEFAULT 0")
        tambah_kolom(
            "peminjaman", "tanggal_bayar_denda", "TEXT NOT NULL DEFAULT ''"
        )
        tambah_kolom(
            "peminjaman", "jatuh_tempo_denda", "TEXT NOT NULL DEFAULT ''"
        )
        tambah_kolom("petugas", "role", "TEXT NOT NULL DEFAULT 'Petugas'")
        tambah_kolom("petugas", "peminjam_id", "INTEGER")
        tambah_kolom(
            "peminjaman", "status_pengajuan",
            "TEXT NOT NULL DEFAULT 'Disetujui'",
        )
        tambah_kolom(
            "peminjaman", "status_penyerahan",
            "TEXT NOT NULL DEFAULT ''",
        )
        tambah_kolom(
            "peminjaman", "tanggal_penyerahan",
            "TEXT NOT NULL DEFAULT ''",
        )
        tambah_kolom(
            "peminjaman", "petugas_serah",
            "TEXT NOT NULL DEFAULT ''",
        )
        tambah_kolom(
            "peminjaman", "catatan_keterlambatan",
            "TEXT NOT NULL DEFAULT ''",
        )
        tambah_kolom(
            "peminjaman", "tanggal_keterlambatan",
            "TEXT NOT NULL DEFAULT ''",
        )
        tambah_kolom(
            "peminjaman", "denda_terlambat",
            "INTEGER NOT NULL DEFAULT 0",
        )
        tambah_kolom(
            "peminjaman", "permintaan_kembali", "INTEGER NOT NULL DEFAULT 0"
        )
        tambah_kolom(
            "peminjaman", "tanggal_permintaan_kembali", "TEXT NOT NULL DEFAULT ''"
        )
        tambah_kolom(
            "peminjaman", "catatan_permintaan_kembali", "TEXT NOT NULL DEFAULT ''"
        )

        # Isi harga default hanya jika belum diubah pengguna.
        for kode, (beli, perbaikan, perbaikan_maks) in HARGA_BARANG.items():
            conn.execute(
                """UPDATE barang
                   SET harga_beli = ?, harga_perbaikan = ?,
                       harga_perbaikan_maks = ?
                   WHERE kode = ? AND harga_beli = 0 AND harga_perbaikan = 0""",
                (beli, perbaikan, perbaikan_maks, kode),
            )
        # Data lama: batas atas belum terisi -> samakan dengan batas bawah.
        conn.execute(
            """UPDATE barang SET harga_perbaikan_maks = harga_perbaikan
               WHERE COALESCE(harga_perbaikan_maks, 0) = 0"""
        )
        # Samakan harga barang bawaan dengan tabel simulasi Word agar
        # kompensasi otomatis memakai angka yang diminta pengguna.
        for kode, (beli, perbaikan, perbaikan_maks) in HARGA_BARANG.items():
            conn.execute(
                """UPDATE barang
                   SET harga_beli = ?, harga_perbaikan = ?,
                       harga_perbaikan_maks = ?
                   WHERE kode = ?""",
                (beli, perbaikan, perbaikan_maks, kode),
            )

        # Pastikan status barang konsisten untuk data lama.
        conn.execute(
            """UPDATE barang SET status = CASE
                   WHEN kondisi = 'Hilang' THEN 'Hilang'
                   WHEN kondisi = 'Baik' THEN 'Tersedia'
                   ELSE 'Rusak' END
               WHERE status IS NULL OR status = ''
                  OR (status = 'Tersedia' AND kondisi <> 'Baik')"""
        )

        # Akun admin dari Secrets / nilai default.
        admin_username = (admin_username or USERNAME_DEFAULT).strip().lower()
        admin = conn.execute(
            "SELECT id FROM petugas WHERE username = ?", (admin_username,)
        ).fetchone()
        if admin is None:
            conn.execute(
                """INSERT INTO petugas (username, nama, password, role)
                   VALUES (?, ?, ?, ?)""",
                (
                    admin_username,
                    "Administrator HMJ",
                    hash_password(admin_password),
                    ROLE_ADMIN,
                ),
            )
        else:
            conn.execute(
                """UPDATE petugas SET role = ?,
                       nama = CASE WHEN nama = '' THEN 'Administrator HMJ'
                                   ELSE nama END
                   WHERE id = ?""",
                (ROLE_ADMIN, admin["id"]),
            )

        # Akun contoh petugas inventaris.
        if conn.execute(
            "SELECT COUNT(*) FROM petugas WHERE role = ?", (ROLE_PETUGAS,)
        ).fetchone()[0] == 0:
            if conn.execute(
                "SELECT COUNT(*) FROM petugas WHERE username = ?",
                (PETUGAS_USERNAME,),
            ).fetchone()[0] == 0:
                conn.execute(
                    """INSERT INTO petugas (username, nama, password, role)
                       VALUES (?, ?, ?, ?)""",
                    (
                        PETUGAS_USERNAME,
                        "Petugas Inventaris",
                        hash_password(PETUGAS_PASSWORD),
                        ROLE_PETUGAS,
                    ),
                )

        # Akun demo untuk role pemegang keputusan bisnis.
        for role, username, password, nama in AKUN_KEPUTUSAN:
            sudah_ada = conn.execute(
                "SELECT COUNT(*) FROM petugas WHERE role = ?", (role,)
            ).fetchone()[0]
            bentrok = conn.execute(
                "SELECT COUNT(*) FROM petugas WHERE username = ?", (username,)
            ).fetchone()[0]
            if sudah_ada == 0 and bentrok == 0:
                conn.execute(
                    """INSERT INTO petugas (username, nama, password, role)
                       VALUES (?, ?, ?, ?)""",
                    (username, nama, hash_password(password), role),
                )

        # Data awal barang.
        if conn.execute("SELECT COUNT(*) FROM barang").fetchone()[0] == 0:
            conn.executemany(
                """INSERT INTO barang
                   (kode, nama, kategori, jumlah_total, jumlah_tersedia,
                    kondisi, lokasi, harga_beli, harga_perbaikan,
                    harga_perbaikan_maks, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Tersedia')""",
                [
                    ("BRG-001", "Proyektor Epson", "Elektronik", 2, 2, "Baik", "Lemari Sekretariat", *HARGA_BARANG["BRG-001"]),
                    ("BRG-002", "Kabel HDMI 10 meter", "Elektronik", 3, 3, "Baik", "Lemari Sekretariat", *HARGA_BARANG["BRG-002"]),
                    ("BRG-003", "Mikrofon Wireless", "Elektronik", 2, 2, "Baik", "Lemari Sekretariat", *HARGA_BARANG["BRG-003"]),
                    ("BRG-004", "Speaker Aktif", "Elektronik", 2, 2, "Baik", "Gudang HMJ", *HARGA_BARANG["BRG-004"]),
                    ("BRG-005", "Kamera DSLR", "Dokumentasi", 1, 1, "Baik", "Lemari Sekretariat", *HARGA_BARANG["BRG-005"]),
                    ("BRG-006", "Tripod Kamera", "Dokumentasi", 2, 2, "Baik", "Gudang HMJ", *HARGA_BARANG["BRG-006"]),
                    ("BRG-007", "Standing Banner", "Perlengkapan Acara", 4, 4, "Baik", "Gudang HMJ", *HARGA_BARANG["BRG-007"]),
                    ("BRG-008", "Tenda Lipat", "Perlengkapan Acara", 2, 2, "Baik", "Gudang HMJ", *HARGA_BARANG["BRG-008"]),
                    ("BRG-009", "Kabel Extension", "Elektronik", 3, 3, "Baik", "Gudang HMJ", *HARGA_BARANG["BRG-009"]),
                    ("BRG-010", "Printer Portable", "Elektronik", 1, 1, "Rusak Ringan", "Lemari Sekretariat", *HARGA_BARANG["BRG-010"]),
                ],
            )

        # Data awal peminjam.
        if conn.execute("SELECT COUNT(*) FROM peminjam").fetchone()[0] == 0:
            conn.executemany(
                """INSERT INTO peminjam (nama, nim, kelas, kontak)
                   VALUES (?, ?, ?, ?)""",
                [
                    ("Abidhah Nur Faizah", "3.51.25.1.01", "AB 1A", "0812-0000-0001"),
                    ("Balindra Salwa Deepsidarta", "3.51.25.1.06", "AB 1B", "0812-0000-0002"),
                    ("Gabriella Gladis A. A.", "3.51.25.1.13", "AB 1A", "0812-0000-0003"),
                ],
            )

        # Role revisi: hanya 3 role yang dapat login. Data peminjam tetap
        # dipakai sebagai data transaksi, bukan sebagai akun login.
        conn.execute(
            "DELETE FROM petugas WHERE role = ?", (ROLE_PEMINJAM,)
        )
        # Hilangkan duplikat akun Ketua dan alias Bendahara lama.
        conn.execute(
            """DELETE FROM petugas
               WHERE username IN ('ketua', 'bendahara') AND username <> ?""",
            (str(admin_username).strip().lower(),),
        )

    # Perbaiki data lama secara idempoten setelah skema siap.
    reparasi_data_lama()


# ---------------------------------------------------------------------------
# Autentikasi, akun, dan audit
# ---------------------------------------------------------------------------


def verifikasi_login(username, password):
    """Kembalikan data pengguna (termasuk role) jika kredensial benar."""
    with koneksi() as conn:
        row = conn.execute(
            "SELECT * FROM petugas WHERE username = ?",
            (str(username).strip().lower(),),
        ).fetchone()
        if row is None:
            return None

        try:
            salt, tersimpan = row["password"].split("$", 1)
            dicek = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000
            ).hex()
        except (ValueError, AttributeError):
            return None

        if hmac.compare_digest(tersimpan, dicek):
            role = normalisasi_role(row["role"])
            if role not in ROLES_LOGIN:
                return None
            _tulis_audit(
                conn, row, "login",
                f"{row['nama']} berhasil masuk sebagai {row['role']}.",
                {"username": row["username"], "role": row["role"]},
            )
            return row
        return None


def get_pengguna(pengguna_id):
    with koneksi() as conn:
        return conn.execute(
            "SELECT * FROM petugas WHERE id = ?", (pengguna_id,)
        ).fetchone()


def list_pengguna(cari="", pengguna=None):
    pastikan(pengguna, "kelola_akses")
    with koneksi() as conn:
        sql = """SELECT u.*, p.nama AS nama_peminjam, p.nim
                 FROM petugas u
                 LEFT JOIN peminjam p ON p.id = u.peminjam_id
                 WHERE 1 = 1"""
        params = []
        if str(cari).strip():
            pola = f"%{str(cari).strip()}%"
            sql += (" AND (u.username LIKE ? OR u.nama LIKE ? OR u.role LIKE ?"
                    " OR p.nim LIKE ?)")
            params.extend([pola, pola, pola, pola])
        sql += " ORDER BY u.role, u.username"
        return conn.execute(sql, params).fetchall()


def tambah_pengguna(username, nama, password, role, peminjam_id=None,
                    pengguna=None):
    pastikan(pengguna, "kelola_akses")
    username = str(username).strip().lower()
    nama = str(nama).strip()
    if not username or not nama:
        raise ValueError("Username dan nama wajib diisi.")
    role = normalisasi_role(role)
    if role not in ROLES_LOGIN:
        raise ValueError(
            "Role tidak valid. Hanya Ketua HMAB, Koordinator/Kepala Inventaris, "
            "dan Admin/Staff Inventaris yang dapat dibuat."
        )
    if len(str(password)) < 6:
        raise ValueError("Password minimal 6 karakter.")
    if role == ROLE_PEMINJAM and not peminjam_id:
        raise ValueError("Akun peminjam harus dihubungkan ke data peminjam.")

    with koneksi() as conn:
        try:
            conn.execute(
                """INSERT INTO petugas
                   (username, nama, password, role, peminjam_id)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    username, nama, hash_password(str(password)), role,
                    peminjam_id if role == ROLE_PEMINJAM else None,
                ),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"Username '{username}' sudah digunakan.")
        _tulis_audit(
            conn, pengguna, "kelola_akses",
            f"Menambah akun {username} dengan role {role}.",
            {"username": username, "role": role, "peminjam_id": peminjam_id},
        )


def ubah_pengguna(pengguna_id, username, nama, role, peminjam_id=None,
                  password=None, pengguna=None):
    pastikan(pengguna, "kelola_akses")
    username = str(username).strip().lower()
    nama = str(nama).strip()
    if not username or not nama:
        raise ValueError("Username dan nama wajib diisi.")
    role = normalisasi_role(role)
    if role not in ROLES_LOGIN:
        raise ValueError(
            "Role tidak valid. Hanya Ketua HMAB, Koordinator/Kepala Inventaris, "
            "dan Admin/Staff Inventaris yang diperbolehkan."
        )
    if password and len(str(password)) < 6:
        raise ValueError("Password minimal 6 karakter.")

    with koneksi() as conn:
        lama = conn.execute(
            "SELECT * FROM petugas WHERE id = ?", (pengguna_id,)
        ).fetchone()
        if lama is None:
            raise ValueError("Akun tidak ditemukan.")
        role_lama = normalisasi_role(lama["role"])
        if role_lama == ROLE_KETUA and role != ROLE_KETUA:
            jumlah_ketua = conn.execute(
                "SELECT COUNT(*) FROM petugas WHERE role IN (?, ?)",
                (ROLE_KETUA, ROLE_ADMIN),
            ).fetchone()[0]
            if jumlah_ketua <= 1:
                raise ValueError("Minimal harus ada satu akun Ketua HMAB.")
        try:
            conn.execute(
                """UPDATE petugas SET username = ?, nama = ?, role = ?,
                       peminjam_id = ? WHERE id = ?""",
                (
                    username, nama, role,
                    None,
                    pengguna_id,
                ),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"Username '{username}' sudah digunakan.")
        if password:
            conn.execute(
                "UPDATE petugas SET password = ? WHERE id = ?",
                (hash_password(str(password)), pengguna_id),
            )
        _tulis_audit(
            conn, pengguna, "kelola_akses",
            f"Mengubah akun {username} (role {role}).",
            {"username": username, "role": role, "peminjam_id": peminjam_id},
        )


def hapus_pengguna(pengguna_id, pengguna=None):
    pastikan(pengguna, "kelola_akses")
    with koneksi() as conn:
        target = conn.execute(
            "SELECT * FROM petugas WHERE id = ?", (pengguna_id,)
        ).fetchone()
        if target is None:
            raise ValueError("Akun tidak ditemukan.")
        if _ambil(pengguna, "id") == pengguna_id:
            raise ValueError("Anda tidak dapat menghapus akun sendiri.")
        if normalisasi_role(target["role"]) == ROLE_KETUA:
            jumlah_ketua = conn.execute(
                "SELECT COUNT(*) FROM petugas WHERE role IN (?, ?)",
                (ROLE_KETUA, ROLE_ADMIN),
            ).fetchone()[0]
            if jumlah_ketua <= 1:
                raise ValueError("Minimal harus ada satu akun Ketua HMAB.")
        conn.execute("DELETE FROM petugas WHERE id = ?", (pengguna_id,))
        _tulis_audit(
            conn, pengguna, "kelola_akses",
            f"Menghapus akun {target['username']} (role {target['role']}).",
            {"username": target["username"], "role": target["role"]},
        )


def list_audit(cari="", limit=300, pengguna=None):
    pastikan(pengguna, "lihat_audit")
    with koneksi() as conn:
        sql = "SELECT * FROM audit WHERE 1 = 1"
        params = []
        if normalisasi_role(_ambil(pengguna, "role")) == ROLE_STAFF:
            # Staff hanya melihat aktivitasnya sendiri; Ketua melihat penuh.
            sql += " AND pengguna = ?"
            params.append(_nama_pengguna(pengguna))
        if str(cari).strip():
            pola = f"%{str(cari).strip()}%"
            sql += (" AND (pengguna LIKE ? OR role LIKE ? OR aksi LIKE ?"
                    " OR keterangan LIKE ? OR detail LIKE ?)")
            params.extend([pola] * 5)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(int(limit))
        return conn.execute(sql, params).fetchall()


# ---------------------------------------------------------------------------
# Aturan kompensasi
# ---------------------------------------------------------------------------

# Denda keterlambatan per hari (rupiah). Dapat disesuaikan sesuai ketentuan HMAB.
DENDA_TERLAMBAT_PER_HARI = 5000


def hitung_denda_terlambat(batas_kembali, tanggal_acuan=None, per_hari=None):
    """Hitung denda keterlambatan per hari.

    Mengembalikan dict: hari_terlambat, per_hari, total_denda.
    Tidak ada denda bila dikembalikan pada/before batas kembali.
    """
    tarif = DENDA_TERLAMBAT_PER_HARI if per_hari is None else int(per_hari)
    if not batas_kembali:
        return {"hari_terlambat": 0, "per_hari": tarif, "total_denda": 0}
    try:
        batas = date.fromisoformat(str(batas_kembali))
        acuan = (
            date.fromisoformat(str(tanggal_acuan))
            if tanggal_acuan
            else date.today()
        )
    except ValueError:
        return {"hari_terlambat": 0, "per_hari": tarif, "total_denda": 0}
    hari = (acuan - batas).days
    if hari < 0:
        hari = 0
    return {"hari_terlambat": hari, "per_hari": tarif, "total_denda": hari * tarif}


def estimasi_kompensasi(jenis, harga_beli, harga_perbaikan, jumlah=1,
                        harga_perbaikan_maks=None):
    """Estimasi kompensasi dari data barang dan jenis kerusakan.

    Batas bawah biaya perbaikan dipakai untuk Rusak Ringan, batas atas untuk
    Rusak Berat, dan harga barang baru untuk Hilang/Tidak Dapat Diperbaiki.
    Nilai final tetap dapat disetujui Admin/Pengurus.
    """
    harga_beli = int(harga_beli or 0)
    harga_perbaikan = int(harga_perbaikan or 0)
    maks = int(harga_perbaikan_maks or 0)
    punya_maks = maks > 0
    if maks < harga_perbaikan:
        maks = harga_perbaikan
    if jenis == "Rusak Ringan":
        nilai = harga_perbaikan
    elif jenis == "Rusak Sedang":
        nilai = (harga_perbaikan + maks) // 2 if punya_maks else int(
            harga_perbaikan * 1.5
        )
    elif jenis == "Rusak Berat":
        nilai = min(harga_beli, maks) if punya_maks else min(
            harga_beli, harga_perbaikan * 2
        )
    elif jenis in ("Rusak Tidak Dapat Diperbaiki", "Hilang"):
        nilai = harga_beli
    else:
        nilai = 0
    return int(nilai * max(int(jumlah), 1))


DASAR_KOMPENSASI = {
    "Rusak Ringan": "Biaya perbaikan aktual (batas bawah estimasi)",
    "Rusak Sedang": "Biaya servis dan komponen (titik tengah estimasi perbaikan)",
    "Rusak Berat": "Estimasi biaya perbaikan (batas atas, maks. harga barang baru)",
    "Rusak Tidak Dapat Diperbaiki": "Harga penggantian barang baru yang setara",
    "Hilang": "Harga penggantian barang baru yang setara",
}


def dasar_kompensasi(jenis):
    """Penjelasan dasar perhitungan kompensasi untuk ditampilkan di UI."""
    return DASAR_KOMPENSASI.get(jenis, "Tidak ada kompensasi")


def deteksi_kondisi_dari_teks(teks):
    """Deteksi kondisi kerusakan dari catatan/tindak lanjut yang diketik.

    Contoh: "rusak ringan", "rusak berat", "hilang". Jika tidak ada kata
    kunci, dikembalikan string kosong agar pilihan manual tetap dipakai.
    """
    t = str(teks or "").strip().lower()
    if not t:
        return ""
    # Kalimat negatif harus dicek lebih dulu agar "tidak rusak" tidak
    # terbaca sebagai kerusakan.
    if any(k in t for k in (
        "tidak rusak", "tak rusak", "ga rusak", "gak rusak",
        "tidak ada kerusakan", "tidak ada yang rusak",
        "tidak hilang", "tidak kehilangan", "selamat", "normal",
    )):
        return "Baik"
    if "hilang" in t or "kehilangan" in t:
        return "Hilang"
    if "tidak dapat diperbaiki" in t or "tidak bisa diperbaiki" in t:
        return "Rusak Tidak Dapat Diperbaiki"
    if "rusak berat" in t or ("rusak" in t and "berat" in t):
        return "Rusak Berat"
    if "rusak sedang" in t:
        return "Rusak Sedang"
    if "rusak ringan" in t:
        return "Rusak Ringan"
    if "rusak" in t or "patah" in t or "pecah" in t:
        return "Rusak Ringan"
    return ""


def rincian_tagihan(kondisi, harga_beli, harga_perbaikan, jumlah=1,
                    batas_kembali=None, tanggal_acuan=None,
                    harga_perbaikan_maks=None):
    """Rincian kompensasi + denda keterlambatan untuk ditampilkan/disimpan."""
    kondisi = deteksi_kondisi_dari_teks(kondisi) or kondisi
    if kondisi not in KONDISI_KEMBALI:
        kondisi = "Baik"
    kompensasi = (
        estimasi_kompensasi(
            kondisi, harga_beli, harga_perbaikan, jumlah,
            harga_perbaikan_maks,
        )
        if kondisi != "Baik" else 0
    )
    telat = hitung_denda_terlambat(batas_kembali, tanggal_acuan)
    denda = int(telat["total_denda"])
    return {
        "kondisi": kondisi,
        "kompensasi": kompensasi,
        "denda_terlambat": denda,
        "total": kompensasi + denda,
        "dasar": dasar_kompensasi(kondisi),
        "hari_terlambat": int(telat["hari_terlambat"]),
        "tarif_per_hari": int(telat["per_hari"]),
    }


def ringkasan_otomatis(rincian):
    """Teks otomatis yang disimpan pada kolom tindak lanjut."""
    return (
        f"Kondisi {rincian['kondisi']}. "
        f"Kompensasi otomatis Rp {rincian['kompensasi']:,} "
        f"({rincian['dasar']}). "
        f"Denda keterlambatan Rp {rincian['denda_terlambat']:,} "
        f"({rincian['hari_terlambat']} hari × "
        f"Rp {rincian['tarif_per_hari']:,}/hari). "
        f"Total tagihan Rp {rincian['total']:,}."
    ).replace(",", ".")


def reparasi_data_lama():
    """Isi otomatis kompensasi/denda pada data lama yang masih kosong.

    Aman dijalankan berulang: hanya memperbaiki baris yang belum memiliki
    nilai dan/atau masih bertanda Baik walaupun catatannya menyebut rusak.
    """
    dengan = koneksi()
    try:
        conn = dengan.__enter__()
        # 1. Laporan kerusakan lama yang nilainya masih Rp 0.
        laporan = conn.execute(
            """
            SELECT k.id, k.jenis, k.detail_id, k.barang_id,
                   b.harga_beli, b.harga_perbaikan, b.harga_perbaikan_maks,
                   COALESCE(d.jumlah, 1) AS jumlah
            FROM kerusakan k
            JOIN barang b ON b.id = k.barang_id
            LEFT JOIN detail_peminjaman d ON d.id = k.detail_id
            WHERE COALESCE(k.nilai_kompensasi, 0) = 0
              AND COALESCE(k.estimasi_biaya, 0) = 0
            """
        ).fetchall()
        for r in laporan:
            nilai = estimasi_kompensasi(
                r["jenis"], r["harga_beli"], r["harga_perbaikan"],
                max(int(r["jumlah"] or 1), 1), r["harga_perbaikan_maks"],
            )
            conn.execute(
                """UPDATE kerusakan
                   SET estimasi_biaya = ?, nilai_kompensasi = ?
                   WHERE id = ?""",
                (nilai, nilai, r["id"]),
            )

        # 2. Detail pengembalian yang catatannya menyebut rusak/hilang tetapi
        #    kondisinya masih tersimpan Baik.
        detail = conn.execute(
            """
            SELECT d.id, d.peminjaman_id, d.barang_id, d.jumlah,
                   d.jumlah_kembali, d.tindak_lanjut, d.tanggal_kembali,
                   p.peminjam_id, p.batas_kembali,
                   b.harga_beli, b.harga_perbaikan, b.harga_perbaikan_maks
            FROM detail_peminjaman d
            JOIN peminjaman p ON p.id = d.peminjaman_id
            JOIN barang b ON b.id = d.barang_id
            WHERE COALESCE(d.jumlah_kembali, 0) > 0
              AND COALESCE(d.kondisi_kembali, 'Baik') = 'Baik'
            """
        ).fetchall()
        for r in detail:
            kondisi = deteksi_kondisi_dari_teks(r["tindak_lanjut"])
            if not kondisi or kondisi == "Baik":
                continue
            jumlah = max(int(r["jumlah_kembali"] or 1), 1)
            rincian = rincian_tagihan(
                kondisi, r["harga_beli"], r["harga_perbaikan"], jumlah,
                r["batas_kembali"], r["tanggal_kembali"],
                r["harga_perbaikan_maks"],
            )
            auto = ringkasan_otomatis(rincian)
            catatan = str(r["tindak_lanjut"] or "").strip()
            tindak = f"{catatan} | {auto}" if catatan else auto
            conn.execute(
                """UPDATE detail_peminjaman
                   SET kondisi_kembali = ?, denda = ?, tindak_lanjut = ?,
                       status_penyelesaian = 'Menunggu Kompensasi'
                   WHERE id = ?""",
                (kondisi, rincian["kompensasi"], tindak, r["id"]),
            )
            if kondisi == "Hilang":
                conn.execute(
                    """UPDATE barang
                       SET jumlah_total = MAX(jumlah_total - ?, 0),
                           jumlah_tersedia = MAX(jumlah_tersedia - ?, 0),
                           kondisi = 'Hilang', status = 'Hilang'
                       WHERE id = ?""",
                    (jumlah, jumlah, r["barang_id"]),
                )
            else:
                conn.execute(
                    """UPDATE barang
                       SET jumlah_tersedia = MAX(jumlah_tersedia - ?, 0),
                           kondisi = ?, status = 'Rusak'
                       WHERE id = ?""",
                    (jumlah, kondisi, r["barang_id"]),
                )
            sudah = conn.execute(
                "SELECT id FROM kerusakan WHERE detail_id = ?", (r["id"],)
            ).fetchone()
            if sudah is None:
                tgl = r["tanggal_kembali"] or date.today().isoformat()
                jatuh = (
                    date.fromisoformat(tgl) + timedelta(days=7)
                ).isoformat()
                conn.execute(
                    """INSERT INTO kerusakan
                       (peminjaman_id, detail_id, peminjam_id, barang_id,
                        jenis, bukti, estimasi_biaya, nilai_kompensasi,
                        status, keterangan, tanggal, tanggal_jatuh_tempo)
                       VALUES (?, ?, ?, ?, ?, '', ?, ?,
                               'Menunggu Persetujuan', ?, ?, ?)""",
                    (
                        r["peminjaman_id"], r["id"], r["peminjam_id"],
                        r["barang_id"], kondisi, rincian["kompensasi"],
                        rincian["kompensasi"], tindak, tgl, jatuh,
                    ),
                )
            conn.execute(
                "UPDATE peminjaman SET denda_terlambat = ? WHERE id = ?",
                (rincian["denda_terlambat"], r["peminjaman_id"]),
            )

        # 3. Lengkapi jatuh tempo yang belum terisi pada data lama.
        conn.execute(
            """UPDATE kerusakan
               SET tanggal_jatuh_tempo = date(tanggal, '+7 day')
               WHERE COALESCE(tanggal_jatuh_tempo, '') = ''
                 AND COALESCE(tanggal, '') <> ''
                 AND status <> 'Ditolak'"""
        )
        conn.execute(
            """UPDATE peminjaman
               SET jatuh_tempo_denda = date(
                   COALESCE(
                       (SELECT MAX(d.tanggal_kembali) FROM detail_peminjaman d
                        WHERE d.peminjaman_id = peminjaman.id
                          AND COALESCE(d.tanggal_kembali, '') <> ''),
                       batas_kembali, date('now')
                   ), '+7 day')
               WHERE COALESCE(denda_terlambat, 0) > 0
                 AND COALESCE(jatuh_tempo_denda, '') = ''"""
        )

        # 4. Denda keterlambatan lama otomatis masuk kas masuk kategori Denda.
        denda_rows = conn.execute(
            """SELECT p.id, p.denda_terlambat,
                      COALESCE(
                          (SELECT MAX(d.tanggal_kembali)
                           FROM detail_peminjaman d
                           WHERE d.peminjaman_id = p.id
                             AND COALESCE(d.tanggal_kembali, '') <> ''),
                          p.batas_kembali, date('now')
                      ) AS tanggal_kas,
                      m.nama, m.nim
               FROM peminjaman p
               JOIN peminjam m ON m.id = p.peminjam_id
               WHERE COALESCE(p.denda_terlambat, 0) > 0"""
        ).fetchall()
        for r in denda_rows:
            _sinkron_kas_denda(
                conn, r["id"], r["tanggal_kas"], r["denda_terlambat"],
                r["nama"], r["nim"], "Otomatis - Sistem", perbarui=True,
            )
    finally:
        dengan.__exit__(None, None, None)


def hitung_denda(kondisi, harga_beli, harga_perbaikan, jumlah=1):
    """Nama lama dipertahankan agar kompatibel dengan fitur sebelumnya."""
    return estimasi_kompensasi(kondisi, harga_beli, harga_perbaikan, jumlah)


# ---------------------------------------------------------------------------
# Data barang
# ---------------------------------------------------------------------------


def list_barang(cari=""):
    with koneksi() as conn:
        sql = "SELECT * FROM barang"
        params = ()
        if str(cari).strip():
            sql += (" WHERE kode LIKE ? OR nama LIKE ? OR kategori LIKE ?"
                    " OR lokasi LIKE ? OR status LIKE ?")
            pola = f"%{str(cari).strip()}%"
            params = (pola, pola, pola, pola, pola)
        sql += " ORDER BY kode"
        return conn.execute(sql, params).fetchall()


def get_barang(barang_id):
    with koneksi() as conn:
        return conn.execute(
            "SELECT * FROM barang WHERE id = ?", (barang_id,)
        ).fetchone()


def _status_dari_kondisi(kondisi):
    if kondisi == "Hilang":
        return "Hilang"
    if kondisi == "Baik":
        return "Tersedia"
    return "Rusak"


def tambah_barang(kode, nama, kategori, jumlah_total, kondisi, lokasi,
                  harga_beli=0, harga_perbaikan=0, pengguna=None,
                  harga_perbaikan_maks=0):
    pastikan(pengguna, "tambah_barang")
    with koneksi() as conn:
        try:
            conn.execute(
                """INSERT INTO barang
                   (kode, nama, kategori, jumlah_total, jumlah_tersedia,
                    kondisi, lokasi, harga_beli, harga_perbaikan,
                    harga_perbaikan_maks, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(kode).strip(), str(nama).strip(), str(kategori).strip(),
                    int(jumlah_total),
                    int(jumlah_total) if kondisi == "Baik" else 0,
                    kondisi, str(lokasi).strip(), int(harga_beli),
                    int(harga_perbaikan), int(harga_perbaikan_maks or 0),
                    _status_dari_kondisi(kondisi),
                ),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"Kode barang '{kode}' sudah digunakan.")
        _tulis_audit(
            conn, pengguna, "tambah_barang",
            f"Menambah barang {kode} — {nama} sebanyak {jumlah_total} unit.",
            {"kode": kode, "nama": nama, "jumlah": int(jumlah_total)},
        )


def ubah_barang(barang_id, kode, nama, kategori, jumlah_total, kondisi, lokasi,
                harga_beli=0, harga_perbaikan=0, pengguna=None,
                harga_perbaikan_maks=0):
    pastikan(pengguna, "ubah_barang")
    with koneksi() as conn:
        lama = conn.execute(
            "SELECT * FROM barang WHERE id = ?", (barang_id,)
        ).fetchone()
        if lama is None:
            raise ValueError("Barang tidak ditemukan.")

        sedang_dipinjam = max(
            int(lama["jumlah_total"]) - int(lama["jumlah_tersedia"]), 0
        )
        # Unit rusak/hilang tidak dihitung tersedia. Jika kondisi diubah ke
        # Baik, unit dianggap sudah diperbaiki sehingga tersedia kembali.
        tersembunyi = 0
        if lama["kondisi"] != "Baik" and kondisi != "Baik":
            tersembunyi = max(
                int(lama["jumlah_total"]) - int(lama["jumlah_tersedia"])
                - _total_dipinjam_barang(conn, barang_id),
                0,
            )

        total_baru = int(jumlah_total)
        if total_baru < sedang_dipinjam:
            raise ValueError(
                f"Jumlah total tidak boleh kurang dari {sedang_dipinjam} unit "
                "yang sedang dipinjam."
            )
        tersedia_baru = max(total_baru - sedang_dipinjam - tersembunyi, 0)

        try:
            conn.execute(
                """UPDATE barang SET kode = ?, nama = ?, kategori = ?,
                       jumlah_total = ?, jumlah_tersedia = ?, kondisi = ?,
                       lokasi = ?, harga_beli = ?, harga_perbaikan = ?,
                       harga_perbaikan_maks = ?, status = ? WHERE id = ?""",
                (
                    str(kode).strip(), str(nama).strip(), str(kategori).strip(),
                    total_baru, tersedia_baru, kondisi, str(lokasi).strip(),
                    int(harga_beli), int(harga_perbaikan),
                    int(harga_perbaikan_maks or 0),
                    _status_dari_kondisi(kondisi), barang_id,
                ),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"Kode barang '{kode}' sudah digunakan.")
        _tulis_audit(
            conn, pengguna, "ubah_barang",
            f"Mengubah barang {kode} — {nama}.",
            {
                "kode": kode, "nama": nama, "jumlah_total": total_baru,
                "kondisi": kondisi, "stok_tersedia": tersedia_baru,
            },
        )


def _total_dipinjam_barang(conn, barang_id):
    row = conn.execute(
        """SELECT COALESCE(SUM(d.jumlah - d.jumlah_kembali), 0)
           FROM detail_peminjaman d
           JOIN peminjaman p ON p.id = d.peminjaman_id
           WHERE d.barang_id = ? AND p.status IN ('Berjalan', 'Sebagian')""",
        (barang_id,),
    ).fetchone()
    return int(row[0] or 0)


def hapus_barang(barang_id, pengguna=None):
    pastikan(pengguna, "hapus_barang")
    with koneksi() as conn:
        barang = conn.execute(
            "SELECT kode, nama FROM barang WHERE id = ?", (barang_id,)
        ).fetchone()
        try:
            conn.execute("DELETE FROM barang WHERE id = ?", (barang_id,))
        except sqlite3.IntegrityError:
            raise ValueError(
                "Barang tidak dapat dihapus karena sudah pernah dipakai "
                "dalam transaksi."
            )
        if barang is not None:
            _tulis_audit(
                conn, pengguna, "hapus_barang",
                f"Menghapus barang {barang['kode']} — {barang['nama']}.",
                {"kode": barang["kode"]},
            )


def perbarui_stok(barang_id, jumlah_tersedia, pengguna=None):
    """Perbarui stok tersedia secara langsung (khusus Admin/Petugas)."""
    pastikan(pengguna, "update_stok")
    with koneksi() as conn:
        barang = conn.execute(
            "SELECT * FROM barang WHERE id = ?", (barang_id,)
        ).fetchone()
        if barang is None:
            raise ValueError("Barang tidak ditemukan.")
        jumlah = int(jumlah_tersedia)
        if jumlah < 0:
            raise ValueError("Stok tersedia tidak boleh negatif.")
        if jumlah > int(barang["jumlah_total"]):
            raise ValueError("Stok tersedia tidak boleh melebihi jumlah total.")
        conn.execute(
            "UPDATE barang SET jumlah_tersedia = ? WHERE id = ?",
            (jumlah, barang_id),
        )
        _tulis_audit(
            conn, pengguna, "update_stok",
            f"Memperbarui stok {barang['kode']} dari "
            f"{barang['jumlah_tersedia']} menjadi {jumlah} unit.",
            {"kode": barang["kode"], "stok_lama": barang["jumlah_tersedia"],
             "stok_baru": jumlah},
        )


# ---------------------------------------------------------------------------
# Data peminjam
# ---------------------------------------------------------------------------


def list_peminjam(cari="", pengguna=None):
    pastikan(pengguna, "lihat_peminjam")
    with koneksi() as conn:
        sql = """SELECT p.*,
                        COALESCE(
                            (SELECT u.username FROM petugas u
                             WHERE u.peminjam_id = p.id AND u.role = ?
                               AND lower(u.username) = lower(p.nim)
                             LIMIT 1),
                            (SELECT u2.username FROM petugas u2
                             WHERE u2.peminjam_id = p.id AND u2.role = ?
                             ORDER BY u2.id LIMIT 1)
                        ) AS akun_username
                 FROM peminjam p"""
        params = [ROLE_PEMINJAM, ROLE_PEMINJAM]
        if str(cari).strip():
            sql += (" WHERE p.nama LIKE ? OR p.nim LIKE ? OR p.kelas LIKE ?"
                    " OR p.kontak LIKE ? OR p.id IN ("
                    "SELECT peminjam_id FROM petugas WHERE username LIKE ?)")
            pola = f"%{str(cari).strip()}%"
            params.extend([pola, pola, pola, pola, pola])
        sql += " ORDER BY p.nama"
        return conn.execute(sql, params).fetchall()


def get_peminjam(peminjam_id):
    with koneksi() as conn:
        return conn.execute(
            "SELECT * FROM peminjam WHERE id = ?", (peminjam_id,)
        ).fetchone()


def _akun_utama_peminjam(conn, peminjam_id, nim_lama=None):
    """Akun login utama milik peminjam (prioritas username = NIM lama)."""
    if nim_lama:
        akun = conn.execute(
            """SELECT * FROM petugas WHERE peminjam_id = ? AND role = ?
               AND lower(username) = ? LIMIT 1""",
            (peminjam_id, ROLE_PEMINJAM, str(nim_lama).strip().lower()),
        ).fetchone()
        if akun is not None:
            return akun
    return conn.execute(
        """SELECT * FROM petugas WHERE peminjam_id = ? AND role = ?
           ORDER BY id LIMIT 1""",
        (peminjam_id, ROLE_PEMINJAM),
    ).fetchone()


def _siapkan_akun_peminjam(conn, peminjam_id, nama, nim, password=None,
                           nim_lama=None):
    """Sinkronkan data peminjam; revisi role tidak membuat akun login.

    Parameter ``password`` tetap diterima agar pemanggilan lama tidak error,
    tetapi diabaikan: Peminjam bukan role yang boleh login.
    """
    username = str(nim).strip().lower()
    # Bersihkan akun Peminjam lama bila masih tersisa dari database versi lama.
    conn.execute(
        "DELETE FROM petugas WHERE peminjam_id = ? AND role = ?",
        (peminjaman_id_aman(peminjam_id), ROLE_PEMINJAM),
    )
    return username, False


def tambah_peminjam(nama, nim, kelas, kontak, password=None, pengguna=None):
    pastikan(pengguna, "kelola_peminjam")
    nama = str(nama).strip()
    nim = str(nim).strip()
    if password and len(str(password)) < 6:
        raise ValueError("Password akun minimal 6 karakter.")
    with koneksi() as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO peminjam (nama, nim, kelas, kontak)"
                " VALUES (?, ?, ?, ?)",
                (
                    nama, nim, str(kelas).strip(), str(kontak).strip(),
                ),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"NIM '{nim}' sudah terdaftar.")
        peminjam_id = cursor.lastrowid
        username, _ = _siapkan_akun_peminjam(
            conn, peminjam_id, nama, nim, password=password
        )
        _tulis_audit(
            conn, pengguna, "kelola_peminjam",
            f"Menambah data peminjam {nama} ({nim}) tanpa akun login.",
            {"peminjam_id": peminjam_id, "nama": nama, "nim": nim,
             "akun_username": username},
        )
        return peminjam_id


def ubah_peminjam(peminjam_id, nama, nim, kelas, kontak, pengguna=None,
                  password=None):
    pastikan(pengguna, "kelola_peminjam")
    nim = str(nim).strip()
    if password and len(str(password)) < 6:
        raise ValueError("Password akun minimal 6 karakter.")
    with koneksi() as conn:
        lama = conn.execute(
            "SELECT * FROM peminjam WHERE id = ?",
            (peminjaman_id_aman(peminjam_id),),
        ).fetchone()
        if lama is None:
            raise ValueError("Data peminjam tidak ditemukan.")
        try:
            conn.execute(
                """UPDATE peminjam SET nama = ?, nim = ?, kelas = ?, kontak = ?
                   WHERE id = ?""",
                (
                    str(nama).strip(), nim, str(kelas).strip(),
                    str(kontak).strip(), peminjaman_id_aman(peminjam_id),
                ),
            )
            akun_username, _ = _siapkan_akun_peminjam(
                conn, peminjaman_id_aman(peminjam_id), nama, nim,
                password=password, nim_lama=lama["nim"],
            )
        except sqlite3.IntegrityError:
            raise ValueError(
                f"NIM '{nim}' sudah terdaftar atau username akun sudah dipakai."
            )
        _tulis_audit(
            conn, pengguna, "kelola_peminjam",
            f"Mengubah data peminjam {nama} ({nim}).",
            {"peminjam_id": peminjaman_id_aman(peminjam_id), "nama": nama,
             "nim": nim, "akun_username": akun_username},
        )


def peminjaman_id_aman(nilai):
    """Konversi id ke integer dengan pesan kesalahan yang jelas."""
    try:
        return int(nilai)
    except (TypeError, ValueError):
        raise ValueError("ID tidak valid.")


def hapus_peminjam(peminjam_id, pengguna=None):
    pastikan(pengguna, "hapus_peminjam")
    with koneksi() as conn:
        data = conn.execute(
            "SELECT nama, nim FROM peminjam WHERE id = ?", (peminjam_id,)
        ).fetchone()
        try:
            conn.execute("DELETE FROM peminjam WHERE id = ?", (peminjam_id,))
        except sqlite3.IntegrityError:
            raise ValueError(
                "Peminjam tidak dapat dihapus karena memiliki riwayat transaksi."
            )
        conn.execute(
            "DELETE FROM petugas WHERE peminjam_id = ? AND role = ?",
            (peminjam_id, ROLE_PEMINJAM),
        )
        if data is not None:
            _tulis_audit(
                conn, pengguna, "hapus_peminjam",
                f"Menghapus peminjam {data['nama']} ({data['nim']}).",
                {"peminjam_id": peminjaman_id_aman(peminjam_id)},
            )


# ---------------------------------------------------------------------------
# Peminjaman: pengajuan, persetujuan, penyerahan, pengembalian
# ---------------------------------------------------------------------------


def ajukan_peminjaman(peminjam_id, tujuan, tanggal_pinjam, batas_kembali,
                      catatan, items, pengguna=None):
    """Mencatat peminjaman langsung (tanpa tahap persetujuan).

    Sesuai revisi alur: saat permintaan diterima dan stok tersedia, transaksi
    langsung dicatat aktif. Stok berkurang saat transaksi dicatat/serah terima.
    """
    role = _role_pengguna(pengguna)
    if role == ROLE_PEMINJAM:
        pastikan(pengguna, "ajukan_peminjaman")
        milik = _ambil(pengguna, "peminjam_id")
        if milik is None or int(milik) != int(peminjam_id):
            raise PermissionError(
                "Peminjam hanya dapat mengajukan untuk akunnya sendiri."
            )
        aksi_audit = "ajukan_peminjaman"
        keterangan_audit = "Mengajukan/mencatat peminjaman"
    else:
        pastikan(pengguna, "catat_peminjaman")
        aksi_audit = "catat_peminjaman"
        keterangan_audit = "Mencatat peminjaman"
    if not items:
        raise ValueError("Pilih minimal satu barang yang akan dipinjam.")

    with koneksi() as conn:
        for barang_id, jumlah in items:
            barang = conn.execute(
                "SELECT nama, jumlah_tersedia, status FROM barang WHERE id = ?",
                (barang_id,),
            ).fetchone()
            if barang is None:
                raise ValueError("Barang yang dipilih tidak ditemukan.")
            if barang["status"] == "Hilang":
                raise ValueError(
                    f"Barang '{barang['nama']}' sedang tidak tersedia."
                )
            if int(jumlah) < 1:
                raise ValueError(f"Jumlah barang '{barang['nama']}' minimal 1.")
            if int(jumlah) > int(barang["jumlah_tersedia"]):
                raise ValueError(
                    f"Stok '{barang['nama']}' tidak cukup. "
                    f"Tersedia {barang['jumlah_tersedia']} unit."
                )

        tanggal_serah = str(tanggal_pinjam)
        cursor = conn.execute(
            """INSERT INTO peminjaman
               (peminjam_id, tujuan, tanggal_pinjam, batas_kembali, petugas,
                status, catatan, status_pengajuan, status_penyerahan,
                tanggal_penyerahan, petugas_serah)
               VALUES (?, ?, ?, ?, ?, 'Berjalan', ?, 'Disetujui', 'Diserahkan', ?, ?)""",
            (
                peminjaman_id_aman(peminjam_id), str(tujuan).strip(),
                tanggal_pinjam, batas_kembali, _nama_pengguna(pengguna),
                str(catatan).strip(), tanggal_serah, _nama_pengguna(pengguna),
            ),
        )
        peminjaman_id = cursor.lastrowid

        for barang_id, jumlah in items:
            barang = conn.execute(
                "SELECT nama, kondisi, jumlah_tersedia FROM barang WHERE id = ?",
                (barang_id,),
            ).fetchone()
            conn.execute(
                """INSERT INTO detail_peminjaman
                   (peminjaman_id, barang_id, jumlah, kondisi_awal)
                   VALUES (?, ?, ?, ?)""",
                (
                    peminjaman_id, barang_id, int(jumlah),
                    barang["kondisi"] if barang else "",
                ),
            )
            # Stok berkurang otomatis saat transaksi dicatat/serah terima.
            conn.execute(
                """UPDATE barang SET jumlah_tersedia = jumlah_tersedia - ?
                   WHERE id = ?""",
                (int(jumlah), barang_id),
            )

        _tulis_audit(
            conn, pengguna, aksi_audit,
            f"{keterangan_audit} #{peminjaman_id} (langsung aktif, tanpa persetujuan).",
            {"peminjaman_id": peminjaman_id, "items": items,
             "status": "Berjalan", "status_pengajuan": "Disetujui"},
        )
        return peminjaman_id


def buat_peminjaman(peminjam_id, tujuan, tanggal_pinjam, batas_kembali,
                    petugas, catatan, items, pengguna=None):
    """Alias lama: sekarang membuat pengajuan yang menunggu persetujuan."""
    if pengguna is None:
        pengguna = {
            "id": None, "username": "sistem", "nama": petugas or "Sistem",
            "role": ROLE_ADMIN, "peminjam_id": None,
        }
    return ajukan_peminjaman(
        peminjam_id, tujuan, tanggal_pinjam, batas_kembali, catatan, items,
        pengguna=pengguna,
    )


def setujui_pengajuan(peminjaman_id, pengguna=None, setuju=True, catatan=""):
    """Admin/Pengurus menyetujui atau menolak pengajuan."""
    pastikan(pengguna, "setujui_pengajuan")
    with koneksi() as conn:
        row = conn.execute(
            "SELECT * FROM peminjaman WHERE id = ?", (peminjaman_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Pengajuan tidak ditemukan.")
        if row["status_pengajuan"] != "Menunggu":
            raise ValueError("Pengajuan ini sudah diproses.")
        status_baru = "Disetujui" if setuju else "Ditolak"
        conn.execute(
            """UPDATE peminjaman SET status_pengajuan = ?, status = ?,
                   catatan = ? WHERE id = ?""",
            (
                status_baru, status_baru,
                (str(catatan).strip() or row["catatan"]), peminjaman_id,
            ),
        )
        aksi = "setujui_pengajuan"
        _tulis_audit(
            conn, pengguna, aksi,
            f"{status_baru} pengajuan peminjaman #{peminjaman_id}.",
            {"peminjaman_id": peminjaman_id, "status": status_baru,
             "catatan": str(catatan).strip()},
        )


def catat_penyerahan(peminjaman_id, pengguna=None, tanggal=None):
    """Catat penyerahan barang.

    Alur revisi mencatat transaksi langsung: stok sudah berkurang dan status
    penyerahan sudah ``Diserahkan`` saat transaksi dibuat. Fungsi ini tetap
    dipakai untuk data lama yang masih menunggu penyerahan dan untuk
    mengonfirmasi ulang penyerahan tanpa memotong stok dua kali.
    """
    pastikan(pengguna, "catat_penyerahan")
    tanggal = tanggal or date.today().isoformat()
    with koneksi() as conn:
        row = conn.execute(
            "SELECT * FROM peminjaman WHERE id = ?", (peminjaman_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Transaksi tidak ditemukan.")
        if row["status"] in ("Selesai", "Ditolak"):
            raise ValueError("Transaksi ini sudah selesai atau ditolak.")

        sudah_diserahkan = row["status_penyerahan"] == "Diserahkan"
        if not sudah_diserahkan:
            if row["status_pengajuan"] != "Disetujui" or row["status"] != "Disetujui":
                raise ValueError(
                    "Barang hanya dapat diserahkan setelah pengajuan disetujui."
                )
            detail = conn.execute(
                """SELECT d.*, b.nama, b.jumlah_tersedia
                   FROM detail_peminjaman d
                   JOIN barang b ON b.id = d.barang_id
                   WHERE d.peminjaman_id = ?""",
                (peminjaman_id,),
            ).fetchall()
            for d in detail:
                if int(d["jumlah"]) > int(d["jumlah_tersedia"]):
                    raise ValueError(
                        f"Stok '{d['nama']}' tidak cukup untuk diserahkan. "
                        f"Tersedia {d['jumlah_tersedia']} unit."
                    )
            for d in detail:
                conn.execute(
                    """UPDATE barang SET jumlah_tersedia = jumlah_tersedia - ?
                       WHERE id = ?""",
                    (int(d["jumlah"]), d["barang_id"]),
                )

        conn.execute(
            """UPDATE peminjaman SET status = 'Berjalan',
                   status_penyerahan = 'Diserahkan',
                   tanggal_penyerahan = ?, petugas_serah = ? WHERE id = ?""",
            (tanggal, _nama_pengguna(pengguna), peminjaman_id),
        )
        _tulis_audit(
            conn, pengguna, "catat_penyerahan",
            f"{'Mengonfirmasi' if sudah_diserahkan else 'Menyerahkan'} barang "
            f"untuk peminjaman #{peminjaman_id} (stok tidak dipotong ulang).",
            {"peminjaman_id": peminjaman_id, "tanggal": tanggal,
             "stok_dipotong": not sudah_diserahkan},
        )

def catat_keterlambatan(peminjaman_id, catatan, pengguna=None):
    pastikan(pengguna, "catat_keterlambatan")
    with koneksi() as conn:
        row = conn.execute(
            "SELECT * FROM peminjaman WHERE id = ?", (peminjaman_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Transaksi tidak ditemukan.")
        conn.execute(
            """UPDATE peminjaman SET catatan_keterlambatan = ?,
                   tanggal_keterlambatan = ? WHERE id = ?""",
            (
                str(catatan).strip(), date.today().isoformat(), peminjaman_id,
            ),
        )
        _tulis_audit(
            conn, pengguna, "catat_keterlambatan",
            f"Mencatat keterlambatan peminjaman #{peminjaman_id}.",
            {"peminjaman_id": peminjaman_id, "catatan": str(catatan).strip()},
        )


def ajukan_pengembalian(peminjaman_id, catatan="", pengguna=None):
    """Peminjam mengajukan permintaan pengembalian barang."""
    pastikan(pengguna, "ajukan_pengembalian")
    with koneksi() as conn:
        peminjaman = conn.execute(
            """SELECT p.*, m.nama AS nama_peminjam, m.nim
               FROM peminjaman p
               JOIN peminjam m ON m.id = p.peminjam_id
               WHERE p.id = ?""",
            (peminjaman_id,),
        ).fetchone()
        if peminjaman is None:
            raise ValueError("Data peminjaman tidak ditemukan.")
        if _role_pengguna(pengguna) == ROLE_PEMINJAM:
            milik = _ambil(pengguna, "peminjam_id")
            if milik is None or int(milik) != int(peminjaman["peminjam_id"]):
                raise PermissionError(
                    "Peminjam hanya dapat mengajukan pengembalian untuk "
                    "peminjamannya sendiri."
                )
        if peminjaman["status_pengajuan"] != "Disetujui":
            raise ValueError(
                "Pengajuan pengembalian hanya untuk peminjaman yang sudah disetujui."
            )
        if peminjaman["status"] in ("Selesai", "Ditolak"):
            raise ValueError("Transaksi ini sudah selesai atau ditolak.")
        if int(peminjaman["permintaan_kembali"] or 0) == 1:
            raise ValueError("Permintaan pengembalian untuk transaksi ini sudah dikirim.")

        tanggal = date.today().isoformat()
        conn.execute(
            """UPDATE peminjaman
               SET permintaan_kembali = 1,
                   tanggal_permintaan_kembali = ?,
                   catatan_permintaan_kembali = ?
               WHERE id = ?""",
            (tanggal, str(catatan).strip(), peminjaman_id),
        )
        _tulis_audit(
            conn, pengguna, "ajukan_pengembalian",
            f"Mengajukan pengembalian peminjaman #{peminjaman_id}.",
            {"peminjaman_id": peminjaman_id, "tanggal": tanggal,
             "catatan": str(catatan).strip()},
        )


def proses_pengembalian(peminjaman_id, tanggal_kembali, items, pengguna=None):
    """items: list dict {detail_id, jumlah, kondisi, tindak_lanjut, bukti}.

    Kerusakan/kehilangan dari pengembalian otomatis membuat laporan kerusakan
    dengan nominal kompensasi dan jatuh tempo. Denda keterlambatan otomatis
    dicatat sebagai kas masuk kategori Denda. Pembayaran kompensasi dicatat
    sebagai kas masuk saat dibayarkan.
    """
    pastikan(pengguna, "catat_pengembalian")
    with koneksi() as conn:
        peminjaman = conn.execute(
            "SELECT * FROM peminjaman WHERE id = ?", (peminjaman_id,)
        ).fetchone()
        if peminjaman is None:
            raise ValueError("Transaksi tidak ditemukan.")
        if peminjaman["status"] == "Selesai":
            raise ValueError("Transaksi ini sudah selesai.")
        if peminjaman["status"] not in ("Berjalan", "Sebagian"):
            raise ValueError("Barang belum diserahkan atau transaksi ditolak.")

        ada_item = False
        for item in items:
            jumlah = int(item["jumlah"])
            if jumlah <= 0:
                continue

            detail = conn.execute(
                """SELECT d.*, b.nama, b.harga_beli, b.harga_perbaikan,
                          b.harga_perbaikan_maks
                   FROM detail_peminjaman d
                   JOIN barang b ON b.id = d.barang_id
                   WHERE d.id = ? AND d.peminjaman_id = ?""",
                (item["detail_id"], peminjaman_id),
            ).fetchone()
            if detail is None:
                raise ValueError("Rincian barang tidak ditemukan.")

            sisa = int(detail["jumlah"]) - int(detail["jumlah_kembali"])
            if jumlah > sisa:
                raise ValueError(
                    f"Jumlah pengembalian '{detail['nama']}' melebihi sisa "
                    f"({sisa} unit)."
                )

            ada_item = True
            catatan = str(item.get("tindak_lanjut", "")).strip()
            terdeteksi = deteksi_kondisi_dari_teks(catatan)
            kondisi = terdeteksi or item["kondisi"]
            if kondisi not in KONDISI_KEMBALI:
                raise ValueError("Kondisi barang tidak valid.")
            bukti = str(item.get("bukti", "")).strip()
            rincian = rincian_tagihan(
                kondisi, detail["harga_beli"], detail["harga_perbaikan"],
                jumlah, peminjaman["batas_kembali"], tanggal_kembali,
                detail["harga_perbaikan_maks"],
            )
            kompensasi = int(rincian["kompensasi"])
            auto = ringkasan_otomatis(rincian)
            tindak_lanjut = f"{catatan} | {auto}" if catatan else auto

            if kondisi == "Hilang":
                conn.execute(
                    """UPDATE barang SET
                           jumlah_total = MAX(jumlah_total - ?, 0),
                           kondisi = 'Hilang', status = 'Hilang'
                       WHERE id = ?""",
                    (jumlah, detail["barang_id"]),
                )
            elif kondisi == "Baik":
                conn.execute(
                    """UPDATE barang SET jumlah_tersedia = jumlah_tersedia + ?,
                           kondisi = 'Baik', status = 'Tersedia' WHERE id = ?""",
                    (jumlah, detail["barang_id"]),
                )
            else:
                # Barang rusak tetap tercatat sebagai total, tetapi tidak
                # dihitung sebagai stok tersedia.
                conn.execute(
                    """UPDATE barang SET kondisi = ?, status = 'Rusak'
                       WHERE id = ?""",
                    (kondisi, detail["barang_id"]),
                )

            if kondisi != "Baik":
                jatuh_tempo = (
                    datetime.strptime(tanggal_kembali, "%Y-%m-%d").date()
                    + timedelta(days=7)
                ).isoformat()
                conn.execute(
                    """INSERT INTO kerusakan
                       (peminjaman_id, detail_id, peminjam_id, barang_id,
                        jenis, bukti, estimasi_biaya, nilai_kompensasi,
                        status, keterangan, tanggal, tanggal_jatuh_tempo)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Menunggu Persetujuan',
                               ?, ?, ?)""",
                    (
                        peminjaman_id, detail["id"],
                        peminjaman["peminjam_id"], detail["barang_id"],
                        kondisi, bukti, kompensasi, kompensasi,
                        tindak_lanjut, tanggal_kembali, jatuh_tempo,
                    ),
                )

            conn.execute(
                """UPDATE detail_peminjaman
                   SET jumlah_kembali = jumlah_kembali + ?,
                       kondisi_kembali = ?, tindak_lanjut = ?, denda = ?,
                       tanggal_kembali = ?, bukti = ?,
                       status_penyelesaian = ?
                   WHERE id = ?""",
                (
                    jumlah, kondisi, tindak_lanjut,
                    kompensasi if kondisi != "Baik" else 0,
                    tanggal_kembali, bukti,
                    "Selesai" if kondisi == "Baik" else "Menunggu Kompensasi",
                    detail["id"],
                ),
            )

        if not ada_item:
            raise ValueError("Isi jumlah barang yang dikembalikan minimal 1 unit.")

        total = conn.execute(
            "SELECT COALESCE(SUM(jumlah), 0) FROM detail_peminjaman"
            " WHERE peminjaman_id = ?",
            (peminjaman_id,),
        ).fetchone()[0]
        kembali = conn.execute(
            "SELECT COALESCE(SUM(jumlah_kembali), 0) FROM detail_peminjaman"
            " WHERE peminjaman_id = ?",
            (peminjaman_id,),
        ).fetchone()[0]

        if kembali >= total:
            status = "Selesai"
        elif kembali > 0:
            status = "Sebagian"
        else:
            status = "Berjalan"

        # Denda keterlambatan dihitung per hari dari batas kembali.
        denda_telat = hitung_denda_terlambat(
            peminjaman["batas_kembali"], tanggal_kembali
        )["total_denda"]
        jatuh_tempo_denda = ""
        if denda_telat > 0:
            jatuh_tempo_denda = (
                datetime.strptime(tanggal_kembali, "%Y-%m-%d").date()
                + timedelta(days=7)
            ).isoformat()

        conn.execute(
            """UPDATE peminjaman
               SET status = ?, denda_terlambat = ?, jatuh_tempo_denda = ?
               WHERE id = ?""",
            (status, denda_telat, jatuh_tempo_denda, peminjaman_id),
        )
        peminjam = conn.execute(
            "SELECT nama, nim FROM peminjam WHERE id = ?",
            (peminjaman["peminjam_id"],),
        ).fetchone()
        _sinkron_kas_denda(
            conn, peminjaman_id, tanggal_kembali, denda_telat,
            peminjam["nama"] if peminjam else "",
            peminjam["nim"] if peminjam else "",
            _nama_pengguna(pengguna), perbarui=True,
        )
        _tulis_audit(
            conn, pengguna, "catat_pengembalian",
            f"Mencatat pengembalian peminjaman #{peminjaman_id} "
            f"(status {status}, denda keterlambatan Rp {denda_telat:,}).".replace(",", "."),
            {"peminjaman_id": peminjaman_id, "status": status,
             "denda_terlambat": denda_telat, "items": items},
        )
        return status


def list_peminjaman(status=None, cari="", pengguna=None, peminjam_id=None):
    """Riwayat peminjaman. Peminjam hanya melihat transaksi miliknya."""
    if pengguna is not None and _role_pengguna(pengguna) == ROLE_PEMINJAM:
        peminjam_id = _ambil(pengguna, "peminjam_id")

    hari_ini = date.today().isoformat()
    pola = f"%{str(cari).strip()}%" if str(cari).strip() else "%"
    sql = """
        SELECT * FROM (
            SELECT p.id, p.peminjam_id, p.tujuan, p.tanggal_pinjam,
                   p.batas_kembali, p.petugas, p.status, p.catatan,
                   p.status_pengajuan, p.status_penyerahan,
                   p.tanggal_penyerahan, p.petugas_serah,
                   p.catatan_keterlambatan, p.tanggal_keterlambatan,
                   p.denda_terlambat, p.denda_dibayar, p.tanggal_bayar_denda,
                   p.jatuh_tempo_denda,
                   p.permintaan_kembali, p.tanggal_permintaan_kembali,
                   p.catatan_permintaan_kembali,
                   m.nama, m.nim, m.kelas, m.kontak,
                   (SELECT COUNT(*) FROM detail_peminjaman d
                    WHERE d.peminjaman_id = p.id) AS jenis_barang,
                   (SELECT COALESCE(SUM(d.jumlah), 0) FROM detail_peminjaman d
                    WHERE d.peminjaman_id = p.id) AS total_barang,
                   (SELECT COALESCE(SUM(d.jumlah - d.jumlah_kembali), 0)
                    FROM detail_peminjaman d
                    WHERE d.peminjaman_id = p.id) AS sisa_barang,
                   (SELECT COUNT(*) FROM detail_peminjaman d
                    JOIN barang b ON b.id = d.barang_id
                    WHERE d.peminjaman_id = p.id
                      AND (b.nama LIKE ? OR b.kode LIKE ?)) AS cocok_barang,
                   CASE
                       WHEN p.status = 'Selesai' THEN 'Selesai'
                       WHEN p.status = 'Ditolak' THEN 'Ditolak'
                       WHEN p.status_pengajuan = 'Menunggu'
                           THEN 'Menunggu Persetujuan'
                       WHEN p.status IN ('Berjalan', 'Sebagian')
                            AND p.batas_kembali < ? THEN 'Terlambat'
                       ELSE p.status
                   END AS status_tampil,
                   CASE
                       WHEN p.status IN ('Berjalan', 'Sebagian')
                            AND p.batas_kembali < ?
                       THEN CAST(julianday(?) - julianday(p.batas_kembali)
                                 AS INTEGER)
                       ELSE 0
                   END AS hari_terlambat
            FROM peminjaman p
            JOIN peminjam m ON m.id = p.peminjam_id
        ) WHERE 1 = 1
    """
    params = [pola, pola, hari_ini, hari_ini, hari_ini]

    if peminjam_id is not None:
        sql += " AND peminjam_id = ?"
        params.append(int(peminjam_id))

    if status:
        tanda = ",".join("?" for _ in status)
        sql += f" AND status_tampil IN ({tanda})"
        params.extend(status)

    if str(cari).strip():
        sql += (
            " AND (nama LIKE ? OR nim LIKE ? OR tujuan LIKE ? OR petugas LIKE ?"
            " OR cocok_barang > 0)"
        )
        params.extend([pola, pola, pola, pola])

    sql += " ORDER BY id DESC"

    with koneksi() as conn:
        return conn.execute(sql, params).fetchall()


def list_peminjaman_aktif(pengguna=None, peminjam_id=None):
    return list_peminjaman(
        status=["Berjalan", "Sebagian", "Terlambat"],
        pengguna=pengguna, peminjam_id=peminjam_id,
    )


def list_pengajuan(status=None, cari="", pengguna=None):
    return list_peminjaman(
        status=status or ["Menunggu Persetujuan", "Disetujui", "Ditolak"],
        cari=cari, pengguna=pengguna,
    )


def list_siap_serah(pengguna=None):
    return list_peminjaman(status=["Disetujui"], pengguna=pengguna)


def get_peminjaman(peminjaman_id):
    with koneksi() as conn:
        return conn.execute(
            """SELECT p.*, m.nama, m.nim, m.kelas, m.kontak,
                      (SELECT COALESCE(SUM(d.jumlah - d.jumlah_kembali), 0)
                       FROM detail_peminjaman d
                       WHERE d.peminjaman_id = p.id) AS sisa_barang
               FROM peminjaman p
               JOIN peminjam m ON m.id = p.peminjam_id
               WHERE p.id = ?""",
            (peminjaman_id,),
        ).fetchone()


def detail_peminjaman(peminjaman_id):
    with koneksi() as conn:
        return conn.execute(
            """SELECT d.*, b.kode, b.nama, b.kategori,
                      b.harga_beli, b.harga_perbaikan, b.harga_perbaikan_maks,
                      b.status AS status_barang,
                      (d.jumlah - d.jumlah_kembali) AS sisa
               FROM detail_peminjaman d
               JOIN barang b ON b.id = d.barang_id
               WHERE d.peminjaman_id = ?
               ORDER BY d.id""",
            (peminjaman_id,),
        ).fetchall()


# ---------------------------------------------------------------------------
# Kerusakan dan kompensasi
# ---------------------------------------------------------------------------


def lapor_kerusakan(peminjaman_id, detail_id, jenis, keterangan="", bukti="",
                    estimasi_biaya=None, pengguna=None):
    """Mencatat laporan kerusakan/kehilangan (termasuk laporan peminjam)."""
    pastikan(pengguna, "catat_kerusakan")
    if jenis not in JENIS_KERUSAKAN:
        raise ValueError("Jenis kerusakan tidak valid.")

    with koneksi() as conn:
        peminjaman = conn.execute(
            "SELECT * FROM peminjaman WHERE id = ?", (peminjaman_id,)
        ).fetchone()
        if peminjaman is None:
            raise ValueError("Transaksi tidak ditemukan.")
        if _role_pengguna(pengguna) == ROLE_PEMINJAM:
            if int(_ambil(pengguna, "peminjam_id") or 0) != int(
                peminjaman["peminjam_id"]
            ):
                raise PermissionError(
                    "Peminjam hanya dapat melaporkan transaksi miliknya."
                )
        detail = conn.execute(
            """SELECT d.*, b.nama, b.harga_beli, b.harga_perbaikan,
                      b.harga_perbaikan_maks
               FROM detail_peminjaman d
               JOIN barang b ON b.id = d.barang_id
               WHERE d.id = ? AND d.peminjaman_id = ?""",
            (detail_id, peminjaman_id),
        ).fetchone()
        if detail is None:
            raise ValueError("Rincian barang tidak ditemukan.")

        estimasi = int(
            estimasi_biaya
            if estimasi_biaya is not None
            else estimasi_kompensasi(
                jenis, detail["harga_beli"], detail["harga_perbaikan"],
                max(int(detail["jumlah"]) - int(detail["jumlah_kembali"]), 1),
                detail["harga_perbaikan_maks"],
            )
        )
        jatuh_tempo = (date.today() + timedelta(days=7)).isoformat()
        cursor = conn.execute(
            """INSERT INTO kerusakan
               (peminjaman_id, detail_id, peminjam_id, barang_id, jenis,
                bukti, estimasi_biaya, nilai_kompensasi, status, keterangan,
                tanggal, tanggal_jatuh_tempo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Menunggu Persetujuan', ?, ?, ?)""",
            (
                peminjaman_id, detail_id, peminjaman["peminjam_id"],
                detail["barang_id"], jenis, str(bukti).strip(), estimasi,
                estimasi, str(keterangan).strip(), date.today().isoformat(),
                jatuh_tempo,
            ),
        )
        _tulis_audit(
            conn, pengguna, "catat_kerusakan",
            f"Mencatat {jenis} untuk {detail['nama']} pada transaksi "
            f"#{peminjaman_id}.",
            {"kerusakan_id": cursor.lastrowid, "peminjaman_id": peminjaman_id,
             "jenis": jenis, "estimasi": estimasi},
        )
        return cursor.lastrowid


def list_kerusakan(status=None, cari="", pengguna=None, peminjam_id=None):
    if pengguna is not None and _role_pengguna(pengguna) == ROLE_PEMINJAM:
        peminjam_id = _ambil(pengguna, "peminjam_id")
    sql = """
        SELECT k.*, m.nama AS peminjam, m.nim, b.kode, b.nama AS barang,
               p.tanggal_pinjam, p.batas_kembali
        FROM kerusakan k
        JOIN peminjam m ON m.id = k.peminjam_id
        JOIN barang b ON b.id = k.barang_id
        LEFT JOIN peminjaman p ON p.id = k.peminjaman_id
        WHERE 1 = 1
    """
    params = []
    if status:
        if isinstance(status, str):
            status = [status]
        tanda = ",".join("?" for _ in status)
        sql += f" AND k.status IN ({tanda})"
        params.extend(status)
    if peminjam_id is not None:
        sql += " AND k.peminjam_id = ?"
        params.append(int(peminjam_id))
    if str(cari).strip():
        pola = f"%{str(cari).strip()}%"
        sql += (" AND (m.nama LIKE ? OR m.nim LIKE ? OR b.nama LIKE ?"
                " OR b.kode LIKE ? OR k.jenis LIKE ?)")
        params.extend([pola] * 5)
    sql += " ORDER BY k.id DESC"
    with koneksi() as conn:
        return conn.execute(sql, params).fetchall()


def setujui_kompensasi(kerusakan_id, nilai_kompensasi, pengguna=None,
                       catatan="", setuju=True, jatuh_tempo=""):
    """Admin menentukan nilai final dan menyetujui/menolak kompensasi."""
    pastikan(pengguna, "kelola_kompensasi")
    nilai = int(nilai_kompensasi)
    if nilai < 0:
        raise ValueError("Nilai kompensasi tidak boleh negatif.")
    with koneksi() as conn:
        row = conn.execute(
            """SELECT k.*, m.nama AS peminjam, b.nama AS barang
               FROM kerusakan k
               JOIN peminjam m ON m.id = k.peminjam_id
               JOIN barang b ON b.id = k.barang_id
               WHERE k.id = ?""",
            (kerusakan_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Laporan kerusakan tidak ditemukan.")
        if row["status"] != "Menunggu Persetujuan":
            raise ValueError("Laporan ini sudah diproses.")
        status = "Disetujui" if setuju else "Ditolak"
        tanggal_proses = date.today().isoformat()
        jatuh = str(jatuh_tempo).strip() or row["tanggal_jatuh_tempo"] or (
            date.today() + timedelta(days=7)
        ).isoformat()
        conn.execute(
            """UPDATE kerusakan SET nilai_kompensasi = ?, status = ?,
                   disetujui_oleh = ?, tanggal_persetujuan = ?,
                   tanggal_jatuh_tempo = ?,
                   keterangan = CASE WHEN ? = '' THEN keterangan ELSE ? END
               WHERE id = ?""",
            (
                nilai, status, _nama_pengguna(pengguna),
                tanggal_proses, jatuh,
                str(catatan).strip(),
                str(catatan).strip(), kerusakan_id,
            ),
        )
        if row["detail_id"]:
            conn.execute(
                """UPDATE detail_peminjaman SET status_penyelesaian = ?
                   WHERE id = ?""",
                (
                    "Menunggu Pembayaran" if setuju and nilai > 0
                    else ("Ditolak" if not setuju else "Selesai"),
                    row["detail_id"],
                ),
            )
        _tulis_audit(
            conn, pengguna, "kelola_kompensasi",
            f"{status} kompensasi kerusakan #{kerusakan_id} "
            f"sebesar Rp {nilai:,}.",
            {"kerusakan_id": kerusakan_id, "nilai": nilai,
             "status": status, "catatan": str(catatan).strip()},
        )


def status_lunas_kerusakan(row):
    nilai = int(row["nilai_kompensasi"] or 0)
    dibayar = int(row["dibayar"] or 0)
    if nilai <= 0:
        return "Tidak Ada Tagihan"
    return "Lunas" if dibayar >= nilai else "Belum Lunas"


def catat_pembayaran_kompensasi(kerusakan_id, tanggal, jumlah, bukti="",
                                pengguna=None):
    """Catat pembayaran kompensasi sebagai kas masuk."""
    pastikan(pengguna, "kas_masuk")
    jumlah = int(jumlah)
    if jumlah <= 0:
        raise ValueError("Jumlah pembayaran harus lebih dari 0.")
    with koneksi() as conn:
        row = conn.execute(
            """SELECT k.*, m.nama AS peminjam, b.nama AS barang
               FROM kerusakan k
               JOIN peminjam m ON m.id = k.peminjam_id
               JOIN barang b ON b.id = k.barang_id
               WHERE k.id = ?""",
            (kerusakan_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Laporan kerusakan tidak ditemukan.")
        if row["status"] not in ("Disetujui", "Dibayar Sebagian"):
            raise ValueError(
                "Kompensasi harus disetujui Admin sebelum pembayaran dicatat."
            )

        sisa = max(int(row["nilai_kompensasi"] or 0) - int(row["dibayar"] or 0), 0)
        if jumlah > sisa:
            raise ValueError(
                f"Jumlah pembayaran melebihi sisa kompensasi ({sisa})."
            )
        dibayar = int(row["dibayar"]) + jumlah
        status = (
            "Selesai" if dibayar >= int(row["nilai_kompensasi"])
            else "Dibayar Sebagian"
        )
        conn.execute(
            """INSERT INTO kas
               (tanggal, jenis, kategori, jumlah, keterangan, barang_id,
                petugas, bukti, kerusakan_id)
               VALUES (?, 'Masuk', 'Kompensasi', ?, ?, ?, ?, ?, ?)""",
            (
                tanggal, jumlah,
                f"Pembayaran kompensasi {row['jenis']} {row['barang']} "
                f"({row['peminjam']}) - Laporan #{kerusakan_id}",
                row["barang_id"], _nama_pengguna(pengguna),
                str(bukti).strip(), kerusakan_id,
            ),
        )
        conn.execute(
            """UPDATE kerusakan SET dibayar = ?, status = ?,
                   tanggal_bayar = ?, petugas_bayar = ?
               WHERE id = ?""",
            (
                dibayar, status, tanggal, _nama_pengguna(pengguna),
                kerusakan_id,
            ),
        )
        if row["detail_id"]:
            conn.execute(
                """UPDATE detail_peminjaman
                   SET status_penyelesaian = ?
                   WHERE id = ?""",
                ("Selesai" if status == "Selesai" else "Menunggu Pembayaran",
                 row["detail_id"]),
            )
        _tulis_audit(
            conn, pengguna, "kas_masuk",
            f"Mencatat pembayaran kompensasi #{kerusakan_id} sebesar "
            f"Rp {jumlah:,}.",
            {"kerusakan_id": kerusakan_id, "jumlah": jumlah,
             "status": status, "bukti": str(bukti).strip()},
        )
        return status


def _sinkron_kas_denda(conn, peminjaman_id, tanggal, jumlah, nama="", nim="",
                       petugas="Sistem", perbarui=True):
    """Pastikan denda keterlambatan tercatat di kas masuk kategori Denda.

    Satu peminjaman memiliki satu baris kas denda otomatis. Baris denda versi
    lama ditautkan lewat nomor transaksi pada keterangan agar tidak dobel.
    Bila sudah ada baris denda lain (mis. pembayaran versi lama), baris
    otomatis hanya mengisi kekurangannya sehingga total kas denda tetap
    sesuai total denda transaksi.
    """
    peminjaman_id = int(peminjaman_id)
    jumlah = int(jumlah or 0)

    lama = conn.execute(
        """SELECT id FROM kas
           WHERE kategori = 'Denda' AND peminjaman_id IS NULL
             AND keterangan LIKE ?""",
        (f"%#{peminjaman_id} -%",),
    ).fetchall()
    for baris in lama:
        conn.execute(
            "UPDATE kas SET peminjaman_id = ? WHERE id = ?",
            (peminjaman_id, baris["id"]),
        )

    otomatis = conn.execute(
        """SELECT id, jumlah FROM kas
           WHERE jenis = 'Masuk' AND kategori = 'Denda'
             AND peminjaman_id = ?
             AND keterangan LIKE 'Denda keterlambatan peminjaman #%'
           ORDER BY id LIMIT 1""",
        (peminjaman_id,),
    ).fetchone()
    lain = int(conn.execute(
        """SELECT COALESCE(SUM(jumlah), 0) FROM kas
           WHERE jenis = 'Masuk' AND kategori = 'Denda'
             AND peminjaman_id = ? AND id <> ?""",
        (peminjaman_id, otomatis["id"] if otomatis else -1),
    ).fetchone()[0] or 0)
    sisa = max(jumlah - lain, 0)

    keterangan = f"Denda keterlambatan peminjaman #{peminjaman_id}"
    if nama:
        keterangan += f" - {nama}" + (f" ({nim})" if nim else "")

    if sisa <= 0:
        if otomatis is not None:
            conn.execute("DELETE FROM kas WHERE id = ?", (otomatis["id"],))
        return

    if otomatis is None:
        conn.execute(
            """INSERT INTO kas
               (tanggal, jenis, kategori, jumlah, keterangan, petugas,
                peminjaman_id)
               VALUES (?, 'Masuk', 'Denda', ?, ?, ?, ?)""",
            (tanggal, sisa, keterangan, petugas, peminjaman_id),
        )
    elif perbarui:
        if int(otomatis["jumlah"] or 0) != sisa or tanggal:
            conn.execute(
                """UPDATE kas SET tanggal = ?, jumlah = ?, keterangan = ?,
                       petugas = ?
                   WHERE id = ?""",
                (tanggal, sisa, keterangan, petugas, otomatis["id"]),
            )
    elif int(otomatis["jumlah"] or 0) != sisa:
        conn.execute(
            "UPDATE kas SET jumlah = ?, keterangan = ? WHERE id = ?",
            (sisa, keterangan, otomatis["id"]),
        )


def list_denda_terlambat(cari="", pengguna=None):
    if pengguna is not None and not (
        bisa(pengguna, "lihat_laporan")
        or bisa(pengguna, "kas_masuk")
        or bisa(pengguna, "kas_keluar")
        or bisa(pengguna, "lihat_riwayat")
    ):
        raise PermissionError("Anda tidak berhak melihat data denda.")
    pola = f"%{str(cari).strip()}%" if str(cari).strip() else "%"
    with koneksi() as conn:
        return conn.execute(
            """SELECT p.id, p.peminjam_id, p.tanggal_pinjam, p.batas_kembali,
                      p.status, p.denda_terlambat,
                      COALESCE(p.denda_dibayar, 0) AS denda_dibayar,
                      COALESCE(p.tanggal_bayar_denda, '') AS tanggal_bayar_denda,
                      COALESCE(p.jatuh_tempo_denda, '') AS jatuh_tempo_denda,
                      m.nama AS nama_peminjam, m.nim
               FROM peminjaman p
               JOIN peminjam m ON m.id = p.peminjam_id
               WHERE COALESCE(p.denda_terlambat, 0) > 0
                 AND (m.nama LIKE ? OR m.nim LIKE ? OR CAST(p.id AS TEXT) LIKE ?)
               ORDER BY p.id DESC""",
            (pola, pola, pola),
        ).fetchall()


def catat_pembayaran_denda(peminjaman_id, tanggal, jumlah, pengguna=None):
    """Catat pembayaran denda dan perbarui status Lunas/Belum Lunas.

    Denda sudah otomatis tercatat sebagai kas masuk kategori Denda saat
    pengembalian diproses, sehingga pembayaran di sini tidak menambah kas lagi
    (mencegah pencatatan ganda). Data lama yang belum punya baris kas denda
    akan dibuatkan otomatis.
    """
    pastikan(pengguna, "kas_masuk")
    jumlah = int(jumlah)
    if jumlah <= 0:
        raise ValueError("Jumlah pembayaran harus lebih dari 0.")
    with koneksi() as conn:
        row = conn.execute(
            """SELECT p.*, m.nama AS nama_peminjam, m.nim
               FROM peminjaman p
               JOIN peminjam m ON m.id = p.peminjam_id
               WHERE p.id = ?""",
            (peminjaman_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Transaksi tidak ditemukan.")
        total = int(row["denda_terlambat"] or 0)
        if total <= 0:
            raise ValueError("Transaksi ini tidak memiliki denda keterlambatan.")
        sisa = max(total - int(row["denda_dibayar"] or 0), 0)
        if jumlah > sisa:
            raise ValueError(
                f"Jumlah pembayaran melebihi sisa denda ({sisa})."
            )
        dibayar = int(row["denda_dibayar"] or 0) + jumlah
        tgl_kas = conn.execute(
            """SELECT MAX(tanggal_kembali) FROM detail_peminjaman
               WHERE peminjaman_id = ?
                 AND COALESCE(tanggal_kembali, '') <> ''""",
            (peminjaman_id,),
        ).fetchone()[0] or tanggal
        _sinkron_kas_denda(
            conn, peminjaman_id, tgl_kas, total,
            row["nama_peminjam"], row["nim"], _nama_pengguna(pengguna),
            perbarui=False,
        )
        conn.execute(
            """UPDATE peminjaman
               SET denda_dibayar = ?, tanggal_bayar_denda = ?
               WHERE id = ?""",
            (dibayar, tanggal, peminjaman_id),
        )
        _tulis_audit(
            conn, pengguna, "kas_masuk",
            f"Mencatat pembayaran denda keterlambatan #{peminjaman_id} "
            f"sebesar Rp {jumlah:,}.",
            {"peminjaman_id": peminjaman_id, "jumlah": jumlah, "dibayar": dibayar,
             "denda_di_kas": total},
        )
        return {"total": total, "dibayar": dibayar, "sisa": max(total - dibayar, 0)}


def status_lunas_denda(row):
    total = int(row["denda_terlambat"] or 0)
    dibayar = int(row["denda_dibayar"] or 0)
    if total <= 0:
        return "Tidak Ada Denda"
    return "Lunas" if dibayar >= total else "Belum Lunas"

def detail_kerusakan(kerusakan_id):
    with koneksi() as conn:
        return conn.execute(
            """SELECT k.*, m.nama AS peminjam, m.nim, b.kode, b.nama AS barang
               FROM kerusakan k
               JOIN peminjam m ON m.id = k.peminjam_id
               JOIN barang b ON b.id = k.barang_id
               WHERE k.id = ?""",
            (kerusakan_id,),
        ).fetchone()


# ---------------------------------------------------------------------------
# Kas masuk dan kas keluar
# ---------------------------------------------------------------------------


def tambah_kas(tanggal, jenis, kategori, jumlah, keterangan="",
               detail_id=None, barang_id=None, bukti="", pengguna=None,
               kerusakan_id=None):
    if jenis not in JENIS_KAS:
        raise ValueError("Jenis kas tidak valid.")
    pastikan(pengguna, "kas_masuk" if jenis == "Masuk" else "kas_keluar")
    jumlah = int(jumlah)
    if jumlah <= 0:
        raise ValueError("Jumlah uang harus lebih dari 0.")
    with koneksi() as conn:
        conn.execute(
            """INSERT INTO kas
               (tanggal, jenis, kategori, jumlah, keterangan, detail_id,
                barang_id, petugas, bukti, kerusakan_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                tanggal, jenis, kategori, jumlah, str(keterangan).strip(),
                detail_id, barang_id, _nama_pengguna(pengguna),
                str(bukti).strip(), kerusakan_id,
            ),
        )
        _tulis_audit(
            conn, pengguna,
            "kas_masuk" if jenis == "Masuk" else "kas_keluar",
            f"Mencatat kas {jenis.lower()} {kategori} sebesar Rp {jumlah:,}.",
            {"tanggal": tanggal, "jenis": jenis, "kategori": kategori,
             "jumlah": jumlah, "keterangan": str(keterangan).strip()},
        )


def list_kas(jenis=None, bulan=None, pengguna=None, mulai=None, selesai=None):
    if pengguna is not None and not (
        bisa(pengguna, "lihat_laporan")
        or bisa(pengguna, "kas_masuk")
        or bisa(pengguna, "kas_keluar")
    ):
        raise PermissionError("Anda tidak berhak melihat data kas.")
    sql = "SELECT * FROM kas WHERE 1 = 1"
    params = []
    if jenis:
        sql += " AND jenis = ?"
        params.append(jenis)
    if bulan:
        sql += " AND substr(tanggal, 1, 7) = ?"
        params.append(bulan)
    if mulai:
        sql += " AND tanggal >= ?"
        params.append(mulai)
    if selesai:
        sql += " AND tanggal <= ?"
        params.append(selesai)
    sql += " ORDER BY tanggal DESC, id DESC"
    with koneksi() as conn:
        return conn.execute(sql, params).fetchall()


def ringkasan_kas_bulan(bulan=None):
    bulan = bulan or date.today().strftime("%Y-%m")
    with koneksi() as conn:
        rows = conn.execute(
            """SELECT jenis, kategori, COALESCE(SUM(jumlah), 0) AS jumlah
               FROM kas WHERE substr(tanggal, 1, 7) = ?
               GROUP BY jenis, kategori""",
            (bulan,),
        ).fetchall()
    rincian_masuk = {
        r["kategori"]: int(r["jumlah"]) for r in rows if r["jenis"] == "Masuk"
    }
    rincian_keluar = {
        r["kategori"]: int(r["jumlah"]) for r in rows if r["jenis"] == "Keluar"
    }
    masuk = sum(rincian_masuk.values())
    keluar = sum(rincian_keluar.values())
    return {
        "bulan": bulan,
        "masuk": masuk,
        "keluar": keluar,
        "laba": masuk - keluar,
        "selisih": masuk - keluar,
        "denda": rincian_masuk.get("Denda", 0),
        "kompensasi": rincian_masuk.get("Kompensasi", 0),
        "rincian_masuk": rincian_masuk,
        "rincian_keluar": rincian_keluar,
    }


def kerugian_barang():
    """Nilai kerugian dari laporan kerusakan yang tidak ditolak."""
    with koneksi() as conn:
        row = conn.execute(
            """SELECT
                   COALESCE(SUM(nilai_kompensasi), 0) AS total,
                   COALESCE(SUM(CASE WHEN jenis <> 'Hilang'
                                     THEN nilai_kompensasi ELSE 0 END), 0)
                       AS rusak,
                   COALESCE(SUM(CASE WHEN jenis = 'Hilang'
                                     THEN nilai_kompensasi ELSE 0 END), 0)
                       AS hilang,
                   COALESCE(SUM(CASE WHEN jenis = 'Rusak Ringan'
                                     THEN nilai_kompensasi ELSE 0 END), 0)
                       AS ringan,
                   COALESCE(SUM(CASE WHEN jenis = 'Rusak Sedang'
                                     THEN nilai_kompensasi ELSE 0 END), 0)
                       AS sedang,
                   COALESCE(SUM(CASE WHEN jenis = 'Rusak Berat'
                                     THEN nilai_kompensasi ELSE 0 END), 0)
                       AS berat,
                   COALESCE(SUM(CASE WHEN jenis =
                                     'Rusak Tidak Dapat Diperbaiki'
                                     THEN nilai_kompensasi ELSE 0 END), 0)
                       AS tidak_dapat,
                   SUM(CASE WHEN jenis <> 'Hilang' THEN 1 ELSE 0 END)
                       AS jml_rusak,
                   SUM(CASE WHEN jenis = 'Hilang' THEN 1 ELSE 0 END)
                       AS jml_hilang,
                   SUM(CASE WHEN jenis = 'Rusak Ringan' THEN 1 ELSE 0 END)
                       AS jml_ringan,
                   SUM(CASE WHEN jenis = 'Rusak Sedang' THEN 1 ELSE 0 END)
                       AS jml_sedang,
                   SUM(CASE WHEN jenis = 'Rusak Berat' THEN 1 ELSE 0 END)
                       AS jml_berat,
                   SUM(CASE WHEN jenis = 'Rusak Tidak Dapat Diperbaiki'
                            THEN 1 ELSE 0 END) AS jml_tidak_dapat
               FROM kerusakan
               WHERE status <> 'Ditolak' AND jenis <> 'Terlambat'""",
        ).fetchone()
    return {
        "total": int(row["total"]),
        "rusak": int(row["rusak"]),
        "hilang": int(row["hilang"]),
        "ringan": int(row["ringan"]),
        "sedang": int(row["sedang"]),
        "berat": int(row["berat"]),
        "tidak_dapat": int(row["tidak_dapat"]),
        "jml_rusak": int(row["jml_rusak"] or 0),
        "jml_hilang": int(row["jml_hilang"] or 0),
        "jml_ringan": int(row["jml_ringan"] or 0),
        "jml_sedang": int(row["jml_sedang"] or 0),
        "jml_berat": int(row["jml_berat"] or 0),
        "jml_tidak_dapat": int(row["jml_tidak_dapat"] or 0),
    }


# ---------------------------------------------------------------------------
# Dashboard dan laporan
# ---------------------------------------------------------------------------


def statistik():
    hari_ini = date.today().isoformat()
    with koneksi() as conn:
        barang = conn.execute(
            """SELECT COUNT(*) AS jenis,
                      COALESCE(SUM(jumlah_total), 0) AS total,
                      COALESCE(SUM(jumlah_tersedia), 0) AS tersedia
               FROM barang"""
        ).fetchone()
        dipinjam = conn.execute(
            """SELECT COALESCE(SUM(d.jumlah - d.jumlah_kembali), 0)
               FROM detail_peminjaman d
               JOIN peminjaman p ON p.id = d.peminjaman_id
               WHERE p.status IN ('Berjalan', 'Sebagian')"""
        ).fetchone()[0]
        berjalan = conn.execute(
            "SELECT COUNT(*) FROM peminjaman"
            " WHERE status NOT IN ('Selesai', 'Ditolak')"
        ).fetchone()[0]
        menunggu = conn.execute(
            "SELECT COUNT(*) FROM peminjaman WHERE status_pengajuan = 'Menunggu'"
        ).fetchone()[0]
        terlambat = conn.execute(
            """SELECT COUNT(*) FROM peminjaman
               WHERE status IN ('Berjalan', 'Sebagian') AND batas_kembali < ?""",
            (hari_ini,),
        ).fetchone()[0]
        return {
            "jenis_barang": barang["jenis"],
            "total_unit": barang["total"],
            "tersedia": barang["tersedia"],
            "dipinjam": dipinjam,
            "transaksi_berjalan": berjalan,
            "pengajuan_menunggu": menunggu,
            "terlambat": terlambat,
        }


def aktivitas_peminjaman(hari=30):
    mulai = (date.today() - timedelta(days=int(hari))).isoformat()
    with koneksi() as conn:
        return conn.execute(
            """SELECT tanggal_pinjam AS tanggal, COUNT(*) AS jumlah
               FROM peminjaman WHERE tanggal_pinjam >= ?
               GROUP BY tanggal_pinjam ORDER BY tanggal_pinjam""",
            (mulai,),
        ).fetchall()


def transaksi_terbaru(limit=6):
    with koneksi() as conn:
        return conn.execute(
            """SELECT p.id, p.tanggal_pinjam, p.batas_kembali, p.status,
                      p.status_pengajuan, m.nama, m.nim,
                      (SELECT COALESCE(SUM(d.jumlah), 0)
                       FROM detail_peminjaman d
                       WHERE d.peminjaman_id = p.id) AS total_barang
               FROM peminjaman p
               JOIN peminjam m ON m.id = p.peminjam_id
               ORDER BY p.id DESC LIMIT ?""",
            (int(limit),),
        ).fetchall()


def mendekati_batas(hari=3):
    hari_ini = date.today().isoformat()
    batas = (date.today() + timedelta(days=int(hari))).isoformat()
    with koneksi() as conn:
        return conn.execute(
            """SELECT p.id, p.batas_kembali, m.nama, m.nim,
                      (SELECT COALESCE(SUM(d.jumlah - d.jumlah_kembali), 0)
                       FROM detail_peminjaman d
                       WHERE d.peminjaman_id = p.id) AS sisa_barang
               FROM peminjaman p
               JOIN peminjam m ON m.id = p.peminjam_id
               WHERE p.status IN ('Berjalan', 'Sebagian')
                 AND p.batas_kembali BETWEEN ? AND ?
               ORDER BY p.batas_kembali""",
            (hari_ini, batas),
        ).fetchall()


def ringkasan_kondisi():
    with koneksi() as conn:
        return conn.execute(
            """SELECT kondisi, COUNT(*) AS jenis_barang,
                      COALESCE(SUM(jumlah_total), 0) AS unit
               FROM barang GROUP BY kondisi ORDER BY kondisi"""
        ).fetchall()


# ---------------------------------------------------------------------------
# KPI dashboard per role pemegang keputusan
# ---------------------------------------------------------------------------

PERIODE_KPI = ["Mingguan", "Bulanan", "Tahunan"]


def rentang_periode(periode="Bulanan"):
    """Rentang tanggal (mulai, selesai) untuk filter KPI dashboard."""
    akhir = date.today()
    if periode == "Mingguan":
        mulai = akhir - timedelta(days=6)
    elif periode == "Tahunan":
        mulai = date(akhir.year, 1, 1)
    else:
        mulai = date(akhir.year, akhir.month, 1)
    return mulai.isoformat(), akhir.isoformat()


def kpi_utama(mulai=None, selesai=None):
    """Empat KPI utama yang dipertahankan pada dokumen revisi.

    Omzet hanya berasal dari penerimaan layanan/peminjaman; kompensasi
    kerusakan/kehilangan ditampilkan terpisah. Laba bersih = omzet - beban
    operasional inventaris (pembelian aset baru tidak otomatis jadi beban).
    """
    if mulai is None or selesai is None:
        mulai, selesai = rentang_periode("Bulanan")

    omzet_kategori = ("Layanan Peminjaman", "Peminjaman")
    beban_kategori = (
        "Perbaikan Barang", "Pembelian Komponen", "Perawatan Inventaris",
        "Lainnya",
    )
    with koneksi() as conn:
        omzet = conn.execute(
            """SELECT COALESCE(SUM(jumlah), 0)
               FROM kas
               WHERE jenis = 'Masuk' AND kategori IN (?, ?)
                 AND tanggal BETWEEN ? AND ?""",
            (*omzet_kategori, mulai, selesai),
        ).fetchone()[0]
        beban = conn.execute(
            """SELECT COALESCE(SUM(jumlah), 0)
               FROM kas
               WHERE jenis = 'Keluar' AND kategori IN (?, ?, ?, ?)
                 AND tanggal BETWEEN ? AND ?""",
            (*beban_kategori, mulai, selesai),
        ).fetchone()[0]
        kompensasi = conn.execute(
            """SELECT COALESCE(SUM(jumlah), 0)
               FROM kas
               WHERE jenis = 'Masuk' AND kategori IN ('Kompensasi', 'Denda')
                 AND tanggal BETWEEN ? AND ?""",
            (mulai, selesai),
        ).fetchone()[0]
        aktif = conn.execute(
            """SELECT COUNT(*) FROM peminjaman
               WHERE status IN ('Berjalan', 'Sebagian', 'Terlambat')"""
        ).fetchone()[0]
        rugi = conn.execute(
            """SELECT
                   COALESCE(SUM(CASE
                       WHEN k.jenis = 'Hilang'
                       THEN COALESCE(NULLIF(b.harga_beli, 0),
                                     k.nilai_kompensasi)
                       ELSE COALESCE(NULLIF(k.estimasi_biaya, 0),
                                     k.nilai_kompensasi)
                   END), 0) AS total,
                   COALESCE(SUM(CASE
                       WHEN k.jenis <> 'Hilang'
                       THEN COALESCE(NULLIF(k.estimasi_biaya, 0),
                                     k.nilai_kompensasi)
                       ELSE 0 END), 0) AS rusak,
                   COALESCE(SUM(CASE
                       WHEN k.jenis = 'Hilang'
                       THEN COALESCE(NULLIF(b.harga_beli, 0),
                                     k.nilai_kompensasi)
                       ELSE 0 END), 0) AS hilang
               FROM kerusakan k
               JOIN barang b ON b.id = k.barang_id
                             WHERE k.tanggal BETWEEN ? AND ? AND k.status <> 'Ditolak'
                                 AND k.jenis <> 'Terlambat'""",
            (mulai, selesai),
        ).fetchone()
        omzet_rows = conn.execute(
            """SELECT tanggal, kategori, jumlah, keterangan
               FROM kas
               WHERE jenis = 'Masuk' AND kategori IN (?, ?)
                 AND tanggal BETWEEN ? AND ?
               ORDER BY tanggal DESC, id DESC""",
            (*omzet_kategori, mulai, selesai),
        ).fetchall()
        beban_rows = conn.execute(
            """SELECT tanggal, kategori, jumlah, keterangan
               FROM kas
               WHERE jenis = 'Keluar' AND kategori IN (?, ?, ?, ?)
                 AND tanggal BETWEEN ? AND ?
               ORDER BY tanggal DESC, id DESC""",
            (*beban_kategori, mulai, selesai),
        ).fetchall()
        rugi_rows = conn.execute(
            """SELECT k.id, b.nama AS nama_barang, k.jenis, k.status,
                      CASE
                        WHEN k.jenis = 'Hilang'
                        THEN COALESCE(NULLIF(b.harga_beli, 0),
                                      k.nilai_kompensasi)
                        ELSE COALESCE(NULLIF(k.estimasi_biaya, 0),
                                      k.nilai_kompensasi)
                      END AS nilai
               FROM kerusakan k
               JOIN barang b ON b.id = k.barang_id
               WHERE k.tanggal BETWEEN ? AND ? AND k.status <> 'Ditolak'
               ORDER BY k.tanggal DESC, k.id DESC""",
            (mulai, selesai),
        ).fetchall()

    omzet = int(omzet or 0)
    beban = int(beban or 0)
    return {
        "mulai": mulai,
        "selesai": selesai,
        "peminjaman_proses": int(aktif or 0),
        "omzet": omzet,
        "laba": omzet - beban,
        "beban": beban,
        "kompensasi": int(kompensasi or 0),
        "kerugian": int(rugi["total"] or 0),
        "kerugian_rusak": int(rugi["rusak"] or 0),
        "kerugian_hilang": int(rugi["hilang"] or 0),
        "rincian_omzet": omzet_rows,
        "rincian_beban": beban_rows,
        "rincian_kerugian": rugi_rows,
    }


def kpi_pemanfaatan_inventaris(mulai, selesai):
    """Tingkat pemanfaatan: unit yang dipinjam pada periode vs total unit."""
    with koneksi() as conn:
        total_unit = conn.execute(
            "SELECT COALESCE(SUM(jumlah_total), 0) FROM barang"
        ).fetchone()[0]
        dipinjam = conn.execute(
            """SELECT COALESCE(SUM(d.jumlah), 0)
               FROM detail_peminjaman d
               JOIN peminjaman p ON p.id = d.peminjaman_id
               WHERE p.tanggal_pinjam BETWEEN ? AND ?
                 AND p.status_pengajuan <> 'Ditolak'""",
            (mulai, selesai),
        ).fetchone()[0]
        transaksi = conn.execute(
            """SELECT COUNT(*) FROM peminjaman
               WHERE tanggal_pinjam BETWEEN ? AND ?
                 AND status_pengajuan <> 'Ditolak'""",
            (mulai, selesai),
        ).fetchone()[0]
    total_unit = int(total_unit or 0)
    dipinjam = int(dipinjam or 0)
    persen = (dipinjam / total_unit * 100) if total_unit else 0.0
    return {
        "total_unit": total_unit,
        "unit_dipinjam": dipinjam,
        "persen": min(persen, 100.0),
        "transaksi": int(transaksi or 0),
    }


def kpi_status_peminjaman(mulai, selesai):
    """Jumlah pengajuan berdasarkan status pada periode tertentu."""
    with koneksi() as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS total,
                      COALESCE(SUM(CASE WHEN status_pengajuan = 'Menunggu'
                                        THEN 1 ELSE 0 END), 0) AS menunggu,
                      COALESCE(SUM(CASE WHEN status_pengajuan = 'Disetujui'
                                        THEN 1 ELSE 0 END), 0) AS disetujui,
                      COALESCE(SUM(CASE WHEN status_pengajuan = 'Ditolak'
                                        THEN 1 ELSE 0 END), 0) AS ditolak,
                      COALESCE(SUM(CASE WHEN status IN ('Berjalan', 'Sebagian')
                                        THEN 1 ELSE 0 END), 0) AS dipinjam,
                      COALESCE(SUM(CASE WHEN status = 'Selesai'
                                        THEN 1 ELSE 0 END), 0) AS selesai
               FROM peminjaman
               WHERE tanggal_pinjam BETWEEN ? AND ?""",
            (mulai, selesai),
        ).fetchone()
    return {k: int(row[k] or 0) for k in row.keys()}


def kpi_kerusakan_kehilangan(mulai, selesai):
    """Jumlah dan persentase kerusakan/kehilangan pada periode tertentu."""
    with koneksi() as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS total,
                      COALESCE(SUM(CASE WHEN jenis = 'Hilang'
                                        THEN 1 ELSE 0 END), 0) AS hilang,
                      COALESCE(SUM(CASE WHEN jenis <> 'Hilang'
                                        THEN 1 ELSE 0 END), 0) AS rusak
               FROM kerusakan
                             WHERE tanggal BETWEEN ? AND ? AND status <> 'Ditolak'
                                 AND jenis <> 'Terlambat'""",
            (mulai, selesai),
        ).fetchone()
        total_unit = conn.execute(
            "SELECT COALESCE(SUM(jumlah_total), 0) FROM barang"
        ).fetchone()[0]
    total = int(row["total"] or 0)
    total_unit = int(total_unit or 0)
    persen = (total / total_unit * 100) if total_unit else 0.0
    return {
        "total": total,
        "rusak": int(row["rusak"] or 0),
        "hilang": int(row["hilang"] or 0),
        "total_unit": total_unit,
        "persen": persen,
    }


def kpi_kondisi_inventaris():
    """Ringkasan unit inventaris menurut kondisi."""
    per_kondisi = {
        row["kondisi"]: int(row["unit"] or 0) for row in ringkasan_kondisi()
    }
    total = sum(per_kondisi.values())
    baik = per_kondisi.get("Baik", 0)
    return {
        "per_kondisi": per_kondisi,
        "total_unit": total,
        "baik": baik,
        "rusak": max(total - baik - per_kondisi.get("Hilang", 0), 0),
        "hilang": per_kondisi.get("Hilang", 0),
    }


def kpi_ketersediaan_barang():
    """Ketersediaan unit: tersedia, dipinjam, dan tidak dapat dipinjam."""
    with koneksi() as conn:
        row = conn.execute(
            """SELECT COALESCE(SUM(jumlah_total), 0) AS total,
                      COALESCE(SUM(jumlah_tersedia), 0) AS tersedia
               FROM barang"""
        ).fetchone()
        dipinjam = conn.execute(
            """SELECT COALESCE(SUM(d.jumlah - d.jumlah_kembali), 0)
               FROM detail_peminjaman d
               JOIN peminjaman p ON p.id = d.peminjaman_id
               WHERE p.status IN ('Berjalan', 'Sebagian')"""
        ).fetchone()[0]
    total = int(row["total"] or 0)
    tersedia = int(row["tersedia"] or 0)
    dipinjam = int(dipinjam or 0)
    return {
        "total_unit": total,
        "tersedia": tersedia,
        "dipinjam": dipinjam,
        "tidak_tersedia": max(total - tersedia - dipinjam, 0),
    }


def kpi_barang_populer(mulai, selesai, limit=5):
    """Barang yang paling sering dipinjam pada periode tertentu."""
    with koneksi() as conn:
        return conn.execute(
            """SELECT b.kode, b.nama,
                      COALESCE(SUM(d.jumlah), 0) AS jumlah,
                      COUNT(DISTINCT p.id) AS transaksi
               FROM detail_peminjaman d
               JOIN peminjaman p ON p.id = d.peminjaman_id
               JOIN barang b ON b.id = d.barang_id
               WHERE p.tanggal_pinjam BETWEEN ? AND ?
                 AND p.status_pengajuan <> 'Ditolak'
               GROUP BY b.id, b.kode, b.nama
               ORDER BY jumlah DESC, b.nama
               LIMIT ?""",
            (mulai, selesai, int(limit)),
        ).fetchall()


def kpi_status_pemeriksaan():
    """Rincian barang yang sudah/belum diperiksa setelah pengembalian."""
    with koneksi() as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS total,
                      COALESCE(SUM(CASE WHEN jumlah_kembali > 0
                                        AND TRIM(COALESCE(kondisi_kembali, '')) <> ''
                                        THEN 1 ELSE 0 END), 0) AS sudah,
                      COALESCE(SUM(CASE WHEN jumlah_kembali < jumlah
                                        OR TRIM(COALESCE(kondisi_kembali, '')) = ''
                                        THEN 1 ELSE 0 END), 0) AS belum
               FROM detail_peminjaman"""
        ).fetchone()
        kondisi = conn.execute(
            """SELECT COALESCE(NULLIF(TRIM(kondisi_kembali), ''),
                              'Belum diperiksa') AS kondisi,
                      COUNT(*) AS jumlah
               FROM detail_peminjaman
               WHERE jumlah_kembali > 0
               GROUP BY kondisi ORDER BY jumlah DESC"""
        ).fetchall()
    return {
        "total": int(row["total"] or 0),
        "sudah": int(row["sudah"] or 0),
        "belum": int(row["belum"] or 0),
        "kondisi": kondisi,
    }


def kpi_kompensasi_belum_dibayar():
    """Kompensasi yang masih memiliki sisa kewajiban pembayaran."""
    with koneksi() as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS jumlah,
                      COALESCE(SUM(CASE WHEN nilai_kompensasi > dibayar
                                        THEN nilai_kompensasi - dibayar
                                        ELSE 0 END), 0) AS sisa
               FROM kerusakan
               WHERE status <> 'Ditolak'
                 AND nilai_kompensasi > dibayar"""
        ).fetchone()
    return {"jumlah": int(row["jumlah"] or 0), "sisa": int(row["sisa"] or 0)}


def kpi_kas(mulai, selesai):
    """Total kas masuk, keluar, dan saldo pada periode tertentu."""
    with koneksi() as conn:
        row = conn.execute(
            """SELECT COALESCE(SUM(CASE WHEN jenis = 'Masuk'
                                       THEN jumlah ELSE 0 END), 0) AS masuk,
                      COALESCE(SUM(CASE WHEN jenis = 'Keluar'
                                       THEN jumlah ELSE 0 END), 0) AS keluar
               FROM kas WHERE tanggal BETWEEN ? AND ?""",
            (mulai, selesai),
        ).fetchone()
    masuk = int(row["masuk"] or 0)
    keluar = int(row["keluar"] or 0)
    return {"masuk": masuk, "keluar": keluar, "saldo": masuk - keluar}


def laporan_inventaris():
    with koneksi() as conn:
        return conn.execute(
            """SELECT kode, nama, kategori, jumlah_total AS total,
                      jumlah_tersedia AS tersedia,
                      (jumlah_total - jumlah_tersedia) AS dipinjam,
                      kondisi, lokasi, harga_beli, harga_perbaikan, status
               FROM barang ORDER BY kode"""
        ).fetchall()


def laporan_transaksi(mulai=None, selesai=None):
    """Riwayat peminjaman sampai tingkat barang, opsional per periode."""
    sql = """
        SELECT p.id AS transaksi, m.nama AS peminjam, m.nim, m.kelas,
               b.kode, b.nama AS barang, d.jumlah,
               d.jumlah_kembali AS kembali,
               (d.jumlah - d.jumlah_kembali) AS sisa,
               d.kondisi_awal, d.kondisi_kembali,
               d.tindak_lanjut, d.denda, d.tanggal_kembali,
               p.tanggal_pinjam, p.batas_kembali, p.tujuan,
               p.petugas, p.status, p.status_pengajuan
        FROM detail_peminjaman d
        JOIN peminjaman p ON p.id = d.peminjaman_id
        JOIN peminjam m ON m.id = p.peminjam_id
        JOIN barang b ON b.id = d.barang_id
        WHERE 1 = 1
    """
    params = []
    if mulai:
        sql += " AND p.tanggal_pinjam >= ?"
        params.append(mulai)
    if selesai:
        sql += " AND p.tanggal_pinjam <= ?"
        params.append(selesai)
    sql += " ORDER BY p.id DESC, d.id"
    with koneksi() as conn:
        return conn.execute(sql, params).fetchall()


def laporan_kerusakan(mulai=None, selesai=None):
    """Laporan kerusakan/kehilangan, opsional per periode."""
    sql = """
        SELECT k.id, k.tanggal, m.nama AS peminjam, m.nim,
               b.kode, b.nama AS barang, k.jenis, k.bukti,
               k.estimasi_biaya, k.nilai_kompensasi, k.status,
               k.keterangan, k.disetujui_oleh, k.tanggal_persetujuan,
               k.dibayar, k.tanggal_bayar
        FROM kerusakan k
        JOIN peminjam m ON m.id = k.peminjam_id
        JOIN barang b ON b.id = k.barang_id
        WHERE k.jenis <> 'Terlambat'
    """
    params = []
    if mulai:
        sql += " AND k.tanggal >= ?"
        params.append(mulai)
    if selesai:
        sql += " AND k.tanggal <= ?"
        params.append(selesai)
    sql += " ORDER BY k.id DESC"
    with koneksi() as conn:
        return conn.execute(sql, params).fetchall()


def laporan_barang_dipinjam():
    """Daftar rincian barang yang masih dipinjam (belum kembali seluruhnya)."""
    with koneksi() as conn:
        return conn.execute(
            """SELECT p.id AS transaksi, m.nama AS peminjam, m.nim,
                      p.tanggal_pinjam, p.batas_kembali, p.status,
                      b.kode, b.nama AS barang, d.jumlah,
                      d.jumlah_kembali AS kembali,
                      (d.jumlah - d.jumlah_kembali) AS sisa
               FROM detail_peminjaman d
               JOIN peminjaman p ON p.id = d.peminjaman_id
               JOIN peminjam m ON m.id = p.peminjam_id
               JOIN barang b ON b.id = d.barang_id
               WHERE p.status IN ('Berjalan', 'Sebagian')
                 AND d.jumlah > d.jumlah_kembali
               ORDER BY p.batas_kembali, p.id, d.id"""
        ).fetchall()
