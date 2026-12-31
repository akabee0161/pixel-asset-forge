"""小さなドラゴンの下描き。大きさ 3 通り × 羽ばたき 4 コマ、正面とうしろ姿。

正は升目（assets/creature/dragon/*.txt）で、このファイルは最初の下描きだけに使った。
ここを直しても絵は変わらない。下描きの書き方の見本として残している（types/creature/SPEC.md「質の出どころ」）。

    tools/draft.py drafts/dragon.py

位置と大きさは体の半径（rx・ry）と頭の半径（hr）との比で書いてあるので、SIZES の数字を変えるだけで
育った姿が、f を変えるだけで羽ばたきのコマができる。
"""
import math

from draft import Draft

TYPE = "creature"
CHARS = {
    "dragon_scale_base": "r", "dragon_scale_hi": "R", "dragon_scale_shadow": "d",
    "dragon_belly_base": "b", "dragon_belly_shadow": "B",
    "dragon_wing_base": "m", "dragon_wing_shadow": "M",
    "dragon_horn": "h", "dragon_spike": "g", "dragon_mouth": "n", "dragon_cheek": "p", "dragon_eye_shine": "w",
}

# cy 体の中心の高さ、rx・ry 体の半径、hr 頭の半径、span・wing_h 羽の幅と高さ、horn 角、tail しっぽ、spikes 背のとげの数、
# eye 目の幅と高さ（正面、うしろ）、grow 細い所の太らせ方
SIZES = {
    "small": dict(w=40, h=40, cy=24, rx=5, ry=5.5, hr=7.6, span=12, wing_h=8, horn=3, tail=8, spikes=2,
                  eye=((2, 3), (2, 2)), grow=1),
    "middle": dict(w=56, h=53, cy=28, rx=6, ry=8.5, hr=7.6, span=19, wing_h=13, horn=5, tail=12, spikes=3,
                   eye=((3, 4), (2, 3)), grow=2),
    "large": dict(w=76, h=70, cy=35, rx=7.5, ry=11.5, hr=9, span=28, wing_h=19, horn=8, tail=17, spikes=4,
                  eye=((3, 5), (3, 3)), grow=3),
}


def eye(d, x, y, size):
    """黒い目に、左上の白い 1 画素。左右とも白は左上（光は左上から）。"""
    w, h = size
    for j in range(h):
        for i in range(w):
            d.dot(x + i, y + j, "contour", mirror=True)
    for row in range(2 if h > 3 else 1):
        d.dot(x, y + row, "dragon_eye_shine")
        d.dot(d.width - x - w, y + row, "dragon_eye_shine")


def tail(d, s, f):
    cx, grow = d.width / 2, s["grow"]
    sway = (-1, 0, 1, 0)[f] * (0.6 + 0.3 * grow)
    points = []
    for i in range(15):
        t = i / 14
        points.append((cx + math.sin(t * 3.6) * sway * 2 * t + math.sin(t * 4) * 1.2 * grow * t,
                       s["cy"] + s["ry"] - 2 + t * s["tail"],
                       s["rx"] * 0.55 * (1 - t) + 0.9))
    with d.layer() as l:
        for x, y, r in points:
            l.ellipse(x, y, r, r, "dragon_scale_base")
        for x, y, r in points[:-3]:
            l.ellipse(x - r * 0.3, y, r * 0.35, r * 0.6, "dragon_scale_hi")
        x, y, _ = points[-1]
        a = 1.7 + 0.75 * grow
        l.polygon([(x, y - a * 0.5), (x + a * 1.35, y - a * 0.35), (x + a * 0.9, y + a * 0.6), (x, y + a * 1.7),
                   (x - a * 0.9, y + a * 0.6), (x - a * 1.35, y - a * 0.35)], "dragon_wing_base")


def wings(d, s, f):
    """羽ばたき。先の点を上下させ、同時に幅を縮める。"""
    down = (0, 0.5, 1, 0.5)[f]
    cx, cy, rx, ry, grow = d.width / 2, s["cy"], s["rx"], s["ry"], s["grow"]
    span, high = s["span"] * (1 - 0.3 * down), s["wing_h"]
    shoulder = (cx + rx * 0.5, cy - ry * 0.35)
    wrist = (shoulder[0] + span * 0.52, shoulder[1] - high * (0.62 - 0.45 * down))
    tips = [(shoulder[0] + span, shoulder[1] - high * (0.28 - 0.62 * down)),
            (shoulder[0] + span * 0.86, shoulder[1] + high * (0.36 + 0.42 * down)),
            (shoulder[0] + span * 0.48, shoulder[1] + high * (0.62 + 0.3 * down))]
    root = (cx + rx * 0.5, cy + ry * 0.45)

    def between(a, b, k):
        """2 点の真ん中を、手首の側へ k だけ引いた点（膜のくぼみ）。"""
        return tuple((p + q) / 2 * (1 - k) + w * k for p, q, w in zip(a, b, wrist))

    with d.layer() as l:
        l.polygon([shoulder, wrist, tips[0], between(tips[0], tips[1], 0.28), tips[1], between(tips[1], tips[2], 0.28),
                   tips[2], between(tips[2], root, 0.2), root], "dragon_wing_base", mirror=True)
        l.polygon([shoulder, wrist, between(tips[1], tips[2], 0.35), tips[2], between(tips[2], root, 0.2), root],
                  "dragon_wing_shadow", mirror=True)
        bone = 0.9 + 0.28 * grow
        for tip in tips:
            l.line(wrist, tip, bone * 0.8, "dragon_scale_shadow", mirror=True)
        l.line(shoulder, wrist, bone * 1.9, "dragon_scale_base", mirror=True)
        l.line(wrist, (wrist[0] + 0.3, wrist[1] - 1.2 - 0.5 * grow), bone, "dragon_horn", mirror=True)


def body(d, s, back):
    cx, cy, rx, ry, grow = d.width / 2, s["cy"], s["rx"], s["ry"], s["grow"]
    with d.layer() as l:  # 足
        l.ellipse(cx + rx * 0.85, cy + ry * 0.72, 1.5 + 0.45 * grow, 1.8 + 0.5 * grow, "dragon_scale_base", mirror=True)
    with d.layer() as l:  # 暗い楕円の上に、少し小さい中間の色を左上へずらす
        l.ellipse(cx, cy, rx, ry, "dragon_scale_shadow")
        l.ellipse(cx - 0.5, cy - 0.6, rx - 0.7, ry - 0.6, "dragon_scale_base")
        if back:
            l.ellipse(cx - rx * 0.45, cy - ry * 0.2, rx * 0.25, ry * 0.5, "dragon_scale_hi")
        else:
            l.ellipse(cx, cy + 1, rx * 0.62, ry * 0.82, "dragon_belly_base")
            for i in range(-2, 3):
                y = cy + 1 + i * ry * 0.3
                l.line((cx - rx * 0.45, y), (cx + rx * 0.45, y), 0.55, "dragon_belly_shadow")


def head_front(d, s):
    cx, hr, grow = d.width / 2, s["hr"], s["grow"]
    y = s["cy"] - s["ry"] - hr * 0.35
    with d.layer() as l:  # 角
        h = s["horn"] * 1.15 + 0.6
        l.polygon([(cx + hr * 0.25, y - hr * 0.6), (cx + hr * 0.75, y - hr * 0.4),
                   (cx + hr * 0.75 + h * 0.4, y - hr * 0.75 - h)], "dragon_horn", mirror=True)
    with d.layer() as l:  # 耳のひれ
        l.polygon([(cx + hr * 0.7, y - hr * 0.1), (cx + hr * 1.45, y - hr * 0.35), (cx + hr * 1.25, y + hr * 0.1),
                   (cx + hr * 1.4, y + hr * 0.5), (cx + hr * 0.7, y + hr * 0.6)], "dragon_wing_base", mirror=True)
    with d.layer() as l:  # 頭のとげ
        c = 1.5 + 0.45 * grow
        l.polygon([(cx - c, y - hr * 0.7), (cx, y - hr * 0.85 - c * 1.3), (cx + c, y - hr * 0.7)], "dragon_spike")
    with d.layer() as l:
        l.ellipse(cx, y, hr, hr * 0.9, "dragon_scale_base")
        l.ellipse(cx - hr * 0.4, y - hr * 0.55, hr * 0.35, hr * 0.2, "dragon_scale_hi")
        l.ellipse(cx, y + hr * 0.5, hr * 0.66, hr * 0.42, "dragon_scale_hi")
    # 目・鼻・口・ほおは、縮めた後に 1 画素ずつ置く
    eye(d, int(cx + hr * 0.3), int(y - hr * 0.42), s["eye"][0])
    d.dot(int(cx + hr * 0.2), int(y + hr * 0.38), "dragon_mouth", mirror=True)
    half = grow + 1
    lip = int(y + hr * 0.62)
    for i in range(half):
        d.dot(int(cx) + i, lip, "dragon_mouth", mirror=True)
    d.dot(int(cx) + half, lip - 1, "dragon_mouth", mirror=True)
    d.dot(int(cx + hr * 0.68), int(y + hr * 0.2), "dragon_cheek", mirror=True)
    if grow > 1:
        d.dot(int(cx) + half - 1, lip + 1, "dragon_eye_shine", mirror=True)  # 牙


def head_back(d, s):
    cx, cy, ry, hr, grow = d.width / 2, s["cy"], s["ry"], s["hr"], s["grow"]
    y = cy - ry - hr * 0.35
    with d.layer(outline=None) as l:  # 背のとげ
        a = 1.3 + 0.35 * grow
        for i in range(s["spikes"] + 1):
            top = cy - ry * 0.45 + i * (ry * 1.5 / (s["spikes"] + 1))
            l.polygon([(cx - a * 0.75, top + a), (cx, top - a * 0.7), (cx + a * 0.75, top + a)], "dragon_spike")
    with d.layer() as l:  # 角。頭より先に重ねて、根元を頭の縁に隠す
        h = s["horn"]
        l.polygon([(cx + hr * 0.6, y + hr * 0.12), (cx + hr * 0.55, y + hr * 0.6),
                   (cx + hr * 0.95 + h * 0.2, y + hr * 0.62 + h * 0.22),
                   (cx + hr + h * 0.75, y + hr * 0.75 + h * 0.75),
                   (cx + hr * 1.05 + h * 0.4, y + hr * 0.35 + h * 0.15)], "dragon_horn", mirror=True)
    with d.layer() as l:
        l.ellipse(cx, y, hr * 0.92, hr * 0.85, "dragon_scale_base")
        l.ellipse(cx, y - hr * 0.75, hr * 0.58, hr * 0.62, "dragon_scale_base")
        l.ellipse(cx - hr * 0.3, y + hr * 0.05, hr * 0.28, hr * 0.4, "dragon_scale_hi")
        l.ellipse(cx, y - hr * 0.95, hr * 0.36, hr * 0.3, "dragon_scale_hi")
    eye(d, int(cx + hr * 0.55), int(y - hr * 0.35), s["eye"][1])
    with d.layer(outline=None) as l:
        l.ellipse(cx + hr * 0.26, y - hr * 1.18, 0.55, 0.55, "dragon_mouth", mirror=True)
        a = 1.2 + 0.3 * grow
        l.polygon([(cx - a, y + hr * 0.55), (cx, y - hr * 0.1), (cx + a, y + hr * 0.55)], "dragon_spike")


def dragon(size, f, back=False):
    s = SIZES[size]
    d = Draft(s["w"], s["h"])
    tail(d, s, f)
    wings(d, s, f)
    body(d, s, back)
    (head_back if back else head_front)(d, s)
    return d


def drafts():
    out = {}
    for size in SIZES:
        for f in range(4):
            out[f"dragon_{size}_front_{f + 1}"] = dragon(size, f)
            out[f"dragon_{size}_back_{f + 1}"] = dragon(size, f, back=True)
    return out
