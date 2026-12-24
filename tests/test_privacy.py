"""The tool, code and results are public; data and matrices are private; Yahoo prices are never published."""
import json
import subprocess

import pytest

from cargospread.paths import ROOT, WEB

FORBIDDEN_KEYS = {"charges_history", "fuel_quarters", "brent_weekly", "surcharges_2026", "freight_rates", "sea", "desk", "returns"}


def test_public_bundle_has_no_data_series_or_matrices():
    pub = json.loads((WEB / "data.public.json").read_text())
    assert pub["mode"] == "public"
    assert not FORBIDDEN_KEYS & set(pub)
    assert len(pub["route_library"]) <= 20 and all(r["from"] == "INNSA" for r in pub["route_library"])
    assert all("lat" not in p and "lon" not in p for p in pub["places"])
    assert len(pub["road"]) <= 1
    assert "quarters" not in pub["fa"]["maersk"]
    assert len(pub["multipliers"]) == 199  # percentiles, not simulated paths


@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="not a git checkout")
def test_yahoo_and_desk_files_are_never_committed():
    for rel in ["data/yahoo/prices.csv", "web/desk.json"]:
        out = subprocess.run(["git", "check-ignore", rel], cwd=ROOT, capture_output=True, text=True)
        assert out.returncode == 0, f"{rel} is not git-ignored"
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout
    assert "yahoo/" not in tracked.replace("src/cargospread/yahoo.py", "") and "desk.json" not in tracked
