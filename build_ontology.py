"""
build_ontology.py
=================
Membangun file ontology OWL (data/ontology.owl) dari:
  1. Skema/TBox  -> didefinisikan di file ini (kelas, hierarki, properti)
  2. Data/ABox   -> diambil dari data/destinasi.json (individu destinasi)

File .owl hasilnya bisa dibuka di Protégé (https://protege.stanford.edu)
untuk melihat hierarki kelas dan gambar ontology.

Jalankan ulang skrip ini setiap kali data/destinasi.json diubah:
    python build_ontology.py
"""
import json
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

BASE = Path(__file__).parent
WIS = Namespace("http://www.semanticweb.org/kelompok/ontologi-wisata#")

# ---------------------------------------------------------------------------
# 1. HIERARKI KELAS (TBox)   format: Kelas -> (Superkelas, Label)
# ---------------------------------------------------------------------------
KELAS = {
    # --- Destinasi ---
    "Destinasi":            (None, "Destinasi Wisata"),
    "DestinasiAlam":        ("Destinasi", "Wisata Alam"),
    "DestinasiPesisir":     ("DestinasiAlam", "Pesisir & Laut"),
    "Pantai":               ("DestinasiPesisir", "Pantai"),
    "TamanLaut":            ("DestinasiPesisir", "Taman Laut"),
    "DestinasiPegunungan":  ("DestinasiAlam", "Pegunungan"),
    "Gunung":               ("DestinasiPegunungan", "Gunung"),
    "DataranTinggi":        ("DestinasiPegunungan", "Dataran Tinggi"),
    "Danau":                ("DestinasiAlam", "Danau"),
    "TamanNasional":        ("DestinasiAlam", "Taman Nasional & Satwa"),
    "DestinasiBudaya":      ("Destinasi", "Wisata Budaya & Sejarah"),
    "Candi":                ("DestinasiBudaya", "Candi"),
    "DesaAdat":             ("DestinasiBudaya", "Desa Adat"),
    "KawasanSejarah":       ("DestinasiBudaya", "Kawasan Sejarah"),
    "DestinasiKota":        ("Destinasi", "Wisata Kota, Kuliner & Belanja"),
    # --- Aktivitas ---
    "Aktivitas":            (None, "Aktivitas"),
    "AktivitasAir":         ("Aktivitas", "Aktivitas Air"),
    "AktivitasPetualangan": ("Aktivitas", "Aktivitas Petualangan"),
    "AktivitasBudaya":      ("Aktivitas", "Aktivitas Budaya"),
    "AktivitasPemandangan": ("Aktivitas", "Menikmati Pemandangan"),
    "AktivitasSantai":      ("Aktivitas", "Aktivitas Santai"),
    "AktivitasSatwa":       ("Aktivitas", "Mengamati Satwa"),
    # --- Konsep pendukung ---
    "Lokasi":               (None, "Lokasi"),
    "Pulau":                ("Lokasi", "Pulau / Kepulauan"),
    "Provinsi":             ("Lokasi", "Provinsi"),
    "TipeWisatawan":        (None, "Tipe Wisatawan"),
    "Musim":                (None, "Musim"),
    "TingkatFisik":         (None, "Tingkat Kesulitan Fisik"),
    "TingkatAkses":         (None, "Tingkat Kemudahan Akses"),
}

# Individu aktivitas -> (kelas, label)
AKTIVITAS = {
    "snorkeling": ("AktivitasAir", "Snorkeling"),
    "diving": ("AktivitasAir", "Diving / Selam"),
    "surfing": ("AktivitasAir", "Surfing"),
    "berenang": ("AktivitasAir", "Berenang"),
    "island_hopping": ("AktivitasAir", "Island Hopping"),
    "pendakian": ("AktivitasPetualangan", "Pendakian Gunung"),
    "trekking": ("AktivitasPetualangan", "Trekking / Jalan Kaki"),
    "camping": ("AktivitasPetualangan", "Camping"),
    "bersepeda": ("AktivitasPetualangan", "Bersepeda"),
    "jeep_tour": ("AktivitasPetualangan", "Jeep Tour"),
    "wisata_sejarah": ("AktivitasBudaya", "Wisata Sejarah"),
    "pertunjukan_budaya": ("AktivitasBudaya", "Pertunjukan Budaya"),
    "wisata_desa_adat": ("AktivitasBudaya", "Mengunjungi Desa Adat"),
    "sunrise": ("AktivitasPemandangan", "Melihat Sunrise"),
    "sunset": ("AktivitasPemandangan", "Melihat Sunset"),
    "fotografi": ("AktivitasPemandangan", "Fotografi"),
    "kuliner": ("AktivitasSantai", "Wisata Kuliner"),
    "belanja": ("AktivitasSantai", "Belanja"),
    "spa_relaksasi": ("AktivitasSantai", "Spa & Relaksasi"),
    "melihat_satwa": ("AktivitasSatwa", "Melihat Satwa Liar"),
}

TIPE_WISATAWAN = {
    "solo": "Solo Traveler",
    "pasangan": "Pasangan",
    "keluarga": "Keluarga (dengan anak)",
    "teman": "Rombongan Teman",
}

# Individu bertingkat: id -> (label, level). Level dipakai untuk membandingkan.
TINGKAT_FISIK = {"ringan": ("Fisik Ringan", 1), "sedang": ("Fisik Sedang", 2), "berat": ("Fisik Berat", 3)}
TINGKAT_AKSES = {"mudah": ("Akses Mudah", 1), "sedang": ("Akses Sedang", 2), "sulit": ("Akses Sulit", 3)}

MUSIM = {
    "Kemarau": [4, 5, 6, 7, 8, 9, 10],
    "Hujan": [11, 12, 1, 2, 3],
}

# Properti objek: nama -> (domain, range, label)
OBJECT_PROPERTIES = {
    "terletakDi": ("Destinasi", "Provinsi", "terletak di"),
    "bagianDariPulau": ("Provinsi", "Pulau", "bagian dari pulau"),
    "punyaAktivitas": ("Destinasi", "Aktivitas", "punya aktivitas"),
    "cocokUntuk": ("Destinasi", "TipeWisatawan", "cocok untuk"),
    "punyaTingkatFisik": ("Destinasi", "TingkatFisik", "tingkat fisik"),
    "punyaAkses": ("Destinasi", "TingkatAkses", "akses"),
}
# Properti data: nama -> (domain, tipe xsd, label)
DATA_PROPERTIES = {
    "biayaPerHari": ("Destinasi", XSD.integer, "perkiraan biaya per orang per hari (Rp)"),
    "durasiMin": ("Destinasi", XSD.integer, "durasi minimal (hari)"),
    "durasiMax": ("Destinasi", XSD.integer, "durasi ideal maksimal (hari)"),
    "bulanTerbaik": ("Destinasi", XSD.integer, "bulan terbaik berkunjung (1-12)"),
    "deskripsi": ("Destinasi", XSD.string, "deskripsi"),
    "level": (None, XSD.integer, "level/urutan tingkat"),
    "mencakupBulan": ("Musim", XSD.integer, "bulan yang termasuk musim ini"),
}


def slug(text: str) -> str:
    """'Jawa Timur' -> 'JawaTimur' (aman dipakai sebagai IRI)."""
    return "".join(ch for ch in text.title() if ch.isalnum())


def build() -> Graph:
    g = Graph()
    g.bind("wis", WIS)
    g.bind("owl", OWL)

    onto = URIRef(str(WIS).rstrip("#"))
    g.add((onto, RDF.type, OWL.Ontology))
    g.add((onto, RDFS.label, Literal("Ontologi Destinasi Wisata Indonesia", lang="id")))

    # --- kelas & hierarki ---
    for nama, (parent, label) in KELAS.items():
        g.add((WIS[nama], RDF.type, OWL.Class))
        g.add((WIS[nama], RDFS.label, Literal(label, lang="id")))
        if parent:
            g.add((WIS[nama], RDFS.subClassOf, WIS[parent]))

    # --- properti ---
    for nama, (dom, rng, label) in OBJECT_PROPERTIES.items():
        g.add((WIS[nama], RDF.type, OWL.ObjectProperty))
        g.add((WIS[nama], RDFS.domain, WIS[dom]))
        g.add((WIS[nama], RDFS.range, WIS[rng]))
        g.add((WIS[nama], RDFS.label, Literal(label, lang="id")))
    for nama, (dom, xsd_type, label) in DATA_PROPERTIES.items():
        g.add((WIS[nama], RDF.type, OWL.DatatypeProperty))
        if dom:
            g.add((WIS[nama], RDFS.domain, WIS[dom]))
        g.add((WIS[nama], RDFS.range, xsd_type))
        g.add((WIS[nama], RDFS.label, Literal(label, lang="id")))

    def individu(iri, kelas, label):
        g.add((iri, RDF.type, OWL.NamedIndividual))
        g.add((iri, RDF.type, WIS[kelas]))
        g.add((iri, RDFS.label, Literal(label, lang="id")))

    # --- individu pendukung ---
    for aid, (kelas, label) in AKTIVITAS.items():
        individu(WIS[aid], kelas, label)
    for tid, label in TIPE_WISATAWAN.items():
        individu(WIS[tid], "TipeWisatawan", label)
    for fid, (label, lvl) in TINGKAT_FISIK.items():
        individu(WIS[f"fisik_{fid}"], "TingkatFisik", label)
        g.add((WIS[f"fisik_{fid}"], WIS.level, Literal(lvl, datatype=XSD.integer)))
    for aid, (label, lvl) in TINGKAT_AKSES.items():
        individu(WIS[f"akses_{aid}"], "TingkatAkses", label)
        g.add((WIS[f"akses_{aid}"], WIS.level, Literal(lvl, datatype=XSD.integer)))
    for musim, bulan in MUSIM.items():
        individu(WIS[f"Musim{musim}"], "Musim", f"Musim {musim}")
        for b in bulan:
            g.add((WIS[f"Musim{musim}"], WIS.mencakupBulan, Literal(b, datatype=XSD.integer)))

    # --- individu destinasi (dari JSON) ---
    data = json.loads((BASE / "data" / "destinasi.json").read_text(encoding="utf-8"))
    for d in data:
        s = WIS[d["id"]]
        g.add((s, RDF.type, OWL.NamedIndividual))
        g.add((s, RDFS.label, Literal(d["nama"], lang="id")))
        for k in d["kelas"]:
            assert k in KELAS, f"Kelas tidak dikenal: {k} ({d['id']})"
            g.add((s, RDF.type, WIS[k]))

        pulau = WIS[f"pulau_{slug(d['pulau'])}"]
        prov = WIS[f"prov_{slug(d['provinsi'])}"]
        individu(pulau, "Pulau", d["pulau"])
        individu(prov, "Provinsi", d["provinsi"])
        g.add((prov, WIS.bagianDariPulau, pulau))
        g.add((s, WIS.terletakDi, prov))

        for a in d["aktivitas"]:
            assert a in AKTIVITAS, f"Aktivitas tidak dikenal: {a} ({d['id']})"
            g.add((s, WIS.punyaAktivitas, WIS[a]))
        for t in d["cocok_untuk"]:
            g.add((s, WIS.cocokUntuk, WIS[t]))
        g.add((s, WIS.punyaTingkatFisik, WIS[f"fisik_{d['tingkat_fisik']}"]))
        g.add((s, WIS.punyaAkses, WIS[f"akses_{d['akses']}"]))
        g.add((s, WIS.biayaPerHari, Literal(d["biaya_per_hari"], datatype=XSD.integer)))
        g.add((s, WIS.durasiMin, Literal(d["durasi_min"], datatype=XSD.integer)))
        g.add((s, WIS.durasiMax, Literal(d["durasi_max"], datatype=XSD.integer)))
        for b in d["bulan_terbaik"]:
            g.add((s, WIS.bulanTerbaik, Literal(b, datatype=XSD.integer)))
        g.add((s, WIS.deskripsi, Literal(d["deskripsi"], lang="id")))
    return g


if __name__ == "__main__":
    graph = build()
    out = BASE / "data" / "ontology.owl"
    graph.serialize(destination=out, format="xml")
    print(f"Ontology tersimpan di {out} ({len(graph)} triple)")
