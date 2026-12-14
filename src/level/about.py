from importlib.metadata import version as _version


def version() -> str:
    return _version("level")
