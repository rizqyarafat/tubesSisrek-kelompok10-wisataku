"""
app.py — GUI Streamlit
======================
Jalankan dengan:   streamlit run app.py

File ini hanya mengurus TAMPILAN. Logikanya ada di:
  knowledge_base.py  -> membaca ontology
  rules.py           -> daftar aturan IF-THEN
  engine.py          -> forward chaining, filter, skor, relaksasi, critiquing
  knowledge_graph.py -> visualisasi knowledge graph
"""
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from engine import JENIS_KRITIK, buat_kritik, rekomendasikan
from knowledge_base import KnowledgeBase
from knowledge_graph import LEGENDA, RELASI, WARNA, dot_hierarki, gambar
from rules import NAMA_BULAN, RULES, rupiah

NAMA_KELOMPOK = "Kelompok 10"   
ANGGOTA = ["Alexandra Yohana daris Naibaho (103012330136)", "Axel Davin Lazar Panenggak (103012330386)", "Jorgha Meshal Ramadhan (103012300113)", "Mochammad Rizqy Arafat (103012300192)"]

st.set_page_config(page_title="WisataKu — Rekomendasi Destinasi Wisata", page_icon="🏝️", layout="wide")


@st.cache_resource
def muat_kb():
    return KnowledgeBase()


kb = muat_kb()
ss = st.session_state
ss.setdefault("input", None)
ss.setdefault("kritik", [])


def rantai_kelas(d):
    """Pantai ⊂ Pesisir & Laut ⊂ Wisata Alam"""
    teks = []
    for k in d.kelas:
        rantai = [k] + kb.superkelas_dari(k)[:-1]      # tanpa 'Destinasi'
        teks.append(" ⊂ ".join(kb.label(x) for x in rantai))
    return "  |  ".join(teks)


# ============================================================================
# SIDEBAR — pertanyaan ke pengguna
# ============================================================================
with st.sidebar:
    st.markdown("## 🧳 Rencana Liburanmu")
    st.caption("Jawab beberapa pertanyaan, sistem akan menalar destinasi yang paling cocok.")

    with st.form("form_input"):
        opsi_minat = [k for _, k in kb.pohon("Destinasi")[1:]]
        level_minat = {k: lvl for lvl, k in kb.pohon("Destinasi")}
        minat = st.multiselect(
            "1. Jenis wisata yang diminati", opsi_minat, placeholder="Semua jenis wisata",
            format_func=lambda k: "　" * (level_minat[k] - 1) + kb.label(k),
            help="Diambil dari hierarki kelas ontology. Memilih kelas induk otomatis mencakup subkelasnya.")

        opsi_akt = []
        for _, k in kb.pohon("Aktivitas")[1:]:
            opsi_akt.append(k)
            opsi_akt += sorted(kb.individu_dari(k))
        aktivitas = st.multiselect(
            "2. Aktivitas yang diinginkan", opsi_akt, placeholder="Pilih aktivitas",
            format_func=lambda a: f"[Semua] {kb.label(a)}" if a in kb.kelas else f"　{kb.label(a)}")

        rombongan = st.radio("3. Pergi bersama", ["solo", "pasangan", "keluarga", "teman"],
                             format_func=kb.label, horizontal=True, index=1)
        anak_lansia = st.checkbox("Membawa anak kecil atau lansia")
        gaya = st.select_slider("4. Gaya liburan", ["Santai", "Seimbang", "Petualang"], value="Seimbang")
        pilihan_budget = list(range(500_000, 5_000_001, 250_000)) + list(range(5_500_000, 20_000_001, 500_000))
        budget = st.select_slider("5. Budget per orang (di luar tiket pesawat)", pilihan_budget,
                                  value=3_000_000, format_func=rupiah)
        durasi = st.slider("6. Lama liburan (hari)", 1, 10, 3)
        bulan = st.selectbox("7. Bulan keberangkatan", list(range(1, 13)), index=11,
                             format_func=lambda b: NAMA_BULAN[b])
        pulau = st.multiselect("8. Pulau tujuan (opsional)", kb.pulau, placeholder="Semua pulau")

        if st.form_submit_button("🔍 Cari Rekomendasi", type="primary", width="stretch"):
            ss.input = dict(minat=minat, aktivitas=aktivitas, rombongan=rombongan,
                            anak_lansia=anak_lansia, gaya=gaya, budget_total=int(budget),
                            durasi=durasi, bulan=bulan, pulau_pilihan=pulau)
            ss.kritik = []

    st.divider()
    st.caption(f"**{NAMA_KELOMPOK}**  \n" + "  \n".join(ANGGOTA))

# ============================================================================
# HEADER
# ============================================================================
st.title("🏝️ WisataKu")
st.markdown("**Sistem rekomendasi destinasi wisata Indonesia berbasis pengetahuan** — "
            "ontology + knowledge graph + rule-based reasoning")

tab_rek, tab_kb, tab_kg, tab_data = st.tabs(
    ["🎯 Rekomendasi", "📚 Basis Pengetahuan", "🕸️ Knowledge Graph", "🗂️ Data Destinasi"])

hasil = rekomendasikan(kb, ss.input, ss.kritik) if ss.input else None

# ============================================================================
# TAB 1 — REKOMENDASI
# ============================================================================
with tab_rek:
    if not hasil:
        st.info("👈 Isi rencana liburanmu di panel kiri, lalu klik **Cari Rekomendasi**.")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Destinasi di basis pengetahuan", len(kb.destinasi))
        c2.metric("Kelas ontology", len(kb.kelas))
        c3.metric("Aturan (rules)", len(RULES))
        c4.metric("Triple knowledge graph", len(kb.g))
        st.markdown("""
#### Cara kerja sistem
1. **Pertanyaan** — kamu menjawab kebutuhan liburan (minat, budget, durasi, rombongan, bulan).
2. **Penalaran (forward chaining)** — aturan IF-THEN menurunkan fakta baru, misalnya
   *Desember → musim hujan → risiko pendakian tinggi → hindari gunung berat*.
3. **Penalaran ontology** — memilih *Wisata Alam* otomatis mencakup Pantai, Gunung, Danau, dll.
4. **Filter & skor** — destinasi yang melanggar batasan dibuang, sisanya diberi skor dari preferensi.
5. **Penjelasan & kritik** — setiap rekomendasi disertai alasannya, dan kamu bisa memberi kritik
   seperti *"lebih murah"* atau *"lebih santai"* untuk memperbaiki hasil.
""")
    else:
        wm = hasil.wm
        f = wm.fakta

        # --- fakta turunan hasil inferensi ---
        st.markdown("#### 🧠 Fakta hasil penalaran")
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Musim", f.get("musim", "-"))
        c2.metric("Budget harian", rupiah(f.get("budget_harian", 0)))
        c3.metric("Kelas budget", f.get("kelas_budget", "-"))
        c4.metric("Fisik maksimal", {1: "Ringan", 2: "Sedang", 3: "Berat"}.get(f.get("fisik_maks"), "-"))
        c5.metric("Akses maksimal", {1: "Mudah", 2: "Sedang", 3: "Sulit"}.get(f.get("akses_maks"), "Bebas"))

        for p in wm.peringatan:
            st.warning(p, icon="⚠️")
        if hasil.dilonggarkan:
            st.info("Tidak ada destinasi yang memenuhi **semua** syarat, jadi sistem **melonggarkan** "
                    "syarat yang paling tidak penting: "
                    + "; ".join(f"**{b.teks}** ({b.rule})" for b in hasil.dilonggarkan), icon="🪢")
        if hasil.kritik_gagal:
            st.error("Tidak ada destinasi yang memenuhi kritik terakhir, jadi kritik itu diabaikan.")
        if ss.kritik:
            cols = st.columns([5, 1])
            cols[0].markdown("**Kritik aktif:** " + " · ".join(f"`{k.teks}`" for k in ss.kritik))
            if cols[1].button("↺ Hapus kritik"):
                ss.kritik = []
                st.rerun()

        if not hasil.rekomendasi:
            st.error("Tidak ada destinasi yang cocok. Coba longgarkan budget, durasi, atau pilihan pulau.")
        else:
            st.markdown(f"#### ✨ {len(hasil.rekomendasi)} rekomendasi teratas")
            for i, r in enumerate(hasil.rekomendasi, 1):
                d = r.dest
                with st.container(border=True):
                    kiri, kanan = st.columns([3, 1])
                    with kiri:
                        st.markdown(f"### {i}. {d.nama}")
                        st.caption(f"📍 {d.provinsi}, {d.pulau}  ·  🏷️ {rantai_kelas(d)}")
                        st.write(d.deskripsi)
                        st.markdown(
                            f"💰 **{rupiah(d.biaya)}**/hari  ·  🥾 Fisik **{d.fisik}**  ·  "
                            f"🚗 Akses **{d.akses}**  ·  🗓️ Ideal {d.durasi_min}–{d.durasi_max} hari  \n"
                            "🎯 " + ", ".join(kb.label(a) for a in d.aktivitas))
                    with kanan:
                        st.metric("Skor kecocokan", f"{r.skor:.0f}%")
                        st.progress(min(r.skor / 100, 1.0))
                    with st.expander("💡 Kenapa direkomendasikan?"):
                        st.markdown("**Syarat wajib yang terpenuhi:**")
                        for b in r.batasan_terpenuhi:
                            st.markdown(f"- ✅ {b.teks} — *{b.rule}*")
                        for b in hasil.dilonggarkan:
                            if b.cek(d):
                                st.markdown(f"- ✅ {b.teks} — *{b.rule}* (sempat dilonggarkan, tetap terpenuhi)")
                            else:
                                st.markdown(f"- ⚠️ **Tidak memenuhi:** {b.teks} — *{b.rule}* (dilonggarkan)")
                        if r.rincian:
                            st.markdown("**Penilaian preferensi:**")
                            for p, s, ket in r.rincian:
                                ikon = "🟢" if s >= 0.99 else ("🟡" if s > 0 else "⚪")
                                st.markdown(f"- {ikon} {p.teks}: **{s * 100:.0f}%** × bobot {p.bobot} "
                                            f"— {ket} — *{p.rule}*")

            # --- critiquing ---
            acuan = hasil.rekomendasi[0].dest
            st.markdown(f"#### 🗣️ Kurang sreg dengan **{acuan.nama}**? Beri kritik")
            st.caption("Kritik ditambahkan sebagai batasan baru relatif terhadap rekomendasi #1 "
                       "(teknik *critiquing* pada knowledge-based recommender).")
            cols = st.columns(len(JENIS_KRITIK))
            for col, (jenis, label) in zip(cols, JENIS_KRITIK.items()):
                if col.button(label, width="stretch", key=f"kritik_{jenis}"):
                    ss.kritik = ss.kritik + [buat_kritik(jenis, acuan)]
                    st.rerun()

        # --- penjelasan penolakan ---
        with st.expander("❓ Kenapa destinasi tertentu tidak direkomendasikan?"):
            ids_rek = {r.dest.id for r in hasil.rekomendasi}
            lain = [d for d in kb.destinasi if d.id not in ids_rek]
            pilih_id = st.selectbox("Pilih destinasi", [d.id for d in lain],
                                    format_func=lambda i: kb.cari(i).nama)
            if pilih_id:
                pilih = kb.cari(pilih_id)
                gagal = hasil.alasan_ditolak(pilih)
                if gagal:
                    for b in gagal:
                        st.markdown(f"- ❌ Tidak memenuhi: **{b.teks}** — *{b.rule}*")
                else:
                    st.markdown("- Memenuhi semua syarat, tetapi **skornya lebih rendah** dari 5 besar.")

        # --- jejak inferensi ---
        with st.expander("🔗 Jejak inferensi (forward chaining)"):
            st.caption("Setiap iterasi menjalankan rule yang kondisinya terpenuhi. Fakta baru dari "
                       "satu iterasi bisa memicu rule lain di iterasi berikutnya.")
            peta = {r.id: r for r in RULES}
            for n, iterasi in enumerate(hasil.jejak, 1):
                st.markdown(f"**Iterasi {n}**")
                for rule, log in iterasi:
                    st.markdown(f"- `{rule.id}` IF *{rule.jika}* → " + "; ".join(log))
            st.caption(f"Selesai setelah {len(hasil.jejak)} iterasi — tidak ada rule baru yang terpicu.")

        # --- knowledge graph hasil ---
        if hasil.rekomendasi:
            with st.expander("🕸️ Knowledge graph rekomendasi (3 teratas)", expanded=False):
                sorot = set(f.get("aktivitas_target", set())) | set(f.get("kelas_target", set()))
                if f.get("rombongan"):
                    sorot.add(f["rombongan"])
                st.caption("Node berbingkai kuning = cocok dengan input kamu.")
                components.html(
                    gambar(kb, fokus={r.dest.id for r in hasil.rekomendasi[:3]}, sorot=sorot,
                           relasi={k for k in RELASI}, tinggi=560), height=580)

# ============================================================================
# TAB 2 — BASIS PENGETAHUAN
# ============================================================================
with tab_kb:
    st.markdown("### 1️⃣ Ontology — hierarki kelas")
    st.caption("File: `data/ontology.owl` (bisa dibuka di Protégé). Panah menunjuk ke superkelas (subClassOf).")
    c1, c2 = st.columns([3, 2])
    c1.graphviz_chart(dot_hierarki(kb, "Destinasi"), width="stretch")
    c2.graphviz_chart(dot_hierarki(kb, "Aktivitas"), width="content")
    c2.graphviz_chart(dot_hierarki(kb, "Lokasi"), width="content")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Object property**")
        st.dataframe(pd.DataFrame([
            ("terletakDi", "Destinasi", "Provinsi"), ("bagianDariPulau", "Provinsi", "Pulau"),
            ("punyaAktivitas", "Destinasi", "Aktivitas"), ("cocokUntuk", "Destinasi", "TipeWisatawan"),
            ("punyaTingkatFisik", "Destinasi", "TingkatFisik"), ("punyaAkses", "Destinasi", "TingkatAkses"),
        ], columns=["Properti", "Domain", "Range"]), hide_index=True, width="stretch")
    with c2:
        st.markdown("**Datatype property**")
        st.dataframe(pd.DataFrame([
            ("biayaPerHari", "Destinasi", "integer"), ("durasiMin / durasiMax", "Destinasi", "integer"),
            ("bulanTerbaik", "Destinasi", "integer (1–12)"), ("deskripsi", "Destinasi", "string"),
            ("level", "TingkatFisik / TingkatAkses", "integer"), ("mencakupBulan", "Musim", "integer"),
        ], columns=["Properti", "Domain", "Range"]), hide_index=True, width="stretch")

    st.markdown(f"### 2️⃣ Rules — {len(RULES)} aturan IF-THEN")
    terpicu = {r.id for it in hasil.jejak for r, _ in it} if hasil else set()
    df_rules = pd.DataFrame([{
        "ID": r.id, "Kelompok": r.kelompok, "IF (jika)": r.jika, "THEN (maka)": r.maka,
        "Terpicu": "✅" if r.id in terpicu else ""} for r in RULES])
    if not hasil:
        df_rules = df_rules.drop(columns="Terpicu")
    st.dataframe(df_rules, hide_index=True, width="stretch", height=600, column_config={
        "ID": st.column_config.TextColumn(width=50),
        "Kelompok": st.column_config.TextColumn(width=140),
        "IF (jika)": st.column_config.TextColumn(width=330),
        "THEN (maka)": st.column_config.TextColumn(width=470),
        "Terpicu": st.column_config.TextColumn(width=60)})

# ============================================================================
# TAB 3 — KNOWLEDGE GRAPH
# ============================================================================
with tab_kg:
    st.markdown("### Knowledge graph destinasi wisata")
    st.caption(f"Dibangun langsung dari {len(kb.g)} triple di ontology. Geser node untuk merapikan, "
               "scroll untuk zoom, arahkan kursor ke node untuk detail.")
    pilihan_rel = st.multiselect(
        "Relasi yang ditampilkan", list(RELASI.values()),
        default=["tipe", "subClassOf", "punyaAktivitas", "terletakDi", "bagianDari"])
    fokus = st.multiselect("Fokus ke destinasi (kosongkan = semua, graf akan sangat ramai)",
                           [d.id for d in kb.destinasi], placeholder="Semua destinasi",
                           default=["raja_ampat", "banda_neira", "candi_borobudur", "danau_toba", "tana_toraja"],
                           format_func=lambda i: kb.cari(i).nama)
    st.markdown(" ".join(
        f"<span style='background:{WARNA[k]};color:white;padding:2px 8px;border-radius:8px;"
        f"font-size:0.8em;margin-right:4px'>{v}</span>" for k, v in LEGENDA.items()),
        unsafe_allow_html=True)
    rel = {p for p, nama in RELASI.items() if nama in pilihan_rel}
    if rel:
        components.html(gambar(kb, fokus=set(fokus) or None, relasi=rel, tinggi=720),
                        height=740)

# ============================================================================
# TAB 4 — DATA
# ============================================================================
with tab_data:
    st.markdown(f"### {len(kb.destinasi)} destinasi di basis pengetahuan")
    st.caption("Biaya adalah perkiraan per orang per hari (penginapan, makan, aktivitas lokal), "
               "di luar tiket pesawat. Data untuk keperluan akademik.")
    st.dataframe(pd.DataFrame([{
        "Destinasi": d.nama, "Kelas": ", ".join(kb.label(k) for k in d.kelas),
        "Provinsi": d.provinsi, "Pulau": d.pulau, "Biaya/hari": d.biaya,
        "Fisik": d.fisik, "Akses": d.akses, "Durasi": f"{d.durasi_min}–{d.durasi_max} hari",
        "Bulan terbaik": ", ".join(NAMA_BULAN[b][:3] for b in d.bulan_terbaik),
        "Cocok untuk": ", ".join(kb.label(t) for t in d.cocok_untuk),
        "Aktivitas": ", ".join(kb.label(a) for a in d.aktivitas),
    } for d in kb.destinasi]), hide_index=True, width="stretch", height=600,
        column_config={"Biaya/hari": st.column_config.NumberColumn(format="Rp %d")})
