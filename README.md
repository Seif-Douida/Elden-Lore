# Elden Path — an Elden Ring lore & guide chatbot (RAG)

A retrieval-augmented chatbot that answers questions about **Elden Ring** and the **Shadow of the Erdtree** DLC — lore, boss strategies, item locations, questlines, weapon stats, and "how many / which is the best" relational queries — grounded in the community wiki so it doesn't hallucinate.

> **Live demo:** [https://elden-path.vercel.app/]

Ask it *"How do I access the DLC?"*, *"What is the heaviest armor set?"*, *"Give me the stats of the Bloodhound's Fang"*, *"Who is Radahn?"*, or even *"How many weapons are there?"* — and it answers from the wiki, in-character, with the relevant item/boss images shown alongside.

---

## Features

- **Grounded answers, not hallucinations** — every factual claim is grounded in retrieved wiki passages; when the wiki doesn't cover something, it says so instead of inventing.
- **Relational & counting queries** — *"how many talismans"*, *"heaviest armor"*, *"cheapest sorcery"*, *"weapons that scale with Dex"*, *"the 9 legendary armaments"*. These are answered by **aggregating structured metadata**
- **Typo & phonetic tolerance** — *"Melania"* → Malenia, *"moon light greatsword"* → Dark Moon Greatsword, via a fuzzy + phonetic (Metaphone) entity resolver over a wiki gazetteer.
- **Two tones** — a **Scholar** voice (precise, grounded) and an optional **Cryptic** voice
- **Multi-turn follow-ups** — *"How do I reach Rykard?"* → *"What does he drop?"* resolves the referent from conversation history.
- **Auto-displayed images** — the relevant item/boss/location art is selected and shown with each answer.
- **Streaming responses** — token streaming over SSE with a typewriter reveal.
- **Guardrails** — off-topic requests and attempts are deflected in-character.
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
| **Deploy** | Frontend → Vercel · Backend, Qdrant and Postgres → one Oracle Cloud VM (arm64) behind Caddy, from CI-built images; backups, restore drill, uptime + canary checks — see the [operations runbook](deploy/README.md) (migration in progress) |
| **Corpus** | Fextralife Elden Ring wiki (base game + Shadow of the Erdtree) — ~39k chunks |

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
  used up. Each call has a deadline, and an answer only switches model before its first word.
- **Gemini Decision 1** picks which wiki entity a name means (a numbered choice, ~0.3 s,
  half the time of an LLM call); the router LLMs take over if it fails.
- Orders and deadlines are environment settings (`GEN_TIER_ORDER`, `ROUTER_TIER_ORDER`,
  `ROUTER_DEADLINE_S`, `GEN_FIRST_TOKEN_S`…; see `.env.example`).

---

## Run it locally

You need **[uv](https://docs.astral.sh/uv/)** (Python), **Node 20+**, **Docker** (for Qdrant + Postgres), and a **free [Google AI Studio API key](https://aistudio.google.com/apikey)** (for Gemini and Gemma).

### 1. Clone & configure

```bash
git clone https://github.com/Seif-Douida/Elden-Lore.git
cd Elden-Lore
cp .env.example .env      # then fill in GOOGLE_API_KEY (minimum)
```

### 2. Start Qdrant + Postgres, create the schema

```bash
docker compose up -d                  # Qdrant on 6333, Postgres on 127.0.0.1:5433
cd backend && uv run alembic upgrade head && cd ..
```

`uv sync` installs everything, including the offline data pipeline (torch, spaCy…). The API server alone needs only `uv sync --no-default-groups`.

### 3. Load the corpus — pick ONE (both skip the whole scrape→chunk→embed pipeline)

The full data pipeline (scrape the wiki, chunk, GPU-embed ~39k chunks) takes a while and needs a GPU. **For testing, don't run it** — load the prebuilt corpus instead:

**Qdrant snapshot**
Download the snapshot ([Google Drive](https://drive.google.com/file/d/1HvlmUeuHTYjRY25N2NBZF7gF2jzFEspH/view?usp=sharing)) and restore it into your local Qdrant:

```bash
curl.exe -X POST "http://localhost:6333/collections/elden_ring/snapshots/upload?priority=snapshot" \
  -H "Content-Type: multipart/form-data" \
  -F "snapshot=@elden_ring.snapshot"
```


> The **backend** downloads a pinned ~436 MB ONNX export of `bge-base` on first run to embed *your queries* — this is automatic and runs fine on CPU (no torch needed).

### 4. Start the backend (port 3000)

```bash
cd backend
uv run uvicorn api.main:app --reload --port 3000
```

### 5. Start the frontend (port 3001)

```bash
cd frontend
npm install
npm run dev -- -p 3001
```

Open **http://localhost:3001** and ask away. (`frontend/.env.local` should have `NEXT_PUBLIC_API_URL=http://localhost:3000`.)



---

## Project structure

```
backend/
  api/    FastAPI app · routers · config · auth · db
  core/   router · entity_resolver · retriever · llm · pipeline · generate · prompts
data_pipeline/
  discover · scrape · chunker · embed · upload   (offline corpus build)
deploy/
  compose stack · Caddy · host scripts · canary  (production, see deploy/README.md)
frontend/
  app · components (ChatView, Message, Sidebar, VoiceToggle) · lib (SSE + typewriter)
```

---

## Future work

- **YouTube transcript ingestion** — pull transcripts from lore channels (VaatiVidya, etc.) into the corpus so the bot can draw on community lore interpretation, not just the wiki's factual pages. This is the biggest planned expansion of the knowledge base.
- **Optional sign-in** — visitors get an anonymous per-browser identity today; signing in would carry history across devices (the schema already keys conversations by user).
- **Inline images** — a second pass to place images *within* the answer at the relevant sentence, not just as a source strip.
- **Multi-tagged entity variants** — richer handling of entities that span several wiki pages (phase-variant bosses, altered armor, etc.).

---

## Notes

- Corpus content belongs to the Fextralife Elden Ring wiki and its contributors; this project is a non-commercial fan/portfolio project. *Elden Ring* is © FromSoftware / Bandai Namco.
- Built as a portfolio project to explore production-grade RAG: structured routing, phonetic entity resolution, facet-based relational retrieval, and tiered LLM fallback with failure memory.
</content>
