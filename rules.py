"""
rules.py
========
Basis aturan (rule base) sistem rekomendasi. Setiap aturan berbentuk IF-THEN.

Aturan dibagi 3 kelompok:
  A. PENURUNAN FAKTA : menurunkan fakta baru dari jawaban pengguna
                       (mis. bulan Desember -> musim Hujan)
  B. BATASAN (hard)  : syarat yang WAJIB dipenuhi destinasi
                       (mis. biaya per hari <= budget harian)
  C. PREFERENSI (soft): kriteria penilaian/skor, tidak wajib
                       (mis. semakin banyak aktivitas yang cocok, skor makin tinggi)

Aturan dijalankan dengan FORWARD CHAINING oleh engine.py: aturan yang syaratnya
terpenuhi akan "terpicu" (fire), menambah fakta baru, lalu fakta baru itu bisa
memicu aturan lain (rantai), sampai tidak ada aturan baru yang bisa terpicu.

Contoh rantai:  R02 (budget harian) -> R03 (kelas budget Hemat) -> R12 (akses maks Sedang)
                -> R20 (batasan akses)
"""
from dataclasses import dataclass, field
from typing import Callable

NAMA_BULAN = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
              "Agustus", "September", "Oktober", "November", "Desember"]
LABEL_LEVEL_FISIK = {1: "Ringan", 2: "Sedang", 3: "Berat"}
LABEL_LEVEL_AKSES = {1: "Mudah", 2: "Sedang", 3: "Sulit"}


def rupiah(x) -> str:
    return "Rp" + f"{int(x):,}".replace(",", ".")


# ============================================================================
# Struktur data
# ============================================================================
@dataclass
class Batasan:
    """Hard constraint: destinasi harus lolos cek()."""
    id: str
    teks: str
    rule: str
    cek: Callable
    prioritas: int = 3          # 1 = paling boleh dilonggarkan, 5 = paling penting
    bisa_dilonggarkan: bool = True


@dataclass
class Preferensi:
    """Soft constraint: nilai(dest) -> (skor 0..1, keterangan).
    Skor None berarti kriteria tidak berlaku sehingga tidak ikut dihitung."""
    id: str
    teks: str
    rule: str
    bobot: float
    nilai: Callable


@dataclass
class WorkingMemory:
    """Tempat menyimpan semua fakta selama proses inferensi."""
    kb: object
    fakta: dict
    batasan: dict = field(default_factory=dict)
    preferensi: dict = field(default_factory=dict)
    peringatan: list = field(default_factory=list)
    _log: list = field(default_factory=list)   # perubahan oleh rule yang sedang jalan

    def ada(self, k):
        v = self.fakta.get(k)
        return v not in (None, [], set(), "")

    def get(self, k, default=None):
        return self.fakta.get(k, default)

    def set(self, k, v, teks=None):
        self.fakta[k] = v
        self._log.append(teks or f"{k} = {v}")

    def set_min(self, k, v, teks):
        """Resolusi konflik: jika beberapa rule mengisi fakta yang sama, ambil yang paling ketat."""
        lama = self.fakta.get(k)
        if lama is None or v < lama:
            self.fakta[k] = v
            self._log.append(teks)
        else:
            self._log.append(f"{teks} (diabaikan, sudah ada batas lebih ketat)")

    def tambah_batasan(self, b: Batasan):
        self.batasan[b.id] = b
        self._log.append(f"BATASAN: {b.teks}")

    def tambah_preferensi(self, p: Preferensi):
        self.preferensi[p.id] = p
        self._log.append(f"PREFERENSI (bobot {p.bobot}): {p.teks}")

    def peringatkan(self, teks):
        self.peringatan.append(teks)
        self._log.append(f"PERINGATAN: {teks}")


@dataclass
class Rule:
    id: str
    kelompok: str     # "A. Penurunan Fakta" / "B. Batasan" / "C. Preferensi"
    jika: str         # teks kondisi (untuk ditampilkan & laporan)
    maka: str         # teks aksi
    kondisi: Callable
    aksi: Callable


A, B, C = "A. Penurunan Fakta", "B. Batasan (wajib)", "C. Preferensi (skor)"


# ============================================================================
# Aksi-aksi aturan (fungsi kecil supaya mudah dibaca)
# ============================================================================
def aksi_musim(wm):
    # Pengetahuan musim diambil dari ontology (individu Musim & properti mencakupBulan)
    for musim, daftar_bulan in wm.kb.musim.items():
        if wm.get("bulan") in daftar_bulan:
            nama = musim.replace("Musim", "")
            wm.set("musim", nama, f"musim = {nama} (bulan {NAMA_BULAN[wm.get('bulan')]})")


def aksi_budget_harian(wm):
    harian = wm.get("budget_total") // wm.get("durasi")
    wm.set("budget_harian", harian, f"budget_harian = {rupiah(harian)} per orang per hari")


def aksi_kelas_target(wm):
    target = set()
    for m in wm.get("minat"):
        target |= wm.kb.subkelas_dari(m)          # penalaran hierarki ontology
    wm.set("kelas_target", target, f"kelas_target = {', '.join(sorted(target))}")


def aksi_aktivitas_target(wm):
    target = set()
    for a in wm.get("aktivitas"):
        target |= wm.kb.aktivitas_dalam(a)        # kelas aktivitas -> individunya
    wm.set("aktivitas_target", target, f"aktivitas_target = {', '.join(sorted(target))}")


def aksi_hapus_diving(wm):
    wm.fakta["aktivitas_target"] = wm.get("aktivitas_target") - {"diving"}
    wm._log.append("aktivitas_target dikurangi 'diving'")
    wm.peringatkan("Diving tidak disarankan untuk anak kecil/lansia, jadi tidak dipakai sebagai kriteria.")


def aksi_hapus_pendakian(wm):
    wm.fakta["aktivitas_target"] = wm.get("aktivitas_target") - {"pendakian", "camping"}
    wm._log.append("aktivitas_target dikurangi 'pendakian' & 'camping'")
    wm.peringatkan("Bulan keberangkatan termasuk musim hujan: jalur pendakian licin dan "
                   "beberapa gunung ditutup, jadi pendakian/camping tidak dijadikan kriteria.")


# --- fungsi skor untuk preferensi ---
def skor_aktivitas(wm):
    def f(d):
        target = wm.get("aktivitas_target", set())
        if not target:
            return None, "semua aktivitas pilihan dibuang oleh rule, kriteria dilewati"
        cocok = sorted(set(d.aktivitas) & target)
        skor = min(1.0, len(cocok) / min(len(target), 3))
        nama = ", ".join(wm.kb.label(a) for a in cocok) or "tidak ada"
        return skor, f"aktivitas cocok: {nama}"
    return f


def skor_pemandangan(d):
    ada = {"sunset", "sunrise"} & set(d.aktivitas)
    return (1.0, "ada spot sunset/sunrise") if ada else (0.0, "tidak ada spot sunset/sunrise")


def skor_petualangan(wm):
    def f(d):
        petualangan = wm.kb.aktivitas_dalam("AktivitasPetualangan")
        cocok = set(d.aktivitas) & petualangan
        return min(1.0, len(cocok) / 2), f"{len(cocok)} aktivitas petualangan"
    return f


def skor_keluarga(d):
    s = (0.5 if d.fisik_level == 1 else 0) + (0.5 if d.akses_level == 1 else 0)
    return s, f"fisik {d.fisik}, akses {d.akses}"


def skor_musim_hujan(d):
    if "DestinasiBudaya" in d.semua_kelas or "DestinasiKota" in d.semua_kelas:
        return 1.0, "wisata budaya/kota tetap nyaman saat hujan"
    if len(d.bulan_terbaik) == 12:
        return 0.7, "bisa dikunjungi sepanjang tahun"
    return 0.0, "kurang ideal saat musim hujan"


def skor_durasi(wm):
    def f(d):
        n = wm.get("durasi")
        if d.durasi_min <= n <= d.durasi_max:
            return 1.0, f"durasi {n} hari pas (ideal {d.durasi_min}-{d.durasi_max} hari)"
        if n > d.durasi_max:
            return 0.5, f"durasi {n} hari lebih panjang dari ideal ({d.durasi_max} hari)"
        return 0.0, f"durasi kurang (minimal {d.durasi_min} hari)"
    return f


def skor_hemat(wm):
    def f(d):
        sisa = 1 - d.biaya / wm.get("budget_harian")
        return max(0.0, sisa), f"biaya {rupiah(d.biaya)}/hari"
    return f


# ============================================================================
# DAFTAR ATURAN
# ============================================================================
RULES = [
    # ------------------------------------------------ A. PENURUNAN FAKTA
    Rule("R01", A, "bulan keberangkatan diketahui",
         "musim = musim (dari ontology) yang mencakup bulan tersebut",
         lambda wm: wm.ada("bulan"), aksi_musim),
    Rule("R02", A, "budget total & durasi diketahui",
         "budget_harian = budget_total / durasi",
         lambda wm: wm.ada("budget_total") and wm.ada("durasi"), aksi_budget_harian),
    Rule("R03", A, "budget_harian < Rp400.000", "kelas_budget = Hemat",
         lambda wm: wm.ada("budget_harian") and wm.get("budget_harian") < 400_000,
         lambda wm: wm.set("kelas_budget", "Hemat")),
    Rule("R04", A, "Rp400.000 ≤ budget_harian < Rp1.000.000", "kelas_budget = Menengah",
         lambda wm: wm.ada("budget_harian") and 400_000 <= wm.get("budget_harian") < 1_000_000,
         lambda wm: wm.set("kelas_budget", "Menengah")),
    Rule("R05", A, "budget_harian ≥ Rp1.000.000", "kelas_budget = Premium",
         lambda wm: wm.ada("budget_harian") and wm.get("budget_harian") >= 1_000_000,
         lambda wm: wm.set("kelas_budget", "Premium")),
    Rule("R06", A, "membawa anak kecil / lansia", "fisik_maks = Ringan",
         lambda wm: wm.get("anak_lansia") is True,
         lambda wm: wm.set_min("fisik_maks", 1, "fisik_maks = Ringan")),
    Rule("R07", A, "gaya liburan = Santai", "fisik_maks = Ringan",
         lambda wm: wm.get("gaya") == "Santai",
         lambda wm: wm.set_min("fisik_maks", 1, "fisik_maks = Ringan")),
    Rule("R08", A, "gaya liburan = Seimbang", "fisik_maks = Sedang",
         lambda wm: wm.get("gaya") == "Seimbang",
         lambda wm: wm.set_min("fisik_maks", 2, "fisik_maks = Sedang")),
    Rule("R09", A, "gaya liburan = Petualang", "fisik_maks = Berat",
         lambda wm: wm.get("gaya") == "Petualang",
         lambda wm: wm.set_min("fisik_maks", 3, "fisik_maks = Berat")),
    Rule("R10", A, "durasi ≤ 2 hari (liburan singkat)", "akses_maks = Mudah",
         lambda wm: wm.ada("durasi") and wm.get("durasi") <= 2,
         lambda wm: wm.set_min("akses_maks", 1, "akses_maks = Mudah")),
    Rule("R11", A, "durasi 3–4 hari", "akses_maks = Sedang",
         lambda wm: wm.ada("durasi") and 3 <= wm.get("durasi") <= 4,
         lambda wm: wm.set_min("akses_maks", 2, "akses_maks = Sedang")),
    Rule("R12", A, "kelas_budget = Hemat",
         "akses_maks = Sedang (transport ke lokasi terpencil mahal)",
         lambda wm: wm.get("kelas_budget") == "Hemat",
         lambda wm: wm.set_min("akses_maks", 2, "akses_maks = Sedang")),
    Rule("R13", A, "musim = Hujan", "risiko_pendakian = Tinggi",
         lambda wm: wm.get("musim") == "Hujan",
         lambda wm: wm.set("risiko_pendakian", "Tinggi")),
    Rule("R14", A, "minat dipilih",
         "kelas_target = semua subkelas dari minat (penalaran ontology)",
         lambda wm: wm.ada("minat"), aksi_kelas_target),
    Rule("R15", A, "aktivitas dipilih",
         "aktivitas_target = semua individu dari kelas aktivitas yang dipilih (ontology)",
         lambda wm: wm.ada("aktivitas"), aksi_aktivitas_target),
    Rule("R16", A, "membawa anak/lansia DAN diving ∈ aktivitas_target",
         "hapus diving dari aktivitas_target + peringatan",
         lambda wm: wm.get("anak_lansia") is True and "diving" in wm.get("aktivitas_target", set()),
         aksi_hapus_diving),
    Rule("R17", A, "risiko_pendakian = Tinggi DAN pendakian/camping ∈ aktivitas_target",
         "hapus pendakian & camping dari aktivitas_target + peringatan",
         lambda wm: wm.get("risiko_pendakian") == "Tinggi"
         and {"pendakian", "camping"} & wm.get("aktivitas_target", set()),
         aksi_hapus_pendakian),

    # ------------------------------------------------ B. BATASAN (WAJIB)
    Rule("R18", B, "budget_harian diketahui", "biaya per hari destinasi ≤ budget_harian",
         lambda wm: wm.ada("budget_harian"),
         lambda wm: wm.tambah_batasan(Batasan(
             "budget", f"Biaya ≤ {rupiah(wm.get('budget_harian'))}/hari", "R18",
             lambda d: d.biaya <= wm.get("budget_harian"), prioritas=5))),
    Rule("R19", B, "fisik_maks diketahui", "tingkat fisik destinasi ≤ fisik_maks",
         lambda wm: wm.ada("fisik_maks"),
         lambda wm: wm.tambah_batasan(Batasan(
             "fisik", f"Tingkat fisik maksimal {LABEL_LEVEL_FISIK[wm.get('fisik_maks')]}", "R19",
             lambda d: d.fisik_level <= wm.get("fisik_maks"), prioritas=4))),
    Rule("R20", B, "akses_maks diketahui", "tingkat akses destinasi ≤ akses_maks",
         lambda wm: wm.ada("akses_maks"),
         lambda wm: wm.tambah_batasan(Batasan(
             "akses", f"Akses maksimal {LABEL_LEVEL_AKSES[wm.get('akses_maks')]}", "R20",
             lambda d: d.akses_level <= wm.get("akses_maks"), prioritas=2))),
    Rule("R21", B, "tipe rombongan diketahui", "destinasi cocokUntuk tipe rombongan",
         lambda wm: wm.ada("rombongan"),
         lambda wm: wm.tambah_batasan(Batasan(
             "rombongan", f"Cocok untuk {wm.kb.label(wm.get('rombongan'))}", "R21",
             lambda d: wm.get("rombongan") in d.cocok_untuk, prioritas=3))),
    Rule("R22", B, "kelas_target diketahui",
         "destinasi harus anggota salah satu kelas_target",
         lambda wm: wm.ada("kelas_target"),
         lambda wm: wm.tambah_batasan(Batasan(
             "minat", "Sesuai minat: " + ", ".join(wm.kb.label(m) for m in wm.get("minat")), "R22",
             lambda d: bool(d.semua_kelas & wm.get("kelas_target")), prioritas=4))),
    Rule("R23", B, "risiko_pendakian = Tinggi",
         "hindari destinasi Gunung dengan tingkat fisik Berat",
         lambda wm: wm.get("risiko_pendakian") == "Tinggi",
         lambda wm: wm.tambah_batasan(Batasan(
             "hujan_gunung", "Bukan pendakian gunung berat (musim hujan)", "R23",
             lambda d: not ("Gunung" in d.semua_kelas and d.fisik_level == 3), prioritas=3))),
    Rule("R24", B, "bulan keberangkatan diketahui",
         "bulan keberangkatan ∈ bulanTerbaik destinasi",
         lambda wm: wm.ada("bulan"),
         lambda wm: wm.tambah_batasan(Batasan(
             "bulan", f"Ideal dikunjungi bulan {NAMA_BULAN[wm.get('bulan')]}", "R24",
             lambda d: wm.get("bulan") in d.bulan_terbaik, prioritas=1))),
    Rule("R25", B, "durasi diketahui", "durasi ≥ durasiMin destinasi",
         lambda wm: wm.ada("durasi"),
         lambda wm: wm.tambah_batasan(Batasan(
             "durasi", f"Bisa dinikmati dalam {wm.get('durasi')} hari", "R25",
             lambda d: wm.get("durasi") >= d.durasi_min, prioritas=2))),
    Rule("R26", B, "pulau tujuan dipilih", "destinasi berada di pulau yang dipilih",
         lambda wm: wm.ada("pulau_pilihan"),
         lambda wm: wm.tambah_batasan(Batasan(
             "pulau", "Berada di " + ", ".join(wm.get("pulau_pilihan")), "R26",
             lambda d: d.pulau in wm.get("pulau_pilihan"), prioritas=3))),

    # ------------------------------------------------ C. PREFERENSI (SKOR)
    Rule("R27", C, "aktivitas_target diketahui",
         "skor naik sesuai banyaknya aktivitas yang cocok (bobot 3)",
         lambda wm: wm.ada("aktivitas"),
         lambda wm: wm.tambah_preferensi(Preferensi(
             "aktivitas", "Aktivitas yang diinginkan tersedia", "R27", 3, skor_aktivitas(wm)))),
    Rule("R28", C, "rombongan = Pasangan",
         "utamakan destinasi dengan sunset/sunrise (bobot 1)",
         lambda wm: wm.get("rombongan") == "pasangan",
         lambda wm: wm.tambah_preferensi(Preferensi(
             "romantis", "Ada pemandangan sunset/sunrise", "R28", 1, skor_pemandangan))),
    Rule("R29", C, "gaya liburan = Petualang",
         "utamakan destinasi dengan aktivitas petualangan (bobot 1.5)",
         lambda wm: wm.get("gaya") == "Petualang",
         lambda wm: wm.tambah_preferensi(Preferensi(
             "petualang", "Banyak aktivitas petualangan", "R29", 1.5, skor_petualangan(wm)))),
    Rule("R30", C, "rombongan = Keluarga",
         "utamakan fisik Ringan dan akses Mudah (bobot 1)",
         lambda wm: wm.get("rombongan") == "keluarga",
         lambda wm: wm.tambah_preferensi(Preferensi(
             "keluarga", "Ramah keluarga (santai & mudah dijangkau)", "R30", 1, skor_keluarga))),
    Rule("R31", C, "musim = Hujan",
         "utamakan wisata budaya/kota atau destinasi sepanjang tahun (bobot 1)",
         lambda wm: wm.get("musim") == "Hujan",
         lambda wm: wm.tambah_preferensi(Preferensi(
             "hujan", "Nyaman dikunjungi saat musim hujan", "R31", 1, skor_musim_hujan))),
    Rule("R32", C, "durasi diketahui",
         "utamakan destinasi yang durasi idealnya sesuai (bobot 1)",
         lambda wm: wm.ada("durasi"),
         lambda wm: wm.tambah_preferensi(Preferensi(
             "durasi_pas", "Durasi sesuai rentang ideal", "R32", 1, skor_durasi(wm)))),
    Rule("R33", C, "kelas_budget = Hemat",
         "utamakan destinasi yang lebih murah (bobot 1)",
         lambda wm: wm.get("kelas_budget") == "Hemat",
         lambda wm: wm.tambah_preferensi(Preferensi(
             "hemat", "Lebih hemat", "R33", 1, skor_hemat(wm)))),
]
