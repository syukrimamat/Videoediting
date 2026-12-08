"""Extract the frames used from each tone-mapped recording and track the MT5 'Profit' row (motion tracking)."""
import cv2, json, os
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build')
ranges = {1: (186, 286), 2: (130, 220), 3: (0, 4), 4: (136, 238)}


def groups_of(g):
    dark = (g[:, 20:200] < 110).sum(1); out = []
    for y in range(1200, 1800):
        if dark[y] > 3:
            if out and y - out[-1][1] <= 3: out[-1][1] = y
            else: out.append([y, y])
    return out


track = {}
for i, (a, b) in ranges.items():
    cap = cv2.VideoCapture(f'{B}/rec0{i}.mp4'); f = 0
    while f < b:
        ok, fr = cap.read()
        if not ok: break
        if f >= a:
            cv2.imwrite(f'{B}/frames/r{i}_{f:04d}.jpg', fr, [cv2.IMWRITE_JPEG_QUALITY, 95])
            gs = groups_of(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)); lab = None
            for k in range(len(gs) - 4):   # Deposit/Profit/Swap/Commission/Balance block
                ys = [gs[k + j][0] for j in range(5)]
                if all(45 < ys[j + 1] - ys[j] < 60 for j in range(4)): lab = ys[1]; break
            track[f'{i}_{f}'] = lab
        f += 1
json.dump(track, open(f'{B}/track.json', 'w'))
