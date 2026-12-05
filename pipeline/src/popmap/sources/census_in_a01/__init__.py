"""Census of India 2011, Table A-1: villages, towns, households, population and area.

One national workbook covering India, states/UTs, districts and sub-districts, each split
into Total, Rural and Urban. It is the source of the official 2011 areas used for density:
state and district areas come from the Survey of India; sub-district areas were digitised
by ORGI (the table's Note 2).

The file was published on the census website's old address and is fetched from a pinned
Internet Archive capture (ADR-0009). Two versions were published: the first (captured
2016-11 to 2018-05) and a revision (captured 2018-07 to 2022-03). They have identical data
and differ only in Note 2. The revision is the one fetched.
"""

from popmap.fetch import FileSpec

SOURCE_ID = "census-in-a01"
OFFICIAL_URL = (
    "http://www.censusindia.gov.in/2011census/"
    "A-1_NO_OF_VILLAGES_TOWNS_HOUSEHOLDS_POPULATION_AND_AREA.xlsx"
)
ARCHIVE_TIMESTAMP = "20220309153414"  # the revised version; same bytes as the 20180731 capture
FILE_KEY = "a01/spreadsheet"


def file_specs() -> list[FileSpec]:
    return [
        FileSpec(
            key=FILE_KEY,
            official_url=OFFICIAL_URL,
            original_name="A-1_NO_OF_VILLAGES_TOWNS_HOUSEHOLDS_POPULATION_AND_AREA.xlsx",
            local_stem="a01-2011",
            expected_formats=frozenset({"xlsx"}),
            archive_timestamp=ARCHIVE_TIMESTAMP,
        )
    ]
