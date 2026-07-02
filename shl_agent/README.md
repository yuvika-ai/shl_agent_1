# SHL Conversational Assessment Recommender — run & deploy

You have a hard deadline tonight (9 PM). Follow this in order. Total time if
nothing breaks: ~30-40 min, most of it the scrape.

## 0. Get a Groq API key (2 min)

console.groq.com → API Keys → create one. Free tier, plenty for this.
You already know this flow from your NL-to-SQL engine.

## 1. Install deps locally

```bash
cd shl_agent
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Scrape the catalog (run once, ~5-10 min)

```bash
cd scraper
python scrape_catalog.py --out ../data/catalog.json
python validate_catalog.py ../data/catalog.json
```

**Check the validate_catalog.py output before moving on.** SHL's DOM shifts
sometimes — if you see >30% missing descriptions or a suspiciously low
entry count, open one product page in a browser, inspect the actual HTML
around the "Test Type:" badges, and fix the CSS selectors in
`parse_listing_page` / `parse_detail_page` in `scrape_catalog.py`. The rest
of the pipeline (retrieval, agent, API) doesn't need to change — it just
reads whatever `catalog.json` ends up containing.

If pagination undercounts (site changes `start=` increments or page size),
bump `--max-pages` or adjust `page_size` in `scrape_all`.

## 3. Run locally

```bash
cd ../app
export GROQ_API_KEY=sk-...        # Windows: set GROQ_API_KEY=sk-...
uvicorn main:app --reload --port 8000
```

Test:

```bash
curl http://localhost:8000/health

curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"I need an assessment"}]}'
```

First call should ask a clarifying question, not recommend anything.

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"messages":[
        {"role":"user","content":"Hiring a mid-level Java developer who works closely with stakeholders"},
        {"role":"assistant","content":"Got it — what seniority level, roughly?"},
        {"role":"user","content":"About 4 years experience"}
      ]}'
```

This one should return a shortlist (1-10 items, real names/urls from your catalog.json).

## 4. Test against the provided conversation traces

Download the traces zip from the assignment (the "10 public conversation
traces" link), unzip into `shl_agent/traces/`, then look at one file to see
its exact schema before writing the runner — the assignment doesn't pin
down the trace JSON shape, so `test_traces.py` below is a starting
skeleton, not a guaranteed match. Adjust field names to whatever the real
files use.

```python
# test_traces.py — adapt field names after inspecting one trace file
import json, glob, requests

for path in glob.glob("traces/*.json"):
    trace = json.load(open(path))
    persona_facts = trace.get("facts") or trace.get("persona", {})
    expected = trace.get("expected_shortlist") or trace.get("expected", [])
    print(f"\n=== {path} ===")
    print("facts:", persona_facts)
    print("expected:", expected)
    # Manually drive a few turns against localhost:8000/chat and eyeball
    # whether expected assessment names show up in recommendations.
```

Read all 10 traces before you trust your agent — this is called out
explicitly in the assignment as something people skip.

## 5. Deploy (public URL required)

Fastest free options that just need your Dockerfile:

**Render.com** (recommended, simplest):
1. Push this folder to a GitHub repo.
2. Render → New → Web Service → connect repo.
3. Environment: Docker (auto-detects `Dockerfile`).
4. Add env var `GROQ_API_KEY`.
5. Deploy. First request after idle can take up to the 2-min cold-start
   grace period the assignment mentions — that's expected on free tiers.

**Hugging Face Spaces** (Docker SDK) is also quick if you already have an
HF account: New Space → Docker → push this folder, add `GROQ_API_KEY` as a
secret.

**Railway / Fly.io** work the same way (Dockerfile auto-detect + one env var).

After deploy, re-run the two curl tests from step 3 against your public URL
before you submit — the assignment is explicit that inaccessible links get
your submission skipped.

## 6. Submit

Form needs: public API URL + a ≤2-page approach doc (see `approach.md` —
fill in the blanks about what didn't work once you've actually run the
scraper and seen real data).
