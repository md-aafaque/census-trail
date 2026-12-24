"""india-boundaries-c2011: Phase 1 geometry for Census 2011 districts (ADR-0012).

Built from DataMeet's free, openly licensed 2011 district layer (CC BY 2.5 India), pinned to
one commit. The shapes are approximate: values never use polygon areas (ADR-0011 §6), and
the geometry moves to official sources before pop-map scales or makes money (ADR-0012).
"""

DATASET_ID = "india-boundaries-c2011"
VERSION = "0.4.0"
ATTRIBUTION = (
    "District boundaries: DataMeet India community, Census 2011 district map "
    "(github.com/datameet/maps), CC BY 2.5 India. The border along Sir Creek: Survey of India "
    "outline, from DataMeet's copy."
)
APPROXIMATE_NOTE = (
    "District boundaries are approximate. They come from a community map, not the Survey of "
    "India, and some districts differ noticeably in shape and area from official figures. "
    "Four former enclaves inside Bangladesh, exchanged in 2015, are left out, and so are four "
    "reefs near Lakshadweep that are mostly under water. "
    "Densities use official census areas, not these shapes."
)
