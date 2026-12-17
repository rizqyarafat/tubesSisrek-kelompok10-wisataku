"""
knowledge_graph.py
==================
Membangun dan menggambar KNOWLEDGE GRAPH dari ontology.

Knowledge graph = kumpulan triple (subjek, predikat, objek), contoh:
    (Nusa Penida)  --punyaAktivitas-->  (Snorkeling)
    (Nusa Penida)  --terletakDi------>  (Bali)
    (Nusa Penida)  --rdf:type-------->  (Pantai)
    (Pantai)       --subClassOf------>  (Pesisir & Laut)

Triple-triple ini dibaca langsung dari file ontology.owl (rdflib), lalu
digambar sebagai graf interaktif dengan pyvis (node bisa digeser & di-zoom).
"""
from pyvis.network import Network
from rdflib.namespace import OWL, RDF, RDFS

from knowledge_base import WIS, KnowledgeBase, local

# Relasi yang ditampilkan: predikat -> label pada garis
RELASI = {
    RDF.type: "tipe",
    RDFS.subClassOf: "subClassOf",
    WIS.punyaAktivitas: "punyaAktivitas",
    WIS.terletakDi: "terletakDi",
    WIS.bagianDariPulau: "bagianDari",
    WIS.cocokUntuk: "cocokUntuk",
    WIS.punyaTingkatFisik: "tingkatFisik",
    WIS.punyaAkses: "akses",
}

WARNA = {
    "Destinasi": "#E4572E",
    "Kelas": "#4C72B0",
    "Aktivitas": "#2E9E5B",
    "Lokasi": "#8172B2",
    "TipeWisatawan": "#C9A227",
    "Tingkat": "#5AA9C8",
}
LEGENDA = {
    "Destinasi": "Individu destinasi",
    "Kelas": "Kelas ontology",
    "Aktivitas": "Aktivitas",
    "Lokasi": "Provinsi / Pulau",
    "TipeWisatawan": "Tipe wisatawan",
    "Tingkat": "Tingkat fisik / akses",
}


def jenis_node(kb: KnowledgeBase, iri) -> str:
    if (iri, RDF.type, OWL.Class) in kb.g:
        return "Kelas"
    tipe = {local(t) for t in kb.g.objects(iri, RDF.type)}
    semua = set()
    for t in tipe:
        if t in kb.kelas:
            semua |= {t, *kb.superkelas_dari(t)}
    if "Destinasi" in semua:
        return "Destinasi"
    if "Aktivitas" in semua:
        return "Aktivitas"
    if "Lokasi" in semua:
        return "Lokasi"
    if "TipeWisatawan" in semua:
        return "TipeWisatawan"
    return "Tingkat"


def triple_relevan(kb: KnowledgeBase, relasi=None):
    relasi = relasi or set(RELASI)
    for s, p, o in kb.g:
        if p not in relasi:
            continue
        if p == RDF.type and (o == OWL.NamedIndividual or o == OWL.Class or str(o).startswith(str(OWL))):
            continue
        if p == RDFS.subClassOf or p == RDF.type:
            # hanya kelas milik ontologi ini
            if not str(o).startswith(str(WIS)):
                continue
        yield s, p, o


OPSI_VIS = """
{
  "physics": {
    "solver": "forceAtlas2Based",
    "forceAtlas2Based": {"gravitationalConstant": -70, "centralGravity": 0.012,
                         "springLength": 110, "springConstant": 0.06, "avoidOverlap": 0.4},
    "stabilization": {"enabled": true, "iterations": 600, "fit": true}
  },
  "interaction": {"hover": true, "navigationButtons": true, "tooltipDelay": 120},
  "edges": {"smooth": {"type": "continuous"}}
}
"""


def gambar(kb: KnowledgeBase, fokus=None, sorot=None, relasi=None, tinggi=650,
           label_garis=None) -> str:
    """
    fokus : set id destinasi. Jika diisi, hanya destinasi tsb + tetangganya
            (+ rantai superkelasnya) yang digambar.
    sorot : set nama lokal node yang ditebalkan (mis. aktivitas/kelas yang cocok
            dengan input pengguna).
    Mengembalikan string HTML yang bisa ditanam di Streamlit.
    """
    sorot = sorot or set()
    triples = list(triple_relevan(kb, relasi))

    if fokus:
        fokus_iri = {WIS[d] for d in fokus}
        dipakai = [t for t in triples if t[0] in fokus_iri]
        # tambahkan rantai: provinsi -> pulau, kelas -> superkelas
        tambahan = {o for _, _, o in dipakai}
        perluas = True
        while perluas:
            perluas = False
            for s, p, o in triples:
                if s in tambahan and p in (RDFS.subClassOf, WIS.bagianDariPulau) and (s, p, o) not in dipakai:
                    dipakai.append((s, p, o))
                    if o not in tambahan:
                        tambahan.add(o)
                        perluas = True
        triples = dipakai
    if label_garis is None:
        label_garis = len(triples) <= 150    # graf besar: label garis hanya muncul saat hover

    net = Network(height=f"{tinggi}px", width="100%", directed=True,
                  cdn_resources="in_line", bgcolor="#FFFFFF", font_color="#222222")
    # graf besar: iterasi stabilisasi dikurangi supaya tetap cepat dimuat
    net.set_options(OPSI_VIS if len(triples) <= 800 else OPSI_VIS.replace('"iterations": 600', '"iterations": 150'))

    def tambah_node(iri):
        nid = local(iri)
        if nid in net.get_nodes():
            return nid
        jenis = jenis_node(kb, iri)
        label = kb.label(nid)
        disorot = nid in sorot
        net.add_node(
            nid, label=label, title=f"{label} [{LEGENDA[jenis]}] ({nid})",
            color={"background": WARNA[jenis], "border": "#FFB000" if disorot else WARNA[jenis]},
            borderWidth=6 if disorot else 1,
            shape="box" if jenis == "Kelas" else "dot",
            size=24 if jenis == "Destinasi" else 12,
            font={"color": "#FFFFFF" if jenis == "Kelas" else "#222222",
                  "size": 18 if jenis == "Destinasi" else 14},
        )
        return nid

    for s, p, o in triples:
        a, b = tambah_node(s), tambah_node(o)
        net.add_edge(a, b, label=RELASI[p] if label_garis else None, title=RELASI[p],
                     arrows="to", color="#C4C4C4", font={"size": 10, "color": "#888888", "strokeWidth": 0})

    html = net.generate_html(notebook=False)
    # buang CSS/JS bootstrap dari CDN (tidak dipakai) supaya graf jalan tanpa internet
    html = "\n".join(b for b in html.split("\n") if "bootstrap" not in b)
    # pastikan graf selalu pas di layar walaupun awalnya digambar di tab/expander tersembunyi
    html = html.replace("</body>", """<script>
(function () {
  function pas() { if (typeof network !== "undefined" && network) { network.redraw(); network.fit(); } }
  window.addEventListener("resize", function () { setTimeout(pas, 100); });
  var el = document.getElementById("mynetwork");
  if (el && window.IntersectionObserver) {
    new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) setTimeout(pas, 100); });
    }).observe(el);
  }
  setTimeout(pas, 1500);
})();
</script>
</body>""")
    return html


def dot_hierarki(kb: KnowledgeBase, akar="Destinasi") -> str:
    """Hierarki kelas dalam format Graphviz DOT (untuk st.graphviz_chart & laporan).
    Superkelas di kiri, subkelas di kanan; panah segitiga menunjuk ke superkelas
    (notasi subClassOf / generalisasi seperti di UML)."""
    baris = ["digraph G {", 'rankdir=LR; nodesep=0.15; ranksep=0.5;',
             'node [shape=box, style="rounded,filled", fillcolor="#4C72B0", fontcolor="white", '
             'fontname="Helvetica", fontsize=11, margin="0.15,0.05"];',
             'edge [color="#888888", dir=back, arrowtail=empty];']
    for level, k in kb.pohon(akar):
        warna = "#2B4C7E" if level == 0 else ("#4C72B0" if kb.subkelas_langsung(k) else "#7A9CCF")
        baris.append(f'"{k}" [label="{kb.label(k)}", fillcolor="{warna}"];')
        sup = kb.superkelas_langsung(k)
        if sup and level > 0:
            baris.append(f'"{sup}" -> "{k}";')
    baris.append("}")
    return "\n".join(baris)


if __name__ == "__main__":
    kb = KnowledgeBase()
    html = gambar(kb, fokus={"nusa_penida", "karimunjawa"})
    with open("contoh_graph.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("contoh_graph.html dibuat")
