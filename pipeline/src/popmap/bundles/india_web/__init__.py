"""india-web: what the Phase 1 explorer loads.

Built from india-population and india-boundaries-c2011 (both published) and Natural Earth land.
Values are copied exactly, never recomputed. A check decodes every value back and compares it
with the published dataset. Geometry is cleaned into a valid coverage, simplified so that shared
borders stay identical, and encoded as TopoJSON.
"""

from popmap.datasets import india_boundaries, india_population

BUNDLE_ID = "india-web"
VERSION = "0.7.0"
INPUTS = (
    f"{india_population.DATASET_ID}@{india_population.VERSION}",
    f"{india_boundaries.DATASET_ID}@{india_boundaries.VERSION}",
)

ROUNDS = (1901, 1911, 1921, 1931, 1941, 1951, 1961, 1971, 1981, 1991, 2001, 2011)
VARIABLES = (
    "pop.persons",
    "pop.males",
    "pop.females",
    "density.persons_per_km2",
    "sex_ratio.females_per_1000_males",
    "growth.pct",
    "growth.annual_pct",
)
COUNTS = ("pop.persons", "pop.males", "pop.females")

# Geometry. Distances are EPSG:3857 metres (the map's own projection).
SNAP_M = 1.0  # snap nearly-identical vertices of neighbouring districts together
GAP_M = 100.0  # merge gaps narrower than this into the neighbour with the longest border
SIMPLIFY_M = 250.0  # Visvalingam-Whyatt tolerance: well under a pixel at zoom 9
# The overview: the same coverage drawn coarser, so the first view appears quickly. The explorer
# shows it until the detail has loaded. At the opening zooms (4.5 and below) a device pixel is
# 1.7 km or more even on a 2x screen, so the difference does not show. 71k points, not 294k.
OVERVIEW_SIMPLIFY_M = 1_500.0
# Lakshadweep is small atolls only, and at 1,500 m they would lose 11% of their area. It touches
# no other shape, so the overview can keep its detail: 225 points, not 82 (2026-12-24).
ATOLLS = "in.c2011.district.587"
QUANTIZATION = 1_000_000  # TopoJSON grid, about 3 m. At 100,000 (30 m) and 300,000 the
# snapping created self-intersections in narrow creeks and spits (measured 2026-12-08).
LAND_BUFFER_M = 1_000.0  # outline within this of neighbouring land is a land border
NEIGHBOUR_MIN_HALF_WIDTH_M = 2_000.0  # neighbouring land must be over 4 km wide somewhere
NEIGHBOUR_MIN_AREA_M2 = 1e9  # and cover at least 1,000 km² (map units): countries, not estuaries
# F-06: the claims bordering India's administered districts, and how far a stretch of their edge
# may lie from Natural Earth's "Line of control" to be called the Line of Control.
CLAIM_PAKISTAN_CHINA = "datameet.data-not-available"
CLAIM_AKSAI_CHIN = "lsib.aksai-chin-in-leh"
# Natural Earth is drawn at 1:10m: 671 of the 740 km edge lies within 20 km of it (2026-12-12).
LOC_MATCH_M = 20_000.0
MAX_ZOOM = 10  # the explorer stops here; the shapes are approximate anyway (ADR-0012)
GZIP_BUDGET_BYTES = 1_000_000  # UX budget: India district boundaries, gzipped
OVERVIEW_GZIP_BUDGET_BYTES = 300_000  # the overview is on the first view's critical path
