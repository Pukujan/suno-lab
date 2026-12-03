# The iteration loop

The point of this project is that **a prompt is a hypothesis with a score, not a
message in a chat**. Everything below is designed so two sessions can work on the
same song without stepping on each other, and so the same finding never has to be
rediscovered.

## Why sessions, not songs, are the unit

A song is a reference track. A **session** is one line of enquiry against it:
"does raising lyric density fix the verse compression?", "does Vocal Gender
survive a section tag that names a male voice?".

Two sessions on `velonica` can hold completely different prompt versions, renders
and scores at the same time, because every row below `sessions` carries
`session_id`. Nothing is keyed globally. `parent_session_id` forks a session when
you want to branch an experiment without losing the original's state.

## The loop

```
1  measure the reference            → songs.measured, songs.bpm, songs.key_name
2  open a session with a hypothesis  → sessions
3  write a prompt version            → prompt_versions (immutable)
4  generate in Suno                  → renders
5  evaluate against the reference    → evaluations (per-dimension)
6  record what you learned           → findings
7  promote corroborated findings     → Octo epistemic claim
```

Step 3 onward repeats. A prompt is **never edited** — `save_prompt.py` always
inserts a new `version_no` with `parent_version_id` pointing at the previous one,
so the lineage is a real tree and "v7 was better than v6 because X" is answerable
later.

## Commands

```bash
cd suno-lab

# open a song + session
python3 scripts/new_song.py --slug velonica --title Velonica --artist "Aqua Timez" \
    --url 'https://youtube.com/watch?v=...' --duration 276.6 --bpm 136.4 --key "E minor" \
    --session "female-vocal-fix" --hypothesis "Vocal Gender dropdown beats tag wording"

# save a prompt (writes DB row + files under prompts/<slug>/v<N>/)
python3 scripts/save_prompt.py --session $SESSION_ID \
    --style-file style.txt --lyrics-file lyrics.txt \
    --model v6 --weirdness 35 --style-influence strong \
    --vocal-gender female --exclude "no drums, no distorted guitar" \
    --rationale "female kept rendering male" \
    --diff "removed density from style box; band drops for her"

# record a render and score it
python3 scripts/record_render.py --prompt-version <uuid> --duration 168 \
    --human-verdict close --score-melody 3 --score-dynamics 2 \
    --score-palette 4 --score-harmony 4 --score-structure 2 \
    --method listened --note "verse compressed to 20s again"
```

## Scoring: per dimension, never averaged

The skill ranks the four factors that make a render sound like its source:

1. **Melody** — step vs leap, contour, register
2. **Dynamics** — real arc vs flat-loud-with-layers
3. **Palette schedule** — when things enter and leave
4. **Harmony** — the chord loop

Score each 0–5 separately. A render that nails palette and harmony but scores 1
on structure is a specific, fixable problem; an average of 3.5 tells you nothing.
`evaluations.method` records whether a score came from `measured` (a script),
`listened` (the omni model) or `guessed` — and only `measured` should ever be
treated as fact.

## Promotion: local finding → durable claim

A `findings` row is session-local and cheap. When a finding holds across two
independent sessions, promote it to an Octo epistemic claim:

```python
import octo
octo.claim(
    statement="Vocal Gender dropdown overrides a section tag naming the other gender",
    evidence="session 7827 v2 vs v1: same lyrics, gender set explicitly, female present",
    scope="platform",
    confidence="corroborated",
)
```

`findings.promoted_claim_id` stores the returned id so the link survives.

## Collision rules

- Never `update` a `prompt_versions` row. Insert a new version.
- Never reuse a `version_no` within a session — the unique constraint enforces it.
- Renders and evaluations cascade from their prompt version, so deleting a
  version removes its evidence. Prefer marking a session `abandoned`.
- When two sessions disagree, that is a signal to measure, not to average. Record
  both findings; the contradiction is the interesting part.
