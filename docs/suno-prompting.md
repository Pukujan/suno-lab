# Suno prompting — what the platform actually supports

Last verified: 2026-12-03. Primary sources are Suno's own Help Center, cited
per claim. Community material is labelled as such and separated from official
documentation. Where a claim could not be verified, it says so.

Companion to `~/.dsh/skills/suno-from-youtube/SKILL.md` (the workflow that uses
this knowledge) and `suno-fiesta-de-guerra.md` (a worked example).

## TL;DR — the five things that matter most

1. **Suno generates up to 8 minutes in a single pass** on v6 / v6-wild / v6-mini.
   Length is a model capability, not a prompt parameter. ([official](https://help.suno.com/en/articles/13924929))
2. **There is no bar, timing, or duration syntax.** Tags like `[Verse]` are
   structural hints only. Writing `[Intro | 12 Bars]` does nothing. (No official
   tag list exists; see "What is NOT supported".)
3. **Exclude** is a real, official field in Custom mode Advanced Options — the
   correct way to say "no distorted guitar". ([official](https://help.suno.com/en/articles/3161921))
4. **Vocal Gender** is an official control (Custom → Advanced Options → Male /
   Female), separate from the style field. ([official](https://help.suno.com/en/articles/10153473))
5. **MIDI upload exists** (Pro/Premier, desktop, Simple mode) — the only way to
   control actual pitches and rhythm. ([official](https://help.suno.com/en/articles/14594177))

---

## 1. Generation length — official

> "Today, Suno can generate **up to 8 minutes** of music in a single generation
> across v6, v6-wild, and v6-mini."
> — [How long will my song be?](https://help.suno.com/en/articles/13924929)

This makes an earlier assumption in our workflow **wrong**: we had been treating
~2:30–3:00 as a hard one-pass ceiling. That was v4-era behaviour. On v6 the
ceiling is 8 minutes, so a 4:36 arrangement is within a single generation's
range.

**Caveat that still holds:** generating 4:36 of *correctly structured* music is
not the same as being allowed 4:36. Prompt adherence still decays over time
(community-reported, see §8), so the back half still tends to simplify. But the
length itself is no longer the constraint — the *description* is.

### Model variants (official)
| Variant | Character | Access |
|---|---|---|
| **v6** | core, balanced, expressive | Pro / Premier |
| **v6-wild** | experimental, genre-blending, pushes away from prompt | Pro / Premier |
| **v6-mini** | lighter, faster, for quick ideas | all plans |
— [What's new in v6?](https://help.suno.com/en/articles/13924801)

Practical read: **v6-wild is the wrong choice** when you need faithful recreation
of a reference track — it deliberately diverges from the prompt. Use core **v6**
with a strong Style Influence setting instead.

---

## 2. The controls that actually exist — official

### Style field
Free text. Suno's own examples are short and dense: *"A 90's alternative song
with female vocals"*, *"blues rock with gritty male vocal"*.
— [Gender of singer](https://help.suno.com/en/articles/10153473)

### Exclude (Custom → Advanced Options)
> "Enter any information (instruments, etc) that you do not want in your track."
> — [How do I exclude elements of a song?](https://help.suno.com/en/articles/3161921)

**This is the correct place for negatives.** We had been appending
`no guitar, no drums` to the end of the style field. That is not what the field
is for, and it competes for weight with the positive tags. Put exclusions in
Exclude.

### Vocal Gender (Custom → Advanced Options)
Male / Female selector, independent of the style field. The docs say to combine
it with style-field descriptors: *"blues rock with gritty male vocal"* in the
style field **while also selecting Male** as Vocal Gender.

**Directly relevant to our two-vocal problem:** the official mechanism for
forcing a gender is this dropdown, not the word "female" in a section tag. When
a female part kept rendering as male, the fix was to author that generation with
Vocal Gender = Female, not to repeat the word more forcefully.

### Creative Sliders (Custom mode) — official
| Slider | Range | Meaning |
|---|---|---|
| **Weirdness** | Safe → Chaos | 50% = "normal" expected result |
| **Style Influence** | Loose → Strong | how closely to follow the style input |
| **Audio Influence** | only with an audio upload | how closely to follow the upload |
— [How to Use: Creative Sliders](https://help.suno.com/en/articles/6141377)

**This is the mechanism we were missing entirely.** For faithful recreation:
**Style Influence → Strong**, **Weirdness → below 50%**. We had been trying to
achieve strictness purely through wording, which is the weaker lever.

---

## 3. Inputs other than text — official

### MIDI upload
> "You can now upload a MIDI file to Create in Simple Mode, the same way you'd
> add audio files or images."
> Available: **desktop web, Pro and Premier plans.**
> — [Using MIDI files in Create](https://help.suno.com/en/articles/14594177)

Official guidance on how prompt and MIDI divide the work:
> "Your MIDI shapes the bones of the song. Your prompt shapes everything else."
> "Name your instruments. The file tells Suno what to play; the prompt tells it
> what to play it on."

This **overturns** the blanket claim in our skill that pitches are uncontrollable
and that MIDI requires a third-party sequencer. Suno accepts `.mid` / `.midi`
directly. Our toolchain already produces MIDI, via `basic-pitch` — so
reference-derived melody can in principle become a Suno input.

Limitations to state honestly: Simple mode only, Pro/Premier only, desktop only,
and the docs do not specify polyphony or track-count limits.

### Audio upload
| Plan | Upload limit |
|---|---|
| Basic (free) | 60 seconds |
| Pro / Premier | **8 minutes** |
— [How to Use: Audio Uploads](https://help.suno.com/en/articles/6141569)

8 minutes means a **full reference track** can be uploaded, not just a snippet.
Combined with the Audio Influence slider this is the strongest conditioning
available. **Copyright still applies** — Suno rejects material matching existing
recordings. Upload your own performance, not someone else's master.

### Voices
Upload an existing voice or record 15s–4min; Suno stem-splits automatically if
music is present. Acapella in an acoustically neutral room gives the cleanest
result. Verification requires reading a phrase aloud.
— [Voices](https://help.suno.com/en/articles/11362369)

---

## 4. Editing after generation — official

| Feature | What it does | Access |
|---|---|---|
| **Extend** | Continue past the end; you drag to choose how much original is kept and where to extend from | all |
| **Get Whole Song** | Stitches an extend onto the original automatically | all |
| **Replace Section** | Regenerate a highlighted middle section; original lyrics are shown and editable | Pro / Premier |
| **Crop** | Trim start or end | Pro / Premier |
| **Remaster** | Subtle variations of a clip | — |
| **Reuse Prompt** | Refill the form from a previous song, then edit lyrics/style/title | all |
| **Cover** | Recreate in a different style | — |
| **Mashup / Sample / Inspo** | Blend, sample, or take stylistic inspiration | — |
| **Get Stems** | Auto Split (up to 12 stems, 50 credits), Split from Mix (10 credits/stem), Advanced Split (≈100 instruments, Premier only) | Pro / Premier |
— [Extend](https://help.suno.com/en/articles/2409601),
[Replace Section](https://help.suno.com/en/articles/3271873),
[Stems](https://help.suno.com/en/articles/13925185),
[Remix](https://help.suno.com/en/articles/6050497)

**Replace Section is the tool we never used.** For a long instrumental block
that came out too short, the correct fix is not a longer tag — it is Replace
Section on that block, with the instrumental described in the replacement prompt.
This is a post-generation correction loop, which is fundamentally more reliable
than trying to steer it in the initial prompt.

---

## 5. What is NOT supported — and the traps

- **No bar / timing / duration syntax.** No official tag list exists at all;
  community sources describe tags as shape *hints*
  ([thesis.app](https://thesis.app/blog/suno-lyrics-format)). `[Intro | 12 Bars]`
  and `[Verse | 25 Seconds]` are not parsed as quantities.
  **Correction of our own prior advice:** we told the user bar counts would
  lengthen instrumental sections. They do not.
- **No official documentation of section-tag vocabulary.** Everything about
  `[Verse]`/`[Chorus]`/`[Break]`/`[Melodic Interlude]` and 7-element pipe tags is
  community lore, not documented behaviour. Treat it as a hypothesis with a good
  track record, not a spec.
- **`[End]`** — community claims ~85–90% reliability. Not officially documented.
- **Genre-cloud claims** (orchestral/epic/cinematic summoning each other; pop
  gravity well) — community, from
  [the Suno Field Guide](https://github.com/mttkllr/suno-field-guide). Plausible
  given how style conditioning works, but unverified by us.

---

## 6. Community guidance (labelled — not official)

From the [Suno Field Guide](https://github.com/mttkllr/suno-field-guide), a
community compilation. Useful, but treat every line as an untested hypothesis
until we measure it:

- **Prompt adherence decays after 30–60s** in a single generation. Front-load
  what must be guaranteed.
- **Long instrumental breaks "almost never appear in a one-pass generation"**,
  and `[Instrumental]` tags "may add a measure or two but won't carry a real
  solo section."
- **Tag budget:** 3–5 tags simple, 8–15 detailed, ~20 max. Pipe tags cap at
  ~7 elements.
- **Word reliability:** `building intensity` works; `crescendo` ignored.
  Emotion descriptors beat technical ones. `ethereal`, `lush`, `shimmering`,
  `realistic` unreliable.
- **Inline ad-libs:** `I'm on top [yeah!] of the world [ooh]` — brackets inside a
  line produce ad-libs; brackets as a section header do not.
- **Parentheses** `(fading away...)` for quiet backing, `(RISE UP NOW!)` for loud.
- **ALL CAPS** raises delivery intensity; `...` slows it; `-` stretches a held note.
- **Punctuation over bars:** for instrumental sections, `.` and `!` on their own
  lines shape pacing rhythm.

Community, and **contradicted by official docs** — do not act on these:
- Claims that v5.5 Extend is unreliable / returns a different song. Official docs
  describe Extend normally; this may be a temporal bug. Test before trusting.
- Claims that one-pass generation is limited to ~2:30. Contradicted by the
  official 8-minute statement.

---

## 7. Revised strategy for recreating a reference track

This replaces the "build it all from parts because one pass is too short"
strategy, which was based on the wrong length ceiling.

**Step 1 — measure** (see the skill's `analyze.py`): BPM, key, chord loop,
sections in seconds *and* bars, vocal-free stretches, per-stem palette.

**Step 2 — attempt one pass first.** v6 allows 8 minutes. Style Influence
Strong, Weirdness below 50%, exclusions in the Exclude field, Vocal Gender set
explicitly. Budget lyric lines against the measured bars — a 74-second verse
block needs ~30 lines, not 8.

**Step 3 — repair, do not regenerate.** For a section that came out too short or
wrong: **Replace Section** on that block. For a too-abrupt ending: **Extend**.

**Step 4 — only then go to parts.** If the arrangement still will not hold,
generate instrumental blocks separately and stitch in Studio.

**Step 5 — if the melody must be exact**, produce MIDI (our `basic-pitch` runs
already can) and upload it. That is the only mechanism that binds actual pitches.

---

## 8. Open questions we have not verified

Recorded so a future session does not re-litigate them from scratch:

1. Does `Style Influence → Strong` measurably reduce drift in the back half of a
   4-minute generation? Needs an A/B with the same prompt at two slider settings.
2. Do repeated break tags (`[Melodic Interlude]` ×4) actually produce ~4–8 bars
   each, or collapse into one? Community claim only.
3. Does Vocal Gender = Female survive a section that also names a male voice, or
   does the section tag override it?
4. What are MIDI upload limits — polyphony, track count, tempo handling?
5. Is the 8-minute limit reachable in practice with a dense arrangement, or does
   quality collapse far earlier?
