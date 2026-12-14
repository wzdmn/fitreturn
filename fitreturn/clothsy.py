"""Clothsy AI try-on API adapter (server-side only).

Implements the documented HTTP API (https://clothsyai.fabricvton.com/docs/api/):

* Base URL ``https://api.clothsyai.fabricvton.com/api/v1``
* Auth: ``Authorization: Bearer <key>`` — the key is read ONLY from the
  ``CLOTHSY_API_KEY`` environment variable on the server. It is never sent
  to the browser, never logged, and never written to a file.
* ``POST /images`` (multipart, field ``file``) uploads a JPEG/PNG <= 4 MB
  and returns ``{id, expiresAt}``; the id works for 24 hours.
* ``POST /tryons`` with an ``Idempotency-Key`` header and JSON body
  ``{personImageId|personImageUrl, garmentImageId|garmentImageUrl,
  title, consent: true}`` returns ``202 {id, status: "pending"}``.
* ``GET /tryons/{id}`` is polled every 2-3 s until ``status`` is
  ``success`` (with ``resultUrl``, valid 24 h) or ``failed`` (credit
  refunded automatically).
* Errors are JSON ``{error, code}``; we branch on ``code`` and map it to a
  shopper-safe message. Retryable codes (429/500/502/503) are retried with
  the SAME idempotency key so a retry can never double-charge a credit.

When no key is configured the adapter reports ``mode == "demo"`` and the
server returns a clearly-labelled synthetic illustration instead of
pretending a real try-on happened. Setting the env var is the only change
needed to go live.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid

DEFAULT_BASE_URL = "https://api.clothsyai.fabricvton.com/api/v1"
MAX_IMAGE_BYTES = 4 * 1024 * 1024
_IDEMPOTENCY_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")

FRIENDLY_MESSAGES = {
    "PERSON_PHOTO_REJECTED": "Please use a clear photo of just you, "
                             "facing the camera.",
    "IMAGE_REJECTED": "That image can't be used for a try-on. "
                      "Try a different photo.",
    "GARMENT_REJECTED": "This item isn't available for virtual try-on.",
    "IMAGE_TOO_LARGE": "Please use a JPEG or PNG under 4 MB.",
    "UNSUPPORTED_IMAGE": "Please use a JPEG or PNG under 4 MB.",
    "INVALID_IMAGE_URL": "The garment image URL must be a public HTTPS "
                         "link to a JPEG or PNG.",
    "IMAGE_DOWNLOAD_FAILED": "We couldn't fetch the garment image. "
                             "Check the URL returns the image directly.",
    "INVALID_IMAGE_ID": "That uploaded photo has expired — please "
                        "upload it again.",
    "CONSENT_REQUIRED": "Consent is required before a try-on can run.",
    "RATE_LIMITED": "Lots of people are trying things on. "
                    "Try again in a minute.",
    "INSUFFICIENT_CREDITS": "Virtual try-on is temporarily unavailable "
                            "(no credits left).",
    "INVALID_API_KEY": "Virtual try-on is not configured correctly "
                       "on the server.",
}
RETRYABLE_CODES = {"RATE_LIMITED", "INTERNAL_ERROR", "START_FAILED",
                   "UNAVAILABLE"}


class ClothsyError(Exception):
    def __init__(self, code, status=None, message=None):
        self.code = code or "UNKNOWN"
        self.status = status
        self.retryable = self.code in RETRYABLE_CODES or (status or 0) >= 500
        super().__init__(message or FRIENDLY_MESSAGES.get(
            self.code, "Virtual try-on isn't available right now. "
                       "Please try again later."))


def _urllib_transport(method, url, headers, body, timeout):
    request = urllib.request.Request(url, data=body, headers=headers,
                                     method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


class ClothsyClient:
    """Thin, testable adapter. ``transport`` is injectable for unit tests:
    ``transport(method, url, headers, body_bytes, timeout) ->
    (status, response_bytes)``."""

    def __init__(self, api_key=None, base_url=None, transport=None,
                 sleep=time.sleep, max_retries=2):
        self.api_key = api_key if api_key is not None else os.environ.get(
            "CLOTHSY_API_KEY", "")
        self.base_url = (base_url or os.environ.get(
            "CLOTHSY_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")
        self.transport = transport or _urllib_transport
        self.sleep = sleep
        self.max_retries = max_retries

    @property
    def mode(self):
        return "live" if self.api_key else "demo"

    # -- low level -----------------------------------------------------
    def _request(self, method, path, headers=None, body=None,
                 retry=False):
        all_headers = {"Authorization": f"Bearer {self.api_key}"}
        all_headers.update(headers or {})
        attempt = 0
        while True:
            status, raw = self.transport(
                method, self.base_url + path, all_headers, body, 60)
            try:
                payload = json.loads(raw.decode("utf-8")) if raw else {}
            except (ValueError, UnicodeDecodeError):
                payload = {}
            if status < 400:
                return status, payload
            error = ClothsyError(payload.get("code"), status)
            if retry and error.retryable and attempt < self.max_retries:
                attempt += 1
                self.sleep(min(2 ** attempt, 8))
                continue
            raise error

    # -- API operations -------------------------------------------------
    def upload_image(self, image_bytes, content_type="image/jpeg"):
        """POST /images — returns the uploaded image id (valid 24 h)."""
        validate_image(image_bytes, content_type)
        boundary = "fitreturn-" + uuid.uuid4().hex
        ext = "png" if content_type == "image/png" else "jpg"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; '
            f'filename="photo.{ext}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode() + image_bytes + f"\r\n--{boundary}--\r\n".encode()
        _, payload = self._request(
            "POST", "/images",
            {"Content-Type": f"multipart/form-data; boundary={boundary}"},
            body, retry=True)
        if not payload.get("id"):
            raise ClothsyError("INTERNAL_ERROR", 502)
        return payload["id"]

    def create_tryon(self, person_image_id=None, person_image_url=None,
                     garment_image_id=None, garment_image_url=None,
                     title="", consent=False, idempotency_key=None):
        """POST /tryons — returns {id, status}. Exactly one of id/url per
        image; consent must be True (adult, own photo, agreed)."""
        if consent is not True:
            raise ClothsyError("CONSENT_REQUIRED", 403)
        if bool(person_image_id) == bool(person_image_url):
            raise ValueError("give exactly one of person_image_id / "
                             "person_image_url")
        if bool(garment_image_id) == bool(garment_image_url):
            raise ValueError("give exactly one of garment_image_id / "
                             "garment_image_url")
        for url in (person_image_url, garment_image_url):
            if url and not url.startswith("https://"):
                raise ClothsyError("INVALID_IMAGE_URL", 400)
        key = idempotency_key or str(uuid.uuid4())
        if not _IDEMPOTENCY_RE.match(key):
            raise ValueError("idempotency_key must be 8-128 chars of "
                             "letters, digits, _ or -")
        body = {"consent": True, "title": (title or "")[:120]}
        if person_image_id:
            body["personImageId"] = person_image_id
        else:
            body["personImageUrl"] = person_image_url
        if garment_image_id:
            body["garmentImageId"] = garment_image_id
        else:
            body["garmentImageUrl"] = garment_image_url
        _, payload = self._request(
            "POST", "/tryons",
            {"Content-Type": "application/json",
             "Idempotency-Key": key},
            json.dumps(body).encode(), retry=True)
        if not payload.get("id"):
            raise ClothsyError("START_FAILED", 502)
        return {"id": payload["id"],
                "status": payload.get("status", "pending")}

    def get_tryon(self, tryon_id):
        """GET /tryons/{id} — {id, status, resultUrl, message?}."""
        _, payload = self._request("GET", f"/tryons/{tryon_id}",
                                   retry=True)
        return {
            "id": payload.get("id", tryon_id),
            "status": payload.get("status", "pending"),
            "resultUrl": payload.get("resultUrl"),
            "message": payload.get("message"),
        }

    def run_tryon(self, poll_interval=2.5, timeout_seconds=180, **kwargs):
        """Create + poll until success/failed or timeout."""
        created = self.create_tryon(**kwargs)
        waited = 0.0
        while True:
            result = self.get_tryon(created["id"])
            if result["status"] in ("success", "failed"):
                return result
            if waited >= timeout_seconds:
                raise ClothsyError(
                    "UNAVAILABLE", 503,
                    "The try-on is taking longer than usual. "
                    "Please try again.")
            self.sleep(poll_interval)
            waited += poll_interval


def validate_image(image_bytes, content_type):
    if content_type not in ("image/jpeg", "image/png"):
        raise ClothsyError("UNSUPPORTED_IMAGE", 400)
    if not image_bytes:
        raise ClothsyError("UNSUPPORTED_IMAGE", 400)
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ClothsyError("IMAGE_TOO_LARGE", 413)
    if content_type == "image/jpeg" and not image_bytes.startswith(b"\xff\xd8"):
        raise ClothsyError("UNSUPPORTED_IMAGE", 400)
    if content_type == "image/png" and not image_bytes.startswith(b"\x89PNG"):
        raise ClothsyError("UNSUPPORTED_IMAGE", 400)
