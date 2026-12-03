-- suno-lab schema — PostgreSQL 16 on the Octo workspace DB.
-- Idempotent: safe to run repeatedly. Applied by db/migrate.sh.

create extension if not exists "pgcrypto";

-- ─────────────────────────────────────────────────────────────── reference songs
create table if not exists songs (
  id            uuid primary key default gen_random_uuid(),
  slug          text not null unique,
  title         text,
  artist        text,
  source_url    text,
  duration_s    numeric(8,2),
  bpm           numeric(6,2),
  key_name      text,
  -- measured facts, kept as jsonb so the analyser can evolve without migrations
  measured      jsonb not null default '{}'::jsonb,
  notes         text,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);

-- ─────────────────────────────────────────────────────────────── sessions
-- The isolation boundary. Two sessions on one song never collide because every
-- downstream row carries session_id. parent_session_id records a fork.
create table if not exists sessions (
  id                uuid primary key default gen_random_uuid(),
  song_id           uuid not null references songs(id) on delete cascade,
  label             text not null,
  parent_session_id uuid references sessions(id) on delete set null,
  -- which skill/tool versions were in play; text so it never blocks a write
  skill_version     text,
  toolchain_version text,
  hypothesis        text,          -- what this session is trying to learn
  status            text not null default 'open'
                      check (status in ('open','concluded','abandoned')),
  conclusion        text,
  created_at        timestamptz not null default now(),
  closed_at         timestamptz
);
create index if not exists sessions_song_idx on sessions(song_id, created_at desc);

-- ─────────────────────────────────────────────────────────────── prompt versions
-- Immutable. Never update a row; insert a new version with parent_version_id.
create table if not exists prompt_versions (
  id                 uuid primary key default gen_random_uuid(),
  session_id         uuid not null references sessions(id) on delete cascade,
  song_id            uuid not null references songs(id) on delete cascade,
  version_no         integer not null,
  parent_version_id  uuid references prompt_versions(id) on delete set null,

  style_box          text not null,
  lyrics_box         text not null,
  -- Suno UI settings that materially change output
  model              text,          -- v6 / v6-wild / v6-mini
  weirdness          numeric(4,2),  -- 0..100, 50 = normal
  style_influence    text,          -- loose | strong
  exclude_field      text,          -- the official Exclude box
  vocal_gender       text,          -- male | female | none
  audio_upload_ref   text,          -- file id if a reference was uploaded
  midi_ref           text,

  -- why this version exists, in one line
  rationale          text,
  -- what changed vs the parent
  diff_note          text,
  created_at         timestamptz not null default now(),
  unique (session_id, version_no)
);
create index if not exists prompt_versions_song_idx on prompt_versions(song_id, version_no);

-- ─────────────────────────────────────────────────────────────── renders
-- What Suno actually produced.
create table if not exists renders (
  id                uuid primary key default gen_random_uuid(),
  prompt_version_id uuid not null references prompt_versions(id) on delete cascade,
  session_id        uuid not null references sessions(id) on delete cascade,
  song_id           uuid not null references songs(id) on delete cascade,
  suno_url          text,
  local_path        text,
  file_id           text,           -- Octo files id if uploaded
  duration_s        numeric(8,2),
  -- measured properties of the render, same shape as songs.measured
  measured          jsonb not null default '{}'::jsonb,
  human_verdict     text            -- free note from the listener
                      check (human_verdict is null or human_verdict in
                        ('good','close','off','bad')),
  created_at        timestamptz not null default now()
);
create index if not exists renders_pv_idx on renders(prompt_version_id);
create index if not exists renders_session_idx on renders(session_id);

-- ─────────────────────────────────────────────────────────────── evaluations
-- One row per render per rubric. Scores are per-dimension so a render that nails
-- texture but misses melody is visible as such instead of averaging to "meh".
create table if not exists evaluations (
  id           uuid primary key default gen_random_uuid(),
  render_id    uuid not null references renders(id) on delete cascade,
  session_id   uuid not null references sessions(id) on delete cascade,
  rubric       text not null,       -- e.g. 'four-factors-v1'
  -- the four ranked factors from the skill, plus extras
  score_melody     numeric(4,2),
  score_dynamics   numeric(4,2),
  score_palette    numeric(4,2),
  score_harmony    numeric(4,2),
  score_structure  numeric(4,2),
  score_overall    numeric(4,2),
  detail       jsonb not null default '{}'::jsonb,
  -- how the score was produced: 'measured' beats 'listened' beats 'guessed'
  method       text not null default 'listened'
                 check (method in ('measured','listened','guessed')),
  created_at   timestamptz not null default now()
);
create index if not exists evaluations_render_idx on evaluations(render_id);

-- ─────────────────────────────────────────────────────────────── findings
-- Session-local learnings. A finding can be promoted to an Octo epistemic claim
-- once it is corroborated; `promoted_claim_id` records that.
create table if not exists findings (
  id                uuid primary key default gen_random_uuid(),
  session_id        uuid references sessions(id) on delete cascade,
  song_id           uuid references songs(id) on delete cascade,
  statement         text not null,
  evidence          text,
  confidence        text not null default 'unverified'
                      check (confidence in ('unverified','observed','measured','corroborated')),
  scope             text not null default 'song'
                      check (scope in ('song','genre','platform')),
  promoted_claim_id text,          -- Octo epistemic claim id, once promoted
  created_at        timestamptz not null default now()
);
create index if not exists findings_session_idx on findings(session_id);

-- ─────────────────────────────────────────────────────────────── OSS registry
-- Everything we depend on, with the version we actually verified.
create table if not exists oss_tools (
  id           uuid primary key default gen_random_uuid(),
  name         text not null,
  kind         text not null,      -- library | cli | model | dataset | service
  repo_url     text,
  license      text,
  version      text,
  purpose      text,
  verified_at  timestamptz,
  verified_how text,
  notes        text,
  unique (name, version)
);

-- ─────────────────────────────────────────────────────────────── eval rubrics
create table if not exists rubrics (
  id           uuid primary key default gen_random_uuid(),
  name         text not null unique,
  description  text,
  dimensions   jsonb not null default '[]'::jsonb,
  created_at   timestamptz not null default now()
);

-- ─────────────────────────────────────────────────────────────── convenience view
-- Latest prompt per session with its best score, for quick comparison.
create or replace view v_session_latest as
select s.id as session_id, s.label, so.slug as song,
       pv.version_no, pv.created_at,
       (select max(e.score_overall) from evaluations e
          join renders r on r.id = e.render_id
         where r.prompt_version_id = pv.id) as best_score
from sessions s
join songs so on so.id = s.song_id
join lateral (
  select * from prompt_versions p where p.session_id = s.id
  order by version_no desc limit 1
) pv on true;
