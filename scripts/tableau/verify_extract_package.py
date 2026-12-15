"""Inspect a local TWBX for structure; does not render or publish Tableau.

Usage: python scripts/tableau/verify_extract_package.py path/to/workbook.twbx
"""
import argparse
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET


def verify(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        corrupted = z.testzip()
        if corrupted:
            raise ValueError(f"Damaged TWBX member: {corrupted}")
        names = z.namelist()
        twbs = [n for n in names if n.endswith(".twb")]
        if len(twbs) != 1:
            raise ValueError(f"Expected one .twb XML document, found {len(twbs)}")
        root = ET.fromstring(z.read(twbs[0]))
        dashboards = [d.get("name") for d in root.findall("./dashboards/dashboard")]
        sources = root.findall("./datasources/datasource")
        hyper_files = [n for n in names if n.lower().endswith(".hyper")]
        content = z.read(twbs[0]).decode("utf-8")
        if len(dashboards) < 2:
            raise ValueError("Expected historical and hypothetical scenario dashboards")
        if len(hyper_files) < 5:
            raise ValueError("No complete set of Hyper extracts found")
        forbidden = ("Estimated Lost Revenue", "Proven Truck Moves", "Confirmed Stockout")
        found = [label for label in forbidden if label.lower() in content.lower()]
        if found:
            raise ValueError(f"Unsupported legacy labels found: {found}")
        return dict(dashboards=dashboards, datasource_count=len(sources), hyper_count=len(hyper_files))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("twbx", type=Path)
    args = parser.parse_args()
    print(verify(args.twbx))


if __name__ == "__main__":
    main()
