"""How many whole cartons fit in a container.

The answer is the smaller of two limits: space (cartons stacked in rows) and weight (the container's payload).
Space is the best of:
  1. one orientation for every carton (all six, or the two upright ones if the carton must stay upright), and
  2. two blocks along the length: one orientation for the first part, a second orientation for the rest.
Real loaders can sometimes beat this by mixing more patterns, so the count is a safe floor, not a ceiling.
"""
import itertools
import json
from dataclasses import dataclass

from cargospread.paths import CONFIG


def containers():
    return {k: v for k, v in json.loads((CONFIG / "containers.json").read_text()).items() if not k.startswith("_")}


@dataclass
class Carton:
    length_mm: float
    width_mm: float
    height_mm: float
    gross_kg: float
    upright_only: bool = True
    max_layers: int | None = None  # how many cartons high before the bottom one crushes

    @property
    def volume_m3(self):
        return self.length_mm * self.width_mm * self.height_mm / 1e9


def orientations(c: Carton):
    dims = (c.length_mm, c.width_mm, c.height_mm)
    if c.upright_only:
        return [(c.length_mm, c.width_mm, c.height_mm), (c.width_mm, c.length_mm, c.height_mm)]
    return sorted(set(itertools.permutations(dims)))


def _layers(h, H, max_layers):
    n = int(H // h)
    return min(n, max_layers) if max_layers else n


def space_limit(box: dict, c: Carton):
    """Return (count, description) of the best layout found."""
    L, W, H = box["length_mm"], box["width_mm"], box["height_mm"]
    best = (0, "")
    ors = orientations(c)
    for (a, b, h) in ors:
        n = int(L // a) * int(W // b) * _layers(h, H, c.max_layers)
        if n > best[0]:
            best = (n, f"single block {a:.0f}x{b:.0f}x{h:.0f} mm")
    # two blocks along the length, each with its own orientation (same height axis keeps stacks simple)
    for (a1, b1, h1), (a2, b2, h2) in itertools.permutations(ors, 2):
        per_row1 = int(W // b1) * _layers(h1, H, c.max_layers)
        per_row2 = int(W // b2) * _layers(h2, H, c.max_layers)
        for k in range(1, int(L // a1) + 1):
            rest = L - k * a1
            n = k * per_row1 + int(rest // a2) * per_row2
            if n > best[0]:
                best = (n, f"{k} rows of {a1:.0f}x{b1:.0f} then {int(rest // a2)} rows of {a2:.0f}x{b2:.0f}")
    return best


def fit(container_key: str, c: Carton):
    box = containers()[container_key]
    by_space, layout = space_limit(box, c)
    by_weight = int(box["payload_kg"] // c.gross_kg)
    n = min(by_space, by_weight)
    return {
        "container": container_key,
        "max_cartons": n,
        "by_space": by_space,
        "by_weight": by_weight,
        "binding": "space" if by_space <= by_weight else "weight",
        "layout": layout,
        "volume_used": round(n * c.volume_m3 / (box["length_mm"] * box["width_mm"] * box["height_mm"] / 1e9), 4),
        "naive_volume_ratio": int((box["length_mm"] * box["width_mm"] * box["height_mm"]) // (c.length_mm * c.width_mm * c.height_mm)),
    }
