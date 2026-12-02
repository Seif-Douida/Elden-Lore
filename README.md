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
┌─────────────┐   bge bi-encoder vector search over Qdrant + payload filters
│  Retriever  │   (category / entity / facets) + a small ADDITIVE structural
└─────────────┘   boost (title/section/breadcrumb match). No neural reranker.
   │              For relational/enumeration/superlative queries, a precise
   │              roster is built from Qdrant metadata (counts, lists, rankings).
   ▼
┌─────────────┐   Gemini streams the answer grounded ONLY in retrieved context,
│  Generator  │   in the chosen tone. Sources + images assembled from metadata.
└─────────────┘
```

**Design choices worth calling out**

- **No neural reranker.** A cross-encoder was tested and dropped — it over-weighted vocabulary overlap. Retrieval uses a small **additive structural boost** so the vector score still dominates.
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

449 tests run in CI ([`ci.yml`](.github/workflows/ci.yml)) on every push and pull request.
Counted on 2026-12-02:

| Suite | Tests | What it covers |
|---|---|---|
| Backend unit | 370 | router guards, entity resolver, retriever filters, LLM fallback chain, API limits and identity, SSE events, eval metrics. No network, GPU, LLM or Qdrant. One known chunker bug is pinned as an expected failure. |
| Backend integration | 22 | retrieval against a real Qdrant; the daily budget and retention against a real Postgres |
| Server without torch | 23 | the API imports without the data-pipeline libraries; ONNX query vectors match committed PyTorch reference vectors |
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
[`ledger.jsonl`](backend/eval/ledger.jsonl)). Retrieval is scored at page level for now: a
retrieved passage counts when its page title names the expected entity. Graded,
section-level relevance labels (Recall@k, nDCG) are the next evaluation milestone.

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

The full data pipeline (scrape the wiki, chunk, GPU-embed ~39k passages) takes hours and needs a
GPU. To run the app, restore the prebuilt Qdrant snapshot instead. Download
`elden_ring-embeddings_v2.snapshot` ([Google Drive](https://drive.google.com/file/d/1HvlmUeuHTYjRY25N2NBZF7gF2jzFEspH/view?usp=sharing), 243 MB),
check that its SHA-256 matches the one in [`deploy/corpus.json`](deploy/corpus.json), then upload
it into your local Qdrant:

```bash
sha256sum elden_ring-embeddings_v2.snapshot   # macOS: shasum -a 256 · PowerShell: Get-FileHash
curl -X POST "http://localhost:6333/collections/elden_ring/snapshots/upload?priority=snapshot" \
  -H "Content-Type: multipart/form-data" \
  -F "snapshot=@elden_ring-embeddings_v2.snapshot"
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
  discover · scrape · chunker · embed · upload   (offline corpus build)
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

- **Retrieval evaluation (next)** — section-level graded relevance labels, Recall@k and nDCG with bootstrap confidence intervals, pass rules committed before the first scored run, and ablations (filters, boost, the removed reranker).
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
