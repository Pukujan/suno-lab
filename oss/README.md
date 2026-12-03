# OSS we depend on

Every tool in the analysis pipeline, with the version actually verified on this
machine and how it was verified. Kept in `oss_tools` in the database too, so
queries can join against it.

Last verified: **2026-12-03**, macOS arm64, Python 3.9.6 system + uv-managed 3.10/3.11/3.12.

## Audio analysis

| Tool | Version | License | Purpose | Verified how |
|---|---|---|---|---|
| **yt-dlp** | 2025.10.14 | Unlicense | Download reference audio | `yt-dlp --version`; successfully fetched a 5.5MiB mp4 |
| **ffmpeg** (imageio_ffmpeg binary) | 7.1 | LGPL/GPL | Convert, split, measure loudness/crest/bands | `-i` on a real file; all measurements produced numbers |
| **madmom** | 0.16.1 | BSD (research) | Chord recognition, key, beat/downbeat, tempo | Produced `Em-C-D` loop and 136.4 BPM on real audio |
| **librosa** | 1.0.1 | ISC | Chroma, onset, spectral flatness, envelope modulation | `beat_track`, `chroma_cqt`, `vocal_free_stretches` all returned data |
| **demucs** (`htdemucs`) | torch 2.15.0 | MIT | Stem separation: drums/bass/other/vocals | Separated a 45s segment into 4 stems, MPS GPU |
| **basic-pitch** (ONNX) | latest | Apache-2.0 | Audio → MIDI notes | `predict()` importable and ran; feeds the MIDI-upload path |
| **soundfile** | 0.14.0 | BSD | Write stems (torchaudio lost its encoder) | Wrote 4 stem wavs |

## Build notes that cost real time

- **madmom needs three patches** to build and run on modern Python:
  `from collections import MutableSequence` → `collections.abc`, `np.float` →
  `np.float64` across ~18 files, and `--no-build-isolation` with Cython/numpy/
  setuptools pre-installed. Encoded in
  `~/.dsh/skills/suno-from-youtube/scripts/setup-toolchain.sh`.
- **demucs CLI is unusable here**: `torchaudio.save` now requires TorchCodec,
  which has no arm64 wheel. Call `demucs.api` directly and write with
  `soundfile`.
- **basic-pitch needs the ONNX backend** — no TensorFlow wheels for arm64 macOS.
  Also needs `setuptools<81` because its `resampy` dep imports `pkg_resources`.
- **All uv dirs must be redirected** (`UV_CACHE_DIR`, `UV_TOOL_DIR`,
  `UV_PYTHON_INSTALL_DIR`) — the defaults under `~/.cache/uv` are not writable
  under the DSH sandbox.

## Models (not OSS, but dependencies)

| Model | Provider | Use | Cost |
|---|---|---|---|
| `google/gemini-4-hydrogen` | OpenRouter | Listening passes, stem ID, timbre/mood | ~$1.50/M in, $7.50/M out |
| `qwen/qwen3.8-omni-flash` | OpenRouter | Cheap routine passes only — truncates and primes | ~$0.15/M in |

## Services

| Service | Role | Notes |
|---|---|---|
| **Octo** (`octodb.design-bakery.com`) | Workspace DB, RAG, epistemic claims, file store | Postgres 16 via `POST /api/workspaces/<id>/query`. Cloudflare blocks the default Python UA — set any UA. |
| **Suno** | Generation target | v6 / v6-wild / v6-mini, up to 8 min per generation |

## Registering a new tool

```python
import octo
octo.query(f"""
  insert into oss_tools (name, kind, repo_url, license, version, purpose,
                         verified_at, verified_how)
  values ('tool', 'library', 'https://github.com/...', 'MIT', '1.2.3',
          'what it does for us', now(), 'ran X on real audio, got Y')
  on conflict (name, version) do update set
    verified_at = now(), verified_how = excluded.verified_how
""")
```

Rule: **`verified_how` must describe an actual run, not an install.** "pip
installed it" is not verification — madmom installs fine and then crashes at
runtime.
