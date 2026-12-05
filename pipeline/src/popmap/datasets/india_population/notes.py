"""The notes shown with india-population values (ADR-0011 §4).

Source notes quote the table notes verbatim: the text is assembled from the staged
notes.json by sheet row, never retyped. Each summary is pop-map's plain-language reading.
A note applies to every cell in its file that carries its marker, plus any cells listed
in `applies`. pop-map notes (source "pop-map") record pop-map's own evidence.
"""

from dataclasses import dataclass

A02, A01, POPMAP = "census-in-a02", "census-in-a01", "pop-map"
GROWTH_ONLY = ("growth.",)
BY_SEX = ("pop.males", "pop.females", "sex_ratio.")
ALL = "*"
EVERY_YEAR: tuple[int, ...] = ()


@dataclass(frozen=True)
class Target:
    """Cells a note applies to: a state, a district ("000" = the state row, ALL = all), years."""

    state: str
    district: str
    years: tuple[int, ...] = EVERY_YEAR


@dataclass(frozen=True)
class NoteSpec:
    note_id: str
    source_id: str
    file_key: str | None
    marker: str | None
    rows: tuple[int, ...]
    summary: str
    applies: tuple[Target, ...] = ()
    unit_level: bool = False  # attach to the unit (all its values) rather than to cells
    vars: tuple[str, ...] = ()  # var_id prefixes the note concerns; () = every variable


def _years(start: int, end: int) -> tuple[int, ...]:
    return tuple(range(start, end + 1, 10))


EARLY = _years(1901, 1941)

NOTES: tuple[NoteSpec, ...] = (
    # --- A-02, India file ---------------------------------------------------------------
    NoteSpec(
        "a02.00.at",
        A02,
        "00/spreadsheet",
        "@",
        (476, 477, 478),
        "India's and Nagaland's published decadal variation for 1941-51 and 1951-61 leaves "
        "out the areas of Tuensang and Mon that were censused for the first time in 1951 "
        "and 1961, so that it compares like with like.",
        vars=GROWTH_ONLY,
    ),
    NoteSpec(
        "a02.00.hash",
        A02,
        "00/spreadsheet",
        "#",
        (480, 481),
        "No census was held in Assam in 1981. Assam's 1981 figures were worked out by "
        "interpolation, and India's 1981 total includes them.",
    ),
    NoteSpec(
        "a02.00.plus",
        A02,
        "00/spreadsheet",
        "+",
        (482, 483),
        "No census was held in Jammu & Kashmir in 1991. Its 1991 figures were worked out by "
        "interpolation, and India's 1991 total includes them.",
    ),
    NoteSpec(
        "a02.00.dollar",
        A02,
        "00/spreadsheet",
        "$",
        (484, 485, 486),
        "Puducherry's population by sex is not available for 1901, 1931 and 1941, so "
        "India's male and female totals for those years leave Puducherry out.",
        vars=BY_SEX,
    ),
    NoteSpec(
        "a02.00.star",
        A02,
        "00/spreadsheet",
        "*",
        (487,),
        "Arunachal Pradesh was censused for the first time in 1961; India's earlier totals "
        "do not include it.",
    ),
    NoteSpec(
        "a02.00.caret",
        A02,
        "00/spreadsheet",
        "^",
        (488, 489, 491, 492, 493, 495, 496, 497, 498),
        "Nagaland: Tuensang was first censused in 1951 (129.5 km² only) and fully in 1961. "
        "Figures for 1901-1951 were estimated for Kohima, Phek, Wokha, Zunheboto and "
        "Mokokchung, and could not be estimated for Tuensang and Mon.",
    ),
    NoteSpec(
        "a02.00.plusplus",
        A02,
        "00/spreadsheet",
        "++",
        (499, 500),
        "Manipur's 2001 population by sex includes estimated figures for the Mao Maram, "
        "Paomata and Purul sub-divisions of Senapati district.",
        vars=BY_SEX,
    ),
    NoteSpec(
        "a02.00.dollardollar",
        A02,
        "00/spreadsheet",
        "$$",
        (502, 503, 504),
        "Madhya Pradesh's 1901 figures for males and females are estimates: the split by sex "
        "is not available for many of its districts that year.",
    ),
    NoteSpec(
        "a02.00.hashhash",
        A02,
        "00/spreadsheet",
        "##",
        (506,),
        "Maharashtra: see the Andhra Pradesh note on the village of Ramtapur.",
    ),
    NoteSpec(
        "a02.00.atat",
        A02,
        "00/spreadsheet",
        "@@",
        (507, 508, 509, 511, 512, 513, 514, 515, 516),
        "Andhra Pradesh: Ramtapur village is counted in Nizamabad for 1901-1951. The state's "
        "1901-1931 totals differ from the sum of its districts, because of an error in the "
        "1941 recasting of Medak and Nizamabad.",
    ),
    # --- A-02, state files --------------------------------------------------------------
    NoteSpec(
        "a02.01.star",
        A02,
        "01/spreadsheet",
        "*",
        (306, 307, 308),
        "No census was held in Jammu & Kashmir in 1991. The 1991 figures for the state and "
        "its districts were worked out by interpolation.",
    ),
    NoteSpec(
        "a02.01.ii",
        A02,
        "01/spreadsheet",
        None,
        (310,),
        "Jammu & Kashmir's 1951 population is the average of its 1941 and 1961 populations: "
        "no 1951 count is shown.",
        applies=(Target("01", ALL, (1951,)),),
    ),
    NoteSpec(
        "a02.01.iii",
        A02,
        "01/spreadsheet",
        None,
        (312,),
        "The population of 41 villages (and parts of 3) of Akhnoor tehsil beyond the Line "
        "of Control is distributed among Udhampur, Kathua and Jammu.",
        applies=(Target("01", "019"), Target("01", "007"), Target("01", "021")),
        unit_level=True,
    ),
    NoteSpec(
        "a02.01.iv",
        A02,
        "01/spreadsheet",
        None,
        (314,),
        "Villages transferred after the 1971 conflict to Kupwara, Kargil, Ladakh and Punch "
        "from beyond the Line of Control are not included.",
        applies=(
            Target("01", "001"),
            Target("01", "004"),
            Target("01", "003"),
            Target("01", "005"),
        ),
        unit_level=True,
    ),
    NoteSpec(
        "a02.02.star",
        A02,
        "02/spreadsheet",
        "*",
        (174,),
        "The 1901 population by sex is not available for this district.",
    ),
    NoteSpec(
        "a02.03.i",
        A02,
        "03/spreadsheet",
        None,
        (280, 281, 282),
        "Punjab: records of 8 princely states merged into PEPSU in 1948 were not available, "
        "so figures for these districts cannot be built for 1901-1941.",
        applies=tuple(
            Target("03", d, EARLY)
            for d in ("036", "040", "042", "044", "045", "046", "047", "048", "053", "054")
        ),
    ),
    NoteSpec(
        "a02.06.star",
        A02,
        "06/spreadsheet",
        "*",
        (297, 298, 299),
        "Haryana: 1901-1941 figures are not available for Kaithal, Panipat, Rewari, "
        "Mahendragarh, Jind, Fatehabad, Hisar and Bhiwani, so the state totals for those "
        "years are more than the sum of the districts shown.",
        applies=tuple(
            Target("06", d, EARLY) for d in ("073", "075", "077", "078", "080", "081", "084", "085")
        ),
    ),
    NoteSpec(
        "a02.07.ii",
        A02,
        "07/spreadsheet",
        None,
        (139,),
        "Before 2001 Delhi had only two districts, Delhi and Mehrauli.",
        applies=(Target("07", ALL),),
        unit_level=True,
    ),
    NoteSpec(
        "a02.07.iii",
        A02,
        "07/spreadsheet",
        None,
        (140,),
        "Delhi's district figures for 1901-1951 are not available.",
        applies=(Target("07", ALL, _years(1901, 1951)),),
    ),
    NoteSpec(
        "a02.11.na",
        A02,
        "11/spreadsheet",
        None,
        (73, 74, 75, 76),
        "Sikkim's state figures cover 1901-2011, but district figures start in 1961 (North "
        "and East) or 1971 (all four districts).",
        applies=(
            Target("11", "241", _years(1901, 1951)),
            Target("11", "244", _years(1901, 1951)),
            Target("11", "242", _years(1901, 1961)),
            Target("11", "243", _years(1901, 1961)),
        ),
    ),
    NoteSpec(
        "a02.12.i",
        A02,
        "12/spreadsheet",
        None,
        (228,),
        "Arunachal Pradesh was censused for the first time in 1961.",
        applies=(Target("12", ALL, _years(1901, 1951)),),
    ),
    NoteSpec(
        "a02.13.ii",
        A02,
        "13/spreadsheet",
        None,
        (163, 164, 165),
        "Tuensang was censused for the first time in 1951, for 129.5 km² only; this grew to "
        "5,356.1 km² in 1961. Its 1951 count covers only that small area.",
        applies=(Target("13", "267", (1951, 1961)), Target("13", "000", (1951, 1961))),
    ),
    NoteSpec(
        "a02.13.iii",
        A02,
        "13/spreadsheet",
        None,
        (166, 167),
        "Figures for Tuensang and Mon could not be recast for 1901-1951, so Nagaland's totals "
        "for those years cover only its other districts. Longleng and Kiphire have no figures "
        "for these years either.",
        applies=(
            Target("13", "261", _years(1901, 1951)),
            Target("13", "267", EARLY),
            Target("13", "268", _years(1901, 1951)),
            Target("13", "269", _years(1901, 1951)),
            Target("13", "000", _years(1901, 1951)),
        ),
    ),
    NoteSpec(
        "a02.13.iv",
        A02,
        "13/spreadsheet",
        "*",
        (168, 169),
        "The published 1941-51 variation leaves out Tuensang's 7,025 people, censused for "
        "the first time in 1951.",
        vars=GROWTH_ONLY,
    ),
    NoteSpec(
        "a02.13.v",
        A02,
        "13/spreadsheet",
        "**",
        (170, 171),
        "The published 1951-61 variation leaves out Tuensang's 74,392 and Mon's 59,883 "
        "people, censused for the first time in 1961.",
        vars=GROWTH_ONLY,
    ),
    NoteSpec(
        "a02.13.vi",
        A02,
        "13/spreadsheet",
        "@",
        (173, 174),
        "Peren's 1951 figure is an estimate: the 1951 census of the area cannot be matched to "
        "Peren's villages.",
    ),
    NoteSpec(
        "a02.14.star",
        A02,
        "14/spreadsheet",
        "*",
        (136, 137),
        "The 2001 population by sex includes estimated figures for the Mao Maram, Paomata and "
        "Purul sub-divisions of Senapati district.",
        vars=BY_SEX,
    ),
    NoteSpec(
        "a02.14.ii",
        A02,
        "14/spreadsheet",
        None,
        (138,),
        "Manipur's district figures for 1901-1941 are not available.",
        applies=(Target("14", ALL, EARLY),),
    ),
    NoteSpec(
        "a02.15.1",
        A02,
        "15/spreadsheet",
        None,
        (125,),
        "District figures start in 1971: before that, Mizoram was a single district of Assam.",
        applies=(Target("15", ALL, _years(1901, 1961)),),
    ),
    NoteSpec(
        "a02.16.star",
        A02,
        "16/spreadsheet",
        "*",
        (73, 74),
        "West Tripura's 1901 figure includes the Udaipur and Amarpur sub-divisions, now in "
        "South Tripura, so 1901 figures for these districts are not comparable with later "
        "years.",
    ),
    NoteSpec(
        "a02.18.hash",
        A02,
        "18/spreadsheet",
        "#",
        (373,),
        "No census was held in Assam in 1981. The state's 1981 figures were worked out by "
        "interpolation; there are no district figures for 1981.",
        applies=(Target("18", ALL, (1981,)),),
    ),
    NoteSpec(
        "a02.23.star",
        A02,
        "23/spreadsheet",
        "*",
        (675, 676),
        "The state's 1901 figures for males and females are estimates.",
    ),
    NoteSpec(
        "a02.28.star",
        A02,
        "28/spreadsheet",
        "*",
        (318, 319, 320, 321, 322, 323, 324),
        "Andhra Pradesh's 1901-1931 totals differ from the sum of its districts because of an "
        "error in the 1941 recasting of Medak and Nizamabad.",
    ),
    NoteSpec(
        "a02.34.i",
        A02,
        "34/spreadsheet",
        None,
        (76,),
        "No split by sex is available for 1901, 1931 and 1941.",
        applies=(Target("34", ALL, (1901, 1931, 1941)),),
    ),
    NoteSpec(
        "a02.34.ii",
        A02,
        "34/spreadsheet",
        None,
        (77, 78),
        "The census here was taken in 1948 rather than 1951; India's totals count it in the "
        "1951 round.",
        applies=(Target("34", ALL, (1948,)),),
    ),
    # --- A-1 (areas) --------------------------------------------------------------------
    NoteSpec(
        "a01.at",
        A01,
        "a01/spreadsheet",
        "@",
        (19999,),
        "Population figures exclude the area under occupation of Pakistan and China, where "
        "the census could not be taken.",
        applies=(Target("00", "000"), Target("01", "000")),
        unit_level=True,
    ),
    NoteSpec(
        "a01.amp",
        A01,
        "a01/spreadsheet",
        "&",
        (20000, 20001),
        "The published area includes 120,849 km² under occupation of Pakistan and China. "
        "Density here uses the area without it, as the census does.",
        applies=(Target("00", "000"), Target("01", "000")),
        unit_level=True,
    ),
    NoteSpec(
        "a01.note4",
        A01,
        "a01/spreadsheet",
        None,
        (20019, 20020, 20021),
        "The census works out density for J&K and India without the occupied area.",
        applies=(Target("00", "000"), Target("01", "000")),
        unit_level=True,
    ),
    NoteSpec(
        "a01.hash3",
        A01,
        "a01/spreadsheet",
        "###",
        (20003, 20004, 20005, 20006),
        "The census gives revised areas for Jalna (7,687.39 km²) and Aurangabad "
        "(10,137.61 km²); density uses them, as the census's own densities do.",
        applies=(Target("27", "514"), Target("27", "515")),
        unit_level=True,
    ),
    NoteSpec(
        "a01.note1",
        A01,
        "a01/spreadsheet",
        None,
        (20016,),
        "India's total area is the geographical area supplied by the Survey of India.",
    ),
    NoteSpec(
        "a01.note2",
        A01,
        "a01/spreadsheet",
        None,
        (20017,),
        "State and district areas come from the Survey of India, except new and affected "
        "districts of J&K.",
    ),
    # --- pop-map ------------------------------------------------------------------------
    NoteSpec(
        "pm.assam-karbi-anglong",
        POPMAP,
        None,
        None,
        (),
        "Assam's totals for 1901-1931 equal the sum of its districts without Karbi Anglong, "
        "which has no figures before 1941, and no note explains why. Golaghat grew only "
        "1.27% in 1931-41, against 13-44% elsewhere in Assam, which suggests Karbi Anglong's "
        "people were counted in neighbouring districts until 1931. Treat these figures with "
        "care.",
    ),
    NoteSpec(
        "pm.off-round",
        POPMAP,
        None,
        None,
        (),
        "The census here was held in a different year from India's decadal round; India's "
        "totals count it in the nearest round.",
        applies=tuple(
            Target(state, ALL, (1900, 1910, 1940, 1950, 1960, 1962)) for state in ("25", "26", "30")
        ),
    ),
)

NOTE_IDS = frozenset(note.note_id for note in NOTES)
if len(NOTE_IDS) != len(NOTES):
    raise ValueError("duplicate note IDs in NOTES")
