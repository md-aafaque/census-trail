"""Census of India 2011, Table A-02: decadal variation in population 1901-2011.

One spreadsheet and one PDF per state/UT plus India, all on 2011 boundaries,
published in the ORGI NADA catalogue. See catalog.json for every file.
"""

from popmap.sources.census_in_a02.catalog import SOURCE_ID, Catalog, file_specs, load_catalog

__all__ = ["SOURCE_ID", "Catalog", "file_specs", "load_catalog"]
