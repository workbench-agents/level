from level import about


def test_version_is_the_project_version() -> None:
    assert about.version() == "0.0.0"
