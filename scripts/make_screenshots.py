#!/usr/bin/env python3
"""Render screenshot previews from the app's real computed output.

Used when no browser is available (CI / headless build): every number and
label comes from the same functions the server calls, and demo/synthetic
labelling is preserved. Retake true browser screenshots before submitting
if possible (see SUBMIT.md checklist).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw, ImageFont

from app import recommend_payload
from fitreturn.catalog import CATALOG, get_garment
from fitreturn.dashboard import simulate

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
OUT.mkdir(exist_ok=True)
W, H = 1600, 1000
BG, CARD, INK, MUTED = (244, 241, 234), (255, 253, 248), (29, 35, 33), (93, 106, 100)
ACCENT, WARN, BAD, GOOD, LINE = (20, 102, 90), (185, 122, 22), (179, 55, 44), (46, 125, 79), (226, 220, 204)
FONTS = "/usr/share/fonts/truetype/dejavu/"


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(FONTS + name, size)
    except OSError:
        return ImageFont.load_default()


def canvas(title, subtitle):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((70, 46), "FitReturn", font=font(54, True), fill=INK)
    d.text((86 + d.textlength("FitReturn", font=font(54, True)), 66), title, font=font(30, True), fill=ACCENT)
    d.text((70, 122), subtitle, font=font(21), fill=MUTED)
    return img, d


def card(d, box):
    d.rounded_rectangle(box, 22, fill=CARD, outline=LINE, width=2)


def wrap(d, text, xy, width, fnt, fill=INK, leading=30):
    x, y = xy
    words, line = text.split(), ""
    for word in words:
        trial = f"{line} {word}".strip()
        if d.textlength(trial, font=fnt) > width and line:
            d.text((x, y), line, font=fnt, fill=fill)
            y += leading
            line = word
        else:
            line = trial
    if line:
        d.text((x, y), line, font=fnt, fill=fill)
        y += leading
    return y


def hex_rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def shot_shopper():
    img, d = canvas("— try-on that cuts returns",
                    "Cross-border fashion: Clothsy virtual try-on + size guidance + return-risk check")
    d.rounded_rectangle((1120, 46, 1530, 96), 25, outline=WARN, width=2, fill=CARD)
    d.text((1145, 60), "DEMO MODE · no API key", font=font(20, True), fill=WARN)
    card(d, (70, 180, 880, 930))
    d.text((105, 210), "1 · Pick a garment", font=font(28, True), fill=INK)
    for i, g in enumerate(CATALOG):
        x = 105 + (i % 3) * 255
        y = 265 + (i // 3) * 300
        sel = g["id"] == "cropped-denim-jacket"
        d.rounded_rectangle((x, y, x + 235, y + 275), 16, fill=(255, 255, 255),
                            outline=ACCENT if sel else LINE, width=4 if sel else 2)
        c = hex_rgb(g["color"])
        d.polygon([(x + 70, y + 35), (x + 165, y + 35), (x + 195, y + 95),
                   (x + 168, y + 105), (x + 172, y + 175), (x + 63, y + 175),
                   (x + 67, y + 105), (x + 40, y + 95)], fill=c)
        wrap(d, g["title"], (x + 16, y + 190), 205, font(19, True), leading=24)
        d.text((x + 16, y + 240), f"${g['price_usd']:.0f} · {g['fit']} fit",
               font=font(17), fill=MUTED)
    card(d, (915, 180, 1530, 930))
    d.text((950, 210), "2 · Your measurements", font=font(28, True), fill=INK)
    fields = [("Height (cm)", "168"), ("Weight (kg)", "62"),
              ("Usual size", "M"), ("Basket size", "S"),
              ("Fit preference", "True to size"), ("Delivery (days)", "14")]
    y = 270
    for label, value in fields:
        d.text((950, y), label, font=font(18), fill=MUTED)
        d.rounded_rectangle((950, y + 28, 1495, y + 78), 10,
                            fill=(255, 255, 255), outline=LINE, width=2)
        d.text((968, y + 40), value, font=font(21), fill=INK)
        y += 100
    d.rounded_rectangle((950, y + 6, 1495, y + 66), 12, fill=ACCENT)
    d.text((1010, y + 20), "Recommend my size & check return risk",
           font=font(20, True), fill=(255, 255, 255))
    img.save(OUT / "01-shopper-flow.png")


def shot_verdict():
    data = recommend_payload({
        "garment_id": "cropped-denim-jacket", "height_cm": 168,
        "weight_kg": 62, "usual_size": "M", "selected_size": "S",
        "delivery_days": 14})
    rec, risk = data["recommendation"], data["risk"]
    img, d = canvas("— your fit verdict",
                    f"{data['garment']['title']} · basket size S · 14-day cross-border delivery")
    card(d, (70, 180, 930, 930))
    d.text((110, 215), rec["recommended_size"], font=font(110, True), fill=ACCENT)
    d.text((110, 345), f"recommended size · {rec['confidence']:.0%} confidence",
           font=font(22), fill=MUTED)
    d.text((110, 380), f"runner-up {rec['runner_up_size']}", font=font(22), fill=MUTED)
    color = BAD if risk["band"] == "high" else WARN if risk["band"] == "medium" else GOOD
    d.text((430, 230), f"Return risk: {risk['risk_score']}/100 ({risk['band']})",
           font=font(30, True), fill=INK)
    d.rounded_rectangle((430, 285, 885, 315), 15, fill=(238, 229, 211))
    d.rounded_rectangle((430, 285, 430 + int(455 * risk["risk_score"] / 100), 315),
                        15, fill=color)
    y = 415
    d.text((110, y), "Before you check out", font=font(26, True), fill=INK)
    y += 44
    for action in risk["actions"][:3]:
        y = wrap(d, "•  " + action["text"], (110, y), 780, font(20), leading=27) + 6
    y += 8
    d.text((110, y), "Every size, scored", font=font(26, True), fill=INK)
    y += 42
    for s in rec["size_scores"]:
        bold = s["size"] == rec["recommended_size"]
        if bold:
            d.rounded_rectangle((100, y - 4, 895, y + 34), 8, fill=(231, 242, 238))
        d.text((115, y), s["size"], font=font(21, bold), fill=INK)
        d.text((260, y), f"fit score {s['score']}", font=font(21, bold), fill=INK)
        d.text((520, y), f"chest ease {s['ease_cm']} cm", font=font(21, bold), fill=INK)
        y += 38
    card(d, (965, 180, 1530, 930))
    d.text((1000, 215), "3 · See it on you", font=font(28, True), fill=INK)
    d.text((1000, 258), "Clothsy AI try-on", font=font(21), fill=MUTED)
    # Synthetic mannequin, labelled exactly like the in-app demo.
    d.rounded_rectangle((1000, 305, 1495, 760), 16, fill=(244, 241, 234), outline=LINE, width=2)
    d.text((1030, 325), "DEMO MODE — synthetic illustration", font=font(20, True), fill=(138, 75, 42))
    d.text((1030, 356), "Not a real try-on.", font=font(18), fill=MUTED)
    d.ellipse((1195, 400, 1300, 505), fill=(217, 194, 165))
    d.polygon([(1185, 510), (1310, 510), (1345, 610), (1315, 620), (1318, 720),
               (1177, 720), (1180, 620), (1150, 610)],
              fill=hex_rgb(get_garment(data["garment"]["id"])["color"]))
    wrap(d, "I am 18 or over, this is a photo of me, and I agree to it being "
            "processed for a virtual try-on. Never use photos of minors.",
         (1000, 785), 495, font(19), leading=27)
    img.save(OUT / "02-fit-verdict-and-tryon.png")


def shot_dashboard():
    sim = simulate()
    img, d = canvas("— retailer view",
                    "Synthetic planning simulation — not measured retailer data")
    card(d, (70, 180, 1530, 930))
    kpis = [
        (f"{sim['with_fitreturn']['return_rate']:.1%}",
         f"return rate (from {sim['baseline']['return_rate']:.0%})"),
        (f"{sim['avoided_returns']:,}", "avoided returns / month"),
        (f"${sim['monthly_saving_usd']:,}", "reverse-logistics saving / month"),
        (f"{sim['co2_saved_kg_month']:,} kg", "return CO2 avoided / month"),
    ]
    for i, (value, label) in enumerate(kpis):
        x = 110 + i * 355
        d.rounded_rectangle((x, 225, x + 330, 375), 16, fill=(247, 243, 232))
        d.text((x + 24, 252), value, font=font(40, True), fill=ACCENT)
        wrap(d, label, (x + 24, 312), 285, font(19), fill=MUTED, leading=25)
    d.text((110, 430), "20,000 orders/month · 35% try-on adoption · "
                       "55% size-guidance adoption · cross-border air lane",
           font=font(22), fill=MUTED)
    rows = [("Baseline", sim["baseline"]), ("With FitReturn", sim["with_fitreturn"])]
    y = 500
    for name, row in rows:
        if name.startswith("With"):
            d.rounded_rectangle((100, y - 8, 1500, y + 58), 10, fill=(231, 242, 238))
        d.text((115, y), name, font=font(25, True), fill=INK)
        d.text((520, y), f"{row['returns']:,} returns", font=font(25), fill=INK)
        d.text((850, y), f"${row['reverse_logistics_cost_usd']:,}", font=font(25), fill=INK)
        d.text((1180, y), f"{row['co2_kg']:,} kg CO2", font=font(25), fill=INK)
        y += 85
    wrap(d, "Assumptions: try-on cuts returns 18% among adopters, size guidance 22%; "
            "$25.00 per return (shipping, inspection, restock, markdown, refund ops); "
            "6.8 kg CO2e per returned parcel on this lane. All figures are a "
            "transparent planning model with adjustable inputs.",
         (110, y + 30), 1380, font(21), fill=MUTED, leading=31)
    img.save(OUT / "03-retailer-dashboard.png")


if __name__ == "__main__":
    shot_shopper()
    shot_verdict()
    shot_dashboard()
    print("wrote", sorted(p.name for p in OUT.glob("*.png")))
