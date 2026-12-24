"""Generate Gnomon's app icon (assets/icon.icns).

The mark: a sundial's gnomon — the ink triangle — standing on its dial
line under an arc of hour marks, with the stretch of line its shadow falls
on drawn in Daybook's accent blue. The shadow is the only colour because the shadow is the part
that tells the time. Tile is the portfolio's paper; border is its hairline
rule (same construction as Palestra's barbell). At 32 pixels and under the
marks are fewer and everything is thicker, or it would blur.

Drawn with AppKit, which the app already depends on, so there is nothing
extra to install. `iconutil` (ships with macOS) packs the .icns.

Usage:  ./venv/bin/python scripts/make_icon.py
"""

import math
import subprocess
import sys
import tempfile
from pathlib import Path

from AppKit import (
    NSAffineTransform,
    NSBezierPath,
    NSBitmapImageFileTypePNG,
    NSBitmapImageRep,
    NSCalibratedRGBColorSpace,
    NSColor,
    NSGraphicsContext,
    NSMakeRect,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "icon.icns"

GRID = 1024.0  # design grid; origin bottom-left, as AppKit draws


def srgb(hex_colour: str):
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    return NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, 1.0)


PAPER = srgb("#FAF7F0")   # --surface
RULE = srgb("#DFD9CC")    # --rule
INK = srgb("#1D1B17")     # --ink
ACCENT = srgb("#24549A")  # --accent


def draw_mark(small: bool = False) -> None:
    """The whole icon, on the 1024 grid."""
    # Tile: Apple's icon grid (824pt square, inset 100) with its corner radius.
    tile = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        NSMakeRect(100, 100, 824, 824), 185, 185
    )
    PAPER.setFill()
    tile.fill()
    RULE.setStroke()
    tile.setLineWidth_(6)
    tile.stroke()

    def line(start, end, width, colour):
        path = NSBezierPath.bezierPath()
        path.moveToPoint_(start)
        path.lineToPoint_(end)
        path.setLineWidth_(width)
        path.setLineCapStyle_(1)  # round
        colour.setStroke()
        path.stroke()

    weight = 60 if small else 36
    line((560, 340), (800, 340), weight, ACCENT)  # where the shadow falls
    line((224, 340), (572, 340), weight, INK)     # dial line under the gnomon

    # Hour marks, on an arc slightly taller than it is wide.
    inner, outer = (268, 316) if small else (262, 318)
    for degrees in (28, 90, 152) if small else (25, 57.5, 90, 122.5, 155):
        across, up = math.cos(math.radians(degrees)), math.sin(math.radians(degrees)) * 1.12
        line(
            (512 + inner * across, 356 + inner * up),
            (512 + outer * across, 356 + outer * up),
            56 if small else 30, INK,
        )

    gnomon = NSBezierPath.bezierPath()
    gnomon.moveToPoint_((332, 334))
    gnomon.lineToPoint_((584, 334))
    gnomon.lineToPoint_((584, 588))
    gnomon.closePath()
    gnomon.setLineJoinStyle_(1)  # round joins soften the sharp toe
    INK.setFill()
    INK.setStroke()
    gnomon.setLineWidth_(24)
    gnomon.fill()
    gnomon.stroke()


def render(pixels: int) -> bytes:
    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, pixels, pixels, 8, 4, True, False, NSCalibratedRGBColorSpace, 0, 0
    )
    context = NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(context)
    scale = NSAffineTransform.transform()
    scale.scaleBy_(pixels / GRID)
    scale.concat()
    draw_mark(small=pixels <= 32)
    NSGraphicsContext.restoreGraphicsState()
    return bytes(rep.representationUsingType_properties_(NSBitmapImageFileTypePNG, None))


def run() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "Gnomon.iconset"
        iconset.mkdir()
        for points in (16, 32, 128, 256, 512):
            (iconset / f"icon_{points}x{points}.png").write_bytes(render(points))
            (iconset / f"icon_{points}x{points}@2x.png").write_bytes(render(points * 2))
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(OUT)], check=True)
    # A flat PNG beside it, for READMEs and for looking at.
    (OUT.parent / "icon-512.png").write_bytes(render(512))
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(run())
