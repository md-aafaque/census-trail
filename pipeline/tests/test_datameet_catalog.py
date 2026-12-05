from popmap.sources.datameet_in_maps import COMMIT, file_specs


def test_every_file_is_pinned_to_one_commit() -> None:
    specs = file_specs()
    assert len(specs) == 24
    assert len({spec.key for spec in specs}) == len(specs)
    assert len({spec.local_name for spec in specs}) == len(specs)
    for spec in specs:
        assert spec.official_url.startswith(
            f"https://raw.githubusercontent.com/datameet/maps/{COMMIT}/"
        )
        assert spec.archive_timestamp is None


def test_shapefile_parts_share_a_base_name() -> None:
    names = {spec.local_name for spec in file_specs(codes={"districts-2011"})}
    assert names == {f"districts-2011.{ext}" for ext in ("shp", "shx", "dbf", "prj")}
