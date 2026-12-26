"""Draws the extension's icons from the pixel folder. No dependencies."""
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import draw  # noqa: E402

light, mid, deep = draw.COLORS["blue"]
INK = {"O": "#0b0e14", "a": light, "b": mid, "c": deep, "w": "#ffffff", "g": "#8c959f"}


def png(size):
    rows, columns = len(draw.PIXELS), len(draw.PIXELS[0])
    cell = size // max(rows, columns)
    left, top = (size - columns * cell) // 2, (size - rows * cell) // 2
    data = bytearray()
    for y in range(size):
        data.append(0)   # no filter on this line
        for x in range(size):
            row, column = (y - top) // cell, (x - left) // cell
            inside = 0 <= row < rows and 0 <= column < columns and y >= top and x >= left
            mark = draw.PIXELS[row][column] if inside else "."
            data += bytes.fromhex(INK[mark][1:] + "ff") if mark != "." else b"\0\0\0\0"

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(data), 9)) + chunk(b"IEND", b""))


for size in (16, 48, 128):
    (HERE / "icons" / f"{size}.png").write_bytes(png(size))
