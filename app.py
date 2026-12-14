#!/usr/bin/env python3
"""FitReturn server — Python standard library only.

Run:  python3 app.py            (http://127.0.0.1:8765)
Live: CLOTHSY_API_KEY=... python3 app.py

The Clothsy key is read from the environment by fitreturn.clothsy and
never leaves this process: the browser only talks to /api/* here.
Without a key the server runs in clearly-labelled demo mode.
"""

import base64
import binascii
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fitreturn.catalog import CATALOG, get_garment
from fitreturn.clothsy import ClothsyClient, ClothsyError
from fitreturn.dashboard import simulate
from fitreturn.demo import demo_svg
from fitreturn.risk import assess_return_risk
from fitreturn.sizing import recommend_size

ROOT = Path(__file__).resolve().parent
CLIENT = ClothsyClient()
MAX_BODY = 6 * 1024 * 1024  # a 4 MB photo in base64 plus fields


def recommend_payload(data):
    garment = get_garment(data.get("garment_id", ""))
    if garment is None:
        raise ValueError("unknown garment_id")
    recommendation = recommend_size(
        garment,
        height_cm=float(data["height_cm"]),
        weight_kg=float(data["weight_kg"]),
        chest_cm=data.get("chest_cm") or None,
        waist_cm=data.get("waist_cm") or None,
        usual_size=data.get("usual_size") or None,
        fit_preference=data.get("fit_preference", "true"),
    )
    risk = assess_return_risk(
        garment, recommendation,
        selected_size=data.get("selected_size")
        or recommendation["recommended_size"],
        tryon_done=bool(data.get("tryon_done")),
        delivery_days=int(data.get("delivery_days", 12)),
        bracket_history=int(data.get("bracket_history", 0)),
        first_order=bool(data.get("first_order", True)),
    )
    return {"garment": {k: garment[k] for k in
                        ("id", "title", "category", "price_usd", "fit",
                         "stretch", "fabric", "notes")},
            "recommendation": recommendation, "risk": risk}


def tryon_payload(data):
    """Start a try-on. Consent + adult confirmation are mandatory in both
    modes; minors' photos must never be used."""
    if data.get("consent") is not True or data.get("adult_confirmed") is not True:
        raise ClothsyError("CONSENT_REQUIRED", 403,
                           "Please confirm you are 18+, this is your own "
                           "photo, and you agree to it being processed "
                           "for a virtual try-on. Never use photos of "
                           "minors.")
    garment = get_garment(data.get("garment_id", ""))
    if garment is None:
        raise ValueError("unknown garment_id")
    size = data.get("size") or "M"

    if CLIENT.mode == "demo":
        # No key: do not accept or store the photo at all. Return a
        # labelled synthetic illustration so the full UX still demos.
        return 200, {
            "mode": "demo", "status": "success", "demo": True,
            "message": "Demo mode: no CLOTHSY_API_KEY is set, so this is "
                       "a synthetic illustration, not a real try-on. "
                       "Your photo was not uploaded.",
            "svg": demo_svg(garment, size),
            "resultUrl": None,
        }

    garment_url = data.get("garment_image_url") or garment["garment_image_url"]
    if not garment_url:
        raise ValueError(
            "Live mode needs a garment image: set garment_image_url in "
            "the catalogue or paste a public HTTPS product-photo URL.")
    person_id = person_url = None
    if data.get("person_image_base64"):
        try:
            raw = base64.b64decode(data["person_image_base64"],
                                   validate=True)
        except (binascii.Error, ValueError):
            raise ClothsyError("UNSUPPORTED_IMAGE", 400)
        person_id = CLIENT.upload_image(
            raw, data.get("person_content_type", "image/jpeg"))
    elif data.get("person_image_url"):
        person_url = data["person_image_url"]
    else:
        raise ValueError("Add your photo (JPEG/PNG, under 4 MB) to run a "
                         "live try-on.")
    created = CLIENT.create_tryon(
        person_image_id=person_id, person_image_url=person_url,
        garment_image_url=garment_url, title=garment["title"],
        consent=True,
        idempotency_key=data.get("request_id") or None)
    return 202, {"mode": "live", "demo": False, **created}


class Handler(BaseHTTPRequestHandler):
    server_version = "FitReturn/1.0"

    def log_message(self, *args):  # keep logs free of request details
        pass

    def _send(self, status, body, content_type="application/json"):
        raw = body if isinstance(body, bytes) else (
            json.dumps(body).encode() if content_type == "application/json"
            else body.encode())
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(raw)

    def _json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("request too large")
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path in ("/", "/index.html"):
                page = (ROOT / "static" / "index.html").read_bytes()
                return self._send(200, page, "text/html; charset=utf-8")
            if parsed.path == "/api/health":
                return self._send(200, {"ok": True, "mode": CLIENT.mode,
                                        "service": "fitreturn"})
            if parsed.path == "/api/catalog":
                return self._send(200, {"garments": CATALOG,
                                        "mode": CLIENT.mode})
            if parsed.path == "/api/dashboard":
                q = {k: v[0] for k, v in parse_qs(parsed.query).items()}
                result = simulate(
                    orders_per_month=int(q.get("orders", 20000)),
                    baseline_return_rate=float(q.get("baseline", 0.27)),
                    tryon_adoption=float(q.get("tryon_adoption", 0.35)),
                    size_guidance_adoption=float(q.get("size_adoption", 0.55)),
                    lane=q.get("lane", "cross_border_air"))
                return self._send(200, result)
            match = re.fullmatch(r"/api/tryon/([A-Za-z0-9_-]+)", parsed.path)
            if match:
                if CLIENT.mode == "demo":
                    return self._send(200, {"mode": "demo", "demo": True,
                                            "status": "success",
                                            "resultUrl": None})
                return self._send(200, {"mode": "live", "demo": False,
                                        **CLIENT.get_tryon(match.group(1))})
            return self._send(404, {"error": "not found"})
        except ClothsyError as exc:
            return self._send(exc.status or 502,
                              {"error": str(exc), "code": exc.code})
        except (ValueError, KeyError) as exc:
            return self._send(400, {"error": str(exc)})

    def do_POST(self):
        try:
            data = self._json_body()
            if self.path == "/api/recommend":
                return self._send(200, recommend_payload(data))
            if self.path == "/api/tryon":
                status, payload = tryon_payload(data)
                return self._send(status, payload)
            if self.path == "/api/simulate":
                return self._send(200, simulate(**{
                    k: data[k] for k in (
                        "orders_per_month", "baseline_return_rate",
                        "tryon_adoption", "size_guidance_adoption", "lane")
                    if k in data}))
            return self._send(404, {"error": "not found"})
        except ClothsyError as exc:
            return self._send(exc.status or 502,
                              {"error": str(exc), "code": exc.code})
        except (ValueError, KeyError, TypeError) as exc:
            return self._send(400, {"error": str(exc)})


def main():
    port = int(os.environ.get("PORT", "8765"))
    print(f"FitReturn on http://127.0.0.1:{port}  (mode: {CLIENT.mode})")
    if CLIENT.mode == "demo":
        print("Demo mode — set CLOTHSY_API_KEY for live Clothsy try-ons.")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
