"""Basemap bundle tests on made-up tiles: layers named like the real ones, holding fake bytes."""

import gzip
import json
from pathlib import Path

import pytest

from popmap.bundles.basemap.checks import Trimmed, check_tiles
from popmap.bundles.basemap.pmtiles import (
    HEADER,
    MAGIC,
    Archive,
    ArchiveError,
    layers,
    pack,
    read,
    write,
)
from popmap.bundles.basemap.publish import run, trim
from popmap.hashing import sha256_bytes
from popmap.staging import StageError

NUMBERS = (0,) * 11 + (1, 2, 2, 1, 0, 10, 600000000, 20000000, 1000000000, 400000000, 0, 0, 0)
EMPTY = Archive(b"", NUMBERS, {}, [])
META = {"vector_layers": [{"id": "earth"}, {"id": "roads"}, {"id": "places"}], "version": "fake"}


def layer(name: str, body: bytes) -> bytes:
    """A vector tile layer: version 2, its name, and one fake feature."""
    inner = b"\x78\x02" + b"\x0a" + bytes([len(name)]) + name.encode() + b"\x12"
    inner += bytes([len(body)]) + body
    return b"\x1a" + bytes([len(inner)]) + inner


def tile(number: int) -> bytes:
    # Roads of irregular length, so that a large directory does not compress to nothing.
    digest = sha256_bytes(b"%d" % number)
    road = digest[: int(digest[:2], 16) % 61].encode()
    town = f"town {number}".encode()
    return layer("earth", b"land") + layer("roads", road) + layer("places", town)


def fake_archive(tiles: int) -> bytes:
    return write(EMPTY, META, ((i, 1, pack(tile(i))) for i in range(tiles)))


@pytest.mark.parametrize(("tiles", "leaves"), [(3, False), (30_000, True)])
def test_an_archive_reads_back_as_written(tiles: int, leaves: bool) -> None:
    archive = read(fake_archive(tiles))
    assert archive.metadata == META
    assert archive.header[8:11] == (tiles, tiles, tiles)
    assert (archive.header[5] > 0) == leaves  # leaf directories only when the root is too big
    assert archive.header[15:] == NUMBERS[15:]
    for entry in (archive.entries[0], archive.entries[-1]):
        assert archive.tile(entry) == tile(entry.tile_id)


def test_equal_tiles_are_stored_once_and_neighbours_become_a_run() -> None:
    sea, land = pack(layer("water", b"sea")), pack(layer("earth", b"land"))
    archive = read(write(EMPTY, META, [(0, 1, sea), (1, 2, sea), (3, 1, land), (7, 1, sea)]))
    assert [(e.tile_id, e.run) for e in archive.entries] == [(0, 3), (3, 1), (7, 1)]
    assert archive.header[8:11] == (5, 3, 2)
    assert archive.entries[0].offset == archive.entries[2].offset


def test_trimming_keeps_the_drawn_layers_byte_for_byte() -> None:
    source = read(fake_archive(50))
    data = trim(source)
    trimmed = read(data)
    assert [v["id"] for v in trimmed.metadata["vector_layers"]] == ["earth", "places"]
    assert layers(trimmed.tile(trimmed.entries[7])) == [
        ("earth", layer("earth", b"land")),
        ("places", layer("places", b"town 7")),
    ]
    assert check_tiles([Trimmed("fake", source, data)]).findings == []
    assert trim(source) == data  # the same input gives the same bytes


def test_a_lost_or_changed_tile_is_flagged() -> None:
    source = read(fake_archive(5))
    kept = [(e.tile_id, e.run, pack(tile(9))) for e in source.entries[:-1]]
    result = check_tiles([Trimmed("fake", source, write(source, META, kept))])
    assert [(f.measure, f.diff) for f in result.findings] == [("tiles", 5)]


def test_only_gzipped_vector_archives_are_read() -> None:
    with pytest.raises(ArchiveError, match="not a PMTiles"):
        read(b"PMTiles\x02" + bytes(200))
    brotli = HEADER.pack(MAGIC, 3, *(0,) * 11, 1, 2, 3, 1, *(0,) * 9)
    with pytest.raises(ArchiveError, match="gzipped vector"):
        read(brotli)


def test_the_bundle_is_written_from_verified_extracts(tmp_path: Path) -> None:
    raw = tmp_path / "raw" / "protomaps-basemap"
    raw.mkdir(parents=True)
    with pytest.raises(StageError, match=r"basemap\.json not found"):
        run(tmp_path)
    data = fake_archive(20)
    (raw / "fake.pmtiles").write_bytes(data)
    record = {
        "build": "https://example.invalid/fake.pmtiles",
        "basemap_version": "fake",
        "osm_replication_time": "2000-01-01T00:00:00Z",
        "licence": "fake",
        "files": [{"file": "fake.pmtiles", "serve_as": "fake.pmtiles", "sha256": "0" * 64}],
    }
    (raw / "basemap.json").write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(StageError, match="differs"):
        run(tmp_path)

    record["files"] = [
        {"file": "fake.pmtiles", "serve_as": "map.pmtiles", "sha256": sha256_bytes(data)}
    ]
    (raw / "basemap.json").write_text(json.dumps(record), encoding="utf-8")
    report, _, folder = run(tmp_path)
    assert report["result"] == "pass" and folder is not None
    manifest = json.loads((folder / "manifest.json").read_text("utf-8"))
    written = (folder / "map.pmtiles").read_bytes()
    assert manifest["files"] == {
        "map.pmtiles": {"sha256": sha256_bytes(written), "bytes": len(written)}
    }
    assert b"road" not in gzip.decompress(written[read(written).header[6] :])
