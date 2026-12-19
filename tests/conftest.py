import pytest

from cargospread.paths import PROCESSED


def pytest_collection_modifyitems(config, items):
    """The public repo ships code and results, not data: tests that need data/processed/ skip there."""
    if (PROCESSED / "fuel_quarters.csv").exists():
        return
    skip = pytest.mark.skip(reason="needs the private data (run make data to rebuild it from the sources)")
    for item in items:
        if "needs_data" in item.keywords or item.module.__name__.split(".")[-1] in {"test_distances", "test_routes"}:
            item.add_marker(skip)


def pytest_configure(config):
    config.addinivalue_line("markers", "needs_data: test needs the private data in data/processed/")
