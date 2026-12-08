"""V2 timeline (seconds). Shared by render_v2.py and audio_v2.py."""
W, H, FPS = 1080, 1920, 60
DUR = 28.0

# Scene starts
HOOK, CP1, CP2, CP3, SUS, FIN, BRAND, END = 0.0, 3.0, 7.0, 11.0, 15.0, 18.0, 24.0, DUR

HITS = [0.0, 0.95, 1.9]          # hook phrases
RED_WIPE = (2.62, 3.0)           # zoom through "RESULT?" into red

# Checkpoint 01 — full-bleed screen, vertical pan
CP1_TEXT = 3.25
CP1_PAN = (4.45, 5.0)
COUNT1 = (4.95, 5.85)
CP1_WHIP = (6.62, 7.0)

# Checkpoint 02 — rolling clock, angled phone, telemetry on top
ROLL2 = (7.0, 7.6)
PHONE2_IN = (7.3, 8.05)
COUNT2 = (8.3, 9.25)
CP2_PUSH = (10.5, 11.0)          # push into the Profit row -> match cut

# Checkpoint 03 — macro, pull back, night
CP3_PULL = (12.2, 13.2)
COUNT3 = (13.4, 14.2)
CP3_OFF = (14.55, 15.0)          # screen powers off into a line

# Suspense
HEARTBEATS = [15.5, 16.3]
TYPE_ON = (16.6, 17.3)
COLLAPSE = (17.7, 18.0)

# Final
REVEAL = 18.0
COUNT4 = (18.0, 18.9)
DROP = 19.0
FIN_MOVE = (20.6, 21.4)
FIN_OUT = (23.7, 24.0)

# Brand
LOGO_WIPE = (24.15, 24.75)
TAG1, TAG2 = 24.95, 25.3
SIG, CTA = 25.8, 26.1

CHECKPOINTS = [
    ("12:15 PM", 12 * 60 + 15, 455.19),
    ("02:50 PM", 14 * 60 + 50, 2482.65),
    ("07:37 PM", 19 * 60 + 37, 2686.97),
    ("02:43 AM", 24 * 60 + 2 * 60 + 43, 4204.00),
]
