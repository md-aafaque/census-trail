"""DataMeet India maps (github.com/datameet/maps): boundary candidates for Phase 1.

Every file is fetched from one pinned commit, so the bytes can never drift. Licences differ
by folder, and DataMeet's READMEs are not fully consistent about them. The README and
LICENSE files are fetched alongside the data so the evidence stays with it. The licence
assessment itself lives with the project's source documentation, not in code.
"""

from collections.abc import Collection

from popmap.fetch import FileSpec
from popmap.formats import FileFormat

SOURCE_ID = "datameet-in-maps"
COMMIT = "b3fbbde595310b397a55d718e0958ce249a4fa1f"  # master on 2022-05-11; pinned 2026-12-05
RAW_URL = "https://raw.githubusercontent.com/datameet/maps/{commit}/{path}"

SHAPE: frozenset[FileFormat] = frozenset({"esri-shape"})
DBF: frozenset[FileFormat] = frozenset({"dbf"})
TEXT: frozenset[FileFormat] = frozenset({"text"})
JSON: frozenset[FileFormat] = frozenset({"json"})

# (key, path in the repo, local file name, expected formats)
_FILES: tuple[tuple[str, str, str, frozenset[FileFormat]], ...] = (
    ("evidence/license", "LICENSE", "repo-LICENSE.txt", TEXT),
    ("evidence/readme", "README.md", "repo-README.md", TEXT),
    (
        "evidence/districts-readme",
        "Districts/README.md",
        "districts-README.md",
        TEXT,
    ),
    ("evidence/country-readme", "Country/README.md", "country-README.md", TEXT),
    (
        "evidence/soi-readme",
        "Survey-of-India-Index-Maps/README.md",
        "soi-README.md",
        TEXT,
    ),
    *(
        (
            f"districts-2011/{ext}",
            f"Districts/Census_2011/2011_Dist.{ext}",
            f"districts-2011.{ext}",
            formats,
        )
        for ext, formats in (
            ("shp", SHAPE),
            ("shx", SHAPE),
            ("dbf", DBF),
            ("prj", TEXT),
        )
    ),
    *(
        (
            f"soi-{layer.lower()}/{ext}",
            f"Survey-of-India-Index-Maps/{layer}/{layer}.{ext}",
            f"soi-{layer.lower()}.{ext}",
            formats,
        )
        for layer in ("IndiaBoundary", "StateBoundary")
        for ext, formats in (
            ("shp", SHAPE),
            ("shx", SHAPE),
            ("dbf", DBF),
            ("prj", TEXT),
            ("cpg", TEXT),
        )
    ),
    (
        "country/india-composite",
        "Country/india-composite.geojson",
        "india-composite.geojson",
        JSON,
    ),
    *(
        (
            f"disputed/{name}",
            f"Country/disputed/{name}.geojson",
            f"disputed-{name}.geojson",
            JSON,
        )
        for name in ("india-disputed-lsib", "pok-alhasan", "pok-districts-alhasan", "shaksgam-ne")
    ),
)


def file_specs(*, codes: Collection[str] | None = None) -> list[FileSpec]:
    """Specs for every pinned file; `codes` filters by key prefix (e.g. 'districts-2011')."""
    specs = []
    for key, path, local_name, formats in _FILES:
        if codes is not None and key.split("/", 1)[0] not in codes:
            continue
        specs.append(
            FileSpec(
                key=key,
                official_url=RAW_URL.format(commit=COMMIT, path=path),
                original_name=path,
                local_stem=local_name.rsplit(".", 1)[0],
                expected_formats=formats,
                archive_timestamp=None,
                local_name=local_name,
            )
        )
    return specs
