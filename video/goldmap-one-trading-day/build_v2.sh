#!/usr/bin/env bash
# Rebuild GOLDMAP_EA_ONE_TRADING_DAY_V2.mp4 (1080x1920, 60 fps, ~28 s) from source.
# Needs: ffmpeg (with zscale), python3 with numpy, opencv-python-headless, pillow, scipy.
# The four original MT5 recordings go in ./footage as rec01.MP4 .. rec04.MP4 (chronological).
set -euo pipefail
cd "$(dirname "$0")"
OUT=GOLDMAP_EA_ONE_TRADING_DAY_V2.mp4
B=build; C=$B/chunks_v2; mkdir -p $C
# render.py (shared helpers) loads the 30 fps track on import
if [ ! -f $B/track.json ]; then echo "run ./build.sh once first (prepares build/track.json)"; exit 1; fi
if [ ! -f $B/track60.json ]; then
  for i in 1 2 3 4; do
    ffmpeg -v error -y -i footage/rec0$i.MP4 -an -vf "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=clip:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,scale=904:1966:flags=lanczos,fps=60" -c:v libx264 -crf 12 -preset fast $B/rec60_0$i.mp4
  done
  python3 src/prep_v2.py
fi
python3 src/audio_v2.py $B/soundtrack_v2.wav
TOTAL=$(python3 -c "import sys;sys.path.insert(0,'src');from cues_v2 import *;print(int(DUR*FPS))")
JOBS=${JOBS:-$(nproc)}
PER=$(( (TOTAL + JOBS - 1) / JOBS ))
: > $C/list.txt
for j in $(seq 0 $((JOBS-1))); do
  a=$((j*PER)); b=$(( (j+1)*PER < TOTAL ? (j+1)*PER : TOTAL ))
  [ $a -ge $TOTAL ] && break
  (cd src && python3 render_v2.py chunk $a $b ../$C/c$j.mp4) &
  echo "file 'c$j.mp4'" >> $C/list.txt
done
wait
ffmpeg -v error -y -f concat -safe 0 -i $C/list.txt -c copy $C/video_only.mp4
ffmpeg -v error -y -i $C/video_only.mp4 -i $B/soundtrack_v2.wav \
  -filter_complex "[1:a]loudnorm=I=-14:TP=-1.0:LRA=11[a]" -map 0:v -map "[a]" \
  -c:v copy -c:a aac -b:a 320k -ar 48000 -movflags +faststart -shortest $C/master.mp4
ffmpeg -v error -y -i $C/master.mp4 -c:v libx264 -preset slow -crf 18 -maxrate 20M -bufsize 40M -profile:v high -level 4.2 -pix_fmt yuv420p -r 60 -c:a copy -movflags +faststart $OUT
echo done
