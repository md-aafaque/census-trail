"""Natural Earth (naturalearthdata.com): public-domain cartographic layers.

Used to tell India's land border from its coast when the web bundle draws the outline, and to
identify which stretches of the limit of census enumeration are the Line of Control and the
Line of Actual Control (F-06). No figure shown to users comes from it. Files come from Natural
Earth's own download host.
"""

from collections.abc import Collection

from popmap.fetch import FileSpec
from popmap.formats import FileFormat

SOURCE_ID = "natural-earth"
VERSION = "5.1.1"  # from ne_10m_land.VERSION.txt inside the zip, checked 2026-12-08
SHAPEFILE_ZIP: frozenset[FileFormat] = frozenset({"shapefile-zip"})

# (key, official URL, local file name)
_FILES: tuple[tuple[str, str, str], ...] = (
    (
        "land-10m",
        "https://naciscdn.org/naturalearth/10m/physical/ne_10m_land.zip",
        "ne_10m_land.zip",
    ),
    (
        "boundary-lines-land-10m",
        "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_boundary_lines_land.zip",
        "ne_10m_admin_0_boundary_lines_land.zip",
    ),
)


def file_specs(*, codes: Collection[str] | None = None) -> list[FileSpec]:
    """Specs for the Natural Earth files we use; `codes` filters by key."""
    return [
        FileSpec(
            key=key,
            official_url=url,
            original_name=url.rsplit("/", 1)[1],
            local_stem=local_name.rsplit(".", 1)[0],
            expected_formats=SHAPEFILE_ZIP,
            archive_timestamp=None,
            local_name=local_name,
        )
        for key, url, local_name in _FILES
        if codes is None or key in codes
    ]
