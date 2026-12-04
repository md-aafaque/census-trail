"""The A-02 file catalogue: which files exist, their official URLs and known archive captures."""

from collections.abc import Collection
from importlib import resources
from typing import Literal
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field

from popmap.fetch import FileSpec
from popmap.formats import FileFormat

SOURCE_ID = "census-in-a02"

Kind = Literal["spreadsheet", "pdf"]
EXPECTED_FORMATS: dict[Kind, frozenset[FileFormat]] = {
    "spreadsheet": frozenset({"xls", "xlsx"}),
    "pdf": frozenset({"pdf"}),
}


class CatalogFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Kind
    resource_id: int
    file: str = Field(description="File name exactly as the catalogue publishes it.")
    archive_timestamp: str | None = Field(pattern=r"^\d{14}$")


class CatalogEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(description="Census 2011 state code ('00' is India), or 'notes'.")
    area: str = Field(description="Area name as the catalogue title gives it.")
    stem: str = Field(pattern=r"^[a-z0-9-]+$", description="Local file name without extension.")
    catalog_id: int
    title: str | None
    files: tuple[CatalogFile, ...]


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: Literal["census-in-a02"]
    title: str
    publisher: str
    download_url_template: str
    entries: tuple[CatalogEntry, ...]

    def official_url(self, entry: CatalogEntry, item: CatalogFile) -> str:
        return self.download_url_template.format(
            catalog_id=entry.catalog_id, resource_id=item.resource_id, file=quote(item.file)
        )


def load_catalog() -> Catalog:
    package = resources.files("popmap.sources.census_in_a02")
    return Catalog.model_validate_json(package.joinpath("catalog.json").read_text("utf-8"))


def file_specs(
    catalog: Catalog,
    *,
    codes: Collection[str] | None = None,
    kinds: Collection[str] | None = None,
) -> list[FileSpec]:
    """Fetch specs for the chosen entries and kinds (all of them by default)."""
    specs: list[FileSpec] = []
    for entry in catalog.entries:
        if codes is not None and entry.code not in codes:
            continue
        for item in entry.files:
            if kinds is not None and item.kind not in kinds:
                continue
            specs.append(
                FileSpec(
                    key=f"{entry.code}/{item.kind}",
                    official_url=catalog.official_url(entry, item),
                    original_name=item.file,
                    local_stem=entry.stem,
                    expected_formats=EXPECTED_FORMATS[item.kind],
                    archive_timestamp=item.archive_timestamp,
                )
            )
    return specs
