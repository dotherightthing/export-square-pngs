#!/usr/bin/env python3
"""Export a square SVG at selected sizes using Inkscape."""

import argparse
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

# Default output widths and heights in pixels.
DEFAULT_SIZES = (16, 32, 64, 128, 256, 512, 1024, 2048)
# Inkscape writes this document name into the SVG it passes to extensions.
DOCUMENT_NAME = "{http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd}docname"
# Require the SVG namespace on the root rather than relying on the filename.
SVG_TAG = "{http://www.w3.org/2000/svg}svg"
# Match absolute SVG lengths and convert SVG/CSS units at 96 pixels per inch.
LENGTH = re.compile(r"(\d*\.?\d+(?:[eE][+-]?\d+)?)(px|in|cm|mm|q|pt|pc)?")
UNIT_SCALE = {"px": 1, "in": 96, "cm": 96 / 2.54, "mm": 96 / 25.4,
              "q": 96 / 101.6, "pt": 96 / 72, "pc": 16}
# GUI installs on macOS do not necessarily add Inkscape to the shell PATH.
MAC_INKSCAPE = Path("/Applications/Inkscape.app/Contents/MacOS/inkscape")


def check_square(source):
    """Check the page dimensions, using the viewBox for a responsive SVG."""
    root = ET.parse(source).getroot()
    if root.tag != SVG_TAG:
        raise ValueError("The source must be an SVG file.")
    dimensions = [root.get(name, "100%").strip() for name in ("width", "height")]
    lengths = [LENGTH.fullmatch(dimension) for dimension in dimensions]
    # The physical page takes precedence over the artwork coordinate system.
    if all(lengths):
        width, height = (float(match[1]) * UNIT_SCALE[match[2] or "px"] for match in lengths)
    elif dimensions[0] == dimensions[1] and dimensions[0].endswith("%"):
        # Equal percentages need a viewBox to determine the page proportions.
        viewbox = re.split(r"[\s,]+", root.get("viewBox", "").strip())
        if len(viewbox) != 4 or float(dimensions[0][:-1]) <= 0:
            raise ValueError("A responsive SVG needs a square viewBox.")
        width, height = map(float, viewbox[2:])
    else:
        raise ValueError("Use equal SVG page dimensions or a square viewBox with equal percentage dimensions.")
    if not all(math.isfinite(side) and side > 0 for side in (width, height)):
        raise ValueError("SVG page dimensions must be positive and finite.")
    if not math.isclose(width, height):
        raise ValueError("The SVG page must be square.")
    return root


def inkscape_command():
    """Find Inkscape from its extension environment, PATH or macOS bundle."""
    command = os.environ.get("INKSCAPE_COMMAND") or shutil.which("inkscape")
    if command:
        return command
    if MAC_INKSCAPE.is_file():
        return str(MAC_INKSCAPE)
    raise ValueError("Inkscape was not found. Add it to PATH or set INKSCAPE_COMMAND.")


def parse_sizes(value):
    """Parse a comma-separated list of positive pixel dimensions."""
    parts = [part.strip() for part in value.split(",")]
    if any(not re.fullmatch(r"[0-9]+", part) for part in parts):
        raise argparse.ArgumentTypeError("Use comma-separated whole pixel sizes, such as 32,128,512.")
    sizes = tuple(map(int, parts))
    if any(size < 1 for size in sizes):
        raise argparse.ArgumentTypeError("Every size must be greater than zero.")
    # Duplicate dimensions would produce the same output name.
    if len(set(sizes)) != len(sizes):
        raise argparse.ArgumentTypeError("Enter each size only once.")
    return sizes


def export_pngs(source, dest, background, sizes, *, use_document_name=False):
    """Render each size directly from the SVG and publish the finished files."""
    if not re.fullmatch(r"[0-9a-fA-F]{6}", background):
        raise ValueError("Enter a six-digit hex background colour without #, such as FFFFFF.")
    source = source.expanduser().resolve(strict=True)
    root = check_square(source)
    stem = source.stem
    # Inkscape exports its working document to a temporary file with a different name.
    if use_document_name:
        stem = Path(root.get(DOCUMENT_NAME, "")).stem or "drawing"
    command = inkscape_command()
    dest = dest.expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    outputs = [dest / f"{stem}-{size}x{size}.png" for size in sizes]
    # Detect known collisions before spending time rendering.
    for output in outputs:
        if output.exists() or output.is_symlink():
            raise ValueError(f"An output already exists: {output}. Choose another folder or move the existing files.")

    # Stage all sizes on the destination filesystem before publishing any of them.
    with tempfile.TemporaryDirectory(prefix=".square-pngs-", dir=dest) as temporary:
        for size, output in zip(sizes, outputs):
            staged = Path(temporary) / output.name
            # Render from the vector source each time and flatten to opaque 8-bit RGB.
            result = subprocess.run(
                [command, str(source), "--export-area-page",
                 f"--export-width={size}", f"--export-height={size}",
                 f"--export-background=#{background}", "--export-background-opacity=1",
                 "--export-png-color-mode=RGB_8", f"--export-filename={staged}"],
                capture_output=True, text=True
            )
            if result.returncode or not staged.is_file():
                raise ValueError(f"Inkscape could not export {size}×{size}. {result.stderr.strip()}")
        # A hard link publishes a finished PNG without replacing an existing path.
        for output in outputs:
            os.link(Path(temporary) / output.name, output)
    return outputs


def main():
    """Accept CLI flags and the document argument supplied by Inkscape."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Square SVG file (required on the command line)")
    parser.add_argument("--dest", required=True, type=Path, help="Output folder")
    parser.add_argument("--background", required=True, help="Six-digit hex colour, without #")
    parser.add_argument("--sizes", type=parse_sizes, default=DEFAULT_SIZES, help="Comma-separated pixel sizes")
    # Inkscape can supply selected objects and the temporary document alongside the extension options.
    parser.add_argument("--id", action="append", help=argparse.SUPPRESS)
    parser.add_argument("--selected-nodes", action="append", help=argparse.SUPPRESS)
    parser.add_argument("document", nargs="?", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()

    # A source from either the standalone command or Inkscape is required.
    if args.source is None and args.document is None:
        parser.error("--source is required on the command line")

    try:
        outputs = export_pngs(args.source or args.document, args.dest, args.background, args.sizes,
                              use_document_name=args.source is None)
        if args.document:
            # Inkscape expects an SVG back from an effect. Leave the open document unchanged.
            sys.stdout.buffer.write(args.document.read_bytes())
        else:
            print("\n".join(map(str, outputs)))
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"Export Square PNGs: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
