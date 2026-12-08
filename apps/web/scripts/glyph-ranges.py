"""List the glyph ranges that the town labels of a Protomaps basemap extract need.

The map draws town names (places layer, kind=locality, name:en) in Noto Sans Regular, and loads
its glyphs from public/glyphs/ in 256-character ranges. Run this on the pinned extract whenever
the basemap changes, and vendor every range it lists (public/glyphs/README.md):

    uv run --no-project --with pmtiles==3.8.1 --with mapbox-vector-tile==2.2.0 \
        python -X utf8 -I scripts/glyph-ranges.py <extract.pmtiles> [max-zoom]
"""

import gzip
import sys
from collections import defaultdict

import mapbox_vector_tile  # type: ignore[import-untyped]
from pmtiles.reader import MmapSource, Reader, all_tiles  # type: ignore[import-untyped]


def main(path: str, max_zoom: int) -> None:
    ranges: dict[int, set[str]] = defaultdict(set)
    example: dict[str, str] = {}
    with open(path, "rb") as f:
        reader = Reader(MmapSource(f))
        for (z, _x, _y), data in all_tiles(reader.get_bytes):
            if z > max_zoom:
                continue
            if data[:2] == b"\x1f\x8b":
                data = gzip.decompress(data)
            layer = mapbox_vector_tile.decode(data).get("places")
            for feature in layer["features"] if layer else []:
                props = feature["properties"]
                name = props.get("name:en")
                if props.get("kind") != "locality" or not name:
                    continue
                for ch in name:
                    ranges[ord(ch) // 256 * 256].add(ch)
                    example.setdefault(ch, name)
    for start in sorted(ranges):
        chars = sorted(ranges[start])
        shown = [c for c in chars if ord(c) > 126][:8]
        samples = ", ".join(f"U+{ord(c):04X} in {example[c]!r}" for c in shown)
        print(f"{start}-{start + 255}: {len(chars)} characters{'; ' + samples if samples else ''}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10)
