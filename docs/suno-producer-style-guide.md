# Suno producer-style prompting guide

**Status:** working reference, last updated 2026-12-03.

This is the durable form of the producer-style Suno v6 guide supplied by the
user, with source confidence separated from recommendations. It is a
**prompting and iteration guide**, not a claim that every technique is official
Suno syntax.

Related documents:

- `docs/suno-prompting.md` — official Suno Help Center capabilities and citations.
- `docs/workflow.md` — versioned prompt/session/eval workflow.
- `docs/songs/velonica.md` — measured reference-track facts.
- `~/.dsh/skills/suno-from-youtube/SKILL.md` — analysis workflow.

## Source confidence

- **Verified by measurement here:** chord/key/tempo measurement, stem
  separation, section analysis, vocal-band gaps, and the male/female voice map of
  WHITE JAM's “Amazing Me”.
- **Observed in the user's reference lyrics:** male ad-libs bridging female-led
  passages; short English hooks; repeated short chants; male/female alternation.
- **Community reports, not proven rules:** Variety=0 diagnostics, slider recipes,
  `[Silence]`, `[2 Bar Rest]`, sibling Mashup benefits, Simple vs Advanced Mode
  differences, Max Mode improving late-song coherence.
- **Officially documented:** see `docs/suno-prompting.md`. Most importantly:
  Exclude field, Vocal Gender dropdown, Creative Sliders, MIDI upload, Replace
  Section, Extend, and up to 8-minute generations.

**Do not claim exact bar counts, section seconds, or modulation times are obeyed
as DAW commands.** They are planning measurements and soft conditioning only.

---

## 1. The producer brief, not a tag cloud

Write the style field as a short production brief with prioritized musical
behavior:

1. **Identity** — one primary musical world: genre/subgenre, era, acoustic vs
   electronic balance.
2. **Pulse** — approximate BPM plus groove/time feel: straight, swung, driving,
   halftime, syncopated, restrained.
3. **Players** — what the important instruments actually do, and when they enter.
4. **Performance** — vocal register, articulation, delivery, dynamics by section.
5. **Arc** — the arrangement's entrances, dropouts, break, climax and outro.
6. **Mix** — audible spatial and tonal relationships: dry/wet, close/distant,
   vocal-forward, wide guitars, controlled low end.
7. **Constraints** — unwanted elements in the official Exclude field, not a long
   negative list in the positive prompt.

**Length discipline:** keep the style box **below 1000 characters**. This is a
practical constraint from the user, not an official character-limit claim. A
short, structured brief beats a paragraph where every instruction has equal
priority.

### Why this beats adjectives

Not:

> emotional female vocal, big drums, epic guitars

But:

> Drums stay restrained in the verse, open the hi-hats before the chorus, then
> enter with a full snare backbeat. Female lead stays close and speech-like in
> the verse; she sustains longer notes in the chorus without shouting.

Every clause should change a musical decision. More detail is not automatically
better; **prioritized specificity** is the goal.

---

## 2. Arrangement arc belongs in the style brief

Section tags are hints. If a structural event matters, describe the actual
musical behavior in the style field as well.

For a long instrumental opening, do not write only:

```
[Intro | 12 Bars]
```

That syntax does not allocate 12 bars. Instead use something like:

> Open with filtered synth alone, then the full distorted-guitar band sustains
> an extended instrumental introduction before any lead vocal. No humming or
> ad-libs during the opening.

For an intimate chorus, do not merely call it `intimate`:

> Pull drums and distorted guitars back in the chorus, leaving soft pad and
> clean guitar around the female lead.

For a break/outro:

> Second half: guitar-and-drums instrumental break with no lead vocal. Outro:
> band drops away, leaving one distorted chord ringing out.

This **reinforces** a section's behavior; it does not guarantee its duration.

### What to do if it still comes out too short

1. Measure the render: actual intro/break/outro seconds, not impressions.
2. Use **Replace Section** on that block with a focused instrumental prompt.
3. Keep the working vocal and chorus; do not reroll the entire song.
4. If two sibling renders each get different sections right, test Mashup before
   rewriting the prompt.
5. Only if necessary, generate an instrumental block separately and stitch it
   with BPM/key locked.

**Repeated interlude tags** are an unverified community technique, not a duration
command. Test them; do not promise four tags produce exactly 16 bars.

---

## 3. Vocal roles: cast the performers

For two singers, use **named roles** and explicit section ownership rather than
letting “male vocal” and “female vocal” average into one voice.

Recommended style-brief structure:

```
Twin vocal performance with distinct roles.
Female Voice leads verses and all main choruses.
Male Voice delivers only short rap bursts between female-led blocks.
Do not use one continuous vocalist.

Female Voice:
Soft and hushed, mid-register, dry close-mic, no vibrato, almost speaking.
Keep her tone and loudness stable across the whole song.

Male Voice:
Japanese tenor, fast syllabic rap-sung, dry close-mic.
```

Also use **Vocal Gender** in Suno's Custom mode Advanced Options. It is the
official control; the text casting is the supporting brief.

### Rules that prevent blend

- One role per section unless an overlap is intentional.
- Keep the female's timbre description stable across versions; do not silently
  rewrite her role or range while borrowing a structure from another song.
- If a voice needs to be heard, **remove competing density** in that section.
  “Airy”, “intimate”, “fragile” alone do not make a quiet voice audible over
  distorted guitars.
- Do not simultaneously ask one singer to whisper, belt, rasp, sound operatic,
  and remain pristine everywhere. Scope behavior by section.

---

## 4. The “Amazing Me” alternation pattern

Pattern only; **do not copy lyrics or melodies**. Verified from a 13-chunk voice
map of WHITE JAM's “Amazing Me”, plus the user's reference lyric sheet.

### Architecture

- **Female is the anchor** for roughly two-thirds of lead-vocal time.
- Male rap is a **10–15 second burst between female-led blocks**, not a co-equal
  verse section.
- She returns after each burst.
- Male also supplies **backing rhythmic chants** under her final section and
  short interjections between her phrases.
- True unison is rare; strict alternation dominates.

### The crucial handoff bridge

```
female singing
    └─ male ad-libs begin 2–6 seconds BEFORE his entrance,
       while she is still singing
male takes lead for the short burst
    └─ female returns after it
```

Every male entrance in the mapped song had a preceding ad-lib bridge. Use this
when two voices need to be audibly sequenced instead of collapsed into one.

Example:

```
朝になる
[Male, ad-lib under her: go, go]

[Male Rap Burst | Fast Syllabic]
[Male: Yo.]
...
```

At the end of a female section, the ad-libs **begin under her**, not after she
has already stopped.

### English and ad-libs

- Use short repeated English hooks at chorus ends.
- Use short English ad-libs such as `yeah`, `go`, `still`, `let go`.
- A spoken `Yo` or `Let's go` cue can mark a male rap entrance.
- Parentheses are appropriate for soft backing tails: `(oooh...)`, `(hmm...)`.
- Keep ad-libs 1–3 words; too many long interjections become a lead line.
- Do **not** include Japanese and romaji side-by-side in the lyrics box. Choose
  one script; otherwise Suno may sing the romanization as extra syllables.

---

## 5. Lyrics as a phrasing control

If a chorus melody is boring or a verse collapses, change the **rhythmic shape
of the lyrics** before adding production adjectives:

- syllable count per line
- line length and line breaks
- repetition and isolated hook words
- asymmetry between lines
- natural punctuation

For longer sections, **supply enough lyric material**. Suno cannot be expected
to invent a long verse from four lines. At 136 BPM, a 4/4 bar is about 1.76s;
use measured bars to budget the approximate lyric load, not to command section
lengths.

Useful starting experiments, not rules:

- shorter lines for rushed vocals
- commas for natural pauses
- repeated hook words for a stronger chorus
- CAPS for intensity on selected lines only

`[Silence]`, `[2 Bar Rest]` and similar tags are **unverified community
experiments**, not official syntax.

---

## 6. Sliders and experimental process

For a reference-recreation test:

- Model: **v6 core**, not v6-wild.
- **Variety = 0** as a diagnostic baseline.
- **Style Influence = Strong** (or a high value).
- **Weirdness** around 35–50 as a starting hypothesis only.
- **Vocal Gender** explicitly set.

These are starting points, **not proven optimum settings**. A successful recipe
in one genre is not universal.

### Iteration protocol

1. Write one baseline producer-style prompt.
2. Generate **two pairs** with Variety=0.
3. Score the specific failures: intro/break length, female audibility, role
   fidelity, handoff timing, late-song vocal stability.
4. Change **one variable**.
5. Generate again and compare across outputs.
6. Keep instructions that reduce failure rate; delete clever-sounding
   instructions that change nothing.
7. If two siblings are complementary, test Mashup before rewriting.
8. Once the song is mostly good, repair locally with Replace Section or Extend.
9. Record the result with the exact prompt version and settings in `suno-lab`.

One generation proves almost nothing. Do not change genre, vocalist, BPM,
sliders, lyric structure, and arrangement at once and call it an experiment.

---

## 7. When text is not enough

Use audio for high-dimensional properties that are inefficient to describe:

- a voice memo for chorus phrasing
- MIDI for melodic contour and note timing
- a reference for groove/bass pocket
- a sibling generation for vocal pacing or a successful section

Assign each source **one job**:

> Use Song A only for melodic contour and vocal pacing. Use Song B only for drum
> pocket and bass movement. Keep the harmony original.

Do not upload several references and ask Suno to “combine everything”; that
averages away the identity.

Suno supports MIDI upload (Pro/Premier, desktop, Simple mode). It is the only
documented route to binding actual pitches; see `docs/suno-prompting.md`.

---

## 8. Compact template

Use this as a starting skeleton, then delete anything not essential:

```
[Primary identity], around [BPM], [groove/time feel], [key/loop if known].
[Opening behavior: what plays, what is absent, and whether it is extended].

[Female/Male Voice]:
[register, delivery, articulation, section ownership, stability constraint].

[Other voice]:
[role, delivery, burst/verse scope, ad-lib/backing behavior].

[Arrangement arc: entrances, chorus density, break, final section, outro].
[Mix relationships: vocal-forward where needed, stereo/low-end/reverb target].
```

Exclude field:

```
[blended vocalist if duet], [wrong lead role], [unwanted vocal technique],
[unwanted instrumentation], [unwanted reverb/density]
```

Keep it **under 1000 characters** in the style box. The lyrics box carries the
exact roles, handoff ad-libs, and enough lines for the section's length.

---

## 9. Current Velonica test

**v8** is the producer-style test:

- original female timbre retained
- female leads verses and choruses
- male only short rap bursts
- ad-libs bridge every male entrance
- extended instrumental intro described in the main style brief
- guitar/drums break and ringing-chord outro described in the main style brief
- style box compressed below 1000 characters
- Variety=0, Style Influence=Strong, Vocal Gender=Female

**What to measure in the render:**

1. Does a real instrumental opening precede the first vocal?
2. Does the male appear only in short bursts?
3. Do his ad-libs begin under her singing before the switch?
4. Does the female remain soft, hushed and audible?
5. Does the outro leave one ringing chord?

If the intro or break is still too short, repair that section. Do not rewrite
the female voice or reassign the lyrics to compensate.

## 10. User-confirmed success and the v9 preference

**2026-12-03, user report:** the producer-style method **worked well and sounded
like Velonica**. This validates the recipe as a repeatable starting point:

- arrangement arc in the main style brief
- structured style box under 1000 characters
- explicit named vocal roles and anti-blend constraint
- female/male alternation with ad-libs bridging the handoff
- Variety=0 for diagnosis, strong Style Influence, explicit Vocal Gender
- local repair instead of rerolling a good song

This is a **user-confirmed successful render**, not yet an independently measured
A/B result. No render audio has been supplied to `eval/score.py`, so do not call
it a measured comparison.

### The user's preferred female sound

Do **not** normalize this singer to “mid-register”:

> Soft, airy, breathy, **high-pitched female voice** with **glitchy pitched-up
> vocal chops** and intimate close-mic detail. Vocal-forward, high above a dense
> wide guitar wall, with light reverb and delay.

There are **two female-vocal roles**, and they must remain distinct:

1. **Lead:** high airy breathy glitchy female choruses, vocal-forward.
2. **Ghost layer:** distant processed female lyric fragments echoing **under the
   male rap**.

The ghost layer is not the chorus lead moved into the background; it is a
separate textural role. Preserve both when iterating.

### v9 starting point

- around **120 BPM**, Japanese lo-fi rock
- E minor, Em–C–D loop, continuous eighth-note bass
- filtered synth opening into an extended distorted-guitar instrumental intro
- second-half distorted lead-guitar/drums break
- band drops to one ringing chord at the end
- brief fast male rap-sung bursts between female blocks
- rhythmic male backing chants in the final section
- Exclude: blended vocalist, male-led full verses, operatic soprano, constant
  backing choir, excessive vocal runs, long hall reverb on the lead vocal

**v9 is the user's own customization, not a return to the earlier neutral
female-voice baseline.**
