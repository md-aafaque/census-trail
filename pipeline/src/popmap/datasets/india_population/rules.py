"""Explicit, note-backed rules for india-population (ADR-0011 §3, §5, §6).

Each rule names the note that justifies it. checks.py tests every rule against the data
(for example, that J&K's 1951 persons are the mean of 1941 and 1961), so a rule cannot
drift away from the source silently.
"""

from dataclasses import dataclass

SEX = ("persons", "males", "females")
ALL_DISTRICTS = "*"

# Nagaland districts whose 1901-1951 figures ORGI estimated. India-file note '^' 2 names
# Kohima, Phek, Wokha, Zunheboto and Mokokchung; Dimapur and Peren were part of that area,
# and Peren 1951 is explicitly estimated (Nagaland note '@').
NAGALAND_ESTIMATED = ("262", "263", "264", "265", "266", "270", "271")
TUENSANG = "267"
TUENSANG_1951_CENSUSED_KM2 = 129.5  # India-file note '^' 1 and Nagaland note ii


@dataclass(frozen=True)
class EstimatedRule:
    """Cells published by the source but not counted (value class `source-estimated`)."""

    state: str
    districts: tuple[str, ...]  # "000" = the state row; ALL_DISTRICTS = state row and all districts
    years: tuple[int, ...]
    measures: tuple[str, ...]
    note_id: str


SOURCE_ESTIMATED: tuple[EstimatedRule, ...] = (
    EstimatedRule("18", ("000",), (1981,), SEX, "a02.18.hash"),
    EstimatedRule("01", (ALL_DISTRICTS,), (1991,), SEX, "a02.01.star"),
    EstimatedRule("01", (ALL_DISTRICTS,), (1951,), SEX, "a02.01.ii"),
    EstimatedRule(
        "13", NAGALAND_ESTIMATED, (1901, 1911, 1921, 1931, 1941, 1951), SEX, "a02.00.caret"
    ),
    # The state totals 1901-1951 are (almost) wholly these estimates: checks.py verifies
    # that the state equals the sum of the estimated districts (plus Tuensang's 7,025 in 1951).
    EstimatedRule("13", ("000",), (1901, 1911, 1921, 1931, 1941, 1951), SEX, "a02.00.caret"),
    EstimatedRule("23", ("000",), (1901,), ("males", "females"), "a02.23.star"),
    EstimatedRule("14", ("000", "272"), (2001,), ("males", "females"), "a02.14.star"),
)


@dataclass(frozen=True)
class CoverageRule:
    """A total that covers only part of its unit (ADR-0011 §6)."""

    state: str
    district: str
    years: tuple[int, ...]
    flag: str  # "partial-coverage" or "coverage-uncertain"
    note_id: str
    covered_districts: tuple[str, ...] = ()  # for a state: the districts it covers
    extra_km2: float = 0.0  # covered area outside those districts (Tuensang 1951)
    density: bool = True  # False when the covered part is too small to describe the unit


COVERAGE: tuple[CoverageRule, ...] = (
    CoverageRule(
        "13",
        "000",
        (1901, 1911, 1921, 1931, 1941),
        "partial-coverage",
        "a02.13.iii",
        covered_districts=NAGALAND_ESTIMATED,
    ),
    CoverageRule(
        "13",
        "000",
        (1951,),
        "partial-coverage",
        "a02.13.iii",
        covered_districts=NAGALAND_ESTIMATED,
        extra_km2=TUENSANG_1951_CENSUSED_KM2,
    ),
    CoverageRule(
        "13",
        TUENSANG,
        (1951,),
        "partial-coverage",
        "a02.13.ii",
        extra_km2=TUENSANG_1951_CENSUSED_KM2,
        density=False,
    ),
    CoverageRule(
        "18", "000", (1901, 1911, 1921, 1931), "coverage-uncertain", "pm.assam-karbi-anglong"
    ),
)

# Growth intervals that cross an undocumented coverage change (KI-021): flagged.
UNCERTAIN_GROWTH: tuple[tuple[str, str, int, str], ...] = (
    ("18", "313", 1941, "pm.assam-karbi-anglong"),  # Golaghat 1931->1941: +1.27%
)

# The source's comparable growth across a coverage change (ADR-0011 §5): taken from the
# published variation columns of the named file. Explained exactly in census-in-a02's
# explained.toml (V-GROWTH-1).
COMPARABLE_GROWTH: tuple[tuple[str, str, str, int, str], ...] = (
    ("00/spreadsheet", "00", "000", 1951, "a02.00.at"),
    ("00/spreadsheet", "00", "000", 1961, "a02.00.at"),
    ("13/spreadsheet", "13", "000", 1951, "a02.13.iv"),
    ("13/spreadsheet", "13", "000", 1961, "a02.13.v"),
)

# Areas whose density basis differs from the published area (census-in-a01).
OCCUPIED_KM2 = 120_849.0  # A-1 note '&': 78,114 + 5,180 + 37,555

# Values the source says are not comparable with later years (density and growth withheld).
NOT_COMPARABLE: tuple[tuple[str, str, int, str], ...] = (
    ("16", "289", 1901, "a02.16.star"),  # West Tripura 1901 includes Udaipur and Amarpur
    ("16", "290", 1901, "a02.16.star"),  # South Tripura 1901 correspondingly lacks them
)
