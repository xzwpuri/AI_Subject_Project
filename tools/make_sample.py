"""Generate synthetic floor plan images for testing.

Rules the service expects from users:
  - white background, black straight lines for outer walls
  - door = gap in a wall
  - one number near the top (or bottom) wall = width in blocks
  - one number near the left (or right) wall = depth in blocks
"""
import os
import random
import sys

import cv2
import numpy as np


def make_sample(path, width=12, depth=8, doors=(("top", 0.5),), seed=0, noise=True):
    rng = random.Random(seed)
    img = np.full((700, 900, 3), 255, np.uint8)
    # rectangle size in pixels does NOT need to match the ratio exactly
    x0, y0 = 150, 150
    x1, y1 = x0 + 600 + rng.randint(-40, 40), y0 + 400 + rng.randint(-40, 40)
    t = 6
    door_px = 60

    def segs(a, b, side):
        cuts = [r for s, r in doors if s == side]
        out, cur = [], a
        for r in sorted(cuts):
            c = a + (b - a) * r
            out.append((cur, int(c - door_px / 2)))
            cur = int(c + door_px / 2)
        out.append((cur, b))
        return out

    for a, b in segs(x0, x1, "top"):
        cv2.line(img, (a, y0), (b, y0), (0, 0, 0), t)
    for a, b in segs(x0, x1, "bottom"):
        cv2.line(img, (a, y1), (b, y1), (0, 0, 0), t)
    for a, b in segs(y0, y1, "left"):
        cv2.line(img, (x0, a), (x0, b), (0, 0, 0), t)
    for a, b in segs(y0, y1, "right"):
        cv2.line(img, (x1, a), (x1, b), (0, 0, 0), t)

    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(img, str(width), ((x0 + x1) // 2 - 25, y0 - 40), font, 1.8, (0, 0, 0), 4)
    cv2.putText(img, str(depth), (x0 - 100, (y0 + y1) // 2 + 20), font, 1.8, (0, 0, 0), 4)

    if noise:
        img = cv2.GaussianBlur(img, (3, 3), 0)
        n = np.random.default_rng(seed).normal(0, 6, img.shape)
        img = np.clip(img.astype(np.int16) + n, 0, 255).astype(np.uint8)
        m = cv2.getRotationMatrix2D((450, 350), rng.uniform(-1.5, 1.5), 1.0)
        img = cv2.warpAffine(img, m, (900, 700), borderValue=(255, 255, 255))
    cv2.imwrite(path, img)
    return path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "samples"
    os.makedirs(out, exist_ok=True)
    cases = [
        (12, 8, (("top", 0.5),)),
        (10, 10, (("bottom", 0.3),)),
        (15, 7, (("left", 0.5), ("top", 0.7))),
        (9, 6, (("right", 0.4),)),
    ]
    for i, (w, d, doors) in enumerate(cases):
        print(make_sample(f"{out}/plan_{w}x{d}.png", w, d, doors, seed=i))
