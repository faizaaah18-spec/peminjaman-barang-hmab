"""Aplikasi Streamlit: Sistem Peminjaman Barang HMJ Administrasi Bisnis.

Tampilan mengikuti desain sebelumnya, ditambah navigasi berbasis role,
dashboard 4 KPI, alur persetujuan, kompensasi, kas, dan audit trail.
"""

from datetime import date, timedelta

import pandas as pd
import streamlit as st

import db

st.set_page_config(
    page_title="Peminjaman Barang HMJ",
    page_icon="📦",
    layout="wide",
)


def admin_dari_secrets():
    """Ambil akun admin dari Streamlit Secrets bila tersedia."""
    try:
        return (
            str(st.secrets.get("ADMIN_USERNAME", db.USERNAME_DEFAULT)),
            str(st.secrets.get("ADMIN_PASSWORD", db.PASSWORD_DEFAULT)),
        )
    except Exception:
        return db.USERNAME_DEFAULT, db.PASSWORD_DEFAULT


db.init_db(*admin_dari_secrets())

st.markdown(
    """
    <style>
        .block-container { padding-top: 1.8rem; }
        h1, h2, h3 { color: #123c63; }
        div[data-testid="stMetric"] {
            background: #f4f7fb;
            border: 1px solid #dde6f0;
            border-radius: 10px;
            padding: 12px 16px;
        }
        .role-badge {
            display: inline-block;
            background: #123c63;
            color: white;
            border-radius: 999px;
            padding: 2px 10px;
            font-size: 0.78rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

if "flash" in st.session_state:
    pesan, ikon = st.session_state.pop("flash")
    st.success(pesan, icon=ikon)


# ---------------------------------------------------------------------------
# Pembantu tampilan
# ---------------------------------------------------------------------------


def flash(pesan, ikon="✅"):
    st.session_state["flash"] = (pesan, ikon)


def pengguna():
    return st.session_state.get("pengguna")


def boleh(aksi, tampilkan_pesan=True):
    if db.bisa(pengguna(), aksi):
        return True
    if tampilkan_pesan:
        st.error(
            "Anda tidak memiliki hak akses untuk tindakan ini. "
            "Hubungi Admin/Pengurus HMJ."
        )
    return False


def tanggal_indo(nilai):
    if not nilai:
        return "-"
    try:
        return date.fromisoformat(str(nilai)).strftime("%d-%m-%Y")
    except ValueError:
        return str(nilai)


def rupiah(nilai):
    try:
        return "Rp " + f"{int(float(nilai)):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "Rp 0"


def ke_dataframe(rows):
    return pd.DataFrame([dict(r) for r in rows])


def format_tanggal(df, kolom):
    for nama in kolom:
        if nama in df.columns:
            df[nama] = df[nama].map(tanggal_indo)
    return df


def unduh_csv(df, nama_file, key):
    st.download_button(
        "⬇️ Unduh CSV",
        df.to_csv(index=False).encode("utf-8-sig"),
        file_name=nama_file,
        mime="text/csv",
        key=key,
    )


def label_status(row):
    pengajuan = row["status_pengajuan"] if "status_pengajuan" in row.keys() else ""
    status = row["status"]
    if pengajuan == "Menunggu":
        return "Menunggu Persetujuan"
    if pengajuan == "Ditolak" or status == "Ditolak":
        return "Ditolak"
    if status == "Selesai":
        return "Selesai"
    if status in ("Berjalan", "Sebagian") and row["batas_kembali"] < date.today().isoformat():
        return "Terlambat"
    return status


def tabel_transaksi(rows, kolom_tambahan=None):
    if not rows:
        st.caption("Belum ada data.")
        return
    df = ke_dataframe(rows)
    df["Keterangan"] = df["hari_terlambat"].map(
        lambda h: f"Terlambat {h} hari" if int(h or 0) > 0 else "-"
    )
    df = df.rename(
        columns={
            "id": "ID",
            "nama": "Peminjam",
            "nim": "NIM",
            "tujuan": "Tujuan",
            "tanggal_pinjam": "Tgl Pinjam",
            "batas_kembali": "Batas Kembali",
            "total_barang": "Total Barang",
            "sisa_barang": "Sisa",
            "status_tampil": "Status",
            "petugas": "Petugas",
            "status_pengajuan": "Status Pengajuan",
        }
    )
    df = format_tanggal(df, ["Tgl Pinjam", "Batas Kembali"])
    kolom = ["ID", "Peminjam", "NIM", "Tujuan", "Tgl Pinjam",
             "Batas Kembali", "Total Barang", "Sisa", "Status",
             "Keterangan", "Petugas"]
    if kolom_tambahan:
        df = df.rename(columns=kolom_tambahan)
        kolom = ["ID", "Peminjam", "NIM", "Tujuan", "Tgl Pinjam",
                 "Batas Kembali", "Total Barang", "Sisa", "Status",
                 "Keterangan", "Status Pengajuan", "Petugas"]
    st.dataframe(df[kolom], hide_index=True)


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


def halaman_login():
    st.title("📦 Sistem Peminjaman Barang HMJ")
    st.caption("HMJ Administrasi Bisnis · Politeknik Negeri Semarang")
    st.info(
        "Masuk sesuai role Anda: **Admin/Pengurus HMJ**, **Petugas Inventaris**, "
        "**Peminjam/Mahasiswa AB**, **Ketua HMAB**, **Koordinator Inventaris**, "
        "atau **Bendahara HMAB**. Setiap role memiliki hak akses berbeda."
    )

    with st.form("form_login"):
        username = st.text_input("Username", placeholder="admin / petugas / NIM")
        password = st.text_input("Password", type="password")
        masuk = st.form_submit_button(
            "Masuk", type="primary", use_container_width=True
        )

    if masuk:
        user = db.verifikasi_login(username, password)
        if user is None:
            st.error("Username atau password salah.")
        else:
            st.session_state["pengguna"] = {
                "id": user["id"],
                "username": user["username"],
                "nama": user["nama"],
                "role": user["role"],
                "peminjam_id": user["peminjam_id"],
            }
            st.rerun()

    with st.expander("Akun contoh untuk pengujian"):
        st.markdown(
            """
            | Role | Username | Password |
            |---|---|---|
            | Admin/Pengurus | `admin` | `admin123` |
            | Petugas Inventaris | `petugas` | `petugas123` |
            | Peminjam | `3.51.25.1.01` atau `peminjam` | `peminjam123` |
            | Ketua HMAB | `ketua` | `ketua123` |
            | Koordinator Inventaris | `koordinator` | `koordinator123` |
            | Bendahara HMAB | `bendahara` | `bendahara123` |

            Akun Admin dapat diganti melalui Streamlit Secrets
            (`ADMIN_USERNAME` / `ADMIN_PASSWORD`).
            """
        )


if pengguna() is None:
    halaman_login()
    st.stop()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


def dashboard_peminjam(user):
    st.header("🏠 Dashboard Saya")
    st.caption(
        f"Selamat datang, {user['nama']}. Ringkasan peminjaman milik Anda."
    )
    loans = db.list_peminjaman(pengguna=user)
    aktif = [l for l in loans if l["status_tampil"] in
             ("Berjalan", "Sebagian", "Terlambat")]
    menunggu = [l for l in loans if l["status_tampil"] == "Menunggu Persetujuan"]
    terlambat = [l for l in loans if l["status_tampil"] == "Terlambat"]

    st.subheader("1. Ringkasan Saya")
    kolom = st.columns(4)
    kolom[0].metric("Pengajuan Menunggu", len(menunggu))
    kolom[1].metric("Sedang Dipinjam", len(aktif))
    kolom[2].metric("Terlambat", len(terlambat))
    kolom[3].metric("Total Riwayat", len(loans))

    if terlambat:
        st.warning("⚠️ Anda memiliki transaksi yang melewati batas pengembalian.")
    else:
        st.info("✅ Tidak ada keterlambatan pada peminjaman Anda.")

    st.divider()
    st.subheader("2. Peminjaman Aktif Saya")
    tabel_transaksi(aktif)
    if aktif:
        perlu = [l for l in aktif if int(l["permintaan_kembali"] or 0) == 0]
        sudah = [l for l in aktif if int(l["permintaan_kembali"] or 0) == 1]
        if sudah:
            st.success(
                f"📤 {len(sudah)} peminjaman sudah diajukan pengembaliannya. "
                "Tunggu petugas memproses saat barang diserahkan."
            )
        if perlu:
            st.warning(
                f"Ada {len(perlu)} peminjaman aktif yang belum diajukan "
                "pengembaliannya."
            )
            for loan in perlu:
                label = (
                    f"Ajukan Pengembalian #{loan['id']} — "
                    f"{tanggal_indo(loan['tanggal_pinjam'])} "
                    f"(batas {tanggal_indo(loan['batas_kembali'])})"
                )
                if st.button(label, key=f"dash_kembali_{loan['id']}"):
                    try:
                        db.ajukan_pengembalian(loan["id"], pengguna=user)
                        flash(
                            f"Permintaan pengembalian transaksi #{loan['id']} "
                            "berhasil dikirim."
                        )
                        st.rerun()
                    except (ValueError, PermissionError) as e:
                        st.error(str(e))

    st.divider()
    st.subheader("3. Status Pengajuan Terbaru")
    tabel_transaksi(loans[:5])

    st.divider()
    st.subheader("4. Barang Tersedia")
    rows = [b for b in db.list_barang() if b["jumlah_tersedia"] > 0]
    if not rows:
        st.caption("Belum ada barang dengan stok tersedia.")
    else:
        df = ke_dataframe(rows)[["kode", "nama", "kategori", "jumlah_tersedia",
                                 "kondisi", "lokasi", "status"]]
        df = df.rename(columns={
            "kode": "Kode", "nama": "Nama Barang", "kategori": "Kategori",
            "jumlah_tersedia": "Tersedia", "kondisi": "Kondisi",
            "lokasi": "Lokasi", "status": "Status",
        })
        st.dataframe(df, hide_index=True)


def pilih_periode(kunci, label="Periode KPI"):
    periode = st.radio(
        label, db.PERIODE_KPI, horizontal=True, index=1, key=kunci,
    )
    mulai, selesai = db.rentang_periode(periode)
    st.caption(
        f"Periode: **{tanggal_indo(mulai)}** s.d. **{tanggal_indo(selesai)}**"
    )
    return periode, mulai, selesai


def dashboard_ketua(user):
    st.header("🏠 Dashboard Ketua HMAB")
    st.caption(
        f"Selamat datang, {user['nama']}. Ringkasan strategis pemanfaatan "
        "inventaris dan layanan peminjaman."
    )
    _, mulai, selesai = pilih_periode("periode_ketua")

    pakai = db.kpi_pemanfaatan_inventaris(mulai, selesai)
    status = db.kpi_status_peminjaman(mulai, selesai)
    rusak = db.kpi_kerusakan_kehilangan(mulai, selesai)
    kondisi = db.kpi_kondisi_inventaris()

    st.subheader("Indikator Kinerja Utama")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Tingkat Pemanfaatan Inventaris", f"{pakai['persen']:.1f}%")
    k1.caption(
        f"{pakai['unit_dipinjam']} dari {pakai['total_unit']} unit · "
        f"{pakai['transaksi']} transaksi"
    )
    k2.metric("Total Pengajuan Peminjaman", status["total"])
    k2.caption(
        f"Menunggu {status['menunggu']} · Disetujui {status['disetujui']} · "
        f"Dipinjam {status['dipinjam']} · Selesai {status['selesai']} · "
        f"Ditolak {status['ditolak']}"
    )
    k3.metric("Tingkat Kerusakan & Kehilangan", f"{rusak['persen']:.1f}%")
    k3.caption(
        f"{rusak['total']} kasus · Rusak {rusak['rusak']} · "
        f"Hilang {rusak['hilang']}"
    )
    k4.metric("Kondisi Inventaris Baik", f"{kondisi['baik']} unit")
    k4.caption(
        f"Rusak {kondisi['rusak']} · Hilang {kondisi['hilang']} · "
        f"Total {kondisi['total_unit']} unit"
    )

    st.divider()
    st.subheader("Rincian Status Peminjaman")
    df_status = pd.DataFrame([
        {"Status": "Menunggu Persetujuan", "Jumlah": status["menunggu"]},
        {"Status": "Disetujui", "Jumlah": status["disetujui"]},
        {"Status": "Sedang Dipinjam", "Jumlah": status["dipinjam"]},
        {"Status": "Selesai", "Jumlah": status["selesai"]},
        {"Status": "Ditolak", "Jumlah": status["ditolak"]},
        {"Status": "Total Pengajuan", "Jumlah": status["total"]},
    ])
    st.dataframe(df_status, hide_index=True)

    st.subheader("Rincian Kondisi Inventaris")
    rows = db.ringkasan_kondisi()
    if not rows:
        st.caption("Belum ada data inventaris.")
    else:
        df = ke_dataframe(rows).rename(columns={
            "kondisi": "Kondisi", "jenis_barang": "Jenis Barang",
            "unit": "Unit",
        })
        st.dataframe(df, hide_index=True)


def dashboard_koordinator(user):
    st.header("🏠 Dashboard Koordinator Inventaris")
    st.caption(
        f"Selamat datang, {user['nama']}. Ringkasan operasional stok, "
        "peminjaman, dan pemeriksaan barang."
    )
    _, mulai, selesai = pilih_periode("periode_koordinator")

    sedia = db.kpi_ketersediaan_barang()
    populer = db.kpi_barang_populer(mulai, selesai, limit=5)
    telat = db.list_peminjaman(["Terlambat"], pengguna=user)
    periksa = db.kpi_status_pemeriksaan()

    st.subheader("Indikator Kinerja Utama")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Ketersediaan Barang", f"{sedia['tersedia']} unit")
    k1.caption(
        f"Dipinjam {sedia['dipinjam']} · Tidak tersedia "
        f"{sedia['tidak_tersedia']} · Total {sedia['total_unit']} unit"
    )
    if populer:
        puncak = populer[0]
        k2.metric("Barang Paling Sering Dipinjam", puncak["nama"])
        k2.caption(
            f"{puncak['jumlah']} unit · {puncak['transaksi']} transaksi"
        )
    else:
        k2.metric("Barang Paling Sering Dipinjam", "-")
        k2.caption("Belum ada data pada periode ini.")
    k3.metric("Pengembalian Terlambat", len(telat))
    k3.caption(
        "Perlu tindak lanjut" if telat else "Tidak ada keterlambatan"
    )
    k4.metric("Status Pemeriksaan Barang", periksa["sudah"])
    k4.caption(
        f"Belum diperiksa {periksa['belum']} · Total "
        f"{periksa['total']} rincian"
    )

    st.divider()
    st.subheader("Barang Paling Sering Dipinjam")
    if not populer:
        st.caption("Belum ada peminjaman pada periode ini.")
    else:
        df = ke_dataframe(populer).rename(columns={
            "kode": "Kode", "nama": "Nama Barang", "jumlah": "Unit Dipinjam",
            "transaksi": "Jumlah Transaksi",
        })
        st.dataframe(df, hide_index=True)

    st.subheader("Pengembalian Terlambat")
    if not telat:
        st.success("✅ Tidak ada pengembalian yang terlambat.")
    else:
        df = ke_dataframe(telat)[[
            "id", "nama", "nim", "batas_kembali", "hari_terlambat",
        ]].rename(columns={
            "id": "ID", "nama": "Peminjam", "nim": "NIM",
            "batas_kembali": "Batas Kembali",
            "hari_terlambat": "Hari Terlambat",
        })
        df = format_tanggal(df, ["Batas Kembali"])
        st.dataframe(df, hide_index=True)

    st.subheader("Status Pemeriksaan Barang")
    rows = periksa["kondisi"]
    if not rows:
        st.caption("Belum ada barang yang diperiksa setelah pengembalian.")
    else:
        df = ke_dataframe(rows).rename(columns={
            "kondisi": "Kondisi Setelah Kembali", "jumlah": "Rincian Barang",
        })
        st.dataframe(df, hide_index=True)

    st.subheader("Ketersediaan Stok")
    barang = db.list_barang()
    if not barang:
        st.caption("Belum ada data barang.")
    else:
        df = ke_dataframe(barang)[[
            "kode", "nama", "kategori", "jumlah_total", "jumlah_tersedia",
            "kondisi", "status",
        ]].rename(columns={
            "kode": "Kode", "nama": "Nama Barang", "kategori": "Kategori",
            "jumlah_total": "Total", "jumlah_tersedia": "Tersedia",
            "kondisi": "Kondisi", "status": "Status",
        })
        st.dataframe(df, hide_index=True)


def dashboard_bendahara(user):
    st.header("🏠 Dashboard Bendahara HMAB")
    st.caption(
        f"Selamat datang, {user['nama']}. Ringkasan arus kas dan "
        "kompensasi inventaris."
    )
    _, mulai, selesai = pilih_periode("periode_bendahara")

    kas = db.kpi_kas(mulai, selesai)
    komp = db.kpi_kompensasi_belum_dibayar()

    st.subheader("Indikator Kinerja Utama")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Kas Masuk", rupiah(kas["masuk"]))
    k1.caption("Penerimaan pada periode ini")
    k2.metric("Total Kas Keluar", rupiah(kas["keluar"]))
    k2.caption("Pengeluaran pada periode ini")
    k3.metric("Kompensasi Belum Dibayar", rupiah(komp["sisa"]))
    k3.caption(f"{komp['jumlah']} kasus masih memiliki sisa")
    k4.metric("Ringkasan Saldo Kas", rupiah(kas["saldo"]))
    k4.caption("Kas masuk - kas keluar")

    st.divider()
    st.subheader("Arus Kas Periode Ini")
    rows = db.list_kas(pengguna=user, mulai=mulai, selesai=selesai)
    if not rows:
        st.caption("Belum ada pencatatan kas pada periode ini.")
    else:
        df = ke_dataframe(rows).rename(columns={
            "id": "ID", "tanggal": "Tanggal", "jenis": "Jenis",
            "kategori": "Kategori", "jumlah": "Jumlah",
            "keterangan": "Keterangan", "petugas": "Petugas",
        })
        df["Jumlah"] = df["Jumlah"].map(rupiah)
        df = format_tanggal(df, ["Tanggal"])
        st.dataframe(
            df[["ID", "Tanggal", "Jenis", "Kategori", "Jumlah",
                "Keterangan", "Petugas"]],
            hide_index=True,
        )


def halaman_dashboard():
    if not boleh("lihat_dashboard"):
        return
    user = pengguna()
    if user["role"] == db.ROLE_PEMINJAM:
        dashboard_peminjam(user)
        return
    if user["role"] == db.ROLE_KETUA:
        dashboard_ketua(user)
        return
    if user["role"] == db.ROLE_KOORDINATOR:
        dashboard_koordinator(user)
        return
    if user["role"] == db.ROLE_BENDAHARA:
        dashboard_bendahara(user)
        return

    st.header("🏠 Dashboard")
    st.caption(
        "Urutan informasi: ringkasan KPI → perlu tindakan → aktivitas → "
        "inventaris → keuangan."
    )

    s = db.statistik()
    keu = db.ringkasan_kas_bulan()
    rugi = db.kerugian_barang()

    with st.expander("ℹ️ Cara membaca dashboard"):
        st.markdown(
            """
            1. **Ringkasan Utama** — 4 KPI utama: peminjaman dalam proses,
               omzet & laba bersih bulan ini, serta kerugian barang rusak/hilang.
            2. **Perlu Tindakan** — pengajuan yang menunggu persetujuan,
               transaksi terlambat, dan transaksi yang mendekati batas.
            3. **Aktivitas Peminjaman** — grafik 30 hari dan transaksi terbaru.
            4. **Kondisi & Stok Inventaris** — kondisi barang dan stok tersedia.
            5. **Keuangan Bulan Ini** — kas masuk, kas keluar, dan selisih bersih.
            """
        )

    # 1. Ringkasan utama ---------------------------------------------------
    st.subheader("1. Ringkasan Utama")
    kolom = st.columns(4)
    kolom[0].metric(
        "Peminjaman dalam Proses", s["transaksi_berjalan"],
        help="Transaksi yang belum selesai (termasuk menunggu persetujuan).",
    )
    with kolom[1]:
        st.metric("Omzet Bulan Ini", rupiah(keu["masuk"]))
        st.caption(f"Laba bersih: **{rupiah(keu['laba'])}**")
    with kolom[2]:
        st.metric("Kerugian Barang Rusak", rupiah(rugi["rusak"]))
        st.caption(f"{rugi['jml_rusak']} laporan kerusakan")
    with kolom[3]:
        st.metric("Kerugian Barang Hilang", rupiah(rugi["hilang"]))
        st.caption(f"{rugi['jml_hilang']} laporan kehilangan")

    # 2. Perlu tindakan ----------------------------------------------------
    st.divider()
    st.subheader("2. Perlu Tindakan")
    menunggu_rows = db.list_pengajuan(["Menunggu Persetujuan"], pengguna=user)
    telat = db.list_peminjaman(["Terlambat"], pengguna=user)
    dekat = db.mendekati_batas(3)

    k1, k2, k3 = st.columns(3)
    k1.metric("Menunggu Persetujuan", len(menunggu_rows))
    k2.metric("Terlambat", len(telat))
    k3.metric("Mendekati Batas (≤ 3 hari)", len(dekat))

    if menunggu_rows:
        st.warning(
            f"📥 Ada **{len(menunggu_rows)} pengajuan** yang menunggu "
            "persetujuan Admin/Pengurus."
        )
    if telat:
        st.warning(
            f"⚠️ Ada **{len(telat)} transaksi** yang melewati batas waktu "
            "pengembalian. Segera tindak lanjuti."
        )
    else:
        st.success("✅ Tidak ada transaksi yang terlambat.")
    if dekat:
        st.info(
            f"⏰ Ada **{len(dekat)} transaksi** yang mendekati batas "
            "pengembalian (≤ 3 hari)."
        )

    tab_menunggu, tab_telat, tab_dekat = st.tabs([
        f"⏳ Menunggu Persetujuan ({len(menunggu_rows)})",
        f"⚠️ Terlambat ({len(telat)})",
        f"⏰ Mendekati Batas ({len(dekat)})",
    ])
    with tab_menunggu:
        if not menunggu_rows:
            st.caption("Tidak ada pengajuan yang menunggu persetujuan.")
        else:
            tabel_transaksi(menunggu_rows)
    with tab_telat:
        if not telat:
            st.caption("Tidak ada keterlambatan.")
        else:
            df = ke_dataframe(telat)[["id", "nama", "nim", "batas_kembali",
                                      "hari_terlambat"]]
            df = df.rename(columns={
                "id": "ID", "nama": "Peminjam", "nim": "NIM",
                "batas_kembali": "Batas Kembali",
                "hari_terlambat": "Hari Terlambat",
            })
            df = format_tanggal(df, ["Batas Kembali"])
            st.dataframe(df, hide_index=True)
    with tab_dekat:
        if not dekat:
            st.caption("Tidak ada transaksi yang mendekati batas.")
        else:
            df = ke_dataframe(dekat).rename(columns={
                "id": "ID", "batas_kembali": "Batas Kembali",
                "nama": "Peminjam", "nim": "NIM", "sisa_barang": "Sisa",
            })
            df = format_tanggal(df, ["Batas Kembali"])
            st.dataframe(df, hide_index=True)

    # 3. Aktivitas peminjaman ---------------------------------------------
    st.divider()
    st.subheader("3. Aktivitas Peminjaman")
    st.markdown("**Grafik 30 Hari Terakhir**")
    aktivitas = db.aktivitas_peminjaman(30)
    if not aktivitas:
        st.caption("Belum ada aktivitas peminjaman dalam 30 hari terakhir.")
    else:
        df_akt = ke_dataframe(aktivitas).set_index("tanggal")
        st.bar_chart(df_akt)

    st.markdown("**Transaksi Terbaru**")
    terbaru = db.transaksi_terbaru(6)
    if not terbaru:
        st.caption("Belum ada transaksi.")
    else:
        df = ke_dataframe(terbaru)
        df["Status"] = df.apply(
            lambda r: "Menunggu Persetujuan"
            if r["status_pengajuan"] == "Menunggu"
            else ("Ditolak" if r["status_pengajuan"] == "Ditolak" else r["status"]),
            axis=1,
        )
        df = df.rename(columns={
            "id": "ID", "tanggal_pinjam": "Tgl Pinjam",
            "batas_kembali": "Batas Kembali", "nama": "Peminjam",
            "nim": "NIM", "total_barang": "Total Barang",
        })
        df = format_tanggal(df, ["Tgl Pinjam", "Batas Kembali"])
        st.dataframe(
            df[["ID", "Peminjam", "NIM", "Tgl Pinjam", "Batas Kembali",
                "Total Barang", "Status"]],
            hide_index=True,
        )

    # 4. Inventaris --------------------------------------------------------
    st.divider()
    st.subheader("4. Kondisi & Stok Inventaris")
    st.markdown("**Ringkasan Kondisi**")
    kondisi = db.ringkasan_kondisi()
    if not kondisi:
        st.caption("Belum ada data inventaris.")
    else:
        df_kondisi = ke_dataframe(kondisi).rename(
            columns={"kondisi": "Kondisi", "jenis_barang": "Jenis Barang",
                     "unit": "Unit"}
        )
        kiri, kanan = st.columns([1, 1])
        with kiri:
            st.bar_chart(df_kondisi.set_index("Kondisi")["Unit"])
        with kanan:
            st.dataframe(df_kondisi, hide_index=True)

    st.markdown("**Stok Barang**")
    barang = db.list_barang()
    if not barang:
        st.caption("Belum ada data barang.")
    else:
        df = ke_dataframe(barang)[["kode", "nama", "kategori", "jumlah_total",
                                   "jumlah_tersedia", "kondisi", "status"]]
        df = df.rename(columns={
            "kode": "Kode", "nama": "Nama Barang", "kategori": "Kategori",
            "jumlah_total": "Total", "jumlah_tersedia": "Tersedia",
            "kondisi": "Kondisi", "status": "Status",
        })
        st.dataframe(df, hide_index=True)

    # 5. Keuangan ----------------------------------------------------------
    if db.bisa(user, "lihat_laporan"):
        st.divider()
        st.subheader("5. Keuangan Bulan Ini")
        c1, c2, c3 = st.columns(3)
        c1.metric("Kas Masuk", rupiah(keu["masuk"]))
        c2.metric("Kas Keluar", rupiah(keu["keluar"]))
        c3.metric("Selisih Bersih", rupiah(keu["selisih"]))
        st.caption(
            "Rumus: **Selisih Bersih Kas = Total Kas Masuk - Total Kas Keluar**."
        )
        kas_bulan_ini = db.list_kas(bulan=keu["bulan"], pengguna=user)
        if not kas_bulan_ini:
            st.caption("Belum ada pencatatan uang masuk/keluar bulan ini.")
        else:
            df_kas = ke_dataframe(kas_bulan_ini)
            harian = df_kas.groupby(
                ["tanggal", "jenis"]
            )["jumlah"].sum().unstack(fill_value=0)
            st.bar_chart(harian)


# ---------------------------------------------------------------------------
# Data barang
# ---------------------------------------------------------------------------


def halaman_barang():
    if not boleh("lihat_barang"):
        return
    user = pengguna()
    st.header("📦 Data Barang")
    st.caption("Ketersediaan, kondisi, lokasi, harga, dan stok inventaris.")

    tab_labels = ["📋 Daftar Barang"]
    if db.bisa(user, "tambah_barang"):
        tab_labels.append("➕ Tambah Barang")
    if db.bisa(user, "ubah_barang"):
        tab_labels.append("✏️ Ubah / Stok / Hapus")
    tabs = st.tabs(tab_labels)
    tab_daftar = tabs[0]

    with tab_daftar:
        cari = st.text_input(
            "Cari barang", placeholder="Kode, nama, kategori, lokasi, atau status...",
            key="cari_barang",
        )
        rows = db.list_barang(cari)
        if not rows:
            st.info("Barang tidak ditemukan.")
        else:
            df = ke_dataframe(rows)
            df = df.rename(
                columns={
                    "kode": "Kode", "nama": "Nama Barang", "kategori": "Kategori",
                    "jumlah_total": "Total", "jumlah_tersedia": "Tersedia",
                    "kondisi": "Kondisi", "lokasi": "Lokasi", "status": "Status",
                    "harga_beli": "Harga Beli",
                    "harga_perbaikan": "Biaya Perbaikan",
                }
            )
            kolom = ["Kode", "Nama Barang", "Kategori", "Total", "Tersedia",
                     "Kondisi", "Lokasi", "Status"]
            if user["role"] != db.ROLE_PEMINJAM:
                df["Harga Beli"] = df["Harga Beli"].map(rupiah)
                df["Biaya Perbaikan"] = df["Biaya Perbaikan"].map(rupiah)
                kolom += ["Harga Beli", "Biaya Perbaikan"]
            st.dataframe(df[kolom], hide_index=True)
            unduh_csv(df[kolom], "data_barang.csv", "unduh_barang")

    posisi = 1
    if db.bisa(user, "tambah_barang"):
        with tabs[posisi]:
            with st.form("form_tambah_barang", clear_on_submit=True):
                kode = st.text_input("Kode Barang *", placeholder="Contoh: BRG-011")
                nama = st.text_input("Nama Barang *", placeholder="Contoh: Proyektor Mini")
                kategori = st.text_input("Kategori *", value="Elektronik")
                c1, c2 = st.columns(2)
                jumlah = c1.number_input("Jumlah Total *", min_value=1, value=1, step=1)
                kondisi = c2.selectbox("Kondisi *", db.KONDISI_BARANG)
                lokasi = st.text_input("Lokasi Penyimpanan *", value="Gudang HMJ")
                c3, c4 = st.columns(2)
                harga_beli = c3.number_input(
                    "Harga Beli Barang Baru (Rp)", min_value=0, value=0, step=50000
                )
                harga_perbaikan = c4.number_input(
                    "Biaya Perbaikan (Rp)", min_value=0, value=0, step=25000
                )
                if st.form_submit_button("Simpan Barang", type="primary"):
                    if not kode.strip() or not nama.strip() or not kategori.strip():
                        st.error("Kode, nama, dan kategori barang wajib diisi.")
                    elif not lokasi.strip():
                        st.error("Lokasi penyimpanan wajib diisi.")
                    else:
                        try:
                            db.tambah_barang(
                                kode, nama, kategori, jumlah, kondisi, lokasi,
                                harga_beli, harga_perbaikan, pengguna=user,
                            )
                            flash(f"Barang '{nama.strip()}' berhasil ditambahkan.")
                            st.rerun()
                        except (ValueError, PermissionError) as e:
                            st.error(str(e))
        posisi += 1

    if db.bisa(user, "ubah_barang"):
        with tabs[posisi]:
            rows = db.list_barang()
            if not rows:
                st.info("Belum ada data barang.")
                return
            opsi = {b["id"]: f'{b["kode"]} — {b["nama"]}' for b in rows}
            pilihan = st.selectbox(
                "Pilih barang", list(opsi), format_func=lambda i: opsi[i],
                key="ubah_barang_pilih",
            )
            barang = db.get_barang(pilihan)

            with st.form("form_ubah_barang"):
                kode = st.text_input("Kode Barang *", value=barang["kode"])
                nama = st.text_input("Nama Barang *", value=barang["nama"])
                kategori = st.text_input("Kategori *", value=barang["kategori"])
                c1, c2 = st.columns(2)
                jumlah = c1.number_input(
                    "Jumlah Total *", min_value=1,
                    value=int(barang["jumlah_total"]), step=1,
                )
                kondisi = c2.selectbox(
                    "Kondisi *", db.KONDISI_BARANG,
                    index=db.KONDISI_BARANG.index(barang["kondisi"])
                    if barang["kondisi"] in db.KONDISI_BARANG else 0,
                )
                lokasi = st.text_input("Lokasi Penyimpanan *", value=barang["lokasi"])
                c3, c4 = st.columns(2)
                harga_beli = c3.number_input(
                    "Harga Beli Barang Baru (Rp)", min_value=0,
                    value=int(barang["harga_beli"] or 0), step=50000,
                )
                harga_perbaikan = c4.number_input(
                    "Biaya Perbaikan (Rp)", min_value=0,
                    value=int(barang["harga_perbaikan"] or 0), step=25000,
                )
                if st.form_submit_button("Simpan Perubahan", type="primary"):
                    if not kode.strip() or not nama.strip() or not kategori.strip():
                        st.error("Kode, nama, dan kategori barang wajib diisi.")
                    else:
                        try:
                            db.ubah_barang(
                                pilihan, kode, nama, kategori, jumlah, kondisi,
                                lokasi, harga_beli, harga_perbaikan, pengguna=user,
                            )
                            flash(f"Barang '{nama.strip()}' berhasil diperbarui.")
                            st.rerun()
                        except (ValueError, PermissionError) as e:
                            st.error(str(e))

            if db.bisa(user, "update_stok"):
                st.divider()
                st.markdown("**Perbarui stok cepat**")
                with st.form("form_stok"):
                    stok = st.number_input(
                        "Stok tersedia (unit)", min_value=0,
                        max_value=int(barang["jumlah_total"]),
                        value=int(barang["jumlah_tersedia"]), step=1,
                    )
                    if st.form_submit_button("Simpan Stok"):
                        try:
                            db.perbarui_stok(pilihan, stok, pengguna=user)
                            flash("Stok berhasil diperbarui.")
                            st.rerun()
                        except (ValueError, PermissionError) as e:
                            st.error(str(e))

            if db.bisa(user, "hapus_barang"):
                st.divider()
                st.markdown("**Hapus barang**")
                st.caption("Barang yang sudah dipakai dalam transaksi tidak dapat dihapus.")
                konfirmasi = st.checkbox(
                    f"Ya, hapus {barang['kode']} — {barang['nama']}",
                    key="konfirmasi_hapus_barang",
                )
                if st.button("Hapus Barang", disabled=not konfirmasi,
                             key="tombol_hapus_barang"):
                    try:
                        db.hapus_barang(pilihan, pengguna=user)
                        flash(f"Barang '{barang['nama']}' berhasil dihapus.")
                        st.rerun()
                    except (ValueError, PermissionError) as e:
                        st.error(str(e))


# ---------------------------------------------------------------------------
# Data peminjam
# ---------------------------------------------------------------------------


def halaman_peminjam():
    if not boleh("lihat_peminjam"):
        return
    user = pengguna()
    st.header("👥 Data Peminjam")
    st.caption("Identitas mahasiswa yang mengajukan peminjaman barang HMJ.")

    tab_labels = ["📋 Daftar Peminjam"]
    if db.bisa(user, "kelola_peminjam"):
        tab_labels.append("➕ Tambah Peminjam")
    if db.bisa(user, "kelola_peminjam"):
        tab_labels.append("✏️ Ubah / Hapus")
    tabs = st.tabs(tab_labels)

    with tabs[0]:
        cari = st.text_input(
            "Cari peminjam", placeholder="Nama, NIM, kelas, atau kontak...",
            key="cari_peminjam",
        )
        rows = db.list_peminjam(cari, pengguna=user)
        if not rows:
            st.info("Peminjam tidak ditemukan.")
        else:
            df = ke_dataframe(rows)[
                ["nama", "nim", "kelas", "kontak", "akun_username"]
            ]
            df["akun_username"] = df["akun_username"].fillna("–")
            df = df.rename(columns={
                "nama": "Nama", "nim": "NIM", "kelas": "Kelas / Prodi",
                "kontak": "Kontak", "akun_username": "Akun Login",
            })
            st.dataframe(df, hide_index=True)
            unduh_csv(df, "data_peminjam.csv", "unduh_peminjam")
            st.caption(
                "Setiap peminjam memiliki akun login sendiri dengan "
                "**username = NIM**. Password awal dapat diubah Admin di "
                "menu **Akun & Role** atau pada tab **Ubah / Hapus**."
            )

    posisi = 1
    if db.bisa(user, "kelola_peminjam"):
        with tabs[posisi]:
            with st.form("form_tambah_peminjam", clear_on_submit=True):
                nama = st.text_input("Nama Lengkap *")
                c1, c2 = st.columns(2)
                nim = c1.text_input("NIM *", placeholder="3.51.25.1.xx")
                kelas = c2.text_input("Kelas / Program Studi *", placeholder="AB 1A")
                kontak = st.text_input("Kontak *", placeholder="No. HP / WhatsApp")
                password = st.text_input(
                    "Password Akun Login *", value=db.PEMINJAM_PASSWORD,
                    type="password",
                    help="Username akun otomatis memakai NIM. "
                         "Password minimal 6 karakter.",
                )
                st.caption(
                    "Akun login Peminjam dibuat otomatis: "
                    f"**username = NIM**, password sesuai kolom di atas."
                )
                if st.form_submit_button("Simpan Peminjam", type="primary"):
                    if not all(x.strip() for x in [nama, nim, kelas, kontak]):
                        st.error("Semua kolom bertanda * wajib diisi.")
                    else:
                        try:
                            db.tambah_peminjam(
                                nama, nim, kelas, kontak,
                                password=password, pengguna=user,
                            )
                            flash(
                                f"Peminjam '{nama.strip()}' berhasil ditambahkan "
                                f"beserta akun login. Username: **{nim.strip()}** · "
                                f"Password: **{password}**"
                            )
                            st.rerun()
                        except (ValueError, PermissionError) as e:
                            st.error(str(e))
        posisi += 1

    if db.bisa(user, "kelola_peminjam"):
        with tabs[posisi]:
            rows = db.list_peminjam(pengguna=user)
            if not rows:
                st.info("Belum ada data peminjam.")
                return
            opsi = {p["id"]: f'{p["nama"]} — {p["nim"]}' for p in rows}
            pilihan = st.selectbox(
                "Pilih peminjam", list(opsi), format_func=lambda i: opsi[i],
                key="ubah_peminjam_pilih",
            )
            data = next(p for p in rows if p["id"] == pilihan)
            st.caption(
                f"Akun login: **{data['akun_username'] or '–'}** · "
                "username otomatis mengikuti NIM."
            )
            with st.form("form_ubah_peminjam"):
                nama = st.text_input("Nama Lengkap *", value=data["nama"])
                c1, c2 = st.columns(2)
                nim = c1.text_input("NIM *", value=data["nim"])
                kelas = c2.text_input("Kelas / Program Studi *", value=data["kelas"])
                kontak = st.text_input("Kontak *", value=data["kontak"])
                password = st.text_input(
                    "Password baru (opsional)", value="", type="password",
                    help="Biarkan kosong jika tidak ingin mengganti password. "
                         "Minimal 6 karakter.",
                )
                if st.form_submit_button("Simpan Perubahan", type="primary"):
                    if not all(x.strip() for x in [nama, nim, kelas, kontak]):
                        st.error("Semua kolom bertanda * wajib diisi.")
                    elif password and len(password) < 6:
                        st.error("Password minimal 6 karakter.")
                    else:
                        try:
                            db.ubah_peminjam(
                                pilihan, nama, nim, kelas, kontak,
                                pengguna=user, password=password or None,
                            )
                            flash(
                                f"Data peminjam '{nama.strip()}' berhasil "
                                "diperbarui. Username akun: "
                                f"**{nim.strip().lower()}**."
                            )
                            st.rerun()
                        except (ValueError, PermissionError) as e:
                            st.error(str(e))

            if db.bisa(user, "hapus_peminjam"):
                st.divider()
                st.markdown("**Hapus peminjam**")
                konfirmasi = st.checkbox(
                    f"Ya, hapus {data['nama']}", key="konfirmasi_hapus_peminjam"
                )
                if st.button("Hapus Peminjam", disabled=not konfirmasi,
                             key="tombol_hapus_peminjam"):
                    try:
                        db.hapus_peminjam(pilihan, pengguna=user)
                        flash(f"Peminjam '{data['nama']}' berhasil dihapus.")
                        st.rerun()
                    except (ValueError, PermissionError) as e:
                        st.error(str(e))


# ---------------------------------------------------------------------------
# Pengajuan peminjaman
# ---------------------------------------------------------------------------


def halaman_ajukan():
    user = pengguna()
    mencatat = user["role"] != db.ROLE_PEMINJAM
    izin = "catat_peminjaman" if mencatat else "ajukan_peminjaman"
    if not boleh(izin):
        return
    st.header("📝 Catat Peminjaman" if mencatat else "📝 Ajukan Peminjaman")
    if mencatat:
        st.caption(
            "Catat peminjaman atas nama peminjam. Stok baru dipotong setelah "
            "pengajuan disetujui Admin/Pengurus atau Petugas sesuai penugasan "
            "dan barang diserahkan Petugas."
        )
    else:
        st.caption(
            "Satu pengajuan dapat memuat beberapa barang. Stok baru dipotong "
            "setelah pengajuan disetujui Admin/Pengurus atau Petugas sesuai "
            "penugasan dan barang diserahkan Petugas."
        )

    if user["role"] == db.ROLE_PEMINJAM:
        data_peminjam = db.get_peminjam(user["peminjam_id"])
        if data_peminjam is None:
            st.error("Akun Anda belum terhubung ke data peminjam. Hubungi Admin.")
            return
        pilihan_peminjam = data_peminjam["id"]
        st.info(
            f"Peminjam: **{data_peminjam['nama']}** · {data_peminjam['nim']} "
            f"· {data_peminjam['kelas']}"
        )
    else:
        daftar_peminjam = db.list_peminjam(pengguna=user)
        if not daftar_peminjam:
            st.warning("Belum ada data peminjam. Tambahkan di menu Data Peminjam.")
            return
        opsi_peminjam = {
            p["id"]: f'{p["nama"]} — {p["nim"]} ({p["kelas"]})'
            for p in daftar_peminjam
        }
        pilihan_peminjam = st.selectbox(
            "Peminjam *", list(opsi_peminjam),
            format_func=lambda i: opsi_peminjam[i], key="pinjam_peminjam",
        )

    daftar_barang = [b for b in db.list_barang() if b["jumlah_tersedia"] > 0]
    if not daftar_barang:
        st.warning("Tidak ada barang dengan stok tersedia.")
        return

    c1, c2 = st.columns(2)
    tgl_pinjam = c1.date_input("Tanggal Pinjam *", value=date.today(), key="pinjam_tgl")
    batas_kembali = c2.date_input(
        "Batas Waktu Pengembalian *",
        value=date.today() + timedelta(days=3), key="pinjam_batas",
    )
    tujuan = st.text_area(
        "Tujuan Penggunaan / Kegiatan *",
        placeholder="Contoh: Rapat pengurus HMJ di Gedung A", key="pinjam_tujuan",
    )
    catatan = st.text_input("Catatan (opsional)", key="pinjam_catatan")

    st.markdown("**Barang yang Dipinjam**")
    opsi_barang = {
        b["id"]: f'{b["kode"]} — {b["nama"]} (tersedia {b["jumlah_tersedia"]})'
        for b in daftar_barang
    }
    dipilih = st.multiselect(
        "Pilih barang *", list(opsi_barang),
        format_func=lambda i: opsi_barang[i], key="pinjam_barang",
    )
    jumlah = {}
    if dipilih:
        kolom = st.columns(3)
        for posisi, barang_id in enumerate(dipilih):
            barang = next(b for b in daftar_barang if b["id"] == barang_id)
            with kolom[posisi % 3]:
                jumlah[barang_id] = st.number_input(
                    f'{barang["nama"]} (maks. {barang["jumlah_tersedia"]})',
                    min_value=1, max_value=int(barang["jumlah_tersedia"]),
                    value=1, step=1, key=f"pinjam_qty_{barang_id}",
                )

    st.divider()
    tombol_simpan = "Simpan Pencatatan" if mencatat else "Kirim Pengajuan"
    if st.button(tombol_simpan, type="primary", key="simpan_peminjaman"):
        if not tujuan.strip():
            st.error("Tujuan penggunaan wajib diisi.")
        elif batas_kembali < tgl_pinjam:
            st.error("Batas waktu pengembalian tidak boleh sebelum tanggal pinjam.")
        elif not dipilih:
            st.error("Pilih minimal satu barang.")
        else:
            try:
                items = [(bid, jumlah[bid]) for bid in dipilih]
                baru = db.ajukan_peminjaman(
                    pilihan_peminjam, tujuan, tgl_pinjam.isoformat(),
                    batas_kembali.isoformat(), catatan, items, pengguna=user,
                )
                for key in list(st.session_state.keys()):
                    if key == "pinjam_barang" or key.startswith("pinjam_qty_"):
                        del st.session_state[key]
                flash(
                    (
                        f"Pencatatan peminjaman #{baru} berhasil disimpan dan "
                        "menunggu persetujuan Admin/Pengurus atau Petugas "
                        "sesuai penugasan."
                    ) if mencatat else (
                        f"Pengajuan #{baru} berhasil dikirim dan menunggu "
                        "persetujuan Admin/Pengurus atau Petugas sesuai "
                        "penugasan."
                    )
                )
                st.rerun()
            except (ValueError, PermissionError) as e:
                st.error(str(e))


# ---------------------------------------------------------------------------
# Pengajuan: pemeriksaan dan persetujuan
# ---------------------------------------------------------------------------


def detail_transaksi_ringkas(peminjaman_id):
    loan = db.get_peminjaman(peminjaman_id)
    detail = db.detail_peminjaman(peminjaman_id)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Peminjam", loan["nama"])
    c2.metric("Tanggal Pinjam", tanggal_indo(loan["tanggal_pinjam"]))
    c3.metric("Batas Kembali", tanggal_indo(loan["batas_kembali"]))
    c4.metric("Status", label_status(loan))
    st.caption(
        f'NIM: {loan["nim"]} · Kelas: {loan["kelas"]} · Kontak: {loan["kontak"]}'
    )
    st.caption(f'Tujuan: {loan["tujuan"]} · Diajukan oleh: {loan["petugas"]}')
    if loan["catatan"]:
        st.caption(f'Catatan: {loan["catatan"]}')
    df = pd.DataFrame(
        [
            {
                "Kode": d["kode"], "Barang": d["nama"],
                "Jumlah": d["jumlah"], "Kondisi Awal": d["kondisi_awal"] or "-",
            }
            for d in detail
        ]
    )
    st.dataframe(df, hide_index=True)
    return loan, detail


def halaman_pengajuan():
    if not boleh("periksa_pengajuan"):
        return
    user = pengguna()
    st.header("📥 Pengajuan Peminjaman")
    st.caption("Periksa pengajuan, lalu setujui atau tolak sesuai kewenangan.")

    tab_menunggu, tab_semua = st.tabs(["⏳ Menunggu Persetujuan", "📋 Semua Pengajuan"])

    with tab_menunggu:
        rows = db.list_pengajuan(["Menunggu Persetujuan"], pengguna=user)
        if not rows:
            st.info("Tidak ada pengajuan yang menunggu persetujuan.")
        else:
            df = ke_dataframe(rows)
            df["Status"] = df["status_tampil"]
            df = df.rename(columns={
                "id": "ID", "nama": "Peminjam", "nim": "NIM",
                "tanggal_pinjam": "Tgl Pinjam",
                "batas_kembali": "Batas Kembali",
                "total_barang": "Total Barang", "tujuan": "Tujuan",
            })
            df = format_tanggal(df, ["Tgl Pinjam", "Batas Kembali"])
            st.dataframe(
                df[["ID", "Peminjam", "NIM", "Tujuan", "Tgl Pinjam",
                    "Batas Kembali", "Total Barang", "Status"]],
                hide_index=True,
            )

            opsi = {
                l["id"]: f'#{l["id"]} — {l["nama"]} ({l["nim"]}) · {l["tujuan"]}'
                for l in rows
            }
            pilihan = st.selectbox(
                "Pilih pengajuan", list(opsi), format_func=lambda i: opsi[i],
                key="periksa_pengajuan_pilih",
            )
            detail_transaksi_ringkas(pilihan)

            if db.bisa(user, "setujui_pengajuan"):
                catatan = st.text_input(
                    "Catatan keputusan (opsional)", key="catatan_persetujuan"
                )
                c1, c2 = st.columns(2)
                if c1.button("✅ Setujui Pengajuan", type="primary",
                             use_container_width=True, key="tombol_setuju"):
                    try:
                        db.setujui_pengajuan(
                            pilihan, pengguna=user, setuju=True, catatan=catatan
                        )
                        flash(f"Pengajuan #{pilihan} disetujui.")
                        st.rerun()
                    except (ValueError, PermissionError) as e:
                        st.error(str(e))
                if c2.button("❌ Tolak Pengajuan", use_container_width=True,
                             key="tombol_tolak"):
                    try:
                        db.setujui_pengajuan(
                            pilihan, pengguna=user, setuju=False, catatan=catatan
                        )
                        flash(f"Pengajuan #{pilihan} ditolak.")
                        st.rerun()
                    except (ValueError, PermissionError) as e:
                        st.error(str(e))
            else:
                st.info(
                    "Role Anda hanya dapat memeriksa pengajuan. "
                    "Persetujuan/penolakan dilakukan oleh Admin/Pengurus atau "
                    "Petugas yang diberi penugasan."
                )

    with tab_semua:
        cari = st.text_input("Cari pengajuan", key="cari_pengajuan")
        rows = db.list_pengajuan(pengguna=user, cari=cari)
        tabel_transaksi(rows, kolom_tambahan={"status_pengajuan": "Status Pengajuan"})


# ---------------------------------------------------------------------------
# Penyerahan barang
# ---------------------------------------------------------------------------


def halaman_penyerahan():
    if not boleh("catat_penyerahan"):
        return
    user = pengguna()
    st.header("📦 Penyerahan Barang")
    st.caption(
        "Catat penyerahan untuk pengajuan yang sudah disetujui. "
        "Stok tersedia berkurang pada tahap ini."
    )
    rows = db.list_siap_serah(pengguna=user)
    if not rows:
        st.info("Tidak ada pengajuan disetujui yang menunggu penyerahan.")
        return

    opsi = {
        l["id"]: f'#{l["id"]} — {l["nama"]} ({l["nim"]}) · '
                 f'{tanggal_indo(l["tanggal_pinjam"])}'
        for l in rows
    }
    pilihan = st.selectbox(
        "Pilih transaksi", list(opsi), format_func=lambda i: opsi[i],
        key="serah_pilih",
    )
    detail_transaksi_ringkas(pilihan)

    tanggal = st.date_input("Tanggal Penyerahan", value=date.today(),
                            key="tanggal_serah")
    st.caption(
        "Pastikan barang sudah diperiksa dan sesuai dengan pengajuan sebelum "
        "diserahkan."
    )
    if st.button("Serahkan Barang", type="primary", key="tombol_serah"):
        try:
            db.catat_penyerahan(
                pilihan, pengguna=user, tanggal=tanggal.isoformat()
            )
            flash(f"Barang untuk transaksi #{pilihan} berhasil diserahkan.")
            st.rerun()
        except (ValueError, PermissionError) as e:
            st.error(str(e))


# ---------------------------------------------------------------------------
# Pengembalian
# ---------------------------------------------------------------------------


def halaman_pengembalian():
    if not boleh("catat_pengembalian"):
        return
    user = pengguna()
    st.header("📤 Pengembalian Barang")
    st.caption("Catat jumlah, kondisi, dan bukti barang setelah digunakan.")

    loans = db.list_peminjaman_aktif(pengguna=user)
    if not loans:
        st.info("Tidak ada transaksi yang menunggu pengembalian.")
        return

    opsi = {}
    for l in loans:
        tanda = " · 📤 diminta kembali" if int(l["permintaan_kembali"] or 0) == 1 else ""
        opsi[l["id"]] = (
            f'#{l["id"]} — {l["nama"]} ({l["nim"]}) · batas '
            f'{tanggal_indo(l["batas_kembali"])}{tanda}'
        )
    pilihan = st.selectbox(
        "Pilih transaksi", list(opsi), format_func=lambda i: opsi[i],
        key="kembali_pilih",
    )
    loan = db.get_peminjaman(pilihan)
    detail = db.detail_peminjaman(pilihan)
    hari_ini = date.today().isoformat()
    if int(loan["permintaan_kembali"] or 0) == 1:
        tgl = tanggal_indo(loan["tanggal_permintaan_kembali"]) or "-"
        cat = (loan["catatan_permintaan_kembali"] or "").strip()
        pesan = f"📤 Peminjam mengajukan pengembalian pada {tgl}."
        if cat:
            pesan += f" Catatan: {cat}"
        st.info(pesan)

    c1, c2, c3 = st.columns(3)
    c1.metric("Peminjam", loan["nama"])
    c2.metric("Batas Kembali", tanggal_indo(loan["batas_kembali"]))
    c3.metric("Sisa Barang", loan["sisa_barang"])
    st.caption(
        f'Tujuan: {loan["tujuan"]} · Petugas: {loan["petugas"]}'
        + (f' · Catatan: {loan["catatan"]}' if loan["catatan"] else "")
    )
    if loan["status"] != "Selesai" and loan["batas_kembali"] < hari_ini:
        selisih = (date.today() - date.fromisoformat(loan["batas_kembali"])).days
        st.warning(f"⚠️ Transaksi ini terlambat {selisih} hari.")

    df = pd.DataFrame(
        [
            {
                "Kode": d["kode"], "Barang": d["nama"], "Jumlah": d["jumlah"],
                "Sudah Kembali": d["jumlah_kembali"], "Sisa": d["sisa"],
                "Kondisi Awal": d["kondisi_awal"] or "-",
                "Kondisi Akhir": d["kondisi_kembali"] or "-",
                "Tindak Lanjut": d["tindak_lanjut"] or "-",
                "Kompensasi": rupiah(d["denda"]),
            }
            for d in detail
        ]
    )
    st.dataframe(df, hide_index=True)

    sisa_items = [d for d in detail if d["sisa"] > 0]
    if not sisa_items:
        st.info("Semua barang pada transaksi ini sudah dikembalikan.")
        return

    st.subheader("Form Pengembalian")
    tanggal_kembali = st.date_input(
        "Tanggal Pengembalian", value=date.today(), key="kembali_tanggal"
    )
    hasil = {}
    for d in sisa_items:
        st.markdown(
            f'**{d["kode"]} — {d["nama"]}** · sisa **{d["sisa"]} unit** · '
            f'kondisi saat dipinjam: {d["kondisi_awal"] or "-"}'
        )
        c1, c2 = st.columns([1, 2])
        qty = c1.number_input(
            "Jumlah dikembalikan", min_value=0, max_value=int(d["sisa"]),
            value=int(d["sisa"]), step=1, key=f'kembali_qty_{d["id"]}',
        )
        kondisi = c2.selectbox(
            "Kondisi setelah digunakan", db.KONDISI_KEMBALI,
            key=f'kembali_kondisi_{d["id"]}',
        )
        c3, c4 = st.columns(2)
        tindak = c3.text_input(
            "Tindak lanjut / catatan",
            placeholder="Wajib diisi jika rusak atau hilang",
            key=f'kembali_tindak_{d["id"]}',
        )
        bukti = c4.text_input(
            "Bukti dokumentasi (opsional)",
            placeholder="Nama file / tautan foto",
            key=f'kembali_bukti_{d["id"]}',
        )
        estimasi = db.estimasi_kompensasi(
            kondisi, d["harga_beli"], d["harga_perbaikan"], qty
        )
        st.caption(
            f"💸 Kompensasi otomatis: **{rupiah(estimasi)}** · dasar: "
            f"{db.dasar_kompensasi(kondisi)} · harga baru "
            f"{rupiah(d['harga_beli'])} · biaya perbaikan "
            f"{rupiah(d['harga_perbaikan'])} · {qty} unit. "
            "Wajib disetujui Admin/Pengurus sebelum menjadi kas masuk."
        )
        hasil[d["id"]] = {
            "jumlah": qty, "kondisi": kondisi, "tindak_lanjut": tindak,
            "bukti": bukti, "nilai_kompensasi": estimasi,
        }

    st.caption(
        "Aturan: **Rusak Ringan** = biaya perbaikan; **Rusak Sedang** = servis "
        "dan komponen; **Rusak Berat** = estimasi perbaikan; **Rusak Tidak "
        "Dapat Diperbaiki / Hilang** = harga barang baru. Barang rusak/hilang "
        "tidak dihitung sebagai stok tersedia."
    )

    if st.button("Proses Pengembalian", type="primary", key="proses_kembali"):
        errors = []
        for d in sisa_items:
            data = hasil[d["id"]]
            if (data["jumlah"] > 0 and data["kondisi"] != "Baik"
                    and not data["tindak_lanjut"].strip()):
                errors.append(
                    f'Tindak lanjut untuk "{d["nama"]}" wajib diisi karena '
                    f'kondisinya {data["kondisi"]}.'
                )
        if errors:
            for pesan_error in errors:
                st.error(pesan_error)
        else:
            try:
                items = [
                    {
                        "detail_id": detail_id, "jumlah": data["jumlah"],
                        "kondisi": data["kondisi"],
                        "tindak_lanjut": data["tindak_lanjut"],
                        "bukti": data["bukti"],
                        "nilai_kompensasi": data["nilai_kompensasi"],
                    }
                    for detail_id, data in hasil.items()
                ]
                status = db.proses_pengembalian(
                    pilihan, tanggal_kembali.isoformat(), items, pengguna=user
                )
                for key in list(st.session_state.keys()):
                    if key.startswith(("kembali_qty_", "kembali_kondisi_",
                                       "kembali_tindak_", "kembali_bukti_")):
                        del st.session_state[key]
                total = sum(
                    data["nilai_kompensasi"] for data in hasil.values()
                )
                flash(
                    f"Pengembalian dicatat. Status: {status}. "
                    f"Estimasi kompensasi: {rupiah(total)} (menunggu persetujuan Admin)."
                )
                st.rerun()
            except (ValueError, PermissionError) as e:
                st.error(str(e))


# ---------------------------------------------------------------------------
# Kerusakan dan kehilangan
# ---------------------------------------------------------------------------


def halaman_kerusakan():
    if not boleh("catat_kerusakan"):
        return
    user = pengguna()
    st.header("🛠️ Kerusakan & Kehilangan")
    st.caption(
        "Laporkan kerusakan/kehilangan barang. Nilai kompensasi final "
        "ditentukan dan disetujui Admin/Pengurus."
    )

    tab_lapor, tab_daftar = st.tabs(["➕ Laporkan", "📋 Daftar Laporan"])

    with tab_lapor:
        loans = db.list_peminjaman(pengguna=user)
        loans = [l for l in loans if l["status_pengajuan"] != "Ditolak"]
        if not loans:
            st.info("Belum ada transaksi yang dapat dilaporkan.")
        else:
            opsi = {
                l["id"]: f'#{l["id"]} — {l["nama"]} ({l["nim"]}) · '
                         f'{tanggal_indo(l["tanggal_pinjam"])}'
                for l in loans
            }
            pilihan = st.selectbox(
                "Pilih transaksi", list(opsi), format_func=lambda i: opsi[i],
                key="lapor_peminjaman",
            )
            detail = db.detail_peminjaman(pilihan)
            opsi_detail = {
                d["id"]: f'{d["kode"]} — {d["nama"]} ({d["jumlah"]} unit)'
                for d in detail
            }
            if not opsi_detail:
                st.info("Transaksi ini tidak memiliki rincian barang.")
            else:
                detail_id = st.selectbox(
                    "Pilih barang", list(opsi_detail),
                    format_func=lambda i: opsi_detail[i], key="lapor_detail",
                )
                d = next(x for x in detail if x["id"] == detail_id)
                c1, c2 = st.columns(2)
                jenis = c1.selectbox(
                    "Jenis kerusakan / kehilangan", db.JENIS_KERUSAKAN,
                    key="lapor_jenis",
                )
                qty = c2.number_input(
                    "Jumlah unit terdampak", min_value=1,
                    max_value=max(int(d["sisa"]) if d["sisa"] > 0
                                  else int(d["jumlah"]), 1),
                    value=max(int(d["sisa"]) if d["sisa"] > 0
                              else int(d["jumlah"]), 1),
                    step=1, key="lapor_qty",
                )
                kompensasi = db.estimasi_kompensasi(
                    jenis, d["harga_beli"], d["harga_perbaikan"], qty
                )
                st.metric("Kompensasi otomatis", rupiah(kompensasi))
                st.caption(
                    f"Dihitung otomatis dari data barang **{d['kode']} — "
                    f"{d['nama']}** · dasar: {db.dasar_kompensasi(jenis)} · "
                    f"harga baru {rupiah(d['harga_beli'])} · biaya perbaikan "
                    f"{rupiah(d['harga_perbaikan'])} · {qty} unit. "
                    "Nominal ini tersimpan otomatis, tidak perlu diisi manual."
                )
                keterangan = st.text_area(
                    "Keterangan kerusakan / kehilangan *", key="lapor_ket"
                )
                bukti = st.text_input(
                    "Bukti dokumentasi (opsional)", key="lapor_bukti"
                )
                if st.button("Kirim Laporan", type="primary", key="kirim_laporan"):
                    if not keterangan.strip():
                        st.error("Keterangan wajib diisi.")
                    else:
                        try:
                            db.lapor_kerusakan(
                                pilihan, detail_id, jenis,
                                keterangan=keterangan, bukti=bukti,
                                estimasi_biaya=kompensasi, pengguna=user,
                            )
                            flash("Laporan kerusakan berhasil dicatat.")
                            st.rerun()
                        except (ValueError, PermissionError) as e:
                            st.error(str(e))

    with tab_daftar:
        cari = st.text_input("Cari laporan", key="cari_kerusakan")
        rows = db.list_kerusakan(cari=cari, pengguna=user)
        if not rows:
            st.info("Belum ada laporan kerusakan.")
        else:
            df = ke_dataframe(rows)
            df["Tanggal"] = df["tanggal"].map(tanggal_indo)
            df["Estimasi"] = df["estimasi_biaya"].map(rupiah)
            df["Kompensasi"] = df["nilai_kompensasi"].map(rupiah)
            df["Dibayar"] = df["dibayar"].map(rupiah)
            df = df.rename(columns={
                "id": "ID", "peminjam": "Peminjam", "nim": "NIM",
                "kode": "Kode", "barang": "Barang", "jenis": "Jenis",
                "bukti": "Bukti", "status": "Status",
                "keterangan": "Keterangan",
                "disetujui_oleh": "Disetujui Oleh",
            })
            kolom = ["ID", "Tanggal", "Peminjam", "NIM", "Kode", "Barang",
                     "Jenis", "Estimasi", "Kompensasi", "Dibayar", "Status",
                     "Bukti", "Keterangan", "Disetujui Oleh"]
            st.dataframe(df[kolom], hide_index=True)
            unduh_csv(df[kolom], "laporan_kerusakan.csv", "unduh_kerusakan")


# ---------------------------------------------------------------------------
# Kompensasi
# ---------------------------------------------------------------------------


def halaman_kompensasi():
    if not boleh("kelola_kompensasi"):
        return
    user = pengguna()
    st.header("💸 Persetujuan Kompensasi")
    st.caption(
        "Nominal kompensasi dihitung otomatis dari data barang (harga baru / "
        "biaya perbaikan). Admin/Pengurus cukup menyetujui atau menolak. "
        "Kas masuk hanya tercatat saat pembayaran benar-benar diterima."
    )

    tab_menunggu, tab_bayar, tab_semua = st.tabs(
        ["⏳ Menunggu Persetujuan", "💳 Siap Dibayar", "📋 Semua Laporan"]
    )

    with tab_menunggu:
        rows = db.list_kerusakan(["Menunggu Persetujuan"], pengguna=user)
        if not rows:
            st.info("Tidak ada kompensasi yang menunggu persetujuan.")
        else:
            df = ke_dataframe(rows)
            df["Tanggal"] = df["tanggal"].map(tanggal_indo)
            df["Kompensasi Otomatis"] = df["nilai_kompensasi"].map(rupiah)
            df = df.rename(columns={
                "id": "ID", "peminjam": "Peminjam", "nim": "NIM",
                "kode": "Kode", "barang": "Barang", "jenis": "Jenis",
                "status": "Status", "keterangan": "Keterangan",
            })
            st.dataframe(
                df[["ID", "Tanggal", "Peminjam", "NIM", "Kode", "Barang",
                    "Jenis", "Kompensasi Otomatis", "Status", "Keterangan"]],
                hide_index=True,
            )
            opsi = {
                r["id"]: f'#{r["id"]} — {r["peminjam"]} · {r["barang"]} '
                         f'({r["jenis"]})'
                for r in rows
            }
            pilihan = st.selectbox(
                "Pilih laporan", list(opsi), format_func=lambda i: opsi[i],
                key="kompensasi_pilih",
            )
            data = next(r for r in rows if r["id"] == pilihan)
            nilai = int(data["nilai_kompensasi"])
            barang = db.get_barang(data["barang_id"])
            st.metric("Kompensasi otomatis", rupiah(nilai))
            if barang is not None:
                st.caption(
                    f"Dasar: {db.dasar_kompensasi(data['jenis'])} · harga baru "
                    f"{rupiah(barang['harga_beli'])} · biaya perbaikan "
                    f"{rupiah(barang['harga_perbaikan'])}. Nominal tidak perlu "
                    "diisi manual."
                )
            catatan = st.text_input("Catatan persetujuan", key="kompensasi_catatan")
            c1, c2 = st.columns(2)
            if c1.button("✅ Setujui Kompensasi", type="primary",
                         use_container_width=True, key="setuju_kompensasi"):
                try:
                    db.setujui_kompensasi(
                        pilihan, nilai, pengguna=user, catatan=catatan, setuju=True
                    )
                    flash(f"Kompensasi #{pilihan} disetujui.")
                    st.rerun()
                except (ValueError, PermissionError) as e:
                    st.error(str(e))
            if c2.button("❌ Tolak Kompensasi", use_container_width=True,
                         key="tolak_kompensasi"):
                try:
                    db.setujui_kompensasi(
                        pilihan, 0, pengguna=user, catatan=catatan, setuju=False
                    )
                    flash(f"Kompensasi #{pilihan} ditolak.")
                    st.rerun()
                except (ValueError, PermissionError) as e:
                    st.error(str(e))

    with tab_bayar:
        rows = db.list_kerusakan(["Disetujui", "Dibayar Sebagian"], pengguna=user)
        if not rows:
            st.info("Tidak ada kompensasi yang siap dibayar.")
        else:
            df = ke_dataframe(rows)
            df["Kompensasi"] = df["nilai_kompensasi"].map(rupiah)
            df["Dibayar"] = df["dibayar"].map(rupiah)
            df["Sisa"] = (df["nilai_kompensasi"] - df["dibayar"]).map(rupiah)
            df = df.rename(columns={
                "id": "ID", "peminjam": "Peminjam", "nim": "NIM",
                "barang": "Barang", "jenis": "Jenis", "status": "Status",
            })
            st.dataframe(
                df[["ID", "Peminjam", "NIM", "Barang", "Jenis",
                    "Kompensasi", "Dibayar", "Sisa", "Status"]],
                hide_index=True,
            )
            opsi = {
                r["id"]: f'#{r["id"]} — {r["peminjam"]} · {r["barang"]} · '
                         f'sisa {rupiah(max(r["nilai_kompensasi"] - r["dibayar"], 0))}'
                for r in rows
            }
            pilihan = st.selectbox(
                "Pilih kompensasi", list(opsi), format_func=lambda i: opsi[i],
                key="bayar_kompensasi_pilih",
            )
            data = next(r for r in rows if r["id"] == pilihan)
            sisa = max(int(data["nilai_kompensasi"]) - int(data["dibayar"]), 0)
            tanggal = st.date_input("Tanggal Pembayaran", value=date.today(),
                                    key="bayar_tanggal")
            jumlah = st.number_input(
                "Jumlah dibayar (Rp)", min_value=1, value=max(sisa, 1),
                step=10000, key="bayar_jumlah",
            )
            bukti = st.text_input("Bukti pembayaran", key="bayar_bukti")
            if st.button("Catat Pembayaran", type="primary", key="catat_bayar"):
                try:
                    status = db.catat_pembayaran_kompensasi(
                        pilihan, tanggal.isoformat(), jumlah, bukti, pengguna=user
                    )
                    flash(
                        f"Pembayaran {rupiah(jumlah)} dicatat. Status: {status}."
                    )
                    st.rerun()
                except (ValueError, PermissionError) as e:
                    st.error(str(e))

    with tab_semua:
        rows = db.list_kerusakan(pengguna=user)
        if not rows:
            st.info("Belum ada laporan kerusakan.")
        else:
            df = ke_dataframe(rows)
            df["Kompensasi"] = df["nilai_kompensasi"].map(rupiah)
            df["Dibayar"] = df["dibayar"].map(rupiah)
            df["Tanggal"] = df["tanggal"].map(tanggal_indo)
            df = df.rename(columns={
                "id": "ID", "peminjam": "Peminjam", "nim": "NIM",
                "barang": "Barang", "jenis": "Jenis", "status": "Status",
                "bukti": "Bukti", "keterangan": "Keterangan",
                "disetujui_oleh": "Disetujui Oleh",
            })
            st.dataframe(
                df[["ID", "Tanggal", "Peminjam", "NIM", "Barang", "Jenis",
                    "Kompensasi", "Dibayar", "Status", "Disetujui Oleh",
                    "Bukti", "Keterangan"]],
                hide_index=True,
            )


# ---------------------------------------------------------------------------
# Keuangan
# ---------------------------------------------------------------------------


def halaman_keuangan():
    if not (boleh("kas_masuk", tampilkan_pesan=False)
            or boleh("kas_keluar", tampilkan_pesan=False)):
        boleh("kas_masuk")
        return
    user = pengguna()
    st.header("💰 Keuangan & Kas")
    st.caption(
        "Catat semua uang masuk/keluar. Nilai kerusakan tidak dihitung sebagai "
        "kas keluar sebelum benar-benar dibayarkan."
    )

    bulan = date.today().strftime("%Y-%m")
    ring = db.ringkasan_kas_bulan(bulan)
    c1, c2, c3 = st.columns(3)
    c1.metric("Uang Masuk Bulan Ini", rupiah(ring["masuk"]))
    c2.metric("Uang Keluar Bulan Ini", rupiah(ring["keluar"]))
    c3.metric("Selisih Bersih Kas", rupiah(ring["selisih"]))

    tabs = st.tabs(["➕ Catat Transaksi", "📋 Riwayat Kas", "📌 Aturan"])

    with tabs[0]:
        jenis = st.radio("Jenis transaksi", db.JENIS_KAS, horizontal=True,
                         key="kas_jenis")
        pilihan_kategori = (
            db.KATEGORI_MASUK if jenis == "Masuk" else db.KATEGORI_KELUAR
        )
        with st.form("form_kas", clear_on_submit=True):
            tanggal = st.date_input("Tanggal", value=date.today(), key="kas_tanggal")
            kategori = st.selectbox(
                "Kategori", pilihan_kategori, key="kas_kategori"
            )
            jumlah = st.number_input(
                "Jumlah (Rp)", min_value=1, value=10000, step=10000,
                key="kas_jumlah",
            )
            keterangan = st.text_input(
                "Keterangan", placeholder="Contoh: Pembelian kabel HDMI",
                key="kas_keterangan",
            )
            bukti = st.text_input(
                "Bukti transaksi (opsional)", key="kas_bukti"
            )
            if st.form_submit_button("Simpan Transaksi", type="primary"):
                try:
                    db.tambah_kas(
                        tanggal.isoformat(), jenis, kategori, jumlah,
                        keterangan, bukti=bukti, pengguna=user,
                    )
                    flash(
                        f"Transaksi kas {jenis.lower()} {rupiah(jumlah)} "
                        "berhasil dicatat."
                    )
                    st.rerun()
                except (ValueError, PermissionError) as e:
                    st.error(str(e))

    with tabs[1]:
        c4, c5 = st.columns(2)
        filter_jenis = c4.selectbox(
            "Filter jenis", ["Semua"] + db.JENIS_KAS, key="kas_filter_jenis"
        )
        filter_bulan = c5.text_input(
            "Periode (YYYY-MM)", value=bulan, key="kas_filter_bulan"
        )
        rows = db.list_kas(
            None if filter_jenis == "Semua" else filter_jenis,
            filter_bulan.strip() or None, pengguna=user,
        )
        if not rows:
            st.info("Belum ada transaksi kas pada periode ini.")
        else:
            df = ke_dataframe(rows)
            df["Tanggal"] = df["tanggal"].map(tanggal_indo)
            df["Jumlah"] = df["jumlah"].map(rupiah)
            df = df.rename(columns={
                "jenis": "Jenis", "kategori": "Kategori",
                "keterangan": "Keterangan", "petugas": "Petugas",
                "bukti": "Bukti",
            })
            kolom = ["Tanggal", "Jenis", "Kategori", "Jumlah", "Keterangan",
                     "Petugas", "Bukti"]
            st.dataframe(df[kolom], hide_index=True)
            unduh_csv(df[kolom], "riwayat_kas.csv", "unduh_kas")

    with tabs[2]:
        st.markdown(
            """
            **Kas masuk:** pembayaran kompensasi barang rusak/hilang,
            denda, donasi, dan penerimaan lain yang berkaitan dengan inventaris.

            **Kas keluar:** biaya servis/perbaikan, pembelian barang pengganti,
            pembelian komponen, dan biaya perawatan inventaris.

            **Rumus:** `Selisih Bersih Kas = Total Kas Masuk - Total Kas Keluar`.

            Nilai kerugian barang **tidak otomatis** menjadi kas keluar.
            Kas keluar hanya dicatat jika HMJ benar-benar mengeluarkan uang.

            | Jenis Kerusakan | Dasar Kompensasi |
            |---|---|
            | Rusak Ringan | Biaya perbaikan aktual |
            | Rusak Sedang | Biaya servis + komponen pengganti |
            | Rusak Berat | Estimasi perbaikan yang disetujui |
            | Rusak Tidak Dapat Diperbaiki | Harga barang baru yang setara |
            | Hilang | Harga penggantian barang baru yang setara |
            """
        )


# ---------------------------------------------------------------------------
# Riwayat transaksi
# ---------------------------------------------------------------------------


def halaman_riwayat():
    if not boleh("lihat_riwayat"):
        return
    user = pengguna()
    st.header("🗂️ Riwayat Transaksi")
    st.caption("Telusuri peminjaman berdasarkan status, peminjam, atau periode.")

    c1, c2 = st.columns([2, 1])
    cari = c1.text_input(
        "Cari", placeholder="Nama, NIM, barang, tujuan, atau petugas...",
        key="riwayat_cari",
    )
    status = c2.multiselect(
        "Status",
        ["Menunggu Persetujuan", "Disetujui", "Berjalan", "Sebagian",
         "Selesai", "Terlambat", "Ditolak"],
        key="riwayat_status",
    )
    pakai_periode = st.checkbox("Batasi periode tanggal pinjam", key="riwayat_periode")
    mulai = selesai = None
    if pakai_periode:
        c3, c4 = st.columns(2)
        mulai = c3.date_input(
            "Dari tanggal", value=date.today() - timedelta(days=30),
            key="riwayat_mulai",
        )
        selesai = c4.date_input("Sampai tanggal", value=date.today(),
                                key="riwayat_selesai")

    loans = db.list_peminjaman(status, cari, pengguna=user)
    if pakai_periode and mulai and selesai:
        if mulai > selesai:
            st.error("Tanggal awal tidak boleh setelah tanggal akhir.")
            return
        loans = [
            l for l in loans
            if mulai.isoformat() <= l["tanggal_pinjam"] <= selesai.isoformat()
        ]

    if not loans:
        st.info("Tidak ada transaksi yang sesuai filter.")
        return

    tabel_transaksi(loans, kolom_tambahan={"status_pengajuan": "Status Pengajuan"})
    st.divider()

    opsi = {
        l["id"]: f'#{l["id"]} — {l["nama"]} · {tanggal_indo(l["tanggal_pinjam"])} '
                 f'· {l["status_tampil"]}'
        for l in loans
    }
    pilihan = st.selectbox(
        "Lihat detail transaksi", list(opsi), format_func=lambda i: opsi[i],
        key="riwayat_pilih",
    )
    loan = db.get_peminjaman(pilihan)
    detail = db.detail_peminjaman(pilihan)

    st.subheader(f'Detail Transaksi #{loan["id"]}')
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Peminjam", loan["nama"])
    c2.metric("Tanggal Pinjam", tanggal_indo(loan["tanggal_pinjam"]))
    c3.metric("Batas Kembali", tanggal_indo(loan["batas_kembali"]))
    c4.metric("Sisa Barang", loan["sisa_barang"])
    st.caption(
        f'NIM: {loan["nim"]} · Kelas: {loan["kelas"]} · Kontak: {loan["kontak"]}'
    )
    st.caption(
        f'Tujuan: {loan["tujuan"]} · Petugas: {loan["petugas"]} · '
        f'Status: {label_status(loan)}'
    )
    if loan["catatan"]:
        st.caption(f'Catatan: {loan["catatan"]}')
    if loan["status_penyerahan"]:
        st.caption(
            f'Penyerahan: {loan["status_penyerahan"]} pada '
            f'{tanggal_indo(loan["tanggal_penyerahan"])} oleh '
            f'{loan["petugas_serah"] or "-"}'
        )
    if loan["catatan_keterlambatan"]:
        st.caption(
            f'Keterlambatan: {loan["catatan_keterlambatan"]} '
            f'({tanggal_indo(loan["tanggal_keterlambatan"])})'
        )
    if loan["status"] in ("Berjalan", "Sebagian") and loan["batas_kembali"] < date.today().isoformat():
        selisih = (date.today() - date.fromisoformat(loan["batas_kembali"])).days
        st.warning(f"⚠️ Terlambat {selisih} hari.")
        if db.bisa(user, "catat_keterlambatan"):
            catatan_telat = st.text_input(
                "Catatan tindak lanjut keterlambatan", key="catatan_telat"
            )
            if st.button("Catat Keterlambatan", key="simpan_telat"):
                try:
                    db.catat_keterlambatan(
                        pilihan, catatan_telat, pengguna=user
                    )
                    flash("Keterlambatan berhasil dicatat.")
                    st.rerun()
                except (ValueError, PermissionError) as e:
                    st.error(str(e))

    df_detail = pd.DataFrame(
        [
            {
                "Kode": d["kode"], "Barang": d["nama"], "Jumlah": d["jumlah"],
                "Kembali": d["jumlah_kembali"], "Sisa": d["sisa"],
                "Kondisi Awal": d["kondisi_awal"] or "-",
                "Kondisi Akhir": d["kondisi_kembali"] or "-",
                "Tgl Kembali": tanggal_indo(d["tanggal_kembali"]),
                "Tindak Lanjut": d["tindak_lanjut"] or "-",
                "Kompensasi": rupiah(d["denda"]),
                "Bukti": d["bukti"] or "-",
                "Penyelesaian": d["status_penyelesaian"] or "-",
            }
            for d in detail
        ]
    )
    st.dataframe(df_detail, hide_index=True)


# ---------------------------------------------------------------------------
# Laporan
# ---------------------------------------------------------------------------


def halaman_laporan():
    if not boleh("lihat_laporan"):
        return
    user = pengguna()
    st.header("📊 Laporan")
    st.caption(
        "Rekap inventaris, barang dipinjam, keterlambatan, transaksi, kas, "
        "dan kerusakan."
    )
    _, mulai, selesai = pilih_periode("periode_laporan", "Periode laporan")

    tabs = st.tabs([
        "📦 Rekap Inventaris", "📦 Barang Masih Dipinjam",
        "⏰ Transaksi Terlambat", "📄 Riwayat Peminjaman",
        "💰 Arus Kas", "🛠️ Kerusakan",
    ])

    with tabs[0]:
        inv = ke_dataframe(db.laporan_inventaris())
        inv = inv.rename(columns={
            "kode": "Kode", "nama": "Nama Barang", "kategori": "Kategori",
            "total": "Total", "tersedia": "Tersedia", "dipinjam": "Dipinjam",
            "kondisi": "Kondisi", "lokasi": "Lokasi", "harga_beli": "Harga Beli",
            "harga_perbaikan": "Biaya Perbaikan", "status": "Status",
        })
        inv["Harga Beli"] = inv["Harga Beli"].map(rupiah)
        inv["Biaya Perbaikan"] = inv["Biaya Perbaikan"].map(rupiah)
        c1, c2, c3 = st.columns(3)
        c1.metric("Total Unit", int(inv["Total"].sum()))
        c2.metric("Tersedia", int(inv["Tersedia"].sum()))
        c3.metric("Sedang Dipinjam", int(inv["Dipinjam"].sum()))
        st.dataframe(inv, hide_index=True)
        unduh_csv(inv, "rekap_inventaris.csv", "unduh_inventaris")
        st.divider()
        c4, c5 = st.columns(2)
        with c4:
            st.markdown("**Unit per Kategori**")
            per_kategori = inv.groupby("Kategori")["Total"].sum().to_frame("Unit")
            st.bar_chart(per_kategori)
        with c5:
            st.markdown("**Jumlah Barang per Kondisi**")
            per_kondisi = (
                inv["Kondisi"].value_counts().rename_axis("Kondisi")
                .to_frame("Jumlah")
            )
            st.bar_chart(per_kondisi)

    with tabs[1]:
        rows = db.laporan_barang_dipinjam()
        if not rows:
            st.info("Tidak ada barang yang masih dipinjam.")
        else:
            df = ke_dataframe(rows).rename(columns={
                "transaksi": "ID Transaksi", "peminjam": "Peminjam",
                "nim": "NIM", "tanggal_pinjam": "Tgl Pinjam",
                "batas_kembali": "Batas Kembali", "status": "Status",
                "kode": "Kode", "barang": "Barang", "jumlah": "Jumlah",
                "kembali": "Kembali", "sisa": "Sisa",
            })
            df = format_tanggal(df, ["Tgl Pinjam", "Batas Kembali"])
            k1, k2 = st.columns(2)
            k1.metric("Rincian Barang", len(df))
            k2.metric("Total Unit Belum Kembali", int(df["Sisa"].sum()))
            kolom = ["ID Transaksi", "Peminjam", "NIM", "Kode", "Barang",
                     "Jumlah", "Kembali", "Sisa", "Tgl Pinjam",
                     "Batas Kembali", "Status"]
            st.dataframe(df[kolom], hide_index=True)
            unduh_csv(df[kolom], "barang_masih_dipinjam.csv",
                      "unduh_barang_dipinjam")

    with tabs[2]:
        st.caption(
            "Daftar seluruh transaksi yang melewati batas kembali "
            "(tidak dibatasi periode)."
        )
        loans = db.list_peminjaman(["Terlambat"], pengguna=user)
        if not loans:
            st.info("Tidak ada transaksi yang terlambat.")
        else:
            df = ke_dataframe(loans)
            df["Keterangan"] = df["hari_terlambat"].map(
                lambda h: f"Terlambat {h} hari"
            )
            df = df.rename(columns={
                "id": "ID", "nama": "Peminjam", "nim": "NIM", "kelas": "Kelas",
                "kontak": "Kontak", "tujuan": "Tujuan",
                "tanggal_pinjam": "Tgl Pinjam",
                "batas_kembali": "Batas Kembali", "sisa_barang": "Sisa Barang",
                "petugas": "Petugas",
            })
            df = format_tanggal(df, ["Tgl Pinjam", "Batas Kembali"])
            kolom = ["ID", "Peminjam", "NIM", "Kelas", "Kontak", "Tujuan",
                     "Tgl Pinjam", "Batas Kembali", "Sisa Barang", "Keterangan",
                     "Petugas"]
            st.dataframe(df[kolom], hide_index=True)
            unduh_csv(df[kolom], "transaksi_terlambat.csv", "unduh_terlambat")

    with tabs[3]:
        st.caption(
            f"Transaksi dengan tanggal pinjam {tanggal_indo(mulai)} "
            f"s.d. {tanggal_indo(selesai)}."
        )
        rows = db.laporan_transaksi(mulai, selesai)
        if not rows:
            st.info("Belum ada riwayat transaksi pada periode ini.")
        else:
            df = ke_dataframe(rows).rename(columns={
                "transaksi": "ID Transaksi", "peminjam": "Peminjam",
                "nim": "NIM", "kelas": "Kelas", "kode": "Kode Barang",
                "barang": "Barang", "jumlah": "Jumlah", "kembali": "Kembali",
                "sisa": "Sisa", "kondisi_awal": "Kondisi Awal",
                "kondisi_kembali": "Kondisi Akhir",
                "tindak_lanjut": "Tindak Lanjut", "denda": "Kompensasi",
                "tanggal_kembali": "Tgl Kembali",
                "tanggal_pinjam": "Tgl Pinjam", "batas_kembali": "Batas Kembali",
                "tujuan": "Tujuan", "petugas": "Petugas", "status": "Status",
                "status_pengajuan": "Status Pengajuan",
            })
            df = format_tanggal(df, ["Tgl Pinjam", "Batas Kembali", "Tgl Kembali"])
            df["Kompensasi"] = df["Kompensasi"].map(rupiah)
            st.dataframe(df, hide_index=True)
            unduh_csv(df, "riwayat_peminjaman.csv", "unduh_laporan_riwayat")

    with tabs[4]:
        kas = db.kpi_kas(mulai, selesai)
        rugi = db.kerugian_barang()
        st.caption(
            f"Arus kas {tanggal_indo(mulai)} s.d. {tanggal_indo(selesai)}."
        )
        k1, k2, k3 = st.columns(3)
        k1.metric("Uang Masuk", rupiah(kas["masuk"]))
        k2.metric("Uang Keluar", rupiah(kas["keluar"]))
        k3.metric("Selisih Bersih Kas", rupiah(kas["saldo"]))
        st.caption(
            f"Kerugian barang rusak {rupiah(rugi['rusak'])} "
            f"({rugi['jml_rusak']} laporan) dan hilang {rupiah(rugi['hilang'])} "
            f"({rugi['jml_hilang']} laporan). Nilai kerugian ditampilkan "
            "terpisah agar tidak terjadi penghitungan ganda dengan kas."
        )
        rows_kas = db.list_kas(pengguna=user, mulai=mulai, selesai=selesai)
        if not rows_kas:
            st.info("Belum ada pencatatan uang masuk/keluar pada periode ini.")
        else:
            df_kas = ke_dataframe(rows_kas)
            df_kas["Tanggal"] = df_kas["tanggal"].map(tanggal_indo)
            df_kas["Jumlah"] = df_kas["jumlah"].map(rupiah)
            df_kas = df_kas.rename(columns={
                "jenis": "Jenis", "kategori": "Kategori",
                "keterangan": "Keterangan", "petugas": "Petugas",
                "bukti": "Bukti",
            })
            kolom_kas = ["Tanggal", "Jenis", "Kategori", "Jumlah",
                         "Keterangan", "Petugas", "Bukti"]
            st.dataframe(df_kas[kolom_kas], hide_index=True)
            unduh_csv(df_kas[kolom_kas], "laporan_arus_kas.csv",
                      "unduh_kas_laporan")

    with tabs[5]:
        st.caption(
            f"Kerusakan/kehilangan {tanggal_indo(mulai)} "
            f"s.d. {tanggal_indo(selesai)}."
        )
        rows = db.laporan_kerusakan(mulai, selesai)
        if not rows:
            st.info("Belum ada laporan kerusakan pada periode ini.")
        else:
            df = ke_dataframe(rows)
            df["Tanggal"] = df["tanggal"].map(tanggal_indo)
            df["Estimasi"] = df["estimasi_biaya"].map(rupiah)
            df["Kompensasi"] = df["nilai_kompensasi"].map(rupiah)
            df["Dibayar"] = df["dibayar"].map(rupiah)
            df = df.rename(columns={
                "id": "ID", "peminjam": "Peminjam", "nim": "NIM",
                "kode": "Kode", "barang": "Barang", "jenis": "Jenis",
                "bukti": "Bukti", "status": "Status", "keterangan": "Keterangan",
                "disetujui_oleh": "Disetujui Oleh",
                "tanggal_persetujuan": "Tanggal Persetujuan",
                "tanggal_bayar": "Tanggal Bayar",
            })
            st.dataframe(df, hide_index=True)
            unduh_csv(df, "laporan_kerusakan.csv", "unduh_laporan_kerusakan")


# ---------------------------------------------------------------------------
# Akun dan role (Admin)
# ---------------------------------------------------------------------------


def halaman_akses():
    if not boleh("kelola_akses"):
        return
    user = pengguna()
    st.header("🔐 Akun & Role")
    st.caption(
        "Kelola akun pengguna, role, dan lihat matriks "
        f"{len(db.AKSI_UTAMA)} tindakan."
    )

    tab_daftar, tab_tambah, tab_ubah, tab_matriks = st.tabs(
        ["📋 Daftar Akun", "➕ Tambah Akun", "✏️ Ubah / Hapus", "🧭 Matriks Hak Akses"]
    )

    with tab_daftar:
        rows = db.list_pengguna(pengguna=user)
        df = ke_dataframe(rows)
        df["Status Peminjam"] = df["nama_peminjam"].fillna("-")
        df = df.rename(columns={
            "id": "ID", "username": "Username", "nama": "Nama",
            "role": "Role", "nim": "NIM",
        })
        st.dataframe(
            df[["ID", "Username", "Nama", "Role", "NIM", "Status Peminjam"]],
            hide_index=True,
        )
        unduh_csv(
            df[["ID", "Username", "Nama", "Role", "NIM", "Status Peminjam"]],
            "daftar_akun.csv", "unduh_akun",
        )
        jumlah = df["Role"].value_counts()
        baris1 = st.columns(3)
        baris1[0].metric("Admin", int(jumlah.get(db.ROLE_ADMIN, 0)))
        baris1[1].metric("Petugas", int(jumlah.get(db.ROLE_PETUGAS, 0)))
        baris1[2].metric("Peminjam", int(jumlah.get(db.ROLE_PEMINJAM, 0)))
        baris2 = st.columns(3)
        baris2[0].metric("Ketua HMAB",
                         int(jumlah.get(db.ROLE_KETUA, 0)))
        baris2[1].metric("Koordinator Inventaris",
                         int(jumlah.get(db.ROLE_KOORDINATOR, 0)))
        baris2[2].metric("Bendahara HMAB",
                         int(jumlah.get(db.ROLE_BENDAHARA, 0)))

    with tab_tambah:
        peminjam_rows = db.list_peminjam(pengguna=user)
        with st.form("form_tambah_akun", clear_on_submit=True):
            username = st.text_input("Username *")
            nama = st.text_input("Nama Lengkap *")
            password = st.text_input("Password * (min. 6 karakter)", type="password")
            role = st.selectbox("Role *", db.ROLES)
            opsi_peminjam = {0: "— Tidak dihubungkan —"}
            opsi_peminjam.update({
                p["id"]: f'{p["nama"]} — {p["nim"]}' for p in peminjam_rows
            })
            peminjam_id = st.selectbox(
                "Hubungkan ke data peminjam (wajib untuk role Peminjam)",
                list(opsi_peminjam), format_func=lambda i: opsi_peminjam[i],
            )
            if st.form_submit_button("Simpan Akun", type="primary"):
                try:
                    db.tambah_pengguna(
                        username, nama, password, role,
                        peminjam_id if peminjam_id else None, pengguna=user,
                    )
                    flash(f"Akun '{username.strip()}' berhasil dibuat.")
                    st.rerun()
                except (ValueError, PermissionError) as e:
                    st.error(str(e))

    with tab_ubah:
        rows = db.list_pengguna(pengguna=user)
        if not rows:
            st.info("Belum ada akun.")
            return
        opsi = {
            u["id"]: f'{u["username"]} — {u["nama"]} ({u["role"]})' for u in rows
        }
        pilihan = st.selectbox(
            "Pilih akun", list(opsi), format_func=lambda i: opsi[i],
            key="pilih_akun_ubah",
        )
        akun = next(u for u in rows if u["id"] == pilihan)
        peminjam_rows = db.list_peminjam(pengguna=user)
        opsi_peminjam = {0: "— Tidak dihubungkan —"}
        opsi_peminjam.update({
            p["id"]: f'{p["nama"]} — {p["nim"]}' for p in peminjam_rows
        })
        daftar_id = list(opsi_peminjam)
        index_peminjam = (
            daftar_id.index(akun["peminjam_id"])
            if akun["peminjam_id"] in daftar_id else 0
        )
        with st.form("form_ubah_akun"):
            username = st.text_input("Username *", value=akun["username"])
            nama = st.text_input("Nama Lengkap *", value=akun["nama"])
            role = st.selectbox(
                "Role *", db.ROLES,
                index=db.ROLES.index(akun["role"])
                if akun["role"] in db.ROLES else 0,
            )
            peminjam_id = st.selectbox(
                "Hubungkan ke data peminjam", daftar_id,
                format_func=lambda i: opsi_peminjam[i], index=index_peminjam,
            )
            password = st.text_input(
                "Password baru (kosongkan jika tidak diubah)", type="password"
            )
            if st.form_submit_button("Simpan Perubahan", type="primary"):
                try:
                    db.ubah_pengguna(
                        pilihan, username, nama, role,
                        peminjam_id if peminjam_id else None,
                        password or None, pengguna=user,
                    )
                    flash(f"Akun '{username.strip()}' berhasil diperbarui.")
                    st.rerun()
                except (ValueError, PermissionError) as e:
                    st.error(str(e))

        st.divider()
        st.markdown("**Hapus akun**")
        konfirmasi = st.checkbox(
            f"Ya, hapus akun {akun['username']}", key="konfirmasi_hapus_akun"
        )
        if st.button("Hapus Akun", disabled=not konfirmasi, key="tombol_hapus_akun"):
            try:
                db.hapus_pengguna(pilihan, pengguna=user)
                flash(f"Akun '{akun['username']}' berhasil dihapus.")
                st.rerun()
            except (ValueError, PermissionError) as e:
                st.error(str(e))

    with tab_matriks:
        st.markdown("**A. Daftar Tindakan/Fitur dan Hak Akses**")
        data = []
        for aksi, nama in db.AKSI_UTAMA:
            data.append({
                "Tindakan": nama,
                "Admin": "✓" if db.bisa({"role": db.ROLE_ADMIN}, aksi) else "–",
                "Petugas": "✓" if db.bisa({"role": db.ROLE_PETUGAS}, aksi) else "–",
                "Peminjam": "✓" if db.bisa({"role": db.ROLE_PEMINJAM}, aksi) else "–",
                "Ketua": "✓" if db.bisa({"role": db.ROLE_KETUA}, aksi) else "–",
                "Koordinator": "✓" if db.bisa({"role": db.ROLE_KOORDINATOR}, aksi) else "–",
                "Bendahara": "✓" if db.bisa({"role": db.ROLE_BENDAHARA}, aksi) else "–",
            })
        st.dataframe(pd.DataFrame(data), hide_index=True)
        st.caption(
            "Admin/Petugas **mencatat** peminjaman atas nama peminjam, "
            "sedangkan Peminjam **mengajukan** untuk dirinya sendiri. "
            "Role Ketua, Koordinator, dan Bendahara hanya memiliki akses "
            "dashboard KPI (read-only). Pembatasan role juga diterapkan di "
            "backend (`db.pastikan`), bukan hanya menyembunyikan menu."
        )

        st.divider()
        st.markdown("**B. Batas Kewenangan Pengguna**")
        batas = [
            ("Menghapus atau mengubah data inventaris", "Boleh",
             "Sesuai kewenangan", "Tidak boleh"),
            ("Mengubah jumlah stok barang", "Boleh",
             "Boleh sesuai tugas", "Tidak boleh"),
            ("Menyetujui pengajuan peminjaman", "Boleh",
             "Boleh sesuai penugasan", "Tidak boleh"),
            ("Menentukan kompensasi kerusakan", "Boleh",
             "Memeriksa dan memberi usulan", "Tidak boleh"),
            ("Mengelola kas masuk dan keluar", "Boleh",
             "Sesuai kewenangan", "Tidak boleh"),
            ("Melihat laporan keuangan", "Boleh",
             "Sesuai kewenangan", "Tidak boleh"),
            ("Melihat audit trail", "Boleh", "Tidak boleh", "Tidak boleh"),
            ("Mengajukan peminjaman", "Tidak untuk fungsi admin",
             "Tidak untuk fungsi petugas", "Boleh"),
            ("Melihat riwayat peminjaman", "Semua transaksi",
             "Sesuai tugas", "Milik sendiri"),
            ("Melaporkan kerusakan barang", "Boleh", "Boleh", "Boleh"),
            ("Mengajukan pengembalian barang", "Tidak untuk fungsi admin",
             "Tidak untuk fungsi petugas", "Boleh"),
        ]
        st.dataframe(
            pd.DataFrame(
                batas,
                columns=["Tindakan", "Admin", "Petugas", "Peminjam"],
            ),
            hide_index=True,
        )


# ---------------------------------------------------------------------------
# Audit trail (Admin)
# ---------------------------------------------------------------------------


def halaman_audit():
    if not boleh("lihat_audit"):
        return
    user = pengguna()
    st.header("🧾 Audit Trail")
    st.caption(
        "Riwayat aktivitas pengguna. Catatan audit hanya dapat ditambah dan "
        "tidak memiliki fitur hapus/ubah."
    )
    c1, c2 = st.columns([3, 1])
    cari = c1.text_input(
        "Cari aktivitas", placeholder="Pengguna, role, aksi, atau keterangan...",
        key="cari_audit",
    )
    limit = c2.number_input(
        "Maksimal baris", min_value=10, max_value=2000, value=300, step=50,
        key="limit_audit",
    )
    rows = db.list_audit(cari, int(limit), pengguna=user)
    if not rows:
        st.info("Belum ada aktivitas yang tercatat.")
        return
    df = ke_dataframe(rows)
    df = df.rename(columns={
        "id": "ID", "waktu": "Waktu", "pengguna": "Pengguna", "role": "Role",
        "aksi": "Jenis Aktivitas", "keterangan": "Keterangan",
        "detail": "Perubahan",
    })
    st.dataframe(
        df[["ID", "Waktu", "Pengguna", "Role", "Jenis Aktivitas",
            "Keterangan", "Perubahan"]],
        hide_index=True,
    )
    unduh_csv(df, "audit_trail.csv", "unduh_audit")


# ---------------------------------------------------------------------------
# Navigasi berbasis role
# ---------------------------------------------------------------------------


def halaman_ajukan_pengembalian():
    if not boleh("ajukan_pengembalian"):
        return
    user = pengguna()
    st.header("📤 Ajukan Pengembalian")
    st.caption(
        "Ajukan pengembalian untuk barang yang sedang Anda pinjam. "
        "Petugas akan memproses pengembalian saat barang diterima."
    )
    loans = db.list_peminjaman(pengguna=user)
    aktif = [
        l for l in loans
        if l["status_tampil"] in ("Berjalan", "Sebagian", "Terlambat")
    ]
    if not aktif:
        st.info("Tidak ada peminjaman aktif yang perlu dikembalikan.")
        return

    for loan in aktif:
        sudah = int(loan["permintaan_kembali"] or 0) == 1
        judul = (
            f"#{loan['id']} — {tanggal_indo(loan['tanggal_pinjam'])} "
            f"s.d. {tanggal_indo(loan['batas_kembali'])} · {loan['status_tampil']}"
        )
        with st.expander(judul, expanded=not sudah):
            detail = db.detail_peminjaman(loan["id"])
            if detail:
                df = ke_dataframe(detail)[["nama", "jumlah", "jumlah_kembali"]]
                df["Sisa"] = df["jumlah"] - df["jumlah_kembali"]
                df = df.rename(columns={
                    "nama": "Barang", "jumlah": "Dipinjam",
                    "jumlah_kembali": "Sudah Kembali",
                })
                st.dataframe(df[["Barang", "Dipinjam", "Sudah Kembali", "Sisa"]],
                             hide_index=True)
            if sudah:
                tgl = tanggal_indo(loan["tanggal_permintaan_kembali"]) or "-"
                st.success(f"Permintaan pengembalian sudah dikirim ({tgl}).")
                cat = (loan["catatan_permintaan_kembali"] or "").strip()
                if cat:
                    st.caption(f"Catatan: {cat}")
            else:
                catatan = st.text_input(
                    "Catatan untuk petugas (opsional)",
                    key=f"catatan_kembali_{loan['id']}",
                    placeholder="Contoh: barang akan dikembalikan besok pagi",
                )
                if st.button(
                    "Ajukan Pengembalian",
                    key=f"ajukan_kembali_{loan['id']}",
                    type="primary",
                ):
                    try:
                        db.ajukan_pengembalian(
                            loan["id"], catatan=catatan, pengguna=user
                        )
                        flash(
                            f"Permintaan pengembalian untuk transaksi #{loan['id']} "
                            "berhasil dikirim."
                        )
                        st.rerun()
                    except (ValueError, PermissionError) as e:
                        st.error(str(e))


MENU = {
    "dashboard": ("🏠 Dashboard", halaman_dashboard),
    "barang": ("📦 Data Barang", halaman_barang),
    "peminjam": ("👥 Data Peminjam", halaman_peminjam),
    "ajukan": ("📝 Ajukan Peminjaman", halaman_ajukan),
    "pengajuan": ("📥 Pengajuan", halaman_pengajuan),
    "penyerahan": ("📦 Penyerahan", halaman_penyerahan),
    "pengembalian": ("📤 Pengembalian", halaman_pengembalian),
    "kerusakan": ("🛠️ Kerusakan & Hilang", halaman_kerusakan),
    "kompensasi": ("💸 Kompensasi", halaman_kompensasi),
    "keuangan": ("💰 Keuangan", halaman_keuangan),
    "riwayat": ("🗂️ Riwayat Transaksi", halaman_riwayat),
    "laporan": ("📊 Laporan", halaman_laporan),
    "akses": ("🔐 Akun & Role", halaman_akses),
    "audit": ("🧾 Audit Trail", halaman_audit),
    "status": ("📌 Status Pengajuan", None),
    "ajukan_pengembalian": ("📤 Ajukan Pengembalian", halaman_ajukan_pengembalian),
}

MENU_ROLE = {
    db.ROLE_ADMIN: [
        "dashboard", "barang", "peminjam", "ajukan", "pengajuan", "penyerahan",
        "pengembalian", "kerusakan", "kompensasi", "keuangan",
        "riwayat", "laporan", "akses", "audit",
    ],
    db.ROLE_PETUGAS: [
        "dashboard", "barang", "peminjam", "ajukan", "pengajuan", "penyerahan",
        "pengembalian", "kerusakan", "keuangan", "riwayat", "laporan",
    ],
    db.ROLE_PEMINJAM: [
        "dashboard", "barang", "ajukan", "status", "ajukan_pengembalian",
        "kerusakan", "riwayat",
    ],
    db.ROLE_KETUA: ["dashboard"],
    db.ROLE_KOORDINATOR: ["dashboard"],
    db.ROLE_BENDAHARA: ["dashboard"],
}


def halaman_status_peminjam():
    if not boleh("lihat_status"):
        return
    user = pengguna()
    st.header("📌 Status Pengajuan Saya")
    st.caption("Pantau status pengajuan dan riwayat peminjaman milik Anda.")
    loans = db.list_peminjaman(pengguna=user)
    tabel_transaksi(loans, kolom_tambahan={"status_pengajuan": "Status Pengajuan"})
    if loans:
        opsi = {
            l["id"]: f'#{l["id"]} — {tanggal_indo(l["tanggal_pinjam"])} '
                     f'· {l["status_tampil"]}'
            for l in loans
        }
        pilihan = st.selectbox(
            "Lihat detail", list(opsi), format_func=lambda i: opsi[i],
            key="status_pilih",
        )
        detail_transaksi_ringkas(pilihan)


MENU["status"] = ("📌 Status Pengajuan", halaman_status_peminjam)

user = pengguna()
role = user["role"]
kunci_menu = MENU_ROLE.get(role, ["dashboard"])
# Admin/Petugas mencatat peminjaman atas nama peminjam, bukan mengajukan
# untuk dirinya sendiri; Peminjam tetap memakai label "Ajukan Peminjaman".
LABEL_KHUSUS = {
    (db.ROLE_ADMIN, "ajukan"): "📝 Catat Peminjaman",
    (db.ROLE_PETUGAS, "ajukan"): "📝 Catat Peminjaman",
}
label_menu = {
    k: LABEL_KHUSUS.get((role, k), MENU[k][0]) for k in kunci_menu
}

with st.sidebar:
    st.markdown("## 📦 Peminjaman Barang")
    st.caption("HMJ Administrasi Bisnis · Politeknik Negeri Semarang")
    pilihan_label = st.radio(
        "Menu", list(label_menu.values()), label_visibility="collapsed"
    )
    if role in db.ROLE_KEPUTUSAN:
        st.caption("Akses: **Dashboard KPI** (read-only)")
    elif role == db.ROLE_PEMINJAM:
        st.caption(
            "Alur: **Ajukan** → **Persetujuan** → **Penyerahan** → "
            "**Pengembalian**"
        )
    else:
        st.caption(
            "Alur: **Catat** → **Persetujuan** → **Penyerahan** → "
            "**Pengembalian**"
        )
    pilihan_menu = next(
        k for k, v in label_menu.items() if v == pilihan_label
    )
    st.divider()
    stat = db.statistik()
    st.caption(
        f"📌 {stat['pengajuan_menunggu']} menunggu · "
        f"{stat['transaksi_berjalan']} proses · {stat['terlambat']} terlambat"
    )
    st.caption("🗄️ Database: `data_hmj.db`")
    st.divider()
    st.markdown(
        f"👤 **{user['nama']}**  \n"
        f'<span class="role-badge">{role}</span>',
        unsafe_allow_html=True,
    )
    if st.button("Keluar", use_container_width=True):
        db.catat_logout(user)
        st.session_state.pop("pengguna", None)
        st.rerun()

MENU[pilihan_menu][1]()
