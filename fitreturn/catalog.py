"""Demo catalogue for cross-border apparel.

Garment measurements are illustrative demo data (centimetres), not a real
brand's size chart. ``garment_image_url`` is intentionally empty: a retailer
plugging in FitReturn points it at their own HTTPS product photo, which is
what the Clothsy API needs. Shoppers may also paste a garment image URL in
the UI for a live try-on.
"""

SIZES = ["XS", "S", "M", "L", "XL", "XXL"]


def _chart(base_chest, step, base_length, length_step=1.5):
    return {
        size: {
            "chest_cm": round(base_chest + i * step, 1),
            "waist_cm": round(base_chest - 8 + i * step, 1),
            "length_cm": round(base_length + i * length_step, 1),
        }
        for i, size in enumerate(SIZES)
    }


CATALOG = [
    {
        "id": "linen-overshirt",
        "title": "Relaxed linen overshirt",
        "category": "tops",
        "price_usd": 49.0,
        "fit": "relaxed",
        "stretch": 0.05,
        "fabric": "100% linen, no elastane",
        "color": "#b7c9a8",
        "baseline_return_rate": 0.24,
        "size_chart": _chart(96, 5, 68),
        "garment_image_url": "",
        "notes": "Linen relaxes ~1 cm after first wash; colour reads lighter in daylight.",
    },
    {
        "id": "cropped-denim-jacket",
        "title": "Cropped denim jacket",
        "category": "outerwear",
        "price_usd": 79.0,
        "fit": "slim",
        "stretch": 0.08,
        "fabric": "Rigid denim, 1% elastane",
        "color": "#5b7fa6",
        "baseline_return_rate": 0.31,
        "size_chart": _chart(90, 5, 52),
        "garment_image_url": "",
        "notes": "Cropped hem sits above the waistband; rigid denim gives little across the shoulders.",
    },
    {
        "id": "knit-midi-dress",
        "title": "Ribbed knit midi dress",
        "category": "dresses",
        "price_usd": 69.0,
        "fit": "slim",
        "stretch": 0.45,
        "fabric": "Ribbed knit, high stretch",
        "color": "#c98a7d",
        "baseline_return_rate": 0.28,
        "size_chart": _chart(78, 6, 112, 2.0),
        "garment_image_url": "",
        "notes": "High stretch: between sizes, most shoppers prefer the smaller one.",
    },
    {
        "id": "wide-leg-trousers",
        "title": "Wide-leg tailored trousers",
        "category": "bottoms",
        "price_usd": 59.0,
        "fit": "regular",
        "stretch": 0.12,
        "fabric": "Poly-viscose twill, slight stretch",
        "color": "#8a7f70",
        "baseline_return_rate": 0.35,
        "size_chart": _chart(84, 5, 102, 1.0),
        "garment_image_url": "",
        "notes": "Waist is the deciding measurement; length assumes a 2 cm heel or a hem.",
    },
    {
        "id": "oversized-hoodie",
        "title": "Oversized brushed hoodie",
        "category": "tops",
        "price_usd": 55.0,
        "fit": "oversized",
        "stretch": 0.25,
        "fabric": "Brushed fleece, moderate stretch",
        "color": "#d9b45b",
        "baseline_return_rate": 0.18,
        "size_chart": _chart(108, 6, 70),
        "garment_image_url": "",
        "notes": "Intentionally oversized: your usual size already reads one size up.",
    },
    {
        "id": "satin-slip-skirt",
        "title": "Bias-cut satin slip skirt",
        "category": "bottoms",
        "price_usd": 45.0,
        "fit": "regular",
        "stretch": 0.03,
        "fabric": "Satin, no stretch, bias cut",
        "color": "#a67fa6",
        "baseline_return_rate": 0.33,
        "size_chart": _chart(82, 5, 80, 1.0),
        "garment_image_url": "",
        "notes": "No stretch and a bias cut: waist ease matters more than the size label.",
    },
]


def get_garment(garment_id):
    for garment in CATALOG:
        if garment["id"] == garment_id:
            return garment
    return None
