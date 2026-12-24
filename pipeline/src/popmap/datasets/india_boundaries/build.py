"""Build india-boundaries-c2011 from the raw datameet-in-maps files (ADR-0012, ADR-0011 §8).

Steps, each documented: verify the raw files against their manifest; repair invalid shapes;
join districts to the india-population units by census code; keep the "Data Not Available"
polygon as a claim area; cut Aksai Chin, and the parts of Leh stranded beyond it, out of Leh's
filled area (claimed territory the census did not enumerate) and keep them as a claim; dissolve
states and India; record each district's area deviation from the official census area.
"""

from dataclasses import dataclass, field
from pathlib import Path

import geopandas as gpd
import pandas as pd
import polars as pl
import shapely

from popmap.hashing import sha256_file
from popmap.manifest import load_manifest

SOURCE_ID = "datameet-in-maps"
REQUIRED = (
    "districts-2011/shp",
    "districts-2011/shx",
    "districts-2011/dbf",
    "districts-2011/prj",
    "disputed/india-disputed-lsib",
    "country/india-composite",
)
EQUAL_AREA = "ESRI:102028"  # Asia South Albers Equal Area Conic
LEH = "003"
AKSAI_CHIN_LABEL = "Aksai Chin (disp)"


class BoundaryError(RuntimeError):
    """The raw inputs are missing or changed."""


@dataclass
class Boundaries:
    districts: gpd.GeoDataFrame
    states: gpd.GeoDataFrame
    country: gpd.GeoDataFrame
    claims: gpd.GeoDataFrame
    outline: gpd.GeoDataFrame
    inputs: list[dict[str, str]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def _verified_paths(raw: Path) -> tuple[dict[str, Path], list[dict[str, str]]]:
    manifest = load_manifest(raw, SOURCE_ID)
    paths: dict[str, Path] = {}
    inputs = []
    for key in REQUIRED:
        record = manifest.get(key)
        if record is None:
            raise BoundaryError(f"{key} not fetched; run `popmap fetch {SOURCE_ID}`")
        path = raw / record.path
        if not path.is_file() or sha256_file(path) != record.sha256:
            raise BoundaryError(f"{path} is missing or differs from the manifest")
        paths[key] = path
        inputs.append({"input": f"{SOURCE_ID}/{record.path}", "sha256": record.sha256})
    return paths, inputs


def _polygonal(geom: shapely.Geometry) -> shapely.Geometry:
    """make_valid, keeping only the polygon parts."""
    fixed = shapely.make_valid(geom)
    if isinstance(fixed, shapely.Polygon | shapely.MultiPolygon):
        return fixed
    parts = [
        g
        for g in getattr(fixed, "geoms", [])
        if isinstance(g, shapely.Polygon | shapely.MultiPolygon)
    ]
    return shapely.union_all(parts)


def cut_out(
    district: shapely.Geometry, claim: shapely.Geometry
) -> tuple[shapely.Geometry, shapely.Geometry]:
    """Split a district into the area to fill with values and the area claimed but not counted.

    Cutting a claim out can strand pieces of the district on its far side, joined to the rest only
    through claimed territory. The census did not enumerate those either, so they go with the
    claim. DataMeet's Leh reaches beyond LSIB's Aksai Chin: 1,563 km² in 32 pieces (2026-12-24).
    """
    filled: list[shapely.Geometry] = []
    claimed = [_polygonal(shapely.intersection(district, claim))]
    for part in shapely.get_parts(district):
        rest = _polygonal(shapely.difference(part, claim))
        pieces = sorted(shapely.get_parts(rest), key=lambda g: g.area)
        filled += pieces[-1:]
        claimed += pieces[:-1]
    return shapely.union_all(filled), _polygonal(shapely.union_all(claimed))


def build(raw: Path, units: pl.DataFrame) -> Boundaries:
    paths, inputs = _verified_paths(raw)
    problems: list[str] = []
    layer = gpd.read_file(paths["districts-2011/shp"]).to_crs("EPSG:4326")
    layer = layer.set_geometry(
        gpd.GeoSeries([_polygonal(g) for g in layer.geometry], index=layer.index, crs=layer.crs)
    )
    repaired = int((~gpd.read_file(paths["districts-2011/shp"]).is_valid).sum())

    no_data = layer[layer["censuscode"] == 0]
    districts = layer[layer["censuscode"] != 0].copy()
    districts["district_code"] = [f"{int(c):03d}" for c in districts["censuscode"]]
    districts["unit_id"] = "in.c2011.district." + districts["district_code"]

    wanted = units.filter(pl.col("level") == "district").select(
        "unit_id", "state_code", "name", "area_km2"
    )
    found = set(districts["unit_id"])
    for uid in sorted(set(wanted["unit_id"]) - found):
        problems.append(f"{uid}: no geometry")
    for uid in sorted(found - set(wanted["unit_id"])):
        problems.append(f"{uid}: geometry for an unknown unit")
    if districts["unit_id"].duplicated().any():
        problems.append("duplicate district codes in the geometry")

    meta = wanted.to_pandas(use_pyarrow_extension_array=False)
    districts = districts.merge(meta, on="unit_id", how="inner").rename(
        columns={"DISTRICT": "source_name", "area_km2": "census_km2", "name": "name"}
    )

    # Cut claimed territory the census did not enumerate out of Leh's filled area.
    lsib = gpd.read_file(paths["disputed/india-disputed-lsib"]).to_crs("EPSG:4326")
    aksai = lsib[lsib["COUNTRY_NA"] == AKSAI_CHIN_LABEL]
    if len(aksai) != 1:
        problems.append(f"expected one '{AKSAI_CHIN_LABEL}' polygon in the LSIB layer")
    claims = [
        {
            "claim_id": "datameet.data-not-available",
            "label": "Data Not Available (DataMeet): territory India claims that the 2011 census "
            "did not enumerate",
            "source": "datameet-in-maps districts-2011",
            "geometry": shapely.union_all(list(no_data.geometry)),
        }
    ]
    if len(aksai) == 1:
        aksai_geom = _polygonal(aksai.geometry.iloc[0])
        leh = districts["district_code"] == LEH
        filled, claimed = cut_out(districts.geometry[leh].iloc[0], aksai_geom)
        claims.append(
            {
                "claim_id": "lsib.aksai-chin-in-leh",
                "label": "Aksai Chin (LSIB) and the parts of the Leh polygon beyond it: claimed "
                "territory that the 2011 census did not enumerate",
                "source": "datameet-in-maps disputed/india-disputed-lsib",
                "geometry": claimed,
            }
        )
        geoms = [filled if is_leh else g for g, is_leh in zip(districts.geometry, leh, strict=True)]
        districts = districts.set_geometry(
            gpd.GeoSeries(geoms, index=districts.index, crs=districts.crs)
        )
    claims_gdf = gpd.GeoDataFrame(claims, geometry="geometry", crs="EPSG:4326")

    equal_area = districts.to_crs(EQUAL_AREA)
    districts["polygon_km2"] = (equal_area.area / 1e6).round(3)
    districts["deviation_pct"] = (
        (districts["polygon_km2"] / districts["census_km2"] - 1) * 100
    ).round(2)
    districts = gpd.GeoDataFrame(
        districts[
            ["unit_id", "district_code", "state_code", "name", "source_name",
             "census_km2", "polygon_km2", "deviation_pct", "geometry"]
        ].sort_values("unit_id").reset_index(drop=True),
        geometry="geometry",
        crs="EPSG:4326",
    )  # fmt: skip

    states = districts.dissolve(by="state_code", as_index=False)[["state_code", "geometry"]]
    states["unit_id"] = "in.c2011.state." + states["state_code"]
    states = gpd.GeoDataFrame(states[["unit_id", "state_code", "geometry"]], crs="EPSG:4326")
    country = gpd.GeoDataFrame(
        {
            "unit_id": ["in.c2011.country.00"],
            "geometry": [shapely.union_all(list(districts.geometry))],
        },
        crs="EPSG:4326",
    )
    outline_layer = gpd.read_file(paths["country/india-composite"]).to_crs("EPSG:4326")
    outline = gpd.GeoDataFrame(
        {
            "outline_id": ["india.official-worldview"],
            "source": ["datameet-in-maps country/india-composite (CC0)"],
            "geometry": [_polygonal(shapely.union_all(list(outline_layer.geometry)))],
        },
        crs="EPSG:4326",
    )
    inputs.append({"input": "repaired invalid shapes", "sha256": str(repaired)})
    return Boundaries(
        districts=districts,
        states=states,
        country=country,
        claims=claims_gdf,
        outline=outline,
        inputs=inputs,
        problems=problems,
    )


def as_table(frame: gpd.GeoDataFrame) -> pd.DataFrame:
    return pd.DataFrame(frame.drop(columns="geometry"))
