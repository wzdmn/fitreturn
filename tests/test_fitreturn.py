import json
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as app_module
from fitreturn.catalog import CATALOG, get_garment
from fitreturn.clothsy import ClothsyClient, ClothsyError
from fitreturn.dashboard import simulate
from fitreturn.demo import demo_svg
from fitreturn.risk import assess_return_risk
from fitreturn.sizing import estimate_body, recommend_size

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


class SizingTests(unittest.TestCase):
    def setUp(self):
        self.overshirt = get_garment("linen-overshirt")

    def test_estimates_missing_measurements(self):
        body = estimate_body(168, 62)
        self.assertEqual(body["estimated_fields"], ["chest_cm", "waist_cm"])
        self.assertTrue(80 < body["chest_cm"] < 105)

    def test_measured_body_not_estimated(self):
        body = estimate_body(168, 62, chest_cm=92, waist_cm=74)
        self.assertEqual(body["estimated_fields"], [])

    def test_rejects_implausible_height(self):
        with self.assertRaises(ValueError):
            estimate_body(80, 62)

    def test_recommendation_shape(self):
        rec = recommend_size(self.overshirt, 168, 62, usual_size="M")
        self.assertIn(rec["recommended_size"],
                      [s["size"] for s in rec["size_scores"]])
        self.assertEqual(len(rec["size_scores"]), 6)
        self.assertTrue(0 < rec["confidence"] <= 0.97)

    def test_bigger_body_gets_bigger_size(self):
        small = recommend_size(self.overshirt, 160, 50)
        large = recommend_size(self.overshirt, 185, 95)
        sizes = ["XS", "S", "M", "L", "XL", "XXL"]
        self.assertLess(sizes.index(small["recommended_size"]),
                        sizes.index(large["recommended_size"]))

    def test_loose_preference_not_smaller_than_snug(self):
        sizes = ["XS", "S", "M", "L", "XL", "XXL"]
        snug = recommend_size(self.overshirt, 170, 68, fit_preference="snug")
        loose = recommend_size(self.overshirt, 170, 68, fit_preference="loose")
        self.assertLessEqual(sizes.index(snug["recommended_size"]),
                             sizes.index(loose["recommended_size"]))

    def test_stretch_allows_smaller_size(self):
        dress = get_garment("knit-midi-dress")
        rec = recommend_size(dress, 165, 60, chest_cm=92, waist_cm=76)
        best = max(rec["size_scores"], key=lambda s: s["score"])
        self.assertEqual(best["size"], rec["recommended_size"])
        self.assertGreater(best["ease_cm"], 0)

    def test_invalid_preference_rejected(self):
        with self.assertRaises(ValueError):
            recommend_size(self.overshirt, 168, 62, fit_preference="baggy")


class RiskTests(unittest.TestCase):
    def setUp(self):
        self.garment = get_garment("cropped-denim-jacket")
        self.rec = recommend_size(self.garment, 168, 62, usual_size="M")

    def test_matching_size_lower_risk_than_mismatch(self):
        match = assess_return_risk(self.garment, self.rec,
                                   self.rec["recommended_size"])
        sizes = ["XS", "S", "M", "L", "XL", "XXL"]
        idx = sizes.index(self.rec["recommended_size"])
        other = sizes[min(idx + 2, 5)] if idx <= 3 else sizes[idx - 2]
        mismatch = assess_return_risk(self.garment, self.rec, other)
        self.assertLess(match["risk_score"], mismatch["risk_score"])

    def test_tryon_reduces_risk(self):
        without = assess_return_risk(self.garment, self.rec, "M")
        with_tryon = assess_return_risk(self.garment, self.rec, "M",
                                        tryon_done=True)
        self.assertLess(with_tryon["risk_score"], without["risk_score"])

    def test_swap_action_when_mismatched(self):
        sizes = ["XS", "S", "M", "L", "XL", "XXL"]
        idx = sizes.index(self.rec["recommended_size"])
        other = sizes[idx + 1] if idx < 5 else sizes[idx - 1]
        risk = assess_return_risk(self.garment, self.rec, other)
        self.assertIn("swap_size", [a["type"] for a in risk["actions"]])

    def test_score_bounds_and_band(self):
        risk = assess_return_risk(self.garment, self.rec, "XXL",
                                  delivery_days=21, bracket_history=3)
        self.assertTrue(2 <= risk["risk_score"] <= 95)
        self.assertIn(risk["band"], ("low", "medium", "high"))
        self.assertTrue(risk["factors"])


class DashboardTests(unittest.TestCase):
    def test_simulation_reduces_returns(self):
        result = simulate()
        self.assertTrue(result["synthetic"])
        self.assertLess(result["with_fitreturn"]["returns"],
                        result["baseline"]["returns"])
        self.assertGreater(result["monthly_saving_usd"], 0)
        self.assertGreater(result["co2_saved_kg_month"], 0)

    def test_zero_adoption_no_saving(self):
        result = simulate(tryon_adoption=0, size_guidance_adoption=0)
        self.assertEqual(result["avoided_returns"], 0)

    def test_invalid_lane_rejected(self):
        with self.assertRaises(ValueError):
            simulate(lane="teleport")


class FakeTransport:
    """Records requests and replays queued (status, payload) responses."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, method, url, headers, body, timeout):
        self.requests.append((method, url, headers, body))
        status, payload = self.responses.pop(0)
        return status, json.dumps(payload).encode()


class ClothsyAdapterTests(unittest.TestCase):
    def client(self, responses):
        transport = FakeTransport(responses)
        return ClothsyClient(api_key="test-key", transport=transport,
                             sleep=lambda _: None), transport

    def test_demo_mode_without_key(self):
        self.assertEqual(ClothsyClient(api_key="").mode, "demo")
        self.assertEqual(ClothsyClient(api_key="x").mode, "live")

    def test_upload_image_multipart(self):
        client, transport = self.client([(201, {"id": "img_abc"})])
        self.assertEqual(client.upload_image(JPEG), "img_abc")
        method, url, headers, body = transport.requests[0]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("/images"))
        self.assertEqual(headers["Authorization"], "Bearer test-key")
        self.assertIn(b'name="file"', body)
        self.assertIn(JPEG, body)

    def test_upload_rejects_wrong_format_and_oversize(self):
        client, _ = self.client([])
        with self.assertRaises(ClothsyError):
            client.upload_image(b"not an image", "image/jpeg")
        with self.assertRaises(ClothsyError):
            client.upload_image(JPEG + b"\x00" * (4 * 1024 * 1024))

    def test_create_tryon_body_and_idempotency(self):
        client, transport = self.client(
            [(202, {"id": "t1", "status": "pending"})])
        created = client.create_tryon(
            person_image_id="img_abc",
            garment_image_url="https://cdn.example.com/jacket.jpg",
            title="Cropped denim jacket", consent=True,
            idempotency_key="fitreturn-12345678")
        self.assertEqual(created["id"], "t1")
        _, url, headers, body = transport.requests[0]
        self.assertTrue(url.endswith("/tryons"))
        self.assertEqual(headers["Idempotency-Key"], "fitreturn-12345678")
        payload = json.loads(body)
        self.assertEqual(payload["personImageId"], "img_abc")
        self.assertEqual(payload["garmentImageUrl"],
                         "https://cdn.example.com/jacket.jpg")
        self.assertIs(payload["consent"], True)

    def test_consent_required(self):
        client, _ = self.client([])
        with self.assertRaises(ClothsyError) as ctx:
            client.create_tryon(person_image_id="i",
                                garment_image_id="g", consent=False)
        self.assertEqual(ctx.exception.code, "CONSENT_REQUIRED")

    def test_exactly_one_image_source(self):
        client, _ = self.client([])
        with self.assertRaises(ValueError):
            client.create_tryon(person_image_id="i",
                                person_image_url="https://x.example/a.jpg",
                                garment_image_id="g", consent=True)

    def test_non_https_garment_rejected(self):
        client, _ = self.client([])
        with self.assertRaises(ClothsyError):
            client.create_tryon(person_image_id="i",
                                garment_image_url="http://x.example/a.jpg",
                                consent=True)

    def test_error_code_mapped_to_friendly_message(self):
        client, _ = self.client(
            [(422, {"error": "nope", "code": "PERSON_PHOTO_REJECTED"})])
        with self.assertRaises(ClothsyError) as ctx:
            client.create_tryon(person_image_id="i", garment_image_id="g",
                                consent=True)
        self.assertIn("clear photo", str(ctx.exception))

    def test_retryable_error_retried_with_same_key(self):
        client, transport = self.client([
            (503, {"code": "UNAVAILABLE"}),
            (202, {"id": "t2", "status": "pending"})])
        created = client.create_tryon(
            person_image_id="i", garment_image_id="g", consent=True,
            idempotency_key="fitreturn-retry-1")
        self.assertEqual(created["id"], "t2")
        keys = [r[2]["Idempotency-Key"] for r in transport.requests]
        self.assertEqual(keys, ["fitreturn-retry-1"] * 2)

    def test_run_tryon_polls_until_success(self):
        client, _ = self.client([
            (202, {"id": "t3", "status": "pending"}),
            (200, {"id": "t3", "status": "pending", "resultUrl": None}),
            (200, {"id": "t3", "status": "success",
                   "resultUrl": "https://api.example/i/x"})])
        result = client.run_tryon(person_image_id="i",
                                  garment_image_id="g", consent=True)
        self.assertEqual(result["status"], "success")
        self.assertTrue(result["resultUrl"].startswith("https://"))

    def test_failed_tryon_surfaces_message(self):
        client, _ = self.client([
            (202, {"id": "t4", "status": "pending"}),
            (200, {"id": "t4", "status": "failed", "resultUrl": None,
                   "message": "credit returned"})])
        result = client.run_tryon(person_image_id="i",
                                  garment_image_id="g", consent=True)
        self.assertEqual(result["status"], "failed")


class DemoAndServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                         app_module.Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def get(self, path):
        with urllib.request.urlopen(
                f"http://127.0.0.1:{self.port}{path}") as res:
            return res.status, res.read().decode()

    def post(self, path, payload):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(request) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_demo_svg_is_labelled(self):
        svg = demo_svg(CATALOG[0], "M")
        self.assertIn("DEMO MODE", svg)
        self.assertIn("Not a real try-on", svg)

    def test_health_and_catalog(self):
        status, body = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertIn(json.loads(body)["mode"], ("demo", "live"))
        status, body = self.get("/api/catalog")
        self.assertEqual(len(json.loads(body)["garments"]), len(CATALOG))

    def test_index_served(self):
        status, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("FitReturn", body)
        self.assertIn("Never use photos of minors", body)

    def test_recommend_endpoint(self):
        status, data = self.post("/api/recommend", {
            "garment_id": "linen-overshirt", "height_cm": 168,
            "weight_kg": 62, "usual_size": "M", "selected_size": "S"})
        self.assertEqual(status, 200)
        self.assertIn("recommended_size", data["recommendation"])
        self.assertIn("risk_score", data["risk"])

    def test_recommend_rejects_unknown_garment(self):
        status, _ = self.post("/api/recommend", {
            "garment_id": "nope", "height_cm": 168, "weight_kg": 62})
        self.assertEqual(status, 400)

    def test_tryon_requires_consent(self):
        status, data = self.post("/api/tryon", {
            "garment_id": "linen-overshirt", "consent": False,
            "adult_confirmed": False})
        self.assertEqual(status, 403)
        self.assertIn("minors", data["error"])

    def test_tryon_demo_mode_labelled(self):
        if app_module.CLIENT.mode != "demo":
            self.skipTest("live key configured")
        status, data = self.post("/api/tryon", {
            "garment_id": "linen-overshirt", "consent": True,
            "adult_confirmed": True, "size": "M"})
        self.assertEqual(status, 200)
        self.assertTrue(data["demo"])
        self.assertIn("DEMO MODE", data["svg"])
        self.assertIsNone(data["resultUrl"])

    def test_dashboard_endpoint(self):
        status, body = self.get("/api/dashboard?orders=10000")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["synthetic"])


if __name__ == "__main__":
    unittest.main()
