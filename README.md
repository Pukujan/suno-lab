# Octo — suno-lab

This folder is a self-contained workspace for iterating on Suno prompts with a
versioned, measured, session-isolated database behind it.

## Credentials

`.env` (git-ignored) holds:

```
OCTO_API=https://octodb.design-bakery.com
OCTO_WORKSPACE_ID=1cc3ad4a-1fd5-45ba-83be-c00a0ab6d12e
OCTO_API_KEY=octo_live_ws_...
OPENROUTER_API_KEY=...        # listening model
```

`.env` is **never** committed. `.env.example` shows the shape.

## What the Octo workspace gives us

Verified live 2026-12-03 against `GET /api/capabilities`:

| Capability | Endpoint | Use here |
|---|---|---|
| `workspaces.query` | `POST /api/workspaces/<id>/query` | **The main one.** PostgreSQL 16, full DDL, multi-statement. All our tables live here. |
| `rag.ingest` / `rag.list` / `rag.get` | `/api/rag/documents` | Index source docs (Suno help pages, field guide, our findings) for semantic lookup |
| `rag.link` | `/api/rag/links` | Link a finding to the source that supports it |
| `epistemic.record` | `POST /api/epistemic/record` | Record a scoped claim + evidence, the durable form of "we proved X" |
| `epistemic.claims_as_of` | `GET /api/epistemic/claims-as-of` | Read the claim ledger as of a date |
| `files.upload` / `files.list` | `/api/files` | Store audio, spectrograms, MIDI artifacts |
| `graph.query` / `graph.project` | `/api/graph/query` | Graph projection — `graph.health` currently reports `stale: true`, so not relied on yet |
| `jobs.run` / `jobs.enqueue` | `/api/jobs` | Background analysis runs |
| `analytics.query` | `/api/workspaces/<id>/analytics/queries` | Long-running SQL as a job |

`workspaces.provision_database` is **FORBIDDEN** for a workspace-scoped key
(verified). The database already exists and is reachable through `query`, so this
is not needed.

## Layout

```
suno-lab/
├── .env                  # secrets, git-ignored
├── .env.example
├── db/
│   ├── schema.sql        # canonical schema, idempotent
│   └── migrate.sh        # applies schema to the Octo workspace DB
├── scripts/
│   ├── octo.py           # tiny client: query(), rag_ingest(), claim()
│   ├── new_song.py       # creates a song + session, prints IDs
│   └── save_prompt.py    # saves a prompt version + its measurements
├── prompts/              # exported prompt versions, one dir per song
├── docs/                 # our own findings, per-song notes
├── eval/                 # eval pipeline: scoring a render against a reference
├── oss/                  # registry of OSS tools we depend on
└── skills/               # skill snapshots that produced each prompt
```

## The core idea: nothing is global

Every artifact hangs off a `song_id` and a `session_id`:

- **`songs`** — one row per reference track (YouTube URL, title, artist, duration, measured BPM/key).
- **`sessions`** — one row per working session against a song. Two sessions can
  work the same song in parallel and never collide, because every prompt,
  measurement, render and eval row carries `session_id`.
- **`prompt_versions`** — immutable. A prompt is never edited; a new version is
  inserted. `parent_version_id` gives the lineage.
- **`renders`** — what Suno actually produced from a prompt version.
- **`evaluations`** — a score per render, with the rubric and the evidence.

A session can be forked: `parent_session_id` records "this session started from
that one's state", so an experiment branch keeps its provenance.

## Quick start

```bash
cd suno-lab
cp .env.example .env      # then fill in the values
bash db/migrate.sh        # create tables (idempotent)
python3 scripts/new_song.py --url 'https://youtube.com/watch?v=...' --title 'Velonica'
```

See `docs/workflow.md` for the full loop.

## Durable guides

- **`docs/suno-producer-style-guide.md`** — the current producer-style Suno
  prompting guide: arrangement behavior in the style brief, under-1000-character
  style boxes, female/male role casting, the measured ad-lib handoff pattern,
  and the one-variable-at-a-time eval protocol.
- `docs/suno-prompting.md` — official Suno capabilities and citations.
- `docs/songs/velonica.md` — measured reference-track facts.
- `~/.dsh/skills/suno-from-youtube/SKILL.md` — analysis and listening workflow;
  it links to the producer guide for complex prompt construction.

## Verified live 2026-12-03

Everything below was exercised against the real API, not assumed:

- `POST /api/workspaces/<id>/query` → PostgreSQL 16, **full DDL**, multi-statement
  (`statementCount: 16` for the schema). This is the backbone.
- `POST /api/rag/documents` → indexed 6 platform docs, embedded with
  `qwen3-embedding:0.6b` (512-dim).
- `POST /api/rag/query` → **hybrid + reranked** search works. "can I put bar
  counts in section tags" returns "no bar or duration syntax" at 0.587.
- `POST /api/epistemic/record` → available, not yet used (findings are promoted
  manually for now).
- `POST /api/files/upload` → multipart, available.
- `workspaces.provision_database` → **FORBIDDEN** for a workspace-scoped key.
  Not needed; the DB already exists.

### One gotcha that will bite you

Cloudflare sits in front of Octo and rejects the default Python `urllib`
User-Agent with `403 error code: 1010`. `scripts/octo.py` sets a normal UA.
If you write your own client, do the same or every call fails mysteriously.

## Current state

```
songs            1   velonica (276.6s, 136.4 BPM, E minor / G major)
sessions         1   bars-correction
prompt_versions  2   v1 baseline, v2 female-gender fix
renders          0   awaiting real Suno generations
evaluations      0
findings         7   platform facts + measurement corrections
oss_tools        7   every analysis dependency, with verified_how
rubrics          1   four-factors-v1
rag documents    6   Suno platform facts, queryable
```
