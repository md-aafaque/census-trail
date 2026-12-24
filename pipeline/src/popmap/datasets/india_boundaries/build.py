"""Build india-boundaries-c2011 from the raw datameet-in-maps files (ADR-0012, ADR-0011 §8).

Steps, each documented: verify the raw files against their manifest; repair invalid shapes;
join districts to the india-population units by census code; correct three districts with the
Survey of India's outline (two border places, and reefs drawn as land); keep the "Data Not
Available" polygon as a claim area; cut Aksai Chin, and the parts of Leh stranded beyond it, out
of Leh's filled area (claimed territory the census did not enumerate) and keep them as a claim;
dissolve states and India; record each district's area deviation from the official census area.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import polars as pl
import shapely
from shapely.ops import substring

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
    "soi-indiaboundary/shp",
    "soi-indiaboundary/shx",
    "soi-indiaboundary/dbf",
    "soi-indiaboundary/prj",
)
EQUAL_AREA = "ESRI:102028"  # Asia South Albers Equal Area Conic
LEH = "003"
AKSAI_CHIN_LABEL = "Aksai Chin (disp)"
KOCH_BIHAR = "329"
KACHCHH = "468"
# The border runs up the middle of Sir Creek from the sea, then east to a corner in the Rann.
SIR_CREEK = ((68.19, 23.69), (68.745, 23.967))  # its two ends, lon/lat
SIR_CREEK_REACH_M = 2_500.0  # the marsh lies at most 2.13 km from that line (2026-12-24)
LAKSHADWEEP = "587"
# Three reefs and a sunken bank that the layer draws as islands, 410 km² in all. The Survey of
# India's outline has no land there, and OpenStreetMap has 0.04 km² (2026-12-24).
REEFS = {  # a point in each, lon/lat
    "Cherbaniani Reef": (71.904, 12.344),
    "Byramgore Reef": (71.789, 11.913),
    "Perumal Par": (72.053, 11.171),
    "Elikalpeni Bank": (74.043, 11.277),
}
SURVEY_OUTLINE = "india.survey-of-india"
SURVEY_SIR_CREEK = "india.survey-of-india.sir-creek"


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
    corrections: list[dict[str, Any]] = field(default_factory=list)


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


def without_outliers(
    district: shapely.Geometry, official: shapely.Geometry, at: shapely.Geometry | None = None
) -> shapely.Geometry:
    """A district without its detached pieces that lie wholly outside the official outline.

    For Koch Bihar these are former enclaves inside Bangladesh. The two countries exchanged their
    enclaves on 31 July 2015, and the map shows today's borders.

    With `at`, only the pieces at those points go. For Lakshadweep these are the reefs: the
    outline also lacks Pitti, which is a real island and stays.
    """
    parts = shapely.get_parts(district)
    outliers = ~shapely.intersects(parts, official)
    if at is not None:
        outliers &= shapely.intersects(parts, at)
    return shapely.union_all(parts[~outliers])


def stretch(
    official: shapely.Geometry, start: shapely.Geometry, end: shapely.Geometry
) -> shapely.Geometry:
    """The official outline's mainland border from one point to another, the shorter way round."""
    ring = max(shapely.get_parts(official), key=lambda g: g.area).exterior
    a, b = sorted((ring.project(start), ring.project(end)))
    rest = [substring(ring, b, ring.length), substring(ring, 0, a)]
    ways = [substring(ring, a, b), shapely.line_merge(shapely.union_all(rest))]
    return min(ways, key=lambda way: way.length)


def joined(district: shapely.Geometry, strip: shapely.Geometry) -> shapely.Geometry:
    """A district and a strip beside it as one shape, with any water they close off filled in.

    DataMeet's Kachchh ends at the marsh east of Sir Creek and has creeks that open on the border.
    India's official border runs down the middle of the creek and straight past the openings.
    """
    both = shapely.union(district, strip)
    ponds = [
        shapely.Polygon(ring)
        for part in shapely.get_parts(both)
        for ring in part.interiors
        if ring.intersects(strip)
    ]
    return _polygonal(shapely.union_all([both, *ponds]))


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

    # The layer leaves India's official border in two places, and draws four reefs as land.
    survey = gpd.read_file(paths["soi-indiaboundary/shp"]).to_crs("EPSG:4326")
    official = _polygonal(shapely.union_all([_polygonal(g) for g in survey.geometry]))
    ends = gpd.GeoSeries(shapely.points(SIR_CREEK), crs="EPSG:4326").to_crs(EQUAL_AREA)
    metric = gpd.GeoSeries([official], crs="EPSG:4326").to_crs(EQUAL_AREA).iloc[0]
    creek = stretch(metric, ends.iloc[0], ends.iloc[1])
    near = shapely.intersection(metric, shapely.buffer(creek, SIR_CREEK_REACH_M))
    beside = max(shapely.get_parts(near), key=lambda g: g.area)  # not islands across the mouth
    creek, strip = gpd.GeoSeries([creek, beside], crs=EQUAL_AREA).to_crs("EPSG:4326")
    shapes = dict(zip(districts["district_code"], districts.geometry, strict=True))
    corrections = []
    for code, change, shape in (
        (
            KOCH_BIHAR,
            "former enclaves inside Bangladesh left out",
            without_outliers(shapes[KOCH_BIHAR], official),
        ),
        (
            KACHCHH,
            "taken up to the official border along Sir Creek",
            joined(shapes[KACHCHH], strip),
        ),
        (
            LAKSHADWEEP,
            f"reefs, mostly under water, left out: {', '.join(REEFS)}",
            without_outliers(
                shapes[LAKSHADWEEP], official, shapely.multipoints(list(REEFS.values()))
            ),
        ),
    ):
        km2 = gpd.GeoSeries([shapes[code], shape], crs="EPSG:4326").to_crs(EQUAL_AREA).area / 1e6
        corrections.append(
            {
                "unit_id": f"in.c2011.district.{code}",
                "change": change,
                "km2_before": round(km2.iloc[0], 3),
                "km2_after": round(km2.iloc[1], 3),
            }
        )
        shapes[code] = shape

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
        shapes[LEH], claimed = cut_out(shapes[LEH], aksai_geom)
        claims.append(
            {
                "claim_id": "lsib.aksai-chin-in-leh",
                "label": "Aksai Chin (LSIB) and the parts of the Leh polygon beyond it: claimed "
                "territory that the 2011 census did not enumerate",
                "source": "datameet-in-maps disputed/india-disputed-lsib",
                "geometry": claimed,
            }
        )
    districts = districts.set_geometry(
        gpd.GeoSeries(
            [shapes[code] for code in districts["district_code"]],
            index=districts.index,
            crs=districts.crs,
        )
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
            "outline_id": ["india.official-worldview", SURVEY_OUTLINE, SURVEY_SIR_CREEK],
            "source": [
                "datameet-in-maps country/india-composite (CC0)",
                "datameet-in-maps soi-indiaboundary, a copy of the Survey of India's outline",
                "datameet-in-maps soi-indiaboundary: the stretch Kachchh is taken up to",
            ],
            "geometry": [
                _polygonal(shapely.union_all(list(outline_layer.geometry))),
                official,
                creek,
            ],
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
        corrections=corrections,
    )


def as_table(frame: gpd.GeoDataFrame) -> pd.DataFrame:
    return pd.DataFrame(frame.drop(columns="geometry"))
