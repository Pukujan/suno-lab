---
name: suno-from-youtube
description: Recreate a YouTube song's sound as Suno AI prompts (Style of Music box + Lyrics box). Downloads the audio, ACTUALLY LISTENS with the OpenRouter google/gemini-4-hydrogen model, then writes the prompts. Use when the user gives YouTube links and asks for Suno prompts, song recreation, or style/lyrics cloning.
---

# Suno prompts from YouTube — listen first, write second

## The hard rule
For every song you MUST actually listen to the downloaded audio via the omni model BEFORE writing any Suno prompt. Never infer genre, mood, tempo, or language from the title, artist, or thumbnail. If the audio cannot be downloaded or a listening call fails, report the concrete error and stop — never fabricate an analysis.

## The second hard rule — never lead the witness
Every analysis call must offer BOTH answers with equal weight, or neither. A follow-up phrased like *"a previous listener said X, settle this"* does not settle anything: the model agrees with the premise. This failed badly in the La Signora session (2026-11-30) — a tie-break that said "a second listener heard zero distorted guitar" produced a confident "pure orchestra, no guitar" verdict on a track with an obvious metal band in it, and the wrong answer reached the user.

Correct patterns:
- **Blind inventory:** "List every sound source you hear and how confident you are." Never mention the instrument you are testing for.
- **Symmetric checklist:** offer YES / NO / UNSURE for *every* candidate layer with equal framing (see `## Layer & structure matrix`). Never ask "is there a guitar?" — ask "for each of these ten layers, present/absent."
- **No genre words in the question** when the question is about timbre. "Is this bowed strings or distorted guitar?" primes the orchestral cloud; "describe the attack transient and whether the waveform is saturated" does not.
- When two passes disagree, the fix is a **new blind pass**, never a tie-break that names the disagreement.
- Ask for the **physical cause**, not the label: pick-attack vs bow-friction, flat-topped clipping vs continuous rosiny tone, ensemble shimmer vs machine-tight unison.

## Toolchain (verified live 2026-12-03)
- yt-dlp (NOT on PATH): `~/Library/Python/3.9/bin/yt-dlp`
- ffmpeg (NOT on PATH): `~/Library/Python/3.9/lib/python/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1`
  If an imageio_ffmpeg upgrade removed that exact name, use the single `ffmpeg-*` binary in that directory.
- **Measured-analysis toolchain** (chords, key, tempo, stems, distortion, gating, MIDI) — see `## Measured analysis` below. Build once with `bash scripts/setup-toolchain.sh`; it lands in `.toolchain/` inside this skill dir by default via `SUNO_TOOLS`.
- Listening model: OpenRouter `google/gemini-4-hydrogen` — POST https://openrouter.ai/api/v1/chat/completions
  This is the DEFAULT as of 2026-12-02 (user override). Verified best of the audio-capable models on OpenRouter for timbre/instrument identification: a cue-free blind pass gave the richest, most internally consistent physical inventory without self-contradiction. Cheaper alternative `qwen/qwen3.8-omni-flash` is acceptable for routine passes but tends to truncate and to agree with any instrument named in the question (priming) — never use it for a tie-break.
- API key: `OPENROUTER_API_KEY` under `refs:` in `~/.dsh/.credentials.yaml`. Read it at runtime. NEVER print, echo, log, or hardcode it into any file (including this skill). To refresh an expired key, replace ONLY that ref value in the credentials file (back it up first), then probe one chunk before resuming.
- Audio goes as a message content part: `{ "type": "input_audio", "input_audio": { "data": "<base64 mp3>", "format": "mp3" } }` alongside a text part. Header: `Authorization: Bearer <key>`.
- Cost: `google/gemini-4-hydrogen` ≈ $1.50/M input, $7.50/M output (≈ $0.0005–0.001 per 30s chunk at typical token counts) — cheap; do not skimp on chunks. `qwen/qwen3.8-omni-flash` ≈ $0.15/M in, $0.47/M out if cost must be minimized.

## Per-song workflow (run_code → tools.bash; slug = short filesystem-safe name)

**Step 0 is measured analysis, not listening.** Run `scripts/analyze.py` FIRST (after download/split) and read `summary.txt`. It settles chords, key, tempo and stem balance with numbers before any model opens its mouth. Everything downstream then only has to answer what measurement cannot: timbre, delivery, emotional register, and what the arrangement *feels* like. See `## Measured analysis`.

1. Identify title/artist:
   `curl -sL '<youtube url>' | grep -oE '<title>[^<]*</title>'` (strip the trailing " - YouTube").
2. Download audio:
   `~/Library/Python/3.9/bin/yt-dlp -x --audio-format mp3 --audio-quality 128K --extractor-args 'youtube:player_client=android' -o '/tmp/suno-<slug>.%(ext)s' '<youtube url>'`
   Postprocessing WILL fail because ffmpeg is not on PATH — that is expected and fine; the media file (usually `.mp4`) still downloads. Run `ls /tmp/suno-<slug>.*` to see what actually landed and use that path below.
3. Convert + split into 30s chunks using a PER-SONG chunk prefix (`/tmp/suno-<slug>-chunk%02d.mp3`). **Delete your own stale chunks FIRST** — leftovers pollute analysis, and a fixed shared prefix collides with other concurrent sessions working in /tmp (both verified pitfalls):
   ```bash
   FF=~/Library/Python/3.9/lib/python/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1
   rm -f /tmp/suno-<slug>-chunk*.mp3
   "$FF" -y -i /tmp/suno-<slug>.mp4 -vn -acodec libmp3lame -b:a 128k /tmp/suno-<slug>.mp3
   "$FF" -y -i /tmp/suno-<slug>.mp3 -f segment -segment_time 30 -c:a libmp3lame -b:a 96k /tmp/suno-<slug>-chunk%02d.mp3
   "$FF" -i /tmp/suno-<slug>.mp3 2>&1 | grep Duration
   ```
4. Pick 4–6 representative chunks: intro (<slug>-chunk00), early verse (~25% in), chorus/drop (~40–55%), bridge or late variation (~65–75%), outro (last chunk). Songs ≤ 2:30: send every chunk.
5. Listen: in run_code, `fs.readFileSync(chunk).toString("base64")` and fetch the API (snippet below). One call per chunk, labeled with its time range ("chunk 3 of 9, ~01:00–01:30"). Ask the analysis questions below. If answers are thin or contradictory, follow up on that chunk or send a neighbor.
6. ONLY AFTER listening, write the Suno prompts (format below).

### Analysis questions (send with each chunk; adapt to what is audible)
- Genre/subgenre — from the sound itself, not the title.
- BPM estimate (a range is fine) and rhythmic feel (straight/swing, dembow, four-on-the-floor, half-time…).
- Key/mode if identifiable; overall mood and energy arc.
- Vocal style: timbre, delivery (sung/rapped/chanted/whispered/autotuned), language(s).
- **Bilingual/multilingual songs:** do languages alternate line-by-line, per-section, or mid-line (code-switching)? Quote 2–3 example lines exactly as heard (romanize non-Latin scripts).
- Every instrument and signature sound (808 glides, supersaws, tabla, bansuri, vinyl crackle, crowd noise, risers…).
- Production/effects: reverb/delay character, sidechain pump, saturation, lo-fi filtering, stereo width, dynamics/loudness.
- Section structure with approximate timestamps (intro/verse/pre-chorus/chorus/drop/bridge/outro).
- What makes this track distinctive versus a generic entry in its genre.
- **HARMONY — always ask, every time:** transcribe the chord progression as a loop, bar by bar, with chord names AND roman numerals. How many bars is the loop? Does it change for a section, or is it literally the same loop throughout? Is there a dominant with a raised leading tone? Send this to at least two chunks and require agreement before writing it into a prompt.
- **MELODY — always ask, every time:** write the main melodic phrase as note names in order; does it move by STEP or LEAP; what is the CONTOUR (rising / falling / arch / descending staircase / zigzag); what note values and syncopation; which mode and does it use the raised 7th. **The melody is what makes it "that song"** — a prompt with perfect texture and no melodic description will sound like the genre and nothing like the track.
- **DYNAMICS — measure, don't assume:** is there an actual loudness arc, or is it flat-loud and built by adding layers? See `## Objective measurement` — the model's impression of "it keeps building" is usually *density*, not volume.

### run_code listening snippet (fetch verified working)
```ts
const fs = await import("node:fs");
const os = await import("node:os");
const cred = fs.readFileSync(os.homedir() + "/.dsh/.credentials.yaml", "utf8");
const key = cred.match(/^  OPENROUTER_API_KEY:[ \t]*(\S+)/m)?.[1];
if (!key) throw new Error("OPENROUTER_API_KEY missing from ~/.dsh/.credentials.yaml");
const b64 = fs.readFileSync("/tmp/suno-<slug>-chunk00.mp3").toString("base64");
const resp = await fetch("https://openrouter.ai/api/v1/chat/completions", {
  method: "POST",
  headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
  body: JSON.stringify({
    model: "google/gemini-4-hydrogen",
    max_tokens: 3000,  // hydrogen needs headroom; 900 truncates it
    messages: [{ role: "user", content: [
      { type: "text", text: "Chunk 1 of N (~00:00–00:30) of a song. " + ANALYSIS_QUESTIONS },
      { type: "input_audio", input_audio: { data: b64, format: "mp3" } },
    ]}],
  }),
});
const j = await resp.json();
if (j.error) throw new Error(JSON.stringify(j.error)); // never log the key
console.log(j.choices[0].message.content);
```
(`ANALYSIS_QUESTIONS` = the question list above, as a string.) Repeat per selected chunk; keep every answer labeled with its time range, then synthesize the full-track picture.

## Objective measurement — do this BEFORE trusting any description
The omni model's prose is useful for timbre and melody; it is unreliable for loudness, structure and instrumentation. Measure these with ffmpeg instead. All verified 2026-11-30.

```bash
FF=~/Library/Python/3.9/lib/python/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1
```

**Loudness arc** — is there really a crescendo? (5-second windows; loop, do not try one streaming pass.)
```bash
for i in $(seq 0 37); do S=$((i*5));
  "$FF" -hide_banner -ss $S -t 5 -i /tmp/suno-<slug>.mp3 -af volumedetect -f null - 2>&1 \
    | grep mean_volume | sed "s/^/$S /";
done
```
Flat within ~2 dB across the track = **no crescendo**; the "buildup" is layers. A track mastered loud from bar one cannot be prompted into a quiet start without contradicting the source.

**Compression / crest factor** — `astats` gives `Crest factor`. Orchestral/acoustic recordings run ~15–20 dB; a loud metal/pop mix runs ~6 dB. This alone distinguishes "orchestral" from "amplified" claims.

**Band energy per second** — the palette fingerprint. A **palette swap** ("changes equipment") shows up as a step change in the 4 kHz+ band, not as a loudness change.
```bash
for i in $(seq 0 189); do line="$i";
  for F in "lowpass=f=120:p=2" "bandpass=f=350:width_type=o:w=1.6" \
           "bandpass=f=1200:width_type=o:w=1.6" "highpass=f=4000:p=2"; do
    V=$("$FF" -hide_banner -ss $i -t 1 -i /tmp/suno-<slug>.mp3 -af "$F,volumedetect" -f null - 2>&1 \
      | grep mean_volume | sed 's/.*mean_volume: //; s/ dB//'); line="$line $V";
  done; echo "$line"; done
```
Read the **4 kHz+ column**: sustained level = one percussion/cymbals palette; a 6–8 dB drop = a palette change; a 15 dB+ collapse = a filter closing into the ending. **Verify a claimed ending**: exact `-91.0 dB` in all bands is digital silence.

**Pitch** — monophonic YIN (numpy is NOT installed; write it in pure Python) works on a solo line, and returns **zero usable frames on a dense choir or orchestra**. Validate the implementation on a synthetic sine before trusting a null result. If YIN finds nothing, ask the omni model for note names instead and treat them as an estimate, not a transcription. Never present estimated pitches as authoritative.

**Spectrogram** — `-lavfi showspectrumpic=s=1600x700:scale=log` gives a whole-track overview: look at the top edge for percussion texture and the very bottom for the low-end arc.

## Measured analysis — the toolchain that beats asking a model
All verified live 2026-12-03 on macOS arm64. Build once:
```bash
cd ~/.dsh/skills/suno-from-youtube
SUNO_TOOLS="$PWD/.toolchain" bash scripts/setup-toolchain.sh     # idempotent
export SUNO_TOOLS="$PWD/.toolchain"
```
Three venvs are created: `madmom-venv`, `demucs-venv`, `basicpitch-venv`. The setup script encodes the patches required to make them build — do not try to install these ad hoc, it will fail.

### Run it
```bash
cd ~/.dsh/skills/suno-from-youtube
export SUNO_TOOLS="$PWD/.toolchain"
$SUNO_TOOLS/demucs-venv/bin/python scripts/analyze.py /tmp/suno-<slug>.mp3 --slug <slug>
```
Outputs to `/tmp/suno-<slug>-analysis/`: `summary.txt` (read this), `chords.txt`, `sections.txt`, `chords.json`, `stems/{drums,bass,other,vocals}.wav`.

### What it measures, and why each one matters
| Measure | Tool | Why it beats the model |
|---|---|---|
| **Chord timeline + key + tempo** | madmom CNN (DeepChroma → CRF; RNN/DBN beats) | Models guess chords inconsistently. On Velonica two passes gave *three different* progressions; madmom gave `G C D E:min E:maj` and the loop `Em–C–D`. Tempo also settles the octave-halving problem (models said 102/172/176/181 BPM for one song; measurement said 136.4). |
| **Stems** | demucs `htdemucs` (MPS) | **The biggest fix.** Asking "is there a guitar?" of a *full mix* is why the La Signora session got contradictory answers twice. Separate first, then ask each stem. |
| **Per-stem crest / RMS / flatness** | librosa | Crest tells you compressed-vs-dynamic per element. Flatness gives distortion a number instead of "heavy". |
| **Envelope modulation spectrum** | librosa, DIY | Detects **gating / tremolo / rhythmic pumping** as a stable rate (Velonica: peaks at 4.56 Hz and 9.13 Hz — exact harmonics, i.e. a sixteenth/eighth gate). A **wah pedal** shows instead as a *moving* bandpass peak — track band centroid over time. Neither is reliably audible to a chat model. |
| **Audio → MIDI notes** | basic-pitch (ONNX) | Real note pitches + timing. Use for vocal range and melody contour. Still approximate — label it. |
| **Section map** | loudness + 4-band discontinuities | Boundaries from measurement, not guesswork. Velonica's 3:00 boundary (low band −41 dB) was invisible to the model. |

### Hard limits of the toolchain — say these out loud
- **No equipment identification.** You can measure "saturated, mid-forward, high-passed near 90 Hz". You **cannot** get "Marshall JCM800" or a pedal model name, and should not imply otherwise. What is measurable: harmonic-generation rate (drive amount), transfer-curve shape (tube vs solid-state), and room decay (reverb size).
- **Chord recognition degrades under distortion.** The script cross-checks mix-vs-bass chords and prints an agreement percentage. **If agreement < 60%, report the loop as uncertain** — do not present it as fact.
- **`other` stem ≠ guitar.** It is guitars + keys + everything that is not drums/bass/vocals. Hand it to the listening model, don't label it yourself.
- **Stems are approximations.** Separation artefacts appear as smearing; do not measure reverb tail from a stem.
- **Key detection returns the global key**, which may name a different mode than the tonic you hear. The report prints both the madmom key and the chord-histogram centre so the ambiguity stays visible.

## Asking the listening model about stems (do this instead of full-mix questions)
Once stems exist, the layer matrix should be run **per stem**, not on the mix. Naming an instrument class is SAFE on a stem (the stem *is* the class); the priming danger was always about asking which of several layers a *mix* contains.

Verified working 2026-12-03 on Velonica — four unambiguous answers where the full-mix matrix had been contradictory:
```
This is ONE isolated stem from a multitrack separation. Answer under 250 words.
1. WHAT IS IT? Pick the closest: DRUMS / BASS GUITAR / ELECTRIC GUITAR / ACOUSTIC GUITAR /
   KEYS-PIANO / SYNTH PAD / STRINGS / LEAD VOCAL / BACKING VOCALS / MIXED-OTHER / OTHER.
2. ATTACK: plucked, struck, bowed, blown, or electronic? How sharp is the transient?
3. REGISTER: low / low-mid / mid / high.
4. PLAYING: strummed chords, picked single notes, arpeggios, sustained pads, rhythmic stabs, or melodic runs?
5. HOW DISTORTED: clean, lightly driven, or heavily saturated?
```
Send a 20–30s clip per stem (44.1k → 96k mp3), not the whole file — cost and latency both drop.

**Cross-check every stem answer against the measured numbers.** On Velonica the numbers and the model agreed, which is the useful case:
| stem | crest | flatness | model answer |
|---|---|---|---|
| drums | 15.2 dB | 0.071 | DRUMS, struck, full-range, clean acoustic kit |
| bass | 14.3 dB | 0.0004 | BASS GUITAR, plucked, low, clean/warm |
| other | 20.1 dB | 0.0047 | ELECTRIC GUITAR, strummed chords + arpeggios, lightly driven |
| vocals | 17.1 dB | 0.022 | LEAD VOCAL + layered backing, tenor, breath-driven |

A **flatness near 0.0004** (the bass) is about as clean as an audio signal gets; **0.07** is bright/transient-heavy source material. If a stem claims "heavily saturated" while flatness is under ~0.01, believe the number. Note that **`other` can legitimately turn out to be just electric guitar** — but you must let the model say so, not assume it.

## Layer & structure matrix — run this on every song
Send **every 15s chunk** with a symmetric checklist (this is the blind pass that produced the correct answer on La Signora after two wrong ones):

```
For this 15-second excerpt answer with a compact checklist. For EACH item write YES / NO / UNSURE, then one short phrase of evidence.
- DISTORTED ELECTRIC GUITAR   - ELECTRIC BASS GUITAR   - ACOUSTIC DRUM KIT
- ORCHESTRAL PERCUSSION       - BOWED STRING SECTION   - BRASS SECTION
- CHOIR (many voices)         - SOLO VOICE (one singer) - SYNTH / ELECTRONIC ELEMENT
- PIANO / HARPSICHORD
Then: DENSITY 1–10. Then: LOUDER / QUIETER / SAME as a typical rock chorus.
```

Build a table of time × layer from the answers. That table **is** the arrangement, and it is what the lyrics box has to describe. A track that reads "density 7 → 3 → 8 → 9 → 4" is an **arch with a hole in it**, not a ladder; a track that reads "7 → 8 → 8 → 9 → 9" is a terraced build. Get this backwards and the render will not sound like the source no matter how good the tags are.

## The four things that actually make a render sound like the source
Ranked by how badly they were missed in the La Signora session, where five versions failed:

1. **The melody.** Step vs leap, contour, register, mode. Missing this is why a render sounds like the genre and not the song. Describe motion, not pitches: `stepwise chorale, conjunct motion no leaps, arch and descending staircase contour, mid-register restrained not soaring`. **Do not write `soaring`, `bel canto`, `maximum power`, `highest register` unless the audio genuinely does that** — those tags produce a generic epic aria and will override a stepwise tune.
2. **The dynamic shape.** Crescendo vs flat-loud-with-layers vs arch-with-a-breakdown. Measure it (`## Objective measurement`); do not infer it.
3. **The palette schedule.** When instruments enter, leave, or get swapped. Name the block and what changes in it.
4. **Harmony.** The chord loop, and whether it ever moves. `fixed 4-bar loop Dm Bb C A never modulating` is worth more than ten adjectives.

## Suno output (only after listening)

Per song, output:
1. **Header** — title/artist plus a 2–3 line "what I heard" evidence summary (BPM, signature sounds, vocal/language mix).
2. **Style of Music box** — compact comma-separated tags: genre/subgenre, BPM, key instruments, vocal type + language(s), mood, production traits. Default to ≤ ~200 characters (older Suno versions cap the box; v4.5+ allows more). NEVER use artist names — Suno rejects them; describe the sound instead.
3. **Lyrics box** — **original** lyrics that recreate the flow; do NOT copy the song's copyrighted lyrics verbatim. Match the observed section structure with `[Intro] [Verse] [Pre-Chorus] [Chorus] [Drop] [Bridge] [Outro]` tags, line length/syllable feel, rhyme density, ad-libs, and the exact language-mixing pattern heard (line-by-line / per-section / mid-line). Instrumental passages get `[Instrumental]`-style tags; for a fully instrumental track, provide a structure-only lyrics box and say so.

## Writing the boxes for Suno (verified 2026-11-30, La Signora session)

**Tag order is weight.** The front of the style box dominates. Never open with the *destination* (the heaviest section) — that makes Suno play the payoff from bar one and destroys any build. Open with the defining constraint (key/loop/melody), then palette, then production.

**Pipe tags carry section-level instruction; commas do not.**
```
[Verse | Stepwise Chorale | Conjunct Motion | Mid-Register Restrained | No Leaps | Hymn-Like]
```
Max ~7 elements, most important first. A long comma list inside a tag collapses.

**`[End]` on its own line.** Without a terminal tag Suno overruns, fades mid-verse, or cuts at the length limit (~85–90% effective).

**Word reliability** (community field-tested): `building intensity` works; **`crescendo` is on the ignored list** — use `building intensity`. Emotion words (`desperate`, `haunting`) beat technique words (`minor key with reverb`). `ethereal`, `lush`, `shimmering`, `realistic` are unreliable.

**Two-vocal arrangements: the female gets eaten.** Verified failure pattern (Velonica session, 2026-12-03). A style box describing a male tenor *and* a female vocal returns one solo voice, and it is nearly always the male. Three causes, all fixable:
1. **Shared descriptors blend the two.** `belted`, `sustained`, `high notes`, `tenor` applied globally get averaged into one mid-register instrument. A tag that says `Belted High Tenor` on the chorus while the style box says "female" fights itself — Suno resolves the conflict by picking one.
2. **`airy`, `intimate`, `breathy`, `fragile` are the weakest words in the vocabulary.** They are texture words, and texture is the first thing lost under a dense wall-of-sound mix. They do not survive 12 seconds of distorted guitar.
3. **A second vocal needs its own bars**, not a descriptor.

**Sequencing two voices with ad-libs — the handoff trick.** A duet fails because
Suno has to *infer* when the voice changes. Ad-libs make the change audible and
unambiguous, because they are a different timbre appearing at a known word:

- **Open the male section with a verbal cue.** `Yo.`, `Check.`, `Yeah.`, `Uh.` on
  its own line before his first lyric. This is a real, genre-conventional signal
  and it makes the rap entrance concrete rather than implied.
- **Close the female section with a soft tail** so her exit is heard:
  `(fading...)`, `(hmm...)`, `(ahh...)`.
- **Hand off mid-line** where you want overlap: `...I'm still here [yeah]` puts
  his voice *under* her last word instead of in a new section.
- **Keep ad-libs 1–3 words.** Anything longer gets promoted to a lead line and
  takes over the section — the same failure as a long standalone bracketed line.

English ad-libs are the safest way to sprinkle English into a Japanese song,
because they are genre-normal in both languages and do not risk switching the
whole section's language. Reserve full English *phrases* for chorus ends.

Do not put ad-libs in every line. Two or three per verse reads as production;
one per line reads as a broken vocal.

Working substitutions:
| Weak | Use instead |
|---|---|
| `airy`, `intimate`, `breathy` | `sparse`, `alone`, `uncompressed`, `dry close-mic`, `soft`, `hushed` |
| `fragile intimate vocal` | `small voice`, `held back`, `almost whispering`, `no vibrato` |
| `high above the dense wall` | `instruments drop away for her`, `band nearly silent under her` |

**Rule: one vocal descriptor per section.** If the chorus is hers, the tag says `female` and nothing about tenors. If a verse is his, it says `male` and nothing about her. Never describe both voices in the same tag — that is the blend trigger.

**Backing vocal interjections** work well when formatted as a bracketed line, and are the cheapest way to get a second timbre in without a second singer:
```
[Male rap line here]
[Soft female, distant: ooooh ...]
```
Keep them to 2–4 words or one sustained vowel. Long interjections get promoted to a lead line and take over the section.

**Range-vs-register:** a voice that should be *high and soft* needs both properties named separately. `soprano` sets pitch; `soft` and `hushed` set level. Writing only `soprano` gets you a soprano at full operatic force, which is the opposite of airy.

## Producer-style brief — the durable prompting guide

**Read `suno-lab/docs/suno-producer-style-guide.md` before writing a complex
style box.** It contains the full producer-brief architecture, the under-1000-
character constraint, the measured Amazing Me handoff pattern, lyric budgeting,
local repair workflow, and the one-variable-at-a-time eval protocol.

Core rule: **Identity → Pulse → Players → Performance → Arc → Mix → Constraints.**
Section behavior must be described as musical behavior in the style brief, not
left solely to a bracket tag. A long instrumental opening is described as an
extended full-band passage before the first vocal; `[Intro | 12 Bars]` does not
allocate bars.

For two singers, keep the female's timbre and lyric roles stable, give each
voice a named role, and use ad-libs that begin **under the current singer**
before the next voice enters. Never silently recast the user's singers while
borrowing a sequencing pattern from another song.

**CONFIRMED WORKING METHOD (user report, Velonica, 2026-12-03).** The
producer-style arrangement brief plus the female/male role-casting and ad-lib
handoff pattern produced a render the user said **worked well and sounded like
Velonica**. Treat this as a validated starting recipe, not just a hypothesis:

1. Put the arrangement arc in the **style brief**, including the extended
   instrumental opening, break and outro — not only in section tags.
2. Keep the style box **under 1000 characters**; use prioritized musical
   behavior rather than a tag cloud.
3. Give each singer a **named role and explicit section ownership**, with an
   explicit `Do not use one continuous vocalist` constraint.
4. For female-anchor/male-burst alternation, begin the male's short ad-libs
   **under the female's current line** before his burst; return to her after it.
5. Use **Variety=0** for diagnosis, Style Influence Strong, and the Vocal Gender
   dropdown. Change one variable per test.
6. Preserve working sections. Repair weak sections locally with Replace Section
   or Extend rather than rerolling the whole song.

**User-confirmed customization:** the female preference is **not a normal
mid-register voice**. It is a **soft, airy, breathy, high-pitched female lead
with glitchy pitched-up vocal chops**, high above a dense wide guitar wall,
with intimate close-mic detail, light reverb and delay. Keep this timbre when
the user says "my female singer".

A second, distinct layer is a **distant processed female ghost-vocal echo**
singing short lyric fragments **under the male rap**. It is not the same as the
female chorus lead. Preserve both roles:
- **Lead:** high airy breathy glitchy female choruses, vocal-forward.
- **Ghost layer:** distant processed female fragments underneath male rap.

Do not flatten these into a generic "soft hushed mid-register female" description.
The user's v9 also uses around **120 BPM**, Japanese lo-fi rock, and a dense wide
guitar wall rather than the earlier nearly-silent chorus arrangement.

Evidence status: **user-confirmed successful render**, but not yet independently
scored in `evaluations` because no render file was supplied. Do not upgrade this
to a measured A/B claim until an audio file and settings are recorded.

## The measured "female-anchor / male-burst" split

Verified 2026-12-03 by running a 13-chunk voice map over **WHITE JAM - Amazing Me**
(3:12, 115.4 BPM, F# major) — a real hit with the exact male/female/call-and-response
pattern the user wanted. Source: https://www.youtube.com/watch?v=M9FPQjm4rzU

**The split is not 50/50.** Female leads ~2/3 of lead-vocal time. Male rap is a
series of **10–15 second inserted bursts**, never a co-equal verse section.

**The handoff rule that actually sequences it:**
```
female singing
   └─ male ad-libs (yeah / go / let go) start 2-6s BEFORE the switch,
      while she is still on lead          ← the bridge
male takes lead, female exits
   └─ she re-enters ~10-15s later
```
Every single male entrance in the track was preceded by this ad-lib bridge.
Without it, two-voice prompts tend to collapse into one blended singer.

**Other measured behaviours:**
- Male as **backing layer**, not lead: rhythmic chants under her final-section melody;
  `Still` / `Oh` interjections between her chorus phrases.
- A spoken **`Let's go` / `Yo` cue** launches several male sections.
- **True unison is rare** — brief overlaps only; almost everything is strict
  alternation.
- **English code-switching pattern:** short repeated English hook phrases at
  chorus ends, and English fragments in *parentheses* as ad-libs. Verses stay
  predominantly Japanese with occasional English words.
- **Layered female harmonies** on repetitive refrain tails (`stay stay stay`).

**Do NOT write both the Japanese line and its romaji into the lyrics box.** The
user's own source had them side by side; Suno would sing the romanization as
extra syllables. Pick one script only.

**Application:** for a female-led track with male rap, do not write
"male verses / female choruses". Write "female anchor, male rap bursts after a
female block, male ad-libs bridge every handoff", and name the roles explicitly
using the casting pattern in the next section.

## Multi-voice casting — the technique real users actually get to work

**This overturns the "keep the style box to one dense line" advice below, for the two-voice case only.** Verified 2026-12-03 by pulling actual published Suno style prompts off a public playlist ([LuriMari](https://suno.com/playlist/810cc4a8-de2e-4334-badf-10f706c30db1)) — these are prompts people shipped songs with, not theory.

The pattern is **named roles, not adjectives**:

```
Twin vocal performance with equal presence.
Verse A is performed by Luri only.
Verse B is performed by Mari only.
Do not use one continuous vocalist.

Luri:
Low husky tone, cool, sharp, rhythmic delivery.

Mari:
Bright cute high tone, expressive, playful but aggressive delivery.

They alternate clearly between Verse A and Verse B.
Hooks are performed in unison by both voices together.
```

Why this works and "female vocal" does not:
1. **Each voice gets its own labelled block**, so Suno treats them as two entities rather than averaging one description.
2. **Role assignment is explicit** — "Verse A is performed by Luri only" is a casting instruction, not a timbre hint.
3. **`Do not use one continuous vocalist.`** is a direct negative aimed at the exact failure mode we hit.
4. **Section labels are referenced by name** (`Verse A`, `Verse B`, `Hooks`), so the lyrics box can use the same words and the mapping is unambiguous.
5. **Unison is specified where wanted** — "Hooks are performed in unison by both voices" — so blending is a decision, not an accident.

Another published variant assigns by function instead of section letter:

```
Luri performs ALL rap sections only.
Luri handles all verses and pre-choruses.
Mari performs ALL hook / chorus sections only.
Do not swap vocal roles.
Do not mix voices within the same section.
Maintain consistent vocal roles throughout the entire song.
```

And these boxes run **long** — 800+ characters, multi-line, with prose sentences. So the "one dense line" rule below is wrong for complex vocal casting. Long is fine **when the length is structured** (labelled blocks) rather than a comma soup. What kills a style box is unstructured length, not length.

**Apply to our case:** give the male and female invented role names (or use `Male Voice` / `Female Voice`), state which sections each owns, add the anti-blend negative, and keep the descriptive blocks short. Use the same role names in the lyrics box tags.

## Style box length — the box is not free space
The style box is a controlled vocabulary, not a paragraph. **Unstructured** length makes Suno ignore or blend later clauses, and the most-crowded clause is always the quieter voice. Note the multi-voice exception above: labelled, block-structured boxes run 800+ characters and work fine. The rule is *structure*, not brevity — but for a single-voice song, one dense line is still the safest default.

Two specific traps, both seen in real boxes:
- **Contradiction inside the box.** A box that opens `dense loud rock mix, heavy compression` and later asks for `fragile intimate vocal` has described a signal that cannot exist — the compressor wins. To get an intimate section, the *section tag* must remove the density: `[Chorus | Female | Alone | Band Nearly Silent | Sparse]`.
- **Style box vs. lyrics box disagreement.** If the box describes a different arrangement than the section tags (box says "piano bridge, half-time verse, sudden stop" while the tags say a straight rock build), Suno follows the **style box** and the tags become decoration. Commit to one arrangement; keep both consistent.

**Bilingual mixing.** For "mostly Japanese with a few English words", the pattern that works is **English only in short, high-impact slots** — one or two words per chorus line, never a full line. Mark it in the tag (`Japanese with English phrases`) and write the English inline in Latin script. A full English sentence inside a Japanese section makes Suno switch the whole section to English.

**Duration follows tag length.** More words in a section tag = more bars. Use this deliberately: a long `[Interlude]` gets you an instrumental passage; a long `[Outro]` invites a fade.

## Section budget — stop guessing the length, but don't trust `12 Bars` either

**CORRECTION (2026-12-03, after checking Suno docs and community references): writing `[Intro | 12 Bars]` does not work.** Earlier in this session I told the user to put bar counts in section tags and that it would extend instrumental sections. It does not. Suno has no bar-count parameter, and the bracket contents are treated as loose adjective hints, not quantities.

**Where the bar count DOES belong: in your own planning.** It is the arithmetic that tells you how many lyric lines a section needs. It is not a message to Suno.

### THE OFFICIAL CONTROLS — use these before writing creative workarounds
Full detail with citations: `docs/suno-prompting.md` in the DSH workspace. The four that change how we prompt:

| Control | Where | Why it matters |
|---|---|---|
| **Exclude** field | Custom → Advanced Options | The **official** home for negatives. Stop appending `no guitar, no drums` to the style field — it competes for weight with the positive tags. |
| **Vocal Gender** selector | Custom → Advanced Options | The **official** mechanism for forcing male/female. If a female part renders male, set the dropdown on that generation; repeating the word "female" in a tag is the weaker lever. Docs say to use both together. |
| **Style Influence** slider | Custom mode | Loose → Strong. **Set to Strong for reference recreation.** This is the real strictness lever we were missing — we were trying to buy fidelity with wording. |
| **Weirdness** slider | Custom mode | Safe → Chaos, 50% = normal. For faithful recreation, **below 50%**. Avoid `v6-wild`, which deliberately diverges from the prompt. |

### Length: one pass is 8 minutes, not 3
> "Today, Suno can generate **up to 8 minutes** of music in a single generation across v6, v6-wild, and v6-mini." — [Suno Help](https://help.suno.com/en/articles/13924929)

This **overturns** an earlier claim in this skill that a 4:36 arrangement needs multi-generation assembly. It does not — it fits in one pass. Adherence still decays over a long generation (community-reported), so the back half simplifies, but the length ceiling is not the constraint. **Try one pass first.**

### Repair before regenerating
For a section that came out too short, wrong, or missing: use **Replace Section** (Pro/Premier) on that block with a corrected prompt, or **Extend** for a bad ending. This is a post-generation correction loop and is far more reliable than trying to steer the initial prompt. Do not regenerate the whole song and hope.

### MIDI is a real input (this overturns an earlier claim)
Suno accepts **`.mid` / `.midi` upload directly** (Pro/Premier, desktop, Simple mode). Uploads: free plan 60s, Pro/Premier **8 minutes**.
— [MIDI](https://help.suno.com/en/articles/14594177), [Audio uploads](https://help.suno.com/en/articles/6141569)

The skill previously said pitches were uncontrollable without a third-party sequencer. That is wrong: **MIDI upload binds real pitches.** Our `analyze.py` already produces MIDI via basic-pitch, so a reference-derived melody can be fed to Suno directly. Official framing: *"Your MIDI shapes the bones of the song. Your prompt shapes everything else."*

### What the references actually say
- **Suno has no official tag list and no bar/timing syntax.** Tags like `[Verse]`/`[Chorus]` are hints about the song's shape ([thesis.app](https://thesis.app/blog/suno-lyrics-format)). There is no duration control in the lyrics box.
- **Instrumental breaks max out around 4–8 bars "no matter what I put"** — the community workaround is to write *multiple* break tags in a row rather than one long one ([r/SunoAI instrumental break lengths](https://www.reddit.com/r/SunoAI/comments/1o1ehpm/instrumental_break_lengths/) — the thread body did not load here, so this is the search snippet, not a verified read).
- **Solo/break sections "tend to keep very short, usually 15–30 seconds max"** even with specific prompts ([r/SunoAI longer solos](https://www.reddit.com/r/SunoAI/comments/1lfhlog/request_how_to_make_longer_solosinstrumental)).
- **"Long instrumental breaks, solos, and extended bridges almost never appear in a one-pass generation. You build them later."** And: *"Suno doesn't reliably invent instrumental filler to stretch runtime. `[Instrumental]` tags may add a measure or two but won't carry a real solo section."* ([Suno Field Guide](https://github.com/mttkllr/suno-field-guide))
- **Tag count is a budget, not a wishlist:** ~3–5 tags for simple songs, 8–15 for detailed control, ~20 absolute maximum. A long pipe tag also has a strict **7-element cap** — beyond that the multi-element tag collapses. ([Suno Field Guide](https://github.com/mttkllr/suno-field-guide))
- **Prompt adherence decays after 30–60 seconds** within a single generation; later sections drift and simplify. Front-load anything that must be guaranteed.

### So: how do you actually get a long instrumental section?
Ranked by reliability:

1. **Let the one pass run.** v6 allows 8 minutes. Leave the instrumental block in the prompt with `No Vocals` and enough surrounding lyric material that the song has room — then repair if it compresses. Do not pre-emptively split a song that fits in one generation.
2. **Replace Section** on the block that came out short, with the instrumental described in the replacement prompt. Post-generation correction beats prompt steering.
3. **Repeat short break tags.** Where you want one 16-bar break, write four `[Melodic Interlude]` tags in sequence. Each tends to land around 4–8 bars (community claim, unverified).
4. **Separate generation + Studio stitch**, only if 1–3 fail. Instrumental block as its own prompt, or Persona.
5. **Assemble-from-parts.** Lock BPM and key at the front of the style field, generate 4–6 candidates with identical values, cut on the downbeat. Last resort, but explicit community support for "full-length tracks with instrumental breaks... things Suno rarely produces in a single pass."
6. **`[Instrumental]` + a duration tag** — write it if you like, but expect a measure or two, not 16 bars.

Extend note: community reports **v5.5 Extend sometimes returns a different song**; official docs describe Extend working normally. Treat as a possible temporal bug, and test before relying on it.

### Two more reliable syntaxes the field guide documents
These are worth an A/B before anything exotic, because they change *actual audible content* rather than hoping a bracket is parsed as a number:

- **Inline ad-libs inside a lyric line** — square brackets *mid-line*, not as a section header:
  `I'm on top [yeah!] of the world [ooh]`
  This is the documented route for non-melodic vocal sounds, interjections and background flecks. Use it when you want a distant `oooh` under a rap line. Keep to 2–3 per verse; every-word bracketing overloads it.
- **Parentheses for background vocals**, with a volume convention:
  `(fading away...)` = quiet background, `(RISE UP NOW!)` = loud background.
  Parentheses read as hierarchical subordination, which is exactly the relationship a distant soprano fleck has to a lead rap.

Both beat `[Soft female, distant: ooooh ...]` on its own line for *small* interjections — a standalone bracketed line is more likely to be promoted into a lead section. Reserve standalone lines for a real call-and-response, and use inline brackets/parentheses for texture.

### Keep the bar arithmetic — for lyric budgeting
```python
bars = seconds * bpm / 60 / 4              # 4/4
lines_needed = bars * syllables_per_bar / syllables_per_line
```
At 136 BPM a bar is ~1.76s. A verse block of 74s is **42 bars** — at 6 lines per 8 bars you need roughly **30 lyric lines**, not 8. Getting this right stops Suno from compressing your verse because you only gave it four lines.

### Worked example: the Velonica bars question (4:36.7s, 136.4 BPM, 157 bars total)

The user asked for a 4:36 arrangement with three long instrumental blocks. Measured section lengths gave:

| Section | Original | One-pass reality |
|---|---|---|
| filtered intro | 8.2s (4.7 bars) | ~4–8s |
| full-band, no vocal | 8.2 → 33s = **25s (14 bars)** | ~4–8 bars unless split out |
| verse block | 33 → 107s = **74s (42 bars)** | needs ~30 lines, not 8 |
| guitar break, no vocal | 107 → 120s = **13s (7 bars)** | ~4–8 bars |
| final cycle | 120 → 255s = **135s (77 bars)** | the part that survives best |
| instrumental outro | 255 → 276.6s = **22s (12 bars)** | ~4–8s |

**The honest recommendation to give the user in this situation — offer both, do not quietly pick one:**

- **Single pass (try this first):** v6 allows 8 minutes, so 4:36 fits. Give the instrumental blocks `No Vocals`, budget the lyric lines against the measured bars, and repair short blocks with Replace Section afterwards. Only if that fails do you sacrifice blocks — and say which ones.
- **Built from parts:** write separate prompts for (a) intro + first verse, (b) the instrumental break, (c) the outro, then stitch in Studio with BPM/key locked. This preserves the full 4:36.

Do not promise a one-pass prompt will reproduce a 4:36 song. It will not, and saying so is the whole point of this section.

### Measure the vocal-free stretches; don't infer them from loudness
A **full-band level drop finds nothing** on this track: below median−12 dB the only hit is the final 2.3s. Velonica stays loud the whole way, so level tells you nothing about where the voice stops.

What works is the **vocal band, 300–3000 Hz**, smoothed over ~1s, against that band's own median:

```python
import librosa, numpy as np
y, sr = librosa.load(wav, sr=22050, mono=True)
S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
f = librosa.fft_frequencies(sr=sr, n_fft=2048)
m = (f >= 300) & (f <= 3000)
v = 20*np.log10(S[m].sum(axis=0) + 1e-10)
vs = np.convolve(v, np.ones(int(sr/512))/(sr/512), mode="same")   # ~1s smoothing
q = vs < (np.median(vs) - 6)          # 6 dB below the track's own vocal-band median
```
Then group `q` into runs and keep stretches ≥1.5s. On Velonica that returned **0.0–8.2s** (the filtered intro). The 107–120s and 255s gaps are filled by lead guitar and by a ringing chord, so the band stays populated — **the omni model's YES/NO vocal question on overlapping chunks is what localises those**, and the two methods should be cross-checked, not trusted alone.

### What to actually do about it
1. **Do not write bar counts into tags expecting a length change** — see the correction at the top of this section. Use them for lyric budgeting only.
2. **Budget the lyric lines.** A verse with 6 lines ≈ 8 bars ≈ 14s at 136 BPM. If the original verse block is 74s you need ~30 lines, not 6, or Suno will compress the section to fit what you wrote.
3. **Never leave a long instrumental block to one short tag.** Either repeat the break tag several times, or repair it with Replace Section afterwards.
4. **Try one pass before planning a build.** v6 allows 8 minutes, so a 4:36 song fits. Only escalate to Assemble-from-parts if Replace Section and Extend have both failed.
5. **Say which blocks you are skipping.** If you drop a 25s instrumental opening, tell the user you dropped it and why, and say what length to expect.

**Set the sliders, not just the words.** For faithful recreation: Style Influence → **Strong**, Weirdness → **below 50%**, exclusions in the **Exclude** field, Vocal Gender set on the **dropdown**. Wording alone is the weaker lever; this is the single biggest prompting upgrade available.

**Genre clouds pull together** — `orchestral, epic, cinematic, dramatic` are tangled and will summon each other. To stay in one, explicitly exclude the neighbours (`not cinematic trailer music`, `no electric guitar, no synths, no drum kit`).

**Note names in the lyrics box are SUNG AS LETTERS.** `F G A B♭` becomes "eff gee ay bee-flat" and the model invents its own tune for those syllables. There is no prompt-level way to specify pitches.

**But there IS a real route: upload MIDI.** Suno accepts `.mid` / `.midi` directly in Simple mode (Pro/Premier, desktop) — [Using MIDI files in Create](https://help.suno.com/en/articles/14594177). Official framing: *"Your MIDI shapes the bones of the song. Your prompt shapes everything else."* Our `analyze.py` produces MIDI via basic-pitch, so a reference-derived melody can be handed to Suno as a file rather than described in words. Say this instead of implying the lyrics box can do it, and do not claim a third-party sequencer is required.

**Writing lyrics that sit on a stepwise melody:** short syllables on adjacent scale degrees. Avoid `Ah`, long melisma syllables, exclamations and wide-open vowels — those instruct a singer to belt, which fights a chorale.

**Audio Influence (upload a reference) is the strongest lever of all** — it conditions on the real recording instead of your description. Two hard constraints:
- **Copyrighted masters are rejected** ("This audio matches an existing recording"). Do NOT help circumvent this — no pitching, filtering, re-recording or noise-adding to defeat a content-ID match. Offer the legitimate alternatives instead: the user records/hums the melody themselves and uploads that, or generate a first pass and feed that render back in.
- With audio influence on, **strip the structural prose out of the lyrics box**. Long production directions fight the reference audio and usually win, because they are more specific than the clip.

**Extend is the guarantee, prompting is only a hint.** For anything that must carry over (a riff, a loop, a build), generate the first section, save it as a Persona, then Extend — Extend continues the actual audio. Standalone sections stitched by description invent new music, which is the single most common cause of "it doesn't sound like the song". Officially, Extend lets you drag to choose *how much of the original is kept and where the extension begins*, and **Get Whole Song** stitches it back together automatically — [How do I make my song longer?](https://help.suno.com/en/articles/2409601).

## Multiple songs & cleanup
- Process songs sequentially with unique slugs; run the stale-chunk cleanup before EVERY song.
- When done, remove ONLY that song's verified temp files (`/tmp/suno-<slug>.*`, which includes its `-chunk` files). Never glob-delete generic `/tmp/suno-chunk*` or other slugs — another session may be mid-analysis on them.

## Failure handling
- yt-dlp errors (age-restriction, geo-block, bot check): report the concrete stderr and ask the user how to proceed before trying other player clients.
- API errors: print the error body (401/402/429 etc.) WITHOUT the key, and stop. Do not substitute a guess.
- 401 "API key expired" is a known failure mode (OpenRouter keys can carry expiry dates): ask the user for a fresh key, update the `OPENROUTER_API_KEY` ref in `~/.dsh/.credentials.yaml`, verify with a one-chunk probe, and resume. Already-downloaded songs and chunks stay usable — no re-download needed.
- **Streaming-filter timeouts:** a whole-track `aspectralstats`/`ametadata` pass run under a short timeout gets backgrounded and never finishes writing its output file, leaving a `FileNotFoundError` downstream. Loop over `-ss/-t` slices instead — restartable, and no partial files.
- **When a user says "it doesn't sound like the song" twice, stop rewriting the prompt.** That is the signal that a *dimension of the analysis is missing*, not that the adjectives need tuning. Ask which of the four ranked factors (melody / dynamics / palette schedule / harmony) was never measured, and go measure it. Five consecutive rewrites of the same prompt is the failure mode this skill exists to prevent.
- **If a measurement exists, run it before reporting a model estimate.** On Velonica (2026-12-03) two listening passes produced three different chord progressions and were reported as "best-supported"; madmom's chord recogniser, one command away, settled it as `Em–C–D` in E minor. Reporting model guesses as conclusions when a measurement was available is the failure this section exists to prevent.
- **Two model passes that disagree are not evidence of anything.** They are evidence that the dimension needs measuring. Do not average them, and do not call the majority "best-supported".

## Honesty rules
- Never present a model estimate as a transcription. If pitches are estimated, say so in the output.
- If a verdict came from a leading question, it is not evidence — rerun it blind before reporting it.
- Do not claim a structural feature (a crescendo, a modulation, a breakdown) that was inferred from genre convention. Measure it or label it as a guess.
- When a previous answer was wrong, say which measurement overturned it. The user is calibrating trust, not just collecting prompts.
