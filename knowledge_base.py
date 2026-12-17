"""
knowledge_base.py
=================
Membaca ontology (data/ontology.owl) dan menyediakan akses yang mudah dipakai
oleh mesin inferensi dan GUI.

Di sinilah "penalaran ontology" terjadi, contohnya:
  - subkelas_dari("DestinasiAlam")  -> {DestinasiAlam, DestinasiPesisir, Pantai,
                                        TamanLaut, Gunung, ...}
    Jadi kalau pengguna memilih "Wisata Alam", destinasi bertipe Pantai juga
    ikut terpilih karena Pantai ⊂ DestinasiPesisir ⊂ DestinasiAlam.
  - aktivitas_dalam("AktivitasAir") -> {snorkeling, diving, surfing, ...}
"""
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from rdflib import Graph, Namespace
from rdflib.namespace import OWL, RDF, RDFS

WIS = Namespace("http://www.semanticweb.org/kelompok/ontologi-wisata#")
ONTOLOGY_PATH = Path(__file__).parent / "data" / "ontology.owl"


def local(iri) -> str:
    """IRI lengkap -> nama lokal. ...#Pantai -> 'Pantai'"""
    return str(iri).split("#")[-1]


@dataclass
class Destinasi:
    id: str
    nama: str
    kelas: list            # kelas langsung, mis. ["Pantai", "TamanLaut"]
    provinsi: str
    pulau: str
    aktivitas: list        # id aktivitas
    cocok_untuk: list      # id tipe wisatawan
    fisik: str             # ringan / sedang / berat
    fisik_level: int
    akses: str             # mudah / sedang / sulit
    akses_level: int
    biaya: int             # Rp per orang per hari
    durasi_min: int
    durasi_max: int
    bulan_terbaik: list
    deskripsi: str
    semua_kelas: set = field(default_factory=set)  # termasuk superkelas (hasil inferensi)


class KnowledgeBase:
    def __init__(self, path: Path = ONTOLOGY_PATH):
        self.g = Graph()
        self.g.parse(path, format="xml")

    # ------------------------------------------------------------------ util
    def label(self, nama_lokal: str) -> str:
        lbl = self.g.value(WIS[nama_lokal], RDFS.label)
        return str(lbl) if lbl else nama_lokal

    def _value(self, s, p):
        return self.g.value(s, p)

    # ------------------------------------------------------- hierarki kelas
    @cached_property
    def kelas(self) -> list:
        return sorted(local(c) for c in self.g.subjects(RDF.type, OWL.Class))

    def superkelas_langsung(self, kelas: str):
        sup = self.g.value(WIS[kelas], RDFS.subClassOf)
        return local(sup) if sup else None

    def subkelas_langsung(self, kelas: str) -> list:
        return sorted(local(c) for c in self.g.subjects(RDFS.subClassOf, WIS[kelas]))

    def subkelas_dari(self, kelas: str) -> set:
        """Penalaran transitif: semua subkelas (termasuk dirinya sendiri)."""
        hasil = {kelas}
        for sub in self.subkelas_langsung(kelas):
            hasil |= self.subkelas_dari(sub)
        return hasil

    def superkelas_dari(self, kelas: str) -> list:
        """Rantai superkelas: Pantai -> [DestinasiPesisir, DestinasiAlam, Destinasi]"""
        rantai, k = [], self.superkelas_langsung(kelas)
        while k:
            rantai.append(k)
            k = self.superkelas_langsung(k)
        return rantai

    def pohon(self, akar: str, level: int = 0) -> list:
        """Untuk ditampilkan sebagai tree: [(level, kelas), ...]"""
        baris = [(level, akar)]
        for sub in self.subkelas_langsung(akar):
            baris += self.pohon(sub, level + 1)
        return baris

    # ------------------------------------------------------------ individu
    def individu_dari(self, kelas: str) -> list:
        """Semua individu yang bertipe kelas ini ATAU subkelasnya."""
        hasil = set()
        for k in self.subkelas_dari(kelas):
            for s in self.g.subjects(RDF.type, WIS[k]):
                hasil.add(local(s))
        return sorted(hasil)

    def aktivitas_dalam(self, kelas_atau_individu: str) -> set:
        """'AktivitasAir' -> {'snorkeling', ...}; 'diving' -> {'diving'}"""
        if kelas_atau_individu in self.kelas:
            return set(self.individu_dari(kelas_atau_individu))
        return {kelas_atau_individu}

    def kelas_aktivitas(self, aktivitas_id: str) -> str:
        for t in self.g.objects(WIS[aktivitas_id], RDF.type):
            if t != OWL.NamedIndividual:
                return local(t)
        return ""

    @cached_property
    def musim(self) -> dict:
        """{'MusimKemarau': [4..10], 'MusimHujan': [...]} dibaca dari ontology."""
        hasil = {}
        for m in self.g.subjects(RDF.type, WIS.Musim):
            hasil[local(m)] = sorted(int(b) for b in self.g.objects(m, WIS.mencakupBulan))
        return hasil

    @cached_property
    def level_fisik(self) -> dict:
        return {local(i).replace("fisik_", ""): int(self._value(i, WIS.level))
                for i in self.g.subjects(RDF.type, WIS.TingkatFisik)}

    @cached_property
    def level_akses(self) -> dict:
        return {local(i).replace("akses_", ""): int(self._value(i, WIS.level))
                for i in self.g.subjects(RDF.type, WIS.TingkatAkses)}

    @cached_property
    def pulau(self) -> list:
        return sorted(self.label(local(p)) for p in self.g.subjects(RDF.type, WIS.Pulau))

    # ----------------------------------------------------------- destinasi
    @cached_property
    def destinasi(self) -> list:
        semua_dest = set(self.individu_dari("Destinasi"))
        hasil = []
        for did in sorted(semua_dest):
            s = WIS[did]
            kelas_langsung = sorted(
                local(t) for t in self.g.objects(s, RDF.type)
                if t != OWL.NamedIndividual)
            semua = set(kelas_langsung)
            for k in kelas_langsung:
                semua |= set(self.superkelas_dari(k))
            prov = self._value(s, WIS.terletakDi)
            pulau = self._value(prov, WIS.bagianDariPulau)
            fisik = self._value(s, WIS.punyaTingkatFisik)
            akses = self._value(s, WIS.punyaAkses)
            hasil.append(Destinasi(
                id=did,
                nama=self.label(did),
                kelas=kelas_langsung,
                provinsi=str(self.g.value(prov, RDFS.label)),
                pulau=str(self.g.value(pulau, RDFS.label)),
                aktivitas=sorted(local(a) for a in self.g.objects(s, WIS.punyaAktivitas)),
                cocok_untuk=sorted(local(t) for t in self.g.objects(s, WIS.cocokUntuk)),
                fisik=local(fisik).replace("fisik_", ""),
                fisik_level=int(self._value(fisik, WIS.level)),
                akses=local(akses).replace("akses_", ""),
                akses_level=int(self._value(akses, WIS.level)),
                biaya=int(self._value(s, WIS.biayaPerHari)),
                durasi_min=int(self._value(s, WIS.durasiMin)),
                durasi_max=int(self._value(s, WIS.durasiMax)),
                bulan_terbaik=sorted(int(b) for b in self.g.objects(s, WIS.bulanTerbaik)),
                deskripsi=str(self._value(s, WIS.deskripsi)),
                semua_kelas=semua,
            ))
        return hasil

    def cari(self, did: str) -> Destinasi:
        return next(d for d in self.destinasi if d.id == did)


if __name__ == "__main__":
    kb = KnowledgeBase()
    print("Jumlah destinasi :", len(kb.destinasi))
    print("Subkelas Wisata Alam :", sorted(kb.subkelas_dari("DestinasiAlam")))
    print("Aktivitas air :", sorted(kb.aktivitas_dalam("AktivitasAir")))
    print("Musim :", kb.musim)
    print(kb.cari("nusa_penida"))
