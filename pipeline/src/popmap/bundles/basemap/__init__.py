"""basemap: the background map the explorer draws under the districts.

Cut from the two Protomaps extracts in raw/protomaps-basemap (OpenStreetMap data): the same
tiles, keeping only the layers the explorer draws. Nothing changes on screen, and the files
become small enough for a free static host.
"""

BUNDLE_ID = "basemap"
VERSION = "0.1.0"
SOURCE_ID = "protomaps-basemap"
# The source-layers named in apps/web/src/explorer/map/style.ts: land, water and town names.
LAYERS = frozenset({"earth", "water", "places"})
SIZE_BUDGET_BYTES = 60_000_000  # both files; Vercel's free plan takes 100 MB for a whole site
