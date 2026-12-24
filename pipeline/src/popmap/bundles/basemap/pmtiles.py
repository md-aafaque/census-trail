"""Read and write PMTiles v3 archives of gzipped vector tiles.

Format: https://github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md. This covers only what
the basemap bundle needs, and is deterministic: the same tiles always give the same bytes.
"""

import gzip
import hashlib
import json
import struct
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from typing import Any

# Magic, version; offset and length of the root directory, metadata, leaf directories and tiles;
# counts of tiles, entries and contents; clustered, the two compressions, tile type, zooms;
# bounds, centre zoom, centre.
HEADER = struct.Struct("<7sB11Q6B4iB2i")
MAGIC, VERSION = b"PMTiles", 3
GZIP, VECTOR = 2, 1
ROOT_LIMIT = 16_384 - HEADER.size  # readers fetch the header and root directory together
LEAF_ENTRIES = 4_096
LAYER_KEY = 3 << 3 | 2  # a vector tile is a protobuf message: field 3, once per layer
NAME_KEY = 1 << 3 | 2  # a layer's field 1


class ArchiveError(ValueError):
    """The bytes are not an archive or tile this module can read."""


@dataclass(frozen=True)
class Entry:
    """`run` consecutive tiles that share one content. A run of 0 points to a leaf directory."""

    tile_id: int
    run: int
    offset: int
    length: int


@dataclass(frozen=True)
class Archive:
    data: bytes
    header: tuple[int, ...]  # every header number after the version, in file order
    metadata: dict[str, Any]
    entries: list[Entry]

    def tile(self, entry: Entry) -> bytes:
        start = self.header[6] + entry.offset
        return gzip.decompress(self.data[start : start + entry.length])

    def by_tile(self) -> dict[int, Entry]:
        return {e.tile_id + i: e for e in self.entries for i in range(e.run)}


def _varint(data: bytes, at: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[at]
        at += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, at
        shift += 7


def _put_varint(out: bytearray, value: int) -> None:
    while value >= 0x80:
        out.append(value & 0x7F | 0x80)
        value >>= 7
    out.append(value)


def pack(data: bytes) -> bytes:
    return gzip.compress(data, 9, mtime=0)


def _read_directory(data: bytes) -> list[Entry]:
    count, at = _varint(data, 0)
    columns: list[list[int]] = []
    for _ in range(4):  # tile ID steps, runs, lengths, offsets
        column = []
        for _ in range(count):
            value, at = _varint(data, at)
            column.append(value)
        columns.append(column)
    entries: list[Entry] = []
    tile_id = 0
    for step, run, length, offset in zip(*columns, strict=True):
        tile_id += step
        follows = entries[-1].offset + entries[-1].length if entries else 0
        entries.append(Entry(tile_id, run, offset - 1 if offset else follows, length))
    return entries


def _write_directory(entries: list[Entry]) -> bytes:
    out = bytearray()
    _put_varint(out, len(entries))
    previous = 0
    for entry in entries:
        _put_varint(out, entry.tile_id - previous)
        previous = entry.tile_id
    for entry in entries:
        _put_varint(out, entry.run)
    for entry in entries:
        _put_varint(out, entry.length)
    follows = -1
    for entry in entries:
        _put_varint(out, 0 if entry.offset == follows else entry.offset + 1)
        follows = entry.offset + entry.length
    return pack(bytes(out))


def _directories(entries: list[Entry]) -> tuple[bytes, bytes]:
    """(root, leaves). Everything goes in the root if it fits; if not, the root lists leaves."""
    root, leaves, size = _write_directory(entries), b"", LEAF_ENTRIES
    while len(root) > ROOT_LIMIT:
        pointers, leaves = [], b""
        for start in range(0, len(entries), size):
            leaf = _write_directory(entries[start : start + size])
            pointers.append(Entry(entries[start].tile_id, 0, len(leaves), len(leaf)))
            leaves += leaf
        root, size = _write_directory(pointers), size * 2
    return root, leaves


def read(data: bytes) -> Archive:
    if len(data) < HEADER.size or data[:8] != MAGIC + bytes([VERSION]):
        raise ArchiveError("not a PMTiles v3 archive")
    header = HEADER.unpack_from(data)[2:]
    if header[12:15] != (GZIP, GZIP, VECTOR):
        raise ArchiveError("expected gzipped vector tiles")
    root, root_length, meta, meta_length, leaves = header[:5]

    def walk(start: int, length: int) -> Iterator[Entry]:
        for entry in _read_directory(gzip.decompress(data[start : start + length])):
            if entry.run:
                yield entry
            else:
                yield from walk(leaves + entry.offset, entry.length)

    metadata = json.loads(gzip.decompress(data[meta : meta + meta_length]))
    return Archive(data, header, metadata, list(walk(root, root_length)))


def write(
    template: Archive, metadata: dict[str, Any], tiles: Iterable[tuple[int, int, bytes]]
) -> bytes:
    """An archive with the template's zooms and bounds. `tiles`: (tile ID, run, gzipped tile)."""
    entries: list[Entry] = []
    contents: list[bytes] = []
    placed: dict[bytes, int] = {}  # equal tiles are stored once
    end = 0
    for tile_id, run, content in tiles:
        digest = hashlib.sha256(content).digest()
        if digest not in placed:
            placed[digest] = end
            contents.append(content)
            end += len(content)
        entry = Entry(tile_id, run, placed[digest], len(content))
        last = entries[-1] if entries else None
        if last and last.offset == entry.offset and last.tile_id + last.run == tile_id:
            entries[-1] = replace(last, run=last.run + run)
        else:
            entries.append(entry)

    root, leaves = _directories(entries)
    meta = pack(json.dumps(metadata, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    header: list[int] = []
    at = HEADER.size
    for length in (len(root), len(meta), len(leaves), end):
        header += [at, length]
        at += length
    header += [sum(e.run for e in entries), len(entries), len(contents)]
    header += [1, GZIP, GZIP, VECTOR, *template.header[15:]]  # 1: tiles are in ID order
    return b"".join([HEADER.pack(MAGIC, VERSION, *header), root, meta, leaves, *contents])


def _layer_name(layer: bytes) -> str:
    at = 0
    while at < len(layer):
        key, at = _varint(layer, at)
        value, at = _varint(layer, at)  # the field's value, or its length if it has a body
        if key == NAME_KEY:
            return layer[at : at + value].decode("utf-8")
        if key & 7 == 2:
            at += value
        elif key & 7 != 0:
            raise ArchiveError("unexpected field in a vector tile layer")
    raise ArchiveError("a vector tile layer without a name")


def layers(tile: bytes) -> list[tuple[str, bytes]]:
    """A vector tile's layers as (name, bytes); joining any of the bytes gives a valid tile."""
    found = []
    at = 0
    while at < len(tile):
        start = at
        key, at = _varint(tile, at)
        if key != LAYER_KEY:
            raise ArchiveError("unexpected field in a vector tile")
        length, at = _varint(tile, at)
        found.append((_layer_name(tile[at : at + length]), tile[start : at + length]))
        at += length
    return found
