# HackTheFashion Global'26 — submission pack (FitReturn)

Verified against the official pages on 2026-12-14:
<https://hackthefashion-global-26.devpost.com/> and `/rules`.

## Facts checked (with two official contradictions — read this)

- **Free, worldwide, individuals or teams**, age of majority where you
  live. No purchase necessary.
- **Track choice: Try-On Commerce** — the track text literally asks for
  "fit and size guidance that cuts returns", which is exactly FitReturn.
- **Must integrate the Clothsy AI try-on API.** Free key: fill the Google
  form linked on the Devpost page ("Get API access"); a key with 100
  try-ons is emailed within 96 hours. Keep it secret — never in browser
  code or a public repo.
- **Submit:** code repo URL, text description, screenshots, 1–3 minute
  public YouTube (preferred) or Vimeo video that **explains how you used
  the Clothsy API** and shows the project running, testing access
  (link/build + login if private), a team Representative. English only.
  Judges may not watch past 3 minutes.
- **Responsible images:** consent from every person pictured; no images
  of minors; nothing deceptive/explicit. FitReturn enforces an 18+ /
  own-photo / consent checkbox before any upload.
- **Deadline contradiction:** the rules say submission ends
  **Dec 31, 2026, 11:45 PM UTC** (= Jan 1, 2027 07:45 Beijing), while the
  Devpost event listing ends **Dec 31, 2026, 17:00 EST** (= Jan 1, 2027
  06:00 Beijing). The rules say rules prevail over other materials, but
  **prepare to submit before the earlier time: Jan 1, 2027 06:00
  Beijing** (i.e. finish on Dec 31 evening Beijing time).
- **Prize contradiction:** the homepage lists Winner $2,500 / 1st
  runner-up $2,000 / 2nd runner-up $500 ("$5,000 in prizes"), while the
  rules table lists 1st $5,000 / 2nd $3,000 / 3rd $2,000. Rules prevail
  per the rules themselves, but plan expectations on the smaller set.
- Judging: pass/fail on theme + Clothsy API use, then equally weighted
  Technological Implementation (depth of API use), Design, Potential
  Impact, Quality of Idea. Winners on/around Jan 31, 2027; prize winners
  must pass identity/eligibility checks and return forms within 10
  business days; taxes/transfer fees are the winner's.

## Devpost text description (paste-ready, English)

**Title:** FitReturn — Try-On That Cuts Returns

**Tagline:** Virtual try-on + size guidance + a return-risk check that
stops cross-border returns before checkout.

**Description:**

Cross-border fashion returns are brutal: a wrong size costs an
international parcel, weeks of exchange time, and often a marked-down
garment. FitReturn attacks the return before checkout, in the Try-On
Commerce track, with three reinforcing layers.

1. **See it on you — Clothsy AI try-on.** The shopper uploads their own
   photo (with an enforced 18+ / own-photo / consent confirmation; never
   minors) and sees the garment on themselves. Our server uploads the
   photo via `POST /images`, starts the try-on via `POST /tryons` with
   the product title, `consent: true` and a per-click Idempotency-Key
   (retries can never double-charge a credit), and relays polling of
   `GET /tryons/{id}` to the browser. The API key lives only in a server
   environment variable — it never reaches the browser or the repo.
   API error codes are mapped to shopper-safe messages, and retryable
   failures retry with backoff under the same idempotency key. Without
   a key the app runs in a clearly-labelled demo mode with a synthetic
   illustration — it never fakes a try-on result.
2. **Size guidance that understands fabric.** A transparent model scores
   every size on ease (garment minus body, adjusted for fabric stretch)
   against the garment's intended fit and the shopper's preference.
   Missing chest/waist measurements are estimated from height and
   weight, with an honest confidence score. Too-tight is penalised more
   than too-loose, because too-tight is the classic cross-border return.
3. **Return-risk score with actions.** An auditable additive score —
   category baseline, size mismatch, confidence, fabric rigidity,
   try-on completion, delivery time, bracketing history — becomes
   concrete pre-checkout actions: swap size, run the try-on, add a
   measurement, set expectations. It explicitly steers shoppers away
   from ordering two sizes, which doubles reverse-logistics cost.

A retailer dashboard (clearly-labelled synthetic simulation with
adjustable assumptions) shows the payoff: at 20,000 orders/month, 35%
try-on adoption and 55% size-guidance adoption, the model estimates the
return rate falling from 27% to 22.2% — 952 avoided returns, about
$23.8k/month of reverse-logistics savings and 6.5 tonnes of
return-shipment CO₂ avoided per month.

Built with the Python standard library only (server + single-page
frontend), 34 automated tests covering the sizing model, risk scoring,
the Clothsy adapter against a mock transport, and the HTTP endpoints.

**Built with:** Python, Clothsy AI try-on API, vanilla JS.

## Screenshot checklist

In `screenshots/` (rendered previews from the app's real computed
output; retake true browser screenshots once the live key is in —
especially one showing a real Clothsy try-on result):

- [ ] `01-shopper-flow.png` — catalogue + measurements (demo badge visible)
- [ ] `02-fit-verdict-and-tryon.png` — size verdict, risk meter, consent + try-on panel
- [ ] `03-retailer-dashboard.png` — synthetic simulation, labelled
- [ ] NEW after key arrives: live try-on result on your own photo
      (AI-generated label visible), and the mode badge reading LIVE

## Demo video script (1–3 minutes, target ~2:15)

Record your screen running the app locally (or the deployed testing
link). No third-party trademarks or copyrighted music. Public on
YouTube (preferred) or Vimeo.

- **0:00–0:15 Hook.** "A wrong size in cross-border fashion doesn't cost
  a bus ride — it costs an international parcel. FitReturn stops the
  return before checkout."
- **0:15–0:45 Size + risk.** Pick the cropped denim jacket, basket size
  S, height 168 / weight 62. Run the check: recommended M, return risk
  ~69/100 high, and *why* — size mismatch, rigid denim, 14-day delivery.
  "Every factor is shown. No black box."
- **0:45–1:35 Clothsy try-on (required API explanation).** Tick the
  consent box (say the 18+/own-photo/no-minors line out loud), upload
  your photo, run it. While it polls, narrate: "My server uploads the
  photo with POST /images, starts POST /tryons with the product title,
  consent true and an idempotency key so retries can't double-charge,
  then polls GET /tryons. The key lives only in a server environment
  variable — never in the browser." Show the result; point out the
  AI-generated label. Then swap the basket to M and show the risk drop.
- **1:35–2:00 Retailer view.** Dashboard sliders: "Synthetic simulation,
  assumptions on screen: 27% to 22.2% returns, ~952 avoided returns a
  month, ~$23.8k saved, 6.5 tonnes of CO₂."
- **2:00–2:15 Close.** "Try-on, sizing and risk in one checkout moment —
  that's FitReturn. Track: Try-On Commerce."

If the key hasn't arrived when you record, say so honestly on camera and
show demo mode — but a live try-on in the video is worth a lot for the
"depth of API use" criterion, so record after the key lands if at all
possible (form → key within 96 hours, so fill the form **now**).

## Your to-do list (only you can do these)

1. **Devpost:** log in / register, open the hackathon page, click
   **Join Hackathon** (solo team, you are the Representative).
2. **Clothsy key:** fill the "Get API access" Google form linked on the
   Devpost page. Key (100 try-ons) arrives by email within 96 hours —
   do this first, it is the long pole. Never paste the key into chat,
   the repo, or screenshots.
3. **Live smoke test:** `CLOTHSY_API_KEY=<key> python3 app.py`, paste a
   public HTTPS garment-photo URL in the UI (or set `garment_image_url`
   in `fitreturn/catalog.py`), run one real try-on on your own photo.
   Confirm the badge reads LIVE and a real result renders.
4. **Testing link:** deploy somewhere judges can open until judging ends
   (Jan 8, 2027) — any host that runs `python3 app.py` with the env var
   set (e.g. a small VPS / PaaS free tier). If you can't deploy, the
   repo + video still carry the submission, but a live link is
   explicitly requested. Keep the key only in the host's env settings.
5. **Screenshots:** retake in the browser, including one live try-on.
6. **Video:** record per script above, upload public to YouTube/Vimeo.
7. **Submit on Devpost** before **Jan 1, 2027 06:00 Beijing** (earlier of
   the two stated deadlines): repo URL, description above, screenshots,
   video link, testing link. Choose track **Try-On Commerce**.
