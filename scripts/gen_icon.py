#!/usr/bin/env python3
"""
gen_icon.py – Generate icon_64.png and icon_128.png for the myUplink Bridge plugin.

Design: dark-blue background, white cloud (top), amber heat-wave lines (bottom).
Uses only Python stdlib (struct, zlib) — no Pillow required.

Usage:
    python scripts/gen_icon.py
Writes: webfrontend/html/icon/icon_64.png
        webfrontend/html/icon/icon_128.png
"""

import math
import os
import struct
import zlib

ROOT    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONDIR = os.path.join(ROOT, "webfrontend", "html", "icon")


def rgba(r, g, b, a=255):
    return (r, g, b, a)


BG    = rgba(0x12, 0x3A, 0x6E)
CLOUD = rgba(0xFF, 0xFF, 0xFF)
HEAT1 = rgba(0xFF, 0xA0, 0x00)
HEAT2 = rgba(0xFF, 0x6D, 0x00)


def circle_mask(cx, cy, r, x, y):
    return (x - cx) ** 2 + (y - cy) ** 2 <= r ** 2


def draw(size):
    s = size / 64.0  # scale factor relative to 64px reference
    W = H = size
    pixels = [[BG] * W for _ in range(H)]

    # Cloud: three overlapping circles in the top half
    cloud_circles = [
        (int(22*s), int(26*s), int(10*s)),
        (int(32*s), int(20*s), int(13*s)),
        (int(42*s), int(26*s), int(10*s)),
    ]
    base_y0, base_y1 = int(27*s), int(33*s)
    base_x0, base_x1 = int(14*s), int(50*s)
    cloud_bottom     = int(35*s)

    for y in range(H):
        for x in range(W):
            in_cloud = any(circle_mask(cx, cy, r, x, y) for cx, cy, r in cloud_circles)
            in_base  = (base_y0 <= y <= base_y1 and base_x0 <= x <= base_x1)
            if (in_cloud or in_base) and y <= cloud_bottom:
                pixels[y][x] = CLOUD

    # Heat-wave lines: three sinusoids in the lower third
    wave_lines = [
        (int(41*s), HEAT1, 2.0 * s),
        (int(48*s), HEAT2, 2.5 * s),
        (int(54*s), HEAT1, 2.0 * s),
    ]
    x0, x1 = int(8*s), int(57*s)
    for center_y, color, amp in wave_lines:
        for x in range(x0, x1):
            wave = int(round(amp * math.sin((x - x0) * math.pi / (12 * s))))
            for dy in [-1, 0, 1]:
                wy = center_y + wave + dy
                if 0 <= wy < H:
                    dist  = min(x - x0, x1 - 1 - x)
                    alpha = min(255, int(dist * 20 / s))
                    r, g, b, _ = color
                    pixels[wy][x] = rgba(r, g, b, alpha)

    return pixels


def pack_chunk(chunk_type, data):
    c = chunk_type + data
    return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)


def write_png(pixels, size, path):
    ihdr = struct.pack(">II", size, size) + bytes([8, 6, 0, 0, 0])  # RGBA
    raw_rows = []
    for row in pixels:
        row_bytes = bytearray([0])  # filter type None
        for r, g, b, a in row:
            row_bytes += bytes([r, g, b, a])
        raw_rows.append(bytes(row_bytes))
    idat = zlib.compress(b"".join(raw_rows), 9)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(pack_chunk(b"IHDR", ihdr))
        f.write(pack_chunk(b"IDAT", idat))
        f.write(pack_chunk(b"IEND", b""))
    print("Written: %s (%d bytes)" % (path, os.path.getsize(path)))


if __name__ == "__main__":
    os.makedirs(ICONDIR, exist_ok=True)
    for size in (64, 128):
        pixels = draw(size)
        write_png(pixels, size, os.path.join(ICONDIR, "icon_%d.png" % size))
