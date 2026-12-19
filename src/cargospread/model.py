"""Shipment economics for a supplier that pays for the ship (CIF or CFR).

A container's ocean cost is charged per box, so the cost per carton is the container cost divided by the
cartons actually loaded. Ocean cost is split into three parts:
  base        what is left of the all-in rate after the two parts below
  fuel        Maersk's quarterly fuel charge (BAF or FFF) plus any Emergency Bunker Surcharge
  emergency   non-fuel emergency charges (Hormuz Emergency Freight Increase, ECS)
"""
from dataclasses import dataclass, field

from cargospread.packing import Carton, fit


@dataclass
class Ocean:
    all_in: float          # all-in ocean rate per container, USD
    fuel: float            # fuel part, USD
    emergency: float = 0.0  # non-fuel emergency part, USD
    label: str = ""

    @property
    def base(self):
        return self.all_in - self.fuel - self.emergency


@dataclass
class Supplier:
    carton: Carton
    net_kg_per_carton: float
    price_per_carton: float      # CIF price agreed with the client, USD
    cogs_per_carton: float       # cost of the goods in one carton, USD
    container: str = "40DRY"
    truck_usd: float = 0.0       # factory to port, per container
    local_usd: float = 0.0       # origin charges per container
    insurance_pct: float = 0.0   # marine insurance, share of CIF value
    notes: dict = field(default_factory=dict)


def economics(s: Supplier, ocean: Ocean, cartons_loaded=None):
    f = fit(s.container, s.carton)
    full = f["max_cartons"]
    n = full if cartons_loaded is None else int(cartons_loaded)
    if n <= 0:
        raise ValueError("cartons_loaded must be positive")
    if n > full:
        raise ValueError(f"only {full} cartons fit")
    per_container = ocean.all_in + s.truck_usd + s.local_usd
    insurance = s.insurance_pct * s.price_per_carton
    freight_per_carton = per_container / n
    margin = s.price_per_carton - s.cogs_per_carton - freight_per_carton - insurance
    return {
        "scenario": ocean.label, "cartons_loaded": n, "max_cartons": full, "fill": n / full,
        "ocean_per_container": ocean.all_in, "fuel_per_container": ocean.fuel,
        "emergency_per_container": ocean.emergency, "base_per_container": ocean.base,
        "freight_per_carton": freight_per_carton,
        "fuel_per_carton": ocean.fuel / n,
        "margin_per_carton": margin,
        "margin_pct_of_price": margin / s.price_per_carton,
        "margin_per_container": margin * n,
    }


def lcl_break_even_rate(s: Supplier, ocean: Ocean, cartons_loaded):
    """LCL (shared container) is charged per revenue tonne: the larger of cubic metres and tonnes.
    Returns the LCL rate per revenue tonne below which sharing is cheaper than your own container."""
    n = int(cartons_loaded)
    cbm = n * s.carton.volume_m3
    tonnes = n * s.carton.gross_kg / 1000
    rev_tonnes = max(cbm, tonnes)
    return (ocean.all_in + s.local_usd) / rev_tonnes


def break_even_fill(s: Supplier, ocean: Ocean, lcl_rate_per_rt):
    """Fill above which your own container beats sharing, for a given LCL quote per revenue tonne."""
    f = fit(s.container, s.carton)
    per_carton_rt = max(s.carton.volume_m3, s.carton.gross_kg / 1000)
    n_star = (ocean.all_in + s.local_usd) / (lcl_rate_per_rt * per_carton_rt)
    return min(1.0, n_star / f["max_cartons"])
