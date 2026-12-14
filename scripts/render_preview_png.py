"""Convert source-controlled, data-labelled SVG card to deterministic PNG.

Usage: python scripts/render_preview_png.py assets/bike_case_study.svg assets/dashboard_preview.png
Requires CairoSVG (`pip install cairosvg`). Presentation graphic, not Tableau screenshot.
"""
from pathlib import Path
import argparse


def render(input_svg: Path, output_png: Path) -> None:
    import cairosvg
    if input_svg.suffix.lower() != '.svg' or output_png.suffix.lower() != '.png':
        raise ValueError('Expected SVG source and PNG output')
    if not input_svg.is_file():
        raise FileNotFoundError(input_svg)
    output_png.parent.mkdir(parents=True, exist_ok=True)
    cairosvg.svg2png(url=str(input_svg), write_to=str(output_png),
                     output_width=1600, output_height=900)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    render(args.source, args.destination)
