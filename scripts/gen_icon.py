#!/usr/bin/env python3
"""
gen_icon.py – Generate the 64x64 PNG icon for the myUplink Bridge plugin.

Design: dark-blue background, white cloud (top), amber heat-wave lines (bottom).
Uses only Python stdlib (struct, zlib) — no Pillow required.

Usage:
    python scripts/gen_icon.py
Writes: webfrontend/html/icon/icon_64.png
"""

import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT  = os.path.join(ROOT, "webfrontend", "html", "icon", "icon_64.png")

W = H = 64


def rgba(r, g, b, a=255):
    return (r, g, b, a)


BG      = rgba(0x12, 0x3A, 0x6E)       # deep blue
CLOUD   = rgba(0xFF, 0xFF, 0xFF)        # white
HEAT1   = rgba(0xFF, 0xA0, 0x00)        # amber
HEAT2   = rgba(0xFF, 0x6D, 0x00)        # deep amber
TRANS   = rgba(0x12, 0x3A, 0x6E, 0)    # transparent (same as BG but alpha=0)


def circle_mask(cx, cy, r, x, y):
    return (x - cx) ** 2 + (y - cy) ** 2 <= r ** 2


def draw():
    pixels = [[BG] * W for _ in range(H)]

    # --- cloud (three overlapping circles, top half) ---
    # centre circles at y≈22, left at x≈22, mid at x≈32, right at x≈42
    cloud_circles = [
        (22, 26, 10),  # left lobe
        (32, 20, 13),  # centre lobe (tallest)
        (42, 26, 10),  # right lobe
    ]
    # flat base bar y=27..33 x=12..52
    for y in range(H):
        for x in range(W):
            in_cloud = any(circle_mask(cx, cy, r, x, y) for cx, cy, r in cloud_circles)
            # also fill the flat base under the cloud
            in_base = (27 <= y <= 33 and 14 <= x <= 50)
            if (in_cloud or in_base) and y <= 35:
                pixels[y][x] = CLOUD

    # --- heat wave lines (bottom third) ---
    # Three sinusoidal lines, amber tones, y = 42, 48, 54
    import math
    for line_idx, (center_y, color, amp) in enumerate([
        (41, HEAT1, 2.0),
        (48, HEAT2, 2.5),
        (54, HEAT1, 2.0),
    ]):
        for x in range(8, 57):
            wave = int(round(amp * math.sin((x - 8) * math.pi / 12)))
            for dy in [-1, 0, 1]:
                wy = center_y + wave + dy
                if 0 <= wy < H:
                    # taper alpha at ends
                    dist = min(x - 8, 56 - x)
                    alpha = min(255, dist * 20)
                    r, g, b, _ = color
                    pixels[wy][x] = rgba(r, g, b, alpha)

    return pixels


def pack_chunk(chunk_type, data):
    c = chunk_type + data
    return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)


def write_png(pixels, path):
    # IHDR
    ihdr_data = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)  # 8-bit RGB — wait, we have RGBA
    # Use colour type 6 (RGBA)
    ihdr_data = struct.pack(">II", W, H) + bytes([8, 6, 0, 0, 0])

    raw_rows = []
    for row in pixels:
        row_bytes = bytearray()
        row_bytes.append(0)  # filter type None
        for r, g, b, a in row:
            row_bytes += bytes([r, g, b, a])
        raw_rows.append(bytes(row_bytes))

    idat_data = zlib.compress(b"".join(raw_rows), 9)

    sig = b"\x89PNG\r\n\x1a\n"
    with open(path, "wb") as f:
        f.write(sig)
        f.write(pack_chunk(b"IHDR", ihdr_data))
        f.write(pack_chunk(b"IDAT", idat_data))
        f.write(pack_chunk(b"IEND", b""))

    print("Written: %s (%d bytes)" % (path, os.path.getsize(path)))


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    pixels = draw()
    write_png(pixels, OUT)
