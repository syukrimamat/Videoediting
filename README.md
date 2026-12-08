# Videoediting — Goldmap EA

Projek video pendek untuk Goldmap EA (Reels / TikTok / Shorts / Meta Ads).

## Kandungan

- `assets/brand/` — logo rasmi Goldmap EA (PNG lutsinar + WebP asal).
- `docs/video-style-guide.md` — panduan gaya video pendek Goldmap (format putih 15 saat).
- `video/goldmap-one-trading-day/` — video sinematik "One Trading Day":
  - `GOLDMAP_EA_ONE_TRADING_DAY.mp4` — versi push-in (38.5 s)
  - `GOLDMAP_EA_ONE_TRADING_DAY_FULLSCREEN.mp4` — skrin telefon penuh, jam telefon ditanda
  - `src/` — kod render (Python + OpenCV + Pillow), muzik sintetik asal, timeline
  - `assets/fonts/` — font berlesen OFL (Anton, Bebas Neue, Inter, Archivo)
  - `build.sh` — render semula (`LAYOUT=full ./build.sh` untuk versi skrin penuh)

## Render semula

Letak empat rakaman MT5 asal dalam `video/goldmap-one-trading-day/footage/` sebagai
`rec01.MP4` … `rec04.MP4` (ikut kronologi), kemudian:

```bash
cd video/goldmap-one-trading-day && ./build.sh
```

Perlu: ffmpeg (dengan zscale), Python 3 dengan numpy, opencv-python-headless, pillow, scipy.

## V2 — high-energy commercial rebuild (`GOLDMAP_EA_ONE_TRADING_DAY_V2.mp4`)
1080×1920 · 60 fps · 28 s · H.264 High · AAC 320k, −14 LUFS.

- `video/goldmap-one-trading-day/src/cues_v2.py` — timeline shared by picture and sound
- `src/render_v2.py` — new scene compositions (hook, CP1–CP3, suspense, final reveal, brand)
- `src/audio_v2.py` — original synthesized soundtrack, 128 BPM (no samples, free for commercial use)
- `src/prep_v2.py` — extracts 60 fps frames + Profit-row tracking from the recordings
- `build_v2.sh` — full rebuild (run `./build.sh` once first so `build/track.json` exists)

Figures shown are exactly the closed profit in the four MT5 recordings
(455.19 / 2,482.65 / 2,686.97 / 4,204.00 USC; ≈ USD 42.04). Counters are separate overlays;
the MT5 screens themselves are untouched.
