"""Return-risk scoring and shopper/retailer actions.

Cross-border returns are expensive and slow, so the score is built to be
acted on *before* checkout: swap the size, set expectations, or (rarely)
order a second size only when an exchange is genuinely cheap. The model is
a transparent additive score over named factors — a retailer can read
exactly why a basket was flagged, which matters more for trust than a
black-box probability.
"""

from .catalog import SIZES


def assess_return_risk(garment, recommendation, selected_size,
                       tryon_done=False, delivery_days=12,
                       bracket_history=0, first_order=True):
    if selected_size not in SIZES:
        raise ValueError("selected_size must be one of " + ", ".join(SIZES))
    factors = []

    def add(name, points, detail):
        if points:
            factors.append({"factor": name, "points": round(points, 1),
                            "detail": detail})

    # Start from the category baseline (synthetic demo prior).
    score = garment["baseline_return_rate"] * 100
    add("category_baseline", score,
        f"{garment['category']} baseline return rate "
        f"{garment['baseline_return_rate']:.0%} (demo prior)")

    rec = recommendation["recommended_size"]
    gap = SIZES.index(selected_size) - SIZES.index(rec)
    if gap != 0:
        add("size_mismatch", 14 * abs(gap),
            f"Selected {selected_size} vs recommended {rec} "
            f"({abs(gap)} size{'s' if abs(gap) > 1 else ''} "
            f"{'up' if gap > 0 else 'down'})")
    else:
        add("size_match", -10, "Selected size matches the recommendation")

    conf = recommendation["confidence"]
    add("low_confidence", max(0.0, (0.75 - conf)) * 40,
        f"Size confidence {conf:.0%}")
    if conf >= 0.85:
        add("high_confidence", -5, f"Size confidence {conf:.0%}")

    stretch = garment.get("stretch", 0.0)
    if stretch < 0.08:
        add("rigid_fabric", 8, "Little/no stretch — fit errors are unforgiving")
    elif stretch >= 0.3:
        add("stretch_fabric", -7, "High stretch forgives size errors")

    if tryon_done:
        add("tryon_completed", -9,
            "Shopper saw the garment on their own photo (Clothsy try-on)")
    else:
        add("no_tryon", 5, "No virtual try-on before checkout")

    if delivery_days >= 14:
        add("slow_cross_border", 6,
            f"{delivery_days}-day delivery: expectations drift, "
            "exchange cycle is long")
    if bracket_history >= 2:
        add("bracketing_history", 8,
            "Shopper has bracketed (ordered 2+ sizes) before")
    if first_order:
        add("first_order", 4, "First order with this brand's sizing")
    if garment["price_usd"] >= 75:
        add("high_price", 4, "Higher price raises fit scrutiny")

    score = round(max(2.0, min(95.0, score + sum(
        f["points"] for f in factors[1:]))), 1)
    band = "low" if score < 25 else "medium" if score < 45 else "high"

    actions = []
    if gap != 0:
        actions.append({
            "type": "swap_size",
            "text": f"Switch to size {rec} before checkout — it is the "
                    "single biggest return-risk reduction here.",
        })
    if not tryon_done:
        actions.append({
            "type": "try_on",
            "text": "Run the Clothsy virtual try-on on your own photo to "
                    "check drape, length and colour before paying for "
                    "cross-border shipping.",
        })
    if recommendation["body"]["estimated_fields"]:
        actions.append({
            "type": "measure",
            "text": "Add a real chest/waist measurement to raise size "
                    "confidence above the height/weight estimate.",
        })
    actions.append({
        "type": "expectation",
        "text": garment["notes"],
    })
    if band == "high" and abs(gap) == 0:
        actions.append({
            "type": "exchange_policy",
            "text": "Risk stays high even in the recommended size: show the "
                    "free size-exchange window and local return point at "
                    "checkout instead of encouraging a second size "
                    "(bracketing doubles reverse-logistics cost).",
        })
    if band == "low":
        actions.append({
            "type": "proceed",
            "text": "Low return risk — proceed with a single size; no need "
                    "to bracket.",
        })
    return {
        "risk_score": score,
        "band": band,
        "factors": factors,
        "actions": actions,
        "selected_size": selected_size,
        "recommended_size": rec,
    }
