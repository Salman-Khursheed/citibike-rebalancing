from bikeshare import config


def test_root_is_repo_folder():
    assert (config.ROOT / "pyproject.toml").is_file()
    assert (config.ROOT / "notebooks").is_dir()


def test_paths_sit_under_root():
    for path in (config.DATA_RAW, config.ASSETS, config.STATIONS_PARQUET, config.HOURLY_PARQUET):
        assert path.is_relative_to(config.ROOT)


def test_peaks_do_not_overlap():
    assert not set(config.AM_HOURS) & set(config.PM_HOURS)
    assert all(0 <= h < 24 for h in config.AM_HOURS + config.PM_HOURS)


def test_role_rule_matches_notebook_04():
    assert config.CONSISTENCY_PCT == 80
    assert config.MIN_BIKES == 10
    assert len(set(config.ROLES)) == 3
