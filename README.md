# Elden Path — an Elden Ring lore & guide chatbot (RAG)

A retrieval-augmented chatbot that answers questions about **Elden Ring** and the **Shadow of the Erdtree** DLC — lore, boss strategies, item locations, questlines, weapon stats, and "how many / which is the best" relational queries — answered from the community wiki rather than the model's memory.

> **Live demo:** [eldenpath.seifdouida.me](https://eldenpath.seifdouida.me)

Ask it *"How do I access the DLC?"*, *"What is the heaviest armor set?"*, *"Give me the stats of the Bloodhound's Fang"*, *"Who is Radahn?"*, or even *"How many weapons are there?"* — and it answers from the wiki, with the item or boss pictures shown above the answer.

---

## Features

- **Answers from the wiki only** — the answer prompt allows only facts from the retrieved wiki passages and tells the model to name what's missing rather than guess. Answers aren't graded automatically yet (see [Evaluation runs](#evaluation-runs)).
- **Relational & counting queries** — *"how many talismans"*, *"heaviest armor"*, *"cheapest sorcery"*, *"weapons that scale with Dex"*, *"the 9 legendary armaments"*. These skip vector search: counts, lists and rankings are built from structured fields stored with every passage (weapon type, scaling, weight, FP cost, DLC), so a count is exact for what the corpus holds.
- **Typo & phonetic tolerance** — *"Melania"* → Malenia, *"rikard"* → Rykard, *"bloodhound fang"* → Bloodhound's Fang, via a fuzzy + phonetic (Metaphone) entity resolver over 4,872 names from the wiki. When several names fit, the router picks one.
- **Two voices** — **Scholar** (the default: clear and practical) and **Cryptic** (atmospheric lore telling that connects the wiki's fragments, without roleplay), switchable for each question. Both take their facts only from the retrieved passages.
- **Multi-turn follow-ups** — *"How do I reach Rykard?"* → *"What does he drop?"* resolves the referent from conversation history.
- **Auto-displayed images** — the relevant item/boss/location art is selected and shown with each answer.
- **Streaming responses** — token streaming over SSE with a typewriter reveal.
- **Stays on Elden Ring** — greetings and small talk get a short reply that points back to the game; questions go through retrieval and are answered from what it finds. When retrieval finds nothing, a fixed reply asks for a specific boss, item, place or NPC instead of letting the model guess.
- **Desktop and phone** — the first screen offers example questions; on a phone the chat list slides in from the side; deleting a chat asks first.
- **Private history, no sign-in** — each browser gets a random anonymous ID and sees only its own conversations.
- **Abuse & quota protection** — per-IP rate limits, a global daily question budget that survives restarts (it protects the free LLM quota), and a kill switch; refusals happen before anything is saved.

---

## How it works

```
Question
   │
   ▼
┌─────────────┐   Gemini Flash-Lite (structured JSON): intent · entities · query
│   Router    │   rewrite · relational facets · tone. Then an INDEX-BASED entity
└─────────────┘   disambiguation on Google's Decisions API (picks a numbered candidate).
   │
   ▼
┌─────────────┐   Fuzzy + phonetic (Metaphone) match against a wiki gazetteer,
│  Resolver   │   so misspelled/aliased names snap to the canonical entity.
└─────────────┘
   │
   ▼
┌─────────────┐   bge bi-encoder vector search over Qdrant: one search with the
│  Retriever  │   router's filters + a small additive boost, one without them
└─────────────┘   (40 passages each). Google's decision model keeps the passages
   │              that answer the question, best first (2 s limit; past it, the
   │              boost order). For relational/enumeration/superlative queries,
   │              a precise roster is built from Qdrant metadata.
   ▼
┌─────────────┐   Gemini streams the answer grounded ONLY in retrieved context,
│  Generator  │   in the chosen tone. Sources + images assembled from metadata.
└─────────────┘
```

**Design choices worth calling out**

- **The reranker is a yes/no question.** A cross-encoder was tried first and dropped: it over-weighted vocabulary overlap. Measured on graded passages it did beat production (H3), so M7a tested rerankers again. The served one asks Google's decision model, for each of the 80 candidates, whether the passage answers the question; on 36 held-out questions it raised nDCG@8 from 0.56 to 0.77 (rule set before the run: [`preregistration-v6.md`](backend/eval/preregistration-v6.md), [findings](backend/eval/runs/20261216-1141_m7a_holdout_dm/findings.md)). If that model reaches its free limit, is retired or fails, a second decision model with its own limit ranks the question. If neither answers within 2 s, the question keeps the boost order.
- **Index-based entity disambiguation.** When candidates are ambiguous, the LLM picks a *numbered* option and we map the index back to the exact string — so it's structurally impossible to paraphrase an entity name.
- **Facets baked into the payload.** Weapon/armor/spell stat cards are parsed into flat, indexed facets so relational filtering and superlatives are exact.

---

## Tech stack

| Layer | Tech |
|---|---|
| **Backend** | Python 3.12 · FastAPI · LangChain · Uvicorn (SSE streaming) |
| **Frontend** | Next.js 16 · React 19 · TypeScript · Tailwind CSS 4 · TanStack Query |
| **Vector DB** | Qdrant (768-dim, cosine; HNSW + payload indexes) |
| **Embeddings** | `BAAI/bge-base-en-v1.5` (768-dim), query-prefixed · corpus embedded with sentence-transformers on GPU · queries embedded with **ONNX Runtime** (no torch in the server), parity-tested against the torch vectors |
| **LLM** | Google **Gemini Flash-Lite** first, then other Gemini and Gemma 4 models (free tier); **Gemini Decision 1** for entity disambiguation |
| **Persistence** | Postgres (conversation history + the daily question budget) |
| **Deploy** | Frontend → Vercel · Backend, Qdrant and Postgres → one Oracle Cloud VM (arm64) behind Caddy, from CI-built images; backups, restore drill, uptime + canary checks — see the [operations runbook](deploy/README.md) |
| **Corpus** | Fextralife Elden Ring wiki (base game + Shadow of the Erdtree) — 39,473 passages from 4,452 pages, scraped 10 July 2026 |

### The LLM tier chain

```
answers:  gemini-3.5-flash-lite ─▶ 3.1-flash-lite ─▶ 2.5-flash-lite ─▶ 2.5-flash ─▶ gemma-4-26b ─▶ gemma-4-31b
router:   gemini-3.5-flash-lite ─▶ 3.1-flash-lite ─▶ 2.5-flash-lite ─▶ gemma-4-26b ─▶ gemma-4-31b
pick:     gemini-decision-1 ─▶ the router chain
```

- All tiers are Google models on **AI Studio's free tier**. The order comes from a probe of
  every free model through the app's own code: on 2026-12-01 the Flash-Lite models answered
  every call in about 1 s while both Gemma 4 models returned "high demand" on every call.
- A model that fails is **skipped for a while** instead of being retried on every request:
  a minute after "high demand" or a timeout, until midnight Pacific when its daily quota is
  used up, an hour when Google answers 404 (the model was retired or renamed). Each call has a
  deadline, and an answer only switches model before its first word.
- A **retired model** stays listed in `/health` (`llm_gone`) until it answers again; the
  twice-daily uptime check then opens a GitHub issue with the models Google offers that aren't
  configured, so the list gets updated instead of silently shrinking.
- **Gemini Decision 1** picks which wiki entity a name means (a numbered choice, ~0.3 s,
  half the time of an LLM call); the router LLMs take over if it fails.
- Orders and deadlines are environment settings (`GEN_TIER_ORDER`, `ROUTER_TIER_ORDER`,
  `ROUTER_DEADLINE_S`, `GEN_FIRST_TOKEN_S`…; see `.env.example`).

---

## How it's checked

### Tests

1,011 tests run in CI ([`ci.yml`](.github/workflows/ci.yml)) on every push and pull request.
Counted on 2026-12-23:

| Suite | Tests | What it covers |
|---|---|---|
| Backend unit | 923 | router guards, entity resolver, retriever filters, LLM fallback chain, API limits and identity, SSE events, eval metrics, the corpus build. No network, GPU, LLM or Qdrant. |
| Backend integration | 28 | retrieval, and loading a corpus build into a new collection behind an alias, against a real Qdrant; the daily budget and retention against a real Postgres |
| Server without torch | 26 | the API imports without the data-pipeline libraries; ONNX query vectors match committed PyTorch reference vectors |
| Frontend unit (Vitest) | 18 | the SSE parser, the visitor id, error messages |
| Frontend end-to-end (Playwright) | 16 | the chat UI against a mocked backend, on a desktop and a phone-sized screen: streaming, errors, tone, limits, the first screen, deleting a chat, images |

### Testing the tests

A test suite proves little until it fails when it should. On 2026-12-02 each rule below was
broken on purpose in a scratch copy, the whole unit suite was run, and the break was reverted.
**11 of 11 were caught** (the suite was green before and after):

| Rule broken | Tests that failed | For example |
|---|---|---|
| Phonetic name matching removed ("Melania" → Malenia) | 1 | `test_phonetic_typo_melania_reaches_malenia` |
| A resolved entity no longer forces retrieval | 1 | `test_grounding_guard_forces_retrieval_when_an_entity_resolves` |
| Entity disambiguation ignores the index the model picked | 4 | `test_call2_index_maps_back_to_the_exact_candidate_string` |
| The router's category guess always used as a hard filter | 3 | `test_category_is_dropped_when_an_entity_is_resolved` |
| The passage-type guess always used as a hard filter | 2 | `test_chunk_type_is_a_hard_filter_only_for_dialogue` |
| A filter no passage carries (`strong_vs`) allowed again | 1 | `test_clean_facets_drops_strong_vs_which_no_chunk_carries` |
| Empty match lists sent to Qdrant (it panics on them) | 2 | `test_empty_values_never_produce_a_condition` |
| A rate limit (429) no longer falls back to the next model | 6 | `test_a_daily_quota_blocks_the_tier_until_midnight_pacific` |
| A bad request (400) falls back instead of failing | 2 | `test_wrapped_client_errors_never_fall_back` |
| A retired model (404) no longer falls back | 6 | `test_a_retired_model_falls_over_and_is_listed_as_gone` |
| A failed question drops the stream instead of showing an error | 1 | `test_conversation_pipeline_failure_sends_error_and_logs_it` |

### Query embedder parity

The corpus was embedded with PyTorch (sentence-transformers, GPU). The server embeds queries
with ONNX Runtime and has no PyTorch at all. Before the switch, the pass rules were written down:

| Check | Rule (set before the run) | Result (2026-11-30) |
|---|---|---|
| Query vectors, 131 questions | cosine ≥ 0.999 to the PyTorch vector | min 0.99999988 (1 − 1.2 × 10⁻⁷) |
| Stored passage vectors, 200 passages | cosine ≥ 0.999 to the vector in Qdrant | min 0.99999988 |
| Top-8 search results, 131 questions | identical, except swaps between exactly tied scores | 97 identical, 34 tie-only swaps, 0 failures |

All 34 tie-only swaps involve duplicate passages with identical text and score, whose order
flips on 10⁻⁷ noise (a deduplication item for the next re-chunk). Report:
[`backend/eval/parity/`](backend/eval/parity/). CI re-checks the cosine rule on 20 reference
queries ([`test_embedder_golden.py`](tests/serving/test_embedder_golden.py)).

### Server image

Moving query embedding from PyTorch to ONNX Runtime, measured on local builds of both commits
(2026-12-01):

| | Before (PyTorch) | After (ONNX Runtime) |
|---|---|---|
| Image size | 10.5 GB | 1.34 GB |
| Python environment | 5.0 GB, of which 2.7 GB CUDA libraries and 556 MB Triton, unusable on a CPU server | 404 MB, plus the 417 MB model |
| Idle memory | 644 MiB | 730 MiB |
| Startup to ready | about 22 s | about 22 s |

Memory did not improve: ONNX Runtime's CPU session takes about 620 MB for the fp32 model. The
gains are the image size, no CUDA or PyTorch, and native arm64 packages for the Oracle VM.

### Evaluation runs

[`backend/eval/`](backend/eval/) runs a frozen question set through the production pipeline,
one question at a time, and commits every run ([`runs/`](backend/eval/runs/),
[`ledger.jsonl`](backend/eval/ledger.jsonl)). These runs score retrieval at page level: a
retrieved passage counts when its page title names the expected entity. Section-level graded
scoring is below.

### Retrieval evaluation

Does retrieval hand the answer model the passages that hold the answer? The rules were
committed before any relevance label or score existed:
[`preregistration-v2.md`](backend/eval/preregistration-v2.md), amended by
[`preregistration-v3.md`](backend/eval/preregistration-v3.md). The saved router decisions,
ranked lists, labels and the full report are committed in [`backend/eval/`](backend/eval/)
([report](backend/eval/runs/20261203-1652_baseline/report.md)).

- **Questions:** 144 ([`sets/v2.json`](backend/eval/sets/v2.json)), about 2/3 `dev` and 1/3
  `test`. Rules are judged on the 84 `dev` questions whose answer lives in passages.
- **Setups**, all replaying the same saved router decision: `vector` (the question as typed,
  vector search only), `filters` (the router's rewritten question and production filters),
  `boost` (production retrieval as served) and `rerank` (`filters` re-scored by a cross-encoder
  that exists only in the evaluation). Each also runs with hand-checked routing, which prices
  the router's mistakes.
- **Labels:** every wiki section any setup ranked in its top 20 (3,950 across 139 questions;
  identical sections count once) was graded by `gemini-3.5-flash-lite` with a fixed rubric:
  2 = contains the answer, 1 = useful background, 0 = not useful. Re-grading a random 10% in a
  new order agreed at kappa 0.79.

| Rule (set before the run) | Measured | Result |
|---|---|---|
| G: the grader can be trusted | kappa (quadratic) between the grader and blind hand grades; 300 passages audited in two batches, the verdict uses the second (100). The first 200 alone: 0.59 ([v3](backend/eval/preregistration-v3.md)) | 0.62 [0.54, 0.70] on all 300; second batch 0.71 [0.57, 0.82]: **pass** |
| H1: filters earn their place | `filters − vector`; pass if the lower bound is above 0 | +0.078 [+0.023, +0.135]: **pass** |
| H2: the additive boost | `boost − filters`; helps, hurts, harmless (lower bound above −0.02) or inconclusive | −0.002 [−0.029, +0.029]: **inconclusive** |
| H3: no neural reranker | `rerank − boost`; a lower bound above 0 reopens the decision | +0.067 [+0.029, +0.106]: **reopened** |

H1 to H3 compare nDCG@8 on `dev` with the router's actual decisions. Brackets are 95%
bootstrap intervals over questions (10,000 resamples, paired for differences). H3 reopened the
decision not to serve a reranker; M7a now serves one ([below](#search-with-a-reranker-m7a)).

| Setup (`dev`, actual routing) | nDCG@8 | Recall@8 | MRR@8 |
|---|---|---|---|
| `vector` | 0.498 [0.440, 0.555] | 0.497 | 0.630 |
| `filters` | 0.577 [0.526, 0.625] | 0.542 | 0.798 |
| `boost` (production) | 0.575 [0.528, 0.621] | 0.528 | 0.785 |
| `rerank` | 0.642 [0.593, 0.689] | 0.607 | 0.797 |

Recall and MRR intervals are in the report. Using hand-checked routing instead of the router's
own changes the production setup's nDCG@8 by −0.002 [−0.033, +0.027]: on `dev`, the router's
mistakes cost no measurable retrieval quality (on these 84 questions it picks the right intent
for 91% and the right entity for 85%). On the 42 held-out `test` questions the production setup scores
nDCG@8 0.563 [0.493, 0.630] and Recall@8 0.470 [0.390, 0.552]. 3 `dev` questions had no answer
anywhere in the pool and are left out of Recall and MRR (one also out of nDCG); the report
lists them as corpus gaps.

Notes on the run (details in v3):

- The router was recorded on `gemini-3.5-flash-lite` alone (production's first model), with a
  20 s deadline and failed calls retried after 65 s. An earlier recording ran while Gemini was
  degraded, errored on 88 of 144 questions and is kept as a void record
  ([`routing/20261203-1519/`](backend/eval/routing/20261203-1519/)).
- `vector` and `filters` were ranked through the retriever's no-boost path, which fetches 20
  passages and then drops duplicates (`boost` and `rerank` fetch 40 first), so many of their
  lists are shorter than 20 and the label pool is a little smaller than planned. In the main
  comparison two `filters` lists hold 7 passages instead of 8; even if each missing slot held
  the best possible passage, no verdict changes. The next run fetches 40 for every setup.
- The grader's reply parser accepts a list-shaped reply, and a batch that fails twice is split
  in half and graded again. The prompt did not change.
- Grading ran on a separate Google project's key, so it never used the live site's quota.
- To re-score from the committed files, from `backend/`:
  `uv run python -m eval.score --run eval/runs/20261203-1652_baseline` (no LLM or Qdrant
  needed). It refuses to run if either pre-registration file is uncommitted or modified.
- Manifest hashes are taken over LF line endings, so they match on any checkout. The older
  M3c ledger hashed `sets/v1.json` as raw CRLF bytes and matches only a Windows checkout.

### Search with a reranker (M7a)

M7a widened the candidate pool (the filtered search plus an unfiltered one, 40 each) and ranked
it with a reranker. The rule and the held-out set were committed before the run
([`preregistration-v6.md`](backend/eval/preregistration-v6.md),
[`sets/holdout1.json`](backend/eval/sets/holdout1.json), 40 questions written for it, never
used for tuning).

| Measured (held-out, 36 questions with an answer in the pool) | Before | After | Difference |
|---|---|---|---|
| nDCG@8 | 0.564 | 0.769 | +0.206 [+0.139, +0.271] |
| Recall@8 | 0.262 | 0.441 | +0.179 [+0.111, +0.249] |

The 42 `test` questions of v2 moved the same way (nDCG@8 +0.290 [+0.222, +0.358]). The grader's
labels were checked against 100 blind hand grades. The hand grades raised 34 and lowered none,
so the grader is the stricter of the two; corrected for that difference, the gain stays
(+0.199 [+0.124, +0.275]). Answer level, on the 67 questions of `sets/v1.json`
([gate 5](backend/eval/runs/20261220-1316_m7a-rerank/gate5.md)): 8 answers better, 4 worse,
the rest the same; median time to the full answer 3.1 s → 3.4 s.

Google later released a second decision model. On the same 162 questions, under a rule committed
before the run ([`preregistration-v7.md`](backend/eval/preregistration-v7.md)), the two were too
close to call (nDCG@8 0.729 against 0.718,
[findings](backend/eval/runs/20261223-2249_m7b_swap/findings.md)). The first model stays, and the
second is its backup.

---

## Run it locally

You need **[uv](https://docs.astral.sh/uv/)** (Python), **Node 20.9+**, **Docker** (for Qdrant + Postgres), and a **free [Google AI Studio API key](https://aistudio.google.com/apikey)** (for Gemini and Gemma).

### 1. Clone & configure

```bash
git clone https://github.com/Seif-Douida/Elden-Lore.git
cd Elden-Lore
cp .env.example .env      # then fill in GOOGLE_API_KEY (minimum)
uv sync --no-default-groups   # the app only (about 230 MB)
```

Plain `uv sync` also installs the offline data pipeline (torch with CUDA, spaCy…), several GB you
only need to rebuild the corpus. The `--no-sync` in the commands below stops `uv run` from
installing it anyway.

### 2. Start Qdrant + Postgres, create the schema

```bash
docker compose up -d                  # Qdrant on 6333, Postgres on 127.0.0.1:5433
cd backend && uv run --no-sync alembic upgrade head && cd ..
```

### 3. Load the corpus

The corpus is built offline ([`data_pipeline/build_corpus.py`](data_pipeline/build_corpus.py))
from a local copy of the wiki's pages that this repository does not include, then embedded on a
GPU. To run the app, restore the prebuilt Qdrant snapshot instead. Download
`elden_ring_m7a_20261220.snapshot` (236 MB; the download link will be added here soon),
check that its SHA-256 matches the one in [`deploy/corpus.json`](deploy/corpus.json), then upload
it into your local Qdrant:

```bash
sha256sum elden_ring_m7a_20261220.snapshot   # macOS: shasum -a 256 · PowerShell: Get-FileHash
curl -X POST "http://localhost:6333/collections/elden_ring/snapshots/upload?priority=snapshot" \
  -H "Content-Type: multipart/form-data" \
  -F "snapshot=@elden_ring_m7a_20261220.snapshot"
```

In Windows PowerShell, type `curl.exe` (plain `curl` is a different command there) and put the
command on one line.

> The **backend** downloads a pinned ~436 MB ONNX export of `bge-base` on first run to embed *your queries* — this is automatic and runs fine on CPU (no torch needed).

### 4. Start the backend (port 3000)

```bash
cd backend
uv run --no-sync uvicorn api.main:app --reload --port 3000
```

### 5. Start the frontend (port 3001)

```bash
cd frontend
npm install
npm run dev -- -p 3001
```

Open **http://localhost:3001** and ask away. The site calls the API at `http://localhost:3000` by
default; to use another address, set `NEXT_PUBLIC_API_URL` in `frontend/.env.local`.

---

## Project structure

```
backend/
  api/    FastAPI app · routers · config · auth (visitor id) · limits · db
  core/   router · entity_resolver · retriever · embedder (ONNX) · llm · fallback · decisions
          pipeline · generate · prompts
  eval/   frozen question set · committed runs + ledger · embedder parity report
data_pipeline/
  build_corpus.py · corpus/ (inventory · parse · chunk · embed · load)   (offline corpus build)
deploy/
  compose stack · Caddy · host scripts · canary  (production, see deploy/README.md)
frontend/
  app · components (ChatView, FirstScreen, Header, Message, Sidebar, VoiceToggle)
  lib (SSE + typewriter) · e2e (Playwright)
tests/
  unit · integration (real Qdrant + Postgres) · serving (no torch)
```

---

## Future work

- **Answer-level evaluation** — grade the answers themselves (not only the passages), starting from the four gate-5 answers the reranker made worse.
- **Corpus audit and re-chunk** — compare the corpus with the live wiki (coverage, edits since July 2026, DLC labels), remove duplicate pages, and fix the chunker's token-budget bug.
- **YouTube transcript ingestion** — pull transcripts from lore channels (VaatiVidya, etc.) into the corpus so the bot can draw on community lore interpretation, not just the wiki's factual pages. This is the biggest planned expansion of the knowledge base.
- **Optional sign-in** — visitors get an anonymous per-browser identity today; signing in would carry history across devices (the schema already keys conversations by user).
- **Inline images** — a second pass to place images *within* the answer at the relevant sentence, not just in a grid above it.
- **Multi-tagged entity variants** — richer handling of entities that span several wiki pages (phase-variant bosses, altered armor, etc.).

---

## Notes

- Corpus content belongs to the Fextralife Elden Ring wiki and its contributors; this project is a non-commercial fan/portfolio project. *Elden Ring* is © FromSoftware / Bandai Namco.
- Built as a portfolio project to explore production-grade RAG: structured routing, phonetic entity resolution, facet-based relational retrieval, and tiered LLM fallback with failure memory.
</content>
