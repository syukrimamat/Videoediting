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
