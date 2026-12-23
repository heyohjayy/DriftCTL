import tomllib
from pathlib import Path

from driftctl import __version__


def test_module_version_matches_distribution():
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    metadata = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    assert __version__ == metadata["project"]["version"]
