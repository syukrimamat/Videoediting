# Goldmap EA — Panduan Gaya Video Pendek (Reels/Shorts/TikTok)

Disarikan daripada 5 video rujukan: `red_day`, `moneyy_in`, `24_hrs_goldmap`,
`still_waiting`, `Every_EA_seller`.

## 1. Spesifikasi teknikal
| Perkara | Nilai |
|---|---|
| Saiz | 1080 × 1920 (9:16) |
| FPS | 30 |
| Tempoh | ~15 s (14.8–15.4 s) |
| Audio | Ada muzik latar (aras purata ≈ -10 dB, puncak 0 dB), tiada suara |
| Babak | 5 babak, tiada potongan keras — setiap babak *fade* masuk |

## 2. Struktur cerita (5 babak)
| # | Masa (contoh `moneyy_in`) | Peranan | Isi |
|---|---|---|---|
| 1 | 0.0–2.2 s | **Hook** | Pill konteks + tajuk 2 baris besar. Tiada kad. |
| 2 | 2.2–5.2 s | **Bukti 1** | Pill + nombor besar + baris kecil + kad screenshot Myfxbook |
| 3 | 5.2–8.8 s | **Bukti 2** | Sama seperti 2 (nombor/carta lain) |
| 4 | 8.8–11.8 s | **Bukti 3 / punchline** | Nombor besar atau tajuk, kad pilihan |
| 5 | 11.8–15.0 s | **CTA** | Logo ke tengah + tajuk 2 baris + butang Telegram + `t.me/EAgoldmap` + 1 baris kecil |

Peraturan tempo: hook ~2.2 s, babak tengah ~3–3.6 s, CTA ~3.2 s.

### Corak cerita yang diguna
- **Jujur/ketelusan**: "A red day." → worst trade → minggu ini -4.61% → 2 hari berikut hijau → "No EA wins every day."
- **Duit masuk/keluar**: deposit → withdraw → baki sekarang → "Don't trust us. Check the record."
- **Sehari bersama EA**: Asia → London → US session → "Runs 24/5 on a VPS."
- **Masalah vs penyelesaian**: "Still watching the chart?" → You vs the EA → 10,432 trades → "Get your time back." → CTA
- **Lawan persepsi**: "Every EA seller shows screenshots." → real account tracked live → red days included → monthly gain → CTA

## 3. Layout (koordinat dalam 1080×1920)
- **Logo GOLDMAP EA**: atas tengah, ~y 190–245, lebar ~240 px. Pada CTA, logo pindah ke tengah (~y 600), lebih besar (~300 px).
- **Blok kandungan**: berpusat menegak sekitar y 480–1300, rata tengah.
- **Disclaimer**: 2 baris, kelabu (#8a8a8f-ish), ~16 px, berpusat pada y ~1510–1535. Sentiasa ada di setiap babak.
- Ruang bawah y 1600–1920 sengaja kosong (zon UI TikTok/Reels).
- Margin sisi kad: ~160 px (kad sempit) hingga ~30 px (jadual lebar).

## 4. Warna

Logo: `assets/brand/goldmap-ea-logo.png` — navy `#061C56`, merah `#DC3635`.

| Token | Hex | Guna |
|---|---|---|
| Latar | `#FFFFFF` + grid halus `#F5F5F5` (petak ~72 px) + glow biru sangat pudar `#F5F7FD` di tengah | Semua babak |
| Ink | `#1D1C1F` | Tajuk baris 1, nombor neutral |
| Biru jenama | `#1D4ED8` | Baris 2 tajuk, butang CTA, pill biru |
| Hijau | ~`#16A34A` | Nombor untung, pill "WITHDRAWN / TRACKED" |
| Merah | ~`#DC2626` | Nombor rugi, perkataan "red", pill "DEPOSITED / NOTHING HIDDEN / US SESSION" |
| Amber | ~`#D97706` | Pill "ASIA SESSION" |
| Kelabu teks | ~`#6B6B70` | Baris sokongan (bahagian pertama) |

## 5. Tipografi
- Font: sans geometrik/grotesk tebal (gaya Inter Display / SF Pro Display Heavy), *tracking* ketat (-3% hingga -4%).
- **Tajuk**: ~95–110 px, Extra Bold/Black, 2 baris. Baris 1 ink, baris 2 biru (atau perkataan kunci berwarna — "A **red** day.").
- **Nombor hero**: ~150–170 px, Black. Warna ikut makna (hitam neutral, hijau untung, merah rugi).
- **Baris sokongan** di bawah nombor: ~40 px, separuh pertama kelabu Medium, separuh akhir hitam Bold.
  Contoh: "USC100,000 · **cent account**", "Screenshots are **easy to fake.**"
- **Pill/eyebrow**: HURUF BESAR, Bold ~28 px, latar warna pudar (cth `#F2D4D3` untuk merah) + teks warna penuh + glow lembut.
  Format: `KONTEKS · DETAIL` (cth `MYFXBOOK · REAL ACCOUNT`, `WED 2 DEC · ONE FULL DAY`).
- Tanda baca: setiap tajuk berakhir dengan titik/tanda soal. Ayat pendek, 2–5 patah perkataan sebaris.

## 6. Kad bukti (screenshot)
- Screenshot sebenar Myfxbook / MT5 dipotong pada bahagian relevan sahaja.
- Bekas putih, sudut bulat ~28 px, bayang lembut besar (blur ~60 px, opacity rendah), sempadan nipis.
- Diletak terus di bawah nombor/baris sokongan, jarak ~40 px.

## 7. Animasi
- **Keluar babak**: semua elemen fade out cepat (~0.2 s).
- **Masuk babak** (berperingkat):
  1. Pill + tajuk/nombor fade in dari pudar (bermula ~40% opacity, warna kelabu muda) ke penuh dalam ~0.3–0.4 s, sedikit naik.
  2. Baris sokongan fade in ~0.15 s selepasnya.
  3. Kad screenshot fade + naik sedikit (~20 px) bermula ~0.3 s selepas tajuk, siap dalam ~0.4 s.
  4. Kemudian **tahan statik** sehingga babak tamat (tiada zoom/pan).
- Logo & disclaimer kekal statik sepanjang video (tidak ikut transisi), kecuali babak CTA di mana logo muncul di tengah.
- CTA: tajuk dulu, kemudian butang + pautan, kemudian baris kecil.
- Babak 1: tajuk sudah kelihatan dari frame pertama (hook segera).

## 8. Suara & copywriting
- Bahasa Inggeris, nada tenang, yakin, telus, anti-hype.
- Tema berulang: "Don't trust us. Check it.", "All on record.", "We don't hide it.", "good and bad".
- Nombor sebenar dengan tarikh. Sentiasa nyatakan USC vs USD ("about USD 14.58").
- CTA tetap: butang **"Join our Telegram channel"** (ikon kapal terbang kertas) + `t.me/EAgoldmap` + 1 baris kecil
  (cth "See every day, **good and bad.**", "Daily results, **posted every day.**").
- Disclaimer wajib: sumber data + tarikh + "100 USC = USD 1" + "Past results do not guarantee future results. Trading involves risk, including loss of capital."
