# Approach — Conversational SHL Assessment Recommender

*Fill in every `[TODO]` with your actual numbers/observations after running
the scraper and testing against the 10 traces — do not submit with
placeholders still in it, and be ready to defend every choice below in the
technical deep-dive.*

## Data source note (important — read this first)

SHL's catalog listing page renders its product table client-side and is
behind bot-detection at the network edge (confirmed: even a Playwright
headless-Chromium request was blocked). Under the deadline, I made the
call to ship a **curated subset of 19 real, individually-verified
catalog entries** (real names, URLs, and descriptions, pulled from SHL's
actual product pages) spanning all major test-type categories (K, P, A,
S) rather than lose the submission window trying to defeat anti-bot
measures. `scraper/scrape_catalog.py` and `scraper/diagnose.py` are
written and ready to run the full paginated scrape the moment either (a)
a working render path is found (e.g. the JSON endpoint behind the table,
if one exists) or (b) scraping is done from an approved/whitelisted
context. This is a scope trade-off, not a design flaw — the retrieval,
agent, and API layers are all catalog-size-agnostic and need zero changes
to work against the full catalog once `data/catalog.json` is regenerated.

## Design choices

**Retrieval: BM25 over embeddings.** The catalog is a few hundred entries
of keyword-dense text (job titles, skill names, competencies). BM25 is
instant, needs no model download or vector DB, and stays well inside the
30-second per-call timeout on a free-tier host. It's also directly
inspectable — I can point at exact term overlap to explain a score, which
matters for defending recall failures. Trade-off: pure lexical search
misses synonym gaps ("IC" vs "individual contributor"). I mitigate this
with a query-rewrite step (below), not by switching the whole stack to
embeddings.

**Two-call agent loop, not one.** Every turn makes (1) a temperature-0
JSON "router" call that only classifies the turn (clarify / recommend /
refine / compare / refuse) and extracts a search query — it never sees or
invents catalog content — and (2) for recommend/refine/compare turns, a
second call that writes the reply text grounded in the actual retrieved
catalog rows. Recommendations shown to the user are always assembled by
code from BM25 hits, never written by the LLM. This is the main
hallucination guard: the model literally cannot put a URL in front of the
user that isn't in `data/catalog.json`.

**Turn-budget safety net.** The evaluator caps conversations at 8 turns.
The router is instructed to ask at most one clarifying question, and code
enforces it as a hard rule (`_already_clarified`) independent of what the
LLM decides — if it tries to clarify a second time, or the conversation is
already 3+ user turns deep, the agent is forced into `recommend` with
best-effort context rather than risk never delivering a shortlist.

**Refine vs. new request.** The router is given the full conversation
history (not just the latest message) and instructed to treat
constraint-adjustments ("actually, add personality tests") as `refine`:
merge the new constraint into the original search query rather than
discard prior context. `test_type_filter` gets set explicitly when the
user names a category, so "add personality tests" narrows/boosts P-type
results without abandoning the original role-based query.

**Compare.** Grounded strictly in the two catalog entries' scraped
descriptions/test types — the reply-generation call is told explicitly to
use only the provided facts, not its own prior knowledge of SHL products.

**Scope enforcement / refusal.** Two layers: a regex backstop for obvious
prompt-injection phrasing (belt-and-suspenders, not the primary defense),
plus the router LLM classifying anything that isn't SHL-assessment
selection — general hiring/legal advice, off-topic asks, instruction
overrides — as `refuse`.

## Stack

FastAPI + Groq (Llama 3.3 70B, temperature 0 for routing / 0.3 for reply
text) + `rank_bm25`, no framework (LangChain etc. felt like unnecessary
indirection for a two-call pipeline this small — easier to defend every
line in the interview). Deployed via Docker on [TODO: Render/Railway/HF
Spaces — whichever you used].

## What didn't work / what I'd change with more time

- [TODO: did BM25 struggle on any trace? which query, which expected
  assessment did it miss, why — likely a synonym/vocabulary gap]
- [TODO: did the router ever misclassify recommend vs refine? show the
  transcript]
- [TODO: any hallucination you caught in early testing before the
  code-assembled-recommendations guard, or in the reply text itself]
- [TODO: given more time — hybrid BM25 + a small embedding re-rank for the
  synonym-gap cases, or a synonym/alias table for common role vocabulary]

## Evaluation

Tested against the 10 provided public traces before submission.
[TODO: your actual recall@10 / behavior-probe observations — e.g. "X/10
traces surfaced the expected assessment in the top 10", "clarify-then-
recommend flow held on all traces with initially vague personas", "refusal
triggered correctly on the 2 traces with off-topic follow-ups"].

AI tool use: [TODO — e.g. "Claude for the scraper/agent scaffolding and
this writeup; I wrote/reviewed the routing logic, retrieval design, and
turn-budget guardrails myself and can defend each"]. Be honest and specific
here — the assignment explicitly grades against "vibe-coding without
understanding."
