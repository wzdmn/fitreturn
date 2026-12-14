"""Retailer dashboard simulation (SYNTHETIC data).

Estimates what virtual try-on + size guidance does to a cross-border
store's returns, reverse-logistics cost and return-shipment emissions.
Every number is derived from the explicit assumptions below — this is a
planning model for the demo, not measured retailer data, and the UI
labels it as such.
"""

# Per-return reverse-logistics cost build-up (USD, cross-border parcel).
RETURN_COST = {
    "return_shipping": 11.50,
    "inspection_and_repack": 3.20,
    "restock_and_handling": 2.10,
    "markdown_loss_expected": 6.40,
    "support_and_refund_ops": 1.80,
}
# kg CO2e per returned parcel by lane (transport + warehousing share).
CO2_PER_RETURN_KG = {"regional": 1.9, "cross_border_air": 6.8,
                     "cross_border_sea": 2.6}


def simulate(orders_per_month=20000, baseline_return_rate=0.27,
             tryon_adoption=0.35, size_guidance_adoption=0.55,
             tryon_effect=0.18, size_effect=0.22,
             lane="cross_border_air", avg_order_value_usd=62.0):
    """Simulate one month. Effects are relative return-rate reductions
    among adopters (demo assumptions, adjustable in the UI)."""
    if orders_per_month <= 0:
        raise ValueError("orders_per_month must be positive")
    for name, value in [("baseline_return_rate", baseline_return_rate),
                        ("tryon_adoption", tryon_adoption),
                        ("size_guidance_adoption", size_guidance_adoption)]:
        if not (0 <= value <= 1):
            raise ValueError(f"{name} must be between 0 and 1")
    if lane not in CO2_PER_RETURN_KG:
        raise ValueError("unknown lane")

    # Shoppers who use both tools don't double-count: combined effect is
    # 1 - (1-a)(1-b) on the overlapping share.
    both = tryon_adoption * size_guidance_adoption
    combined_effect = 1 - (1 - tryon_effect) * (1 - size_effect)
    relative_reduction = (
        (tryon_adoption - both) * tryon_effect
        + (size_guidance_adoption - both) * size_effect
        + both * combined_effect
    )
    new_rate = baseline_return_rate * (1 - relative_reduction)
    baseline_returns = orders_per_month * baseline_return_rate
    new_returns = orders_per_month * new_rate
    avoided = baseline_returns - new_returns
    cost_per_return = sum(RETURN_COST.values())
    co2 = CO2_PER_RETURN_KG[lane]

    sensitivity = []
    for adoption in (0.15, 0.35, 0.55, 0.75):
        rel = adoption * tryon_effect + size_guidance_adoption * size_effect \
            - adoption * size_guidance_adoption * tryon_effect * size_effect
        sensitivity.append({
            "tryon_adoption": adoption,
            "return_rate": round(baseline_return_rate * (1 - rel), 4),
            "avoided_returns": round(orders_per_month
                                     * baseline_return_rate * rel),
        })

    return {
        "synthetic": True,
        "assumptions": {
            "orders_per_month": orders_per_month,
            "baseline_return_rate": baseline_return_rate,
            "tryon_adoption": tryon_adoption,
            "size_guidance_adoption": size_guidance_adoption,
            "tryon_effect_relative": tryon_effect,
            "size_effect_relative": size_effect,
            "lane": lane,
            "avg_order_value_usd": avg_order_value_usd,
            "return_cost_breakdown_usd": RETURN_COST,
            "co2_per_return_kg": co2,
        },
        "baseline": {
            "return_rate": round(baseline_return_rate, 4),
            "returns": round(baseline_returns),
            "reverse_logistics_cost_usd": round(baseline_returns * cost_per_return),
            "co2_kg": round(baseline_returns * co2),
        },
        "with_fitreturn": {
            "return_rate": round(new_rate, 4),
            "returns": round(new_returns),
            "reverse_logistics_cost_usd": round(new_returns * cost_per_return),
            "co2_kg": round(new_returns * co2),
        },
        "avoided_returns": round(avoided),
        "monthly_saving_usd": round(avoided * cost_per_return),
        "annual_saving_usd": round(avoided * cost_per_return * 12),
        "co2_saved_kg_month": round(avoided * co2),
        "revenue_protected_usd_month": round(avoided * avg_order_value_usd),
        "sensitivity": sensitivity,
    }
