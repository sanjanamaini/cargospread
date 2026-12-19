import json

import pytest

from cargospread.paths import RESULTS

pytestmark = pytest.mark.needs_data


def test_q7_verdict_follows_the_rule():
    q7 = json.loads((RESULTS / "metrics.json").read_text())["q7_maersk_forecast"]
    m = q7["mae_usd_m"]
    assert q7["beats_baselines"] == (m["unit_economics"] <= 0.9 * min(m["naive_last_quarter"], m["same_quarter_last_year"]))
    assert q7["small_sample"] == (q7["n_common"] < 12)


def test_attribution_adds_up():
    from cargospread.company import attribution
    a = attribution()
    parts = a[["freight_rate", "volume", "bunker_price", "bunker_consumption", "other"]].sum(axis=1)
    assert (abs(parts - a.change) < 1e-6).all()
