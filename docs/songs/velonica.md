# Per-song notes — Velonica (Aqua Timez, BLEACH OP9)

Reference: https://www.youtube.com/watch?v=zeN8dKhM-0g
Duration 276.6s (4:36.6). Slug `velonica`, song id `539a6fd5-d5a7-4b28-9827-9726d310098a`.

## Measured facts

| Property | Value | How |
|---|---|---|
| Tempo | **136.4 BPM** | madmom RNN/DBN beats, median inter-beat 0.440s. Model estimates said 102/172/176/181 — all wrong. |
| Key | **G major** (bass stem: E minor) | madmom CNN key. The bass stem reading is the one that matches the chords. |
| Chord loop | **Em – C – D** | madmom DeepChroma + CRF. Time share: D 25.0%, C 24.4%, G 22.4%, Em 11.8%, E 7.1%. |
| Loop confidence | **62%** mix-vs-bass agreement | Below the 60% line under distortion, so the loop is well-supported but not certain. |
| Crest factor | 9.8 dB | Heavily limited, loud mix. |
| Spectral flatness | 0.0278 | Low for a rock track. |
| Onset rate | 2.9/s | |
| Envelope modulation | **4.57 Hz and 9.13 Hz** | Exact harmonics = a rhythmic gate at eighth/sixteenth rate. |

## Structure, measured

```
 0.0– 20.0s    20.0s = 11.4 bars   filtered intro (top −31.8 = dull)
20.0– 49.0s    29.0s = 16.5 bars   full band, no vocal
49.0–108.0s    59.0s = 33.5 bars   verse/chorus block
108.0–136.0s   28.0s = 15.9 bars   guitar-led break, no vocal
136.0–179.0s   43.0s = 24.4 bars   chorus block
179.0–257.0s   78.0s = 44.3 bars   final block
257.0–271.0s   14.0s =  8.0 bars   instrumental outro
271.0–276.6s    5.6s =  3.2 bars   digital silence (mean −55 dB)
```

Total **157 bars**. Vocal-free, confirmed two ways:
- vocal-band scan (300–3000 Hz): **0.0–8.2s** only — under-reports
- omni YES/NO on overlapping 20s chunks: **no vocal 0–33s, 107–120s, 195–200s, 255–end**

The band method misses 107–120s and 255s because lead guitar and a ringing chord
fill that range. Cross-check both; trust neither alone.

## Stems (demucs htdemucs)

| Stem | Crest | Flatness | Model verdict |
|---|---|---|---|
| drums | 15.2 dB | 0.0713 | DRUMS, struck, full-range, clean acoustic kit |
| bass | 14.3 dB | 0.0004 | BASS GUITAR, plucked, low, clean and warm |
| other | 20.1 dB | 0.0047 | **ELECTRIC GUITAR**, strummed chords + arpeggios, lightly driven |
| vocals | 17.1 dB | 0.0223 | LEAD VOCAL + layered backing, tenor, breath-driven |

Flatness 0.0004 on the bass is about as clean as audio gets. Four unambiguous
answers, where full-mix questions had flip-flopped between guitar/synth/unsure.

## What went wrong in our first attempts

1. **Reported model chord guesses as conclusions** when madmom was one command
   away. Two passes gave three different progressions; measurement settled it.
2. **Asked "is there a guitar?" of a full mix** — the reason the layer matrix
   contradicted itself across chunks. Stems fixed this.
3. **Told the user `[Intro | 12 Bars]` would lengthen the instrumental.** It does
   not; Suno has no bar syntax.
4. **Wrote a vocal line through the 25-second band-only opening**, so Suno had no
   reason to hold the band. The block then did not exist at all.
5. **Budgeted 60 bars of lyrics against a 157-bar song.** Suno compresses to what
   you wrote.
6. **Tried to force a female vocal with tag wording** when Vocal Gender is an
   official dropdown.

## Session history

| Session | Hypothesis | Outcome |
|---|---|---|
| `bars-correction` (78279566) | one pass under the 8-min ceiling + lyric budget beats a multi-generation build | open |

## Prompt versions

| v | Model | Weirdness | Style Infl. | Vocal gender | Change |
|---|---|---|---|---|---|
| 1 | v6 | 35 | strong | — | baseline |
| 2 | v6 | 35 | strong | female | band drops for her; airy/intimate removed; gender set explicitly |
