# FitReturn — Try-On That Cuts Returns

**HackTheFashion Global'26 · Track: Try-On Commerce**

Cross-border fashion has a returns problem: a wrong size doesn't cost a
bus ride, it costs an international parcel, weeks of exchange time, and
often a marked-down garment that never resells at full price. FitReturn
attacks the return *before checkout* with three layers that reinforce
each other:

1. **Virtual try-on (Clothsy AI API)** — the shopper sees the garment on
   their own photo, checking drape, length and colour.
2. **Size recommendation** — a transparent model over height/weight
   (chest/waist estimated when unknown, with a confidence score), the
   garment's intended fit, fabric stretch and length. Every size is
   scored and explained; too-tight is penalised more than too-loose,
   because too-tight is the classic cross-border return.
3. **Return-risk score + actions** — an auditable additive score
   (category baseline, size mismatch, confidence, fabric rigidity,
   try-on completion, delivery time, bracketing history) that turns
   into concrete pre-checkout actions: swap size, run the try-on, add a
   measurement, set expectations — and explicitly *not* "order two
   sizes", which doubles reverse-logistics cost.

Plus a **retailer dashboard**: a clearly-labelled synthetic simulation of
avoided returns, reverse-logistics savings (shipping + inspection +
restock + markdown + refund ops per return) and return-shipment CO₂,
with adjustable adoption assumptions.

![Shopper flow](screenshots/01-shopper-flow.png)
![Fit verdict and try-on](screenshots/02-fit-verdict-and-tryon.png)
![Retailer dashboard](screenshots/03-retailer-dashboard.png)

## Run it

Python 3.10+ standard library only — no dependencies.

```bash
python3 app.py            # http://127.0.0.1:8765  (demo mode)
```

### Demo mode vs live mode

Without an API key the app runs in **demo mode**: the full UX works, but
the try-on result is a clearly-labelled synthetic SVG illustration
("DEMO MODE — Not a real try-on") and the shopper's photo is never
uploaded. It never pretends to be a real try-on result.

To go live, set the key in the server environment — that is the only
change needed:

```bash
CLOTHSY_API_KEY=<your key> python3 app.py
```

Get a key for the hackathon via the form linked on the
[Devpost page](https://hackthefashion-global-26.devpost.com/)
(100 try-ons per team, emailed within 96 hours). **Never put the key in
browser code, a public repo, or a screenshot** — FitReturn reads it only
from the environment, on the server.

In live mode you also need a garment image: set `garment_image_url` per
product in `fitreturn/catalog.py` to your public HTTPS product photo, or
paste a garment image URL in the UI.

## How the Clothsy API is used

Adapter: [`fitreturn/clothsy.py`](fitreturn/clothsy.py), implementing the
[documented HTTP API](https://clothsyai.fabricvton.com/docs/api/):

- `POST /images` — multipart upload of the shopper's JPEG/PNG (≤ 4 MB,
  magic-byte validated) → image id valid 24 h.
- `POST /tryons` — JSON `{personImageId, garmentImageUrl, title,
  consent: true}` with a per-click `Idempotency-Key`, so retries can
  never double-charge a credit. The product title is always sent (it
  improves garment placement).
- `GET /tryons/{id}` — the browser polls *our* server every 2.5 s; our
  server polls Clothsy. `resultUrl` (valid 24 h) is shown with an
  "AI-generated" label.
- Errors branch on the API's `code` and map to shopper-safe messages
  (`PERSON_PHOTO_REJECTED`, `IMAGE_TOO_LARGE`, `RATE_LIMITED`, …);
  retryable codes (429/500/502/503) retry with backoff and the **same**
  idempotency key. A failed try-on refunds its credit automatically.
- Consent is enforced before anything is uploaded: the shopper must
  confirm they are 18+, it is their own photo, and they agree to
  processing. Photos of minors must never be used. The server rejects
  try-on requests without both confirmations, in demo mode too.

The browser only ever talks to this server's `/api/*` endpoints; the key
never leaves the server process.

## API

| Endpoint | What |
| --- | --- |
| `GET /api/health` | `{ok, mode: "demo"\|"live"}` |
| `GET /api/catalog` | demo garments with size charts |
| `POST /api/recommend` | size recommendation + return-risk assessment |
| `POST /api/tryon` | start try-on (202 + id in live mode; labelled demo SVG otherwise) |
| `GET /api/tryon/<id>` | poll try-on status |
| `GET /api/dashboard` / `POST /api/simulate` | synthetic retailer simulation |

## Tests

```bash
python3 -m unittest discover -s tests -v
```

34 tests: sizing model, risk scoring, dashboard simulation, Clothsy
adapter against a mock transport (upload format, idempotency, consent,
error mapping, retry-with-same-key, polling), and server endpoints
(including consent rejection and demo-mode labelling).

## Honest limitations

- Catalogue, size charts, baseline return rates and dashboard figures
  are **synthetic demo data**, labelled as such in the UI. The models
  are transparent and adjustable so a retailer can drop in real numbers.
- Body-measurement estimation from height/weight is an approximation;
  the confidence score says so, and real measurements raise it.
- Live try-on needs a Clothsy key and a public HTTPS garment image.

## Layout

```
app.py                  stdlib HTTP server + /api endpoints
fitreturn/catalog.py    demo garments + size charts
fitreturn/sizing.py     size recommendation model
fitreturn/risk.py       return-risk score + actions
fitreturn/clothsy.py    Clothsy API adapter (server-side, env key)
fitreturn/dashboard.py  synthetic retailer simulation
fitreturn/demo.py       labelled demo-mode illustration
static/index.html       single-page frontend
tests/                  34 unit/integration tests
screenshots/            rendered previews from real computed output
```

MIT licensed.
