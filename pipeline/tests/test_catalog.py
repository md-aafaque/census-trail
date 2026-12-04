from popmap.sources.census_in_a02 import file_specs, load_catalog


def test_catalog_covers_india_and_all_35_states_and_uts() -> None:
    catalog = load_catalog()
    codes = [entry.code for entry in catalog.entries if entry.code != "notes"]
    assert codes == [f"{n:02d}" for n in range(36)]
    assert len({entry.stem for entry in catalog.entries}) == len(catalog.entries)


def test_every_state_entry_has_one_spreadsheet_and_one_pdf() -> None:
    for entry in load_catalog().entries:
        if entry.code == "notes":
            continue
        assert sorted(item.kind for item in entry.files) == ["pdf", "spreadsheet"], entry.code
        assert all(item.file.startswith(entry.code) for item in entry.files), entry.code


def test_official_urls_point_at_the_census_catalogue() -> None:
    specs = file_specs(load_catalog())
    assert len(specs) == 73
    assert len({spec.key for spec in specs}) == len(specs)
    for spec in specs:
        assert spec.official_url.startswith("https://censusindia.gov.in/nada/index.php/catalog/")
        assert " " not in spec.official_url


def test_filters() -> None:
    catalog = load_catalog()
    assert [s.key for s in file_specs(catalog, codes={"18"})] == ["18/spreadsheet", "18/pdf"]
    assert {s.key for s in file_specs(catalog, codes={"18"}, kinds={"pdf"})} == {"18/pdf"}
