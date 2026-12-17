"""
engine.py
=========
Mesin inferensi sistem rekomendasi berbasis pengetahuan.

Alur kerja:
  1. FORWARD CHAINING  : jalankan rules.py sampai tidak ada rule baru yang terpicu.
                         Hasilnya: fakta turunan + daftar BATASAN + daftar PREFERENSI.
  2. FILTER            : destinasi yang melanggar salah satu batasan dibuang.
  3. SKOR (utilitas)   : destinasi yang lolos dinilai dari preferensi (rata-rata berbobot).
  4. RELAKSASI         : jika tidak ada destinasi yang lolos, cari batasan paling
                         tidak penting yang bisa dilonggarkan supaya tetap ada hasil.
  5. CRITIQUING        : pengguna bisa memberi kritik ("lebih murah", "lebih santai", ...)
                         yang ditambahkan sebagai batasan baru, lalu proses diulang.
"""
from dataclasses import dataclass, field
from itertools import combinations

from rules import RULES, Batasan, WorkingMemory, rupiah


# ============================================================================
# 1. Forward chaining
# ============================================================================
def forward_chaining(wm: WorkingMemory, rules=RULES):
    """Mengembalikan jejak: list iterasi, tiap iterasi = list (rule, [perubahan])."""
    sudah_terpicu, jejak = set(), []
    while True:
        conflict_set = [r for r in rules if r.id not in sudah_terpicu and r.kondisi(wm)]
        if not conflict_set:
            break                         # titik tetap: tidak ada rule baru -> selesai
        iterasi = []
        for r in conflict_set:
            if not r.kondisi(wm):         # bisa berubah oleh rule sebelumnya di siklus ini
                continue
            wm._log = []
            r.aksi(wm)
            sudah_terpicu.add(r.id)       # refraction: satu rule terpicu sekali saja
            iterasi.append((r, list(wm._log)))
        jejak.append(iterasi)
    return jejak


# ============================================================================
# 2-5. Rekomendasi
# ============================================================================
@dataclass
class Rekomendasi:
    dest: object
    skor: float                     # 0-100
    rincian: list                   # [(preferensi, skor0..1, keterangan)]
    batasan_terpenuhi: list


@dataclass
class Hasil:
    wm: WorkingMemory
    jejak: list
    rekomendasi: list
    batasan_aktif: list             # batasan yang dipakai saat filter
    dilonggarkan: list = field(default_factory=list)
    kritik: list = field(default_factory=list)
    kritik_gagal: bool = False

    def alasan_ditolak(self, dest):
        """Batasan mana saja yang dilanggar sebuah destinasi (untuk penjelasan)."""
        return [b for b in self.batasan_aktif + self.kritik if not b.cek(dest)]


def nilai(dest, preferensi):
    if not preferensi:
        return 100.0, []
    total = bobot = 0.0
    rincian = []
    for p in preferensi:
        s, ket = p.nilai(dest)
        if s is None:                 # kriteria tidak berlaku -> dilewati
            continue
        total += p.bobot * s
        bobot += p.bobot
        rincian.append((p, s, ket))
    if bobot == 0:
        return 100.0, rincian
    return round(100 * total / bobot, 1), rincian


def saring(destinasi, batasan):
    return [d for d in destinasi if all(b.cek(d) for b in batasan)]


def relaksasi(destinasi, batasan, maks=3):
    """Cari himpunan batasan TERKECIL (dan prioritas paling rendah) yang jika
    dilonggarkan membuat minimal satu destinasi lolos."""
    bisa = [b for b in batasan if b.bisa_dilonggarkan]
    for n in range(1, maks + 1):
        pilihan = sorted(combinations(bisa, n), key=lambda c: sum(b.prioritas for b in c))
        for kombinasi in pilihan:
            sisa = [b for b in batasan if b not in kombinasi]
            if saring(destinasi, sisa):
                return list(kombinasi), sisa
    return None, batasan


def rekomendasikan(kb, input_pengguna: dict, kritik=None, top_n=5) -> Hasil:
    kritik = kritik or []
    wm = WorkingMemory(kb=kb, fakta=dict(input_pengguna))
    jejak = forward_chaining(wm)

    batasan = list(wm.batasan.values())
    preferensi = list(wm.preferensi.values())
    kandidat_awal = kb.destinasi

    # Kritik pengguna = batasan tambahan yang tidak boleh dilonggarkan
    lolos = saring(kandidat_awal, batasan + kritik)
    dilonggarkan, kritik_gagal = [], False
    if not lolos and kritik:
        # kritik terlalu ketat -> beri tahu pengguna, abaikan kritik terakhir
        kritik_gagal = True
        kritik = kritik[:-1]
        lolos = saring(kandidat_awal, batasan + kritik)
    if not lolos:
        dilonggarkan, batasan = relaksasi(kandidat_awal, batasan)
        dilonggarkan = dilonggarkan or []
        lolos = saring(kandidat_awal, batasan + kritik)

    hasil = []
    for d in lolos:
        skor, rincian = nilai(d, preferensi)
        hasil.append(Rekomendasi(d, skor, rincian, batasan + kritik))
    hasil.sort(key=lambda r: (-r.skor, r.dest.biaya))

    return Hasil(wm, jejak, hasil[:top_n], batasan, dilonggarkan, kritik, kritik_gagal)


# ============================================================================
# Critiquing: kritik relatif terhadap destinasi acuan (biasanya rekomendasi #1)
# ============================================================================
JENIS_KRITIK = {
    "lebih_murah": "💸 Lebih murah",
    "lebih_santai": "🧘 Lebih santai",
    "lebih_mudah": "🚗 Lebih mudah dijangkau",
    "pulau_lain": "🗺️ Di pulau lain",
    "lebih_banyak_aktivitas": "🎯 Lebih banyak aktivitas",
}


def buat_kritik(jenis: str, acuan) -> Batasan:
    if jenis == "lebih_murah":
        return Batasan(f"k_murah_{acuan.id}", f"Lebih murah dari {acuan.nama} (< {rupiah(acuan.biaya)})",
                       "Kritik", lambda d, x=acuan.biaya: d.biaya < x, 9, False)
    if jenis == "lebih_santai":
        return Batasan(f"k_santai_{acuan.id}", f"Lebih santai dari {acuan.nama} (fisik < {acuan.fisik})",
                       "Kritik", lambda d, x=acuan.fisik_level: d.fisik_level < x, 9, False)
    if jenis == "lebih_mudah":
        return Batasan(f"k_mudah_{acuan.id}", f"Lebih mudah dijangkau dari {acuan.nama} (akses < {acuan.akses})",
                       "Kritik", lambda d, x=acuan.akses_level: d.akses_level < x, 9, False)
    if jenis == "pulau_lain":
        return Batasan(f"k_pulau_{acuan.id}", f"Bukan di pulau {acuan.pulau}",
                       "Kritik", lambda d, x=acuan.pulau: d.pulau != x, 9, False)
    if jenis == "lebih_banyak_aktivitas":
        return Batasan(f"k_aktivitas_{acuan.id}", f"Aktivitas lebih banyak dari {acuan.nama} (> {len(acuan.aktivitas)})",
                       "Kritik", lambda d, x=len(acuan.aktivitas): len(d.aktivitas) > x, 9, False)
    raise ValueError(jenis)


if __name__ == "__main__":
    # Contoh penggunaan tanpa GUI (mode CLI)
    from knowledge_base import KnowledgeBase

    kb = KnowledgeBase()
    contoh = dict(minat=["DestinasiPesisir"], aktivitas=["AktivitasAir"], rombongan="pasangan",
                  anak_lansia=False, gaya="Seimbang", budget_total=3_000_000, durasi=3, bulan=7,
                  pulau_pilihan=[])
    h = rekomendasikan(kb, contoh)
    for i, it in enumerate(h.jejak, 1):
        print(f"--- Iterasi {i}")
        for r, log in it:
            print(f"  {r.id}: {'; '.join(log)}")
    print("\nDilonggarkan:", [b.teks for b in h.dilonggarkan])
    for r in h.rekomendasi:
        print(f"{r.skor:5.1f}  {r.dest.nama:30s} {rupiah(r.dest.biaya)}")
