"""Shared timeline (seconds). Both render.py and audio.py read these, so picture and sound stay in sync."""
W, H, FPS = 1080, 1920, 30
DUR = 38.5

# Scene boundaries
S1, S2, S3, S4, S5, S6, S7, S8, END = 0.0, 4.0, 7.0, 12.0, 17.0, 22.0, 28.0, 33.0, DUR

# Scene 1: hook lines slam in
HOOK_HITS = [0.45, 1.35, 2.30]

# Scene 2: clock spin
S2_CLOCK = (4.15, 6.45)

# Checkpoint counters (start, end) — impact on end
COUNT1 = (8.6, 9.8)
COUNT2 = (14.0, 15.2)
COUNT3 = (18.8, 19.8)
COUNT4 = (28.35, 29.5)

# Clock roll transitions between checkpoints
ROLL2 = (12.0, 12.7)
ROLL3 = (17.0, 17.7)
ROLL4 = (22.3, 23.3)

# Phone entrances
PHONE_IN = {1: 7.0, 2: 12.7, 3: 17.6, 4: 28.0}

# Scene 6 suspense
MUSIC_FADE = (21.0, 24.0)
HEARTBEATS = [25.0, 25.85]
FINAL_TEXT = 26.2
REVEAL = 28.0
DROP = COUNT4[1]

# Scene 8
STING = 33.4
TAG1, TAG2 = 34.5, 34.9
BENEFITS = 35.6
CTA = 36.3

# Checkpoint data (verified against the MT5 recordings)
CHECKPOINTS = [
    # label, recording clock, minutes since 00:00 on 3 Dec, closed profit USC
    ("12:15 PM", 12 * 60 + 15, 455.19),
    ("02:50 PM", 14 * 60 + 50, 2482.65),
    ("07:37 PM", 19 * 60 + 37, 2686.97),
    ("02:43 AM", 24 * 60 + 2 * 60 + 43, 4204.00),
]
