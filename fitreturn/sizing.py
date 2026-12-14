"""Size recommendation model.

Inputs are deliberately forgiving: cross-border shoppers rarely know their
chest/waist in centimetres, so missing measurements are estimated from
height + weight (BMI-based linear model) and the confidence score says how
much to trust the result. Every size in the garment's chart is scored on
ease (garment minus body, adjusted for fabric stretch) against a target
ease that depends on the garment's intended fit and the shopper's fit
preference, plus a length check against height.
"""

from .catalog import SIZES

# Target chest ease (cm) for a "true to size" feel, by garment fit.
TARGET_EASE = {"slim": 4.0, "regular": 8.0, "relaxed": 13.0, "oversized": 19.0}
PREFERENCE_SHIFT = {"snug": -3.0, "true": 0.0, "loose": 4.0}


def estimate_body(height_cm, weight_kg, chest_cm=None, waist_cm=None):
    """Return body measurements, estimating any that are missing."""
    if not (120 <= height_cm <= 220):
        raise ValueError("height_cm must be between 120 and 220")
    if not (30 <= weight_kg <= 250):
        raise ValueError("weight_kg must be between 30 and 250")
    bmi = weight_kg / ((height_cm / 100.0) ** 2)
    estimated = []
    if chest_cm is None:
        # Rough adult approximation: chest grows with BMI and height.
        chest_cm = round(62 + 1.55 * bmi + 0.06 * (height_cm - 165), 1)
        estimated.append("chest_cm")
    if waist_cm is None:
        waist_cm = round(chest_cm - 14 + max(0.0, bmi - 24) * 1.1, 1)
        estimated.append("waist_cm")
    if not (55 <= chest_cm <= 180) or not (45 <= waist_cm <= 180):
        raise ValueError("chest_cm/waist_cm out of plausible range")
    return {
        "height_cm": height_cm,
        "weight_kg": weight_kg,
        "bmi": round(bmi, 1),
        "chest_cm": chest_cm,
        "waist_cm": waist_cm,
        "estimated_fields": estimated,
    }


def _size_score(garment, size, body, fit_preference):
    chart = garment["size_chart"][size]
    stretch = garment.get("stretch", 0.0)
    # Stretch fabric effectively adds ease: a 45%-stretch knit at 84 cm
    # behaves like a much larger rigid garment.
    effective_chest = chart["chest_cm"] * (1 + 0.35 * stretch)
    effective_waist = chart["waist_cm"] * (1 + 0.35 * stretch)
    ease = effective_chest - body["chest_cm"]
    waist_ease = effective_waist - body["waist_cm"]
    target = TARGET_EASE[garment["fit"]] + PREFERENCE_SHIFT[fit_preference]

    # Gaussian-ish penalty around target ease; too tight hurts more than
    # too loose, because too-tight is the classic cross-border return.
    diff = ease - target
    penalty = (diff * 1.6) ** 2 if diff < 0 else (diff * 1.0) ** 2
    if waist_ease < 0:
        penalty += (waist_ease * 2.2) ** 2
    # Length sanity: tops should cover roughly 38-46% of height, dresses
    # and bottoms are checked loosely (hem preference varies).
    ratio = chart["length_cm"] / body["height_cm"]
    ideal = {"tops": 0.42, "outerwear": 0.38, "dresses": 0.68,
             "bottoms": 0.60}.get(garment["category"], 0.45)
    penalty += max(0.0, abs(ratio - ideal) - 0.07) * 220
    score = max(0.0, 100.0 - penalty * 0.55)
    return {
        "size": size,
        "score": round(score, 1),
        "ease_cm": round(ease, 1),
        "waist_ease_cm": round(waist_ease, 1),
        "length_cm": chart["length_cm"],
    }


def recommend_size(garment, height_cm, weight_kg, chest_cm=None, waist_cm=None,
                   usual_size=None, fit_preference="true"):
    if fit_preference not in PREFERENCE_SHIFT:
        raise ValueError("fit_preference must be snug, true or loose")
    if usual_size is not None and usual_size not in SIZES:
        raise ValueError("usual_size must be one of " + ", ".join(SIZES))
    body = estimate_body(height_cm, weight_kg, chest_cm, waist_cm)
    scored = [_size_score(garment, s, body, fit_preference) for s in SIZES]
    ranked = sorted(scored, key=lambda r: r["score"], reverse=True)
    best, runner = ranked[0], ranked[1]

    confidence = 0.55
    if not body["estimated_fields"]:
        confidence += 0.25
    elif len(body["estimated_fields"]) == 1:
        confidence += 0.12
    margin = best["score"] - runner["score"]
    confidence += min(0.15, margin / 200.0)
    if usual_size:
        gap = abs(SIZES.index(best["size"]) - SIZES.index(usual_size))
        confidence += 0.05 if gap == 0 else -0.04 * gap
    confidence = round(max(0.15, min(0.97, confidence)), 2)

    reasons = [
        f"Size {best['size']} gives {best['ease_cm']} cm of chest ease "
        f"for a {garment['fit']} fit in {garment['fabric'].lower()}.",
    ]
    if garment.get("stretch", 0) >= 0.3:
        reasons.append("High-stretch fabric: the effective ease is larger "
                       "than the flat measurement suggests.")
    if body["estimated_fields"]:
        reasons.append("Chest/waist estimated from height and weight — "
                       "adding real measurements raises confidence.")
    if usual_size and usual_size != best["size"]:
        reasons.append(f"This differs from your usual {usual_size}: this "
                       "brand's chart runs "
                       + ("small" if SIZES.index(best["size"]) > SIZES.index(usual_size)
                          else "large") + " for this style.")
    return {
        "recommended_size": best["size"],
        "runner_up_size": runner["size"],
        "confidence": confidence,
        "body": body,
        "size_scores": scored,
        "reasons": reasons,
    }
