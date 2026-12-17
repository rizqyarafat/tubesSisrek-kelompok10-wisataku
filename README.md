# 🏝️ WisataKu — Sistem Rekomendasi Destinasi Wisata Indonesia

Sistem rekomendasi **berbasis pengetahuan** (*knowledge-based recommender system*) untuk
memilih destinasi wisata di Indonesia. Pengetahuan direpresentasikan dengan tiga cara sekaligus:

| Representasi | File | Fungsinya |
|---|---|---|
| **Ontology (OWL)** | `data/ontology.owl` | Hierarki kelas destinasi & aktivitas, properti, dan individu destinasi |
| **Knowledge graph** | dibangun dari triple ontology (`knowledge_graph.py`) | Relasi antar entitas: destinasi → aktivitas, lokasi, tipe wisatawan |
| **Rules (IF–THEN)** | `rules.py` | 33 aturan yang dijalankan dengan *forward chaining* |

**Kelompok:** 10 |
**Anggota:**
1. Alexandra Yohana daris Naibaho (103012330136)
2. Axel Davin Lazar Panenggak (103012330386)
3. Jorgha Meshal Ramadhan (103012300113)
4. Mochammad Rizqy Arafat (103012300192)

---

## 1. Cara menjalankan

Syarat: Python 3.9 atau lebih baru.

```bash
# 1. install library (sekali saja)
pip install -r requirements.txt

# 2. jalankan aplikasi
streamlit run app.py
```

Browser akan terbuka otomatis di `http://localhost:8501`.
Jika tidak, buka alamat itu secara manual. Hentikan aplikasi dengan `Ctrl + C` di terminal.

Jika `data/destinasi.json` diubah, bangun ulang ontology-nya:

```bash
python build_ontology.py
```

Untuk mencoba mesin inferensi tanpa GUI: `python engine.py`

---

## 2. Struktur project

```
tubesSisrek-kelompok10-wisataku/
├── app.py               ← GUI Streamlit (file yang dijalankan)
├── engine.py            ← mesin inferensi: forward chaining, filter, skor, relaksasi, critiquing
├── rules.py             ← basis aturan IF–THEN (33 rule)
├── knowledge_base.py    ← membaca ontology + penalaran hierarki kelas (subclass)
├── knowledge_graph.py   ← membangun & menggambar knowledge graph
├── build_ontology.py    ← membuat data/ontology.owl dari data/destinasi.json
├── data/
│   ├── destinasi.json   ← data mentah 100 destinasi (mudah diedit)
│   └── ontology.owl     ← ontology OWL (buka dengan Protégé)
├── requirements.txt
└── .gitignore
```

---

## 3. Alur kerja sistem

```
Pengguna menjawab pertanyaan  ─►  Working memory (fakta awal)
                                        │
                    ┌───────────────────┘
                    ▼
     FORWARD CHAINING (rules.py)  ◄── penalaran ontology (subkelas, musim)
       A. menurunkan fakta baru      (mis. Desember → musim Hujan)
       B. membuat BATASAN wajib      (mis. biaya ≤ budget harian)
       C. membuat PREFERENSI skor    (mis. aktivitas yang cocok)
                    │
                    ▼
     FILTER destinasi dengan batasan ──► tidak ada hasil? ──► RELAKSASI batasan
                    │                                         (longgarkan yang paling tidak penting)
                    ▼
     SKOR = rata-rata berbobot preferensi (0–100%)
                    │
                    ▼
     Tampilkan 5 teratas + PENJELASAN (rule mana yang terpenuhi)
                    │
                    ▼
     CRITIQUING: "lebih murah", "lebih santai", "pulau lain", ... ──► ulangi
```

### Mekanisme interaksi
1. **Conversational / tanya-jawab** — pengguna menjawab 8 pertanyaan di panel kiri.
2. **Penjelasan** — setiap rekomendasi punya bagian *"Kenapa direkomendasikan?"* yang
   menunjukkan syarat dan preferensi beserta ID rule-nya.
3. **Critiquing** — pengguna memberi kritik relatif terhadap rekomendasi #1; kritik menjadi
   batasan baru dan rekomendasi dihitung ulang.
4. **Penjelasan penolakan** — pengguna bisa bertanya *"kenapa destinasi X tidak muncul?"*.
5. **Jejak inferensi** — menampilkan rule yang terpicu di tiap iterasi forward chaining.

---

## 4. Ontology

**Kelas utama:**
```
Destinasi
├── DestinasiAlam
│   ├── DestinasiPesisir ── Pantai, TamanLaut
│   ├── DestinasiPegunungan ── Gunung, DataranTinggi
│   ├── Danau
│   └── TamanNasional
├── DestinasiBudaya ── Candi, DesaAdat, KawasanSejarah
└── DestinasiKota
Aktivitas ── AktivitasAir, AktivitasPetualangan, AktivitasBudaya,
             AktivitasPemandangan, AktivitasSantai, AktivitasSatwa
Lokasi ── Pulau, Provinsi
TipeWisatawan, Musim, TingkatFisik, TingkatAkses
```

**Object property:** `terletakDi`, `bagianDariPulau`, `punyaAktivitas`, `cocokUntuk`,
`punyaTingkatFisik`, `punyaAkses`
**Datatype property:** `biayaPerHari`, `durasiMin`, `durasiMax`, `bulanTerbaik`,
`deskripsi`, `level`, `mencakupBulan`

Contoh penalaran: pengguna memilih **Wisata Alam** → rule R14 mengambil semua subkelasnya dari
ontology → destinasi bertipe Pantai, Gunung, Danau, dst. ikut dipertimbangkan.

Untuk gambar ontology di laporan: buka `data/ontology.owl` di **Protégé** → tab *Entities* /
*OntoGraf*, atau gunakan tab **Basis Pengetahuan** di aplikasi.

---

## 5. Contoh rantai rule (forward chaining)

Input: bulan **Desember**, ingin **pendakian**.

| Iterasi | Rule | Hasil |
|---|---|---|
| 1 | R01 | musim = Hujan *(bulan Desember ada di `MusimHujan.mencakupBulan`)* |
| 1 | R15 | aktivitas_target = {pendakian} |
| 2 | R13 | risiko_pendakian = Tinggi |
| 3 | R17 | pendakian dihapus dari kriteria + peringatan |
| 3 | R23 | batasan: hindari gunung dengan fisik Berat |

Daftar lengkap ke-33 rule ada di `rules.py` dan di tab **Basis Pengetahuan** aplikasi.

---

## 6. Catatan data

Biaya adalah perkiraan per orang per hari (penginapan, makan, aktivitas lokal) di luar tiket
pesawat. Bulan terbaik dan informasi lainnya disederhanakan untuk keperluan akademik.
