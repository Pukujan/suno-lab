#!/usr/bin/env python3
"""
analyze.py -- measured audio analysis for suno-from-youtube.

This runs INSIDE the demucs venv (it needs torch + librosa + soundfile).
Everything here is a MEASUREMENT, not a model opinion. Its job is to produce
numbers that a listening model cannot reliably give: chords, key, tempo,
stems, per-stem dynamics, gating/tremolo rate, distortion, and section map.

Usage:
  export SUNO_TOOLS=~/.dsh/skills/suno-from-youtube/.toolchain
  $SUNO_TOOLS/demucs-venv/bin/python analyze.py /tmp/suno-<slug>.mp3 --slug <slug>

Writes (all under --outdir, default /tmp/suno-<slug>-analysis/):
  summary.txt          human-readable report -- read this first
  chords.txt           full chord timeline
  sections.txt         section boundaries + density/band map
  chords.json          machine-readable
  stems/<name>.wav     separated stems (drums, bass, other, vocals)

IMPORTANT HONESTY NOTES baked into the output:
  * Chord recognition degrades under heavy distortion. Cross-check the
    bass-stem reading; if they disagree the report says so.
  * Key detection returns the global key, which may be a mode of the tonic you
    actually hear. Both the madmom key and the chord-histogram centre are
    printed so you can see the ambiguity instead of being handed one answer.
  * Stem separation is approximate. "other" is guitars+keys+anything not
    drums/bass/vocals -- never report it as "guitar" without the listening
    model agreeing.
"""

import argparse
import json
import os
import subprocess
import sys
import wave
from collections import Counter
from pathlib import Path

import numpy as np

FF_DEFAULT = os.path.expanduser(
    "~/Library/Python/3.9/lib/python/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1"
)
FF = os.environ.get("FFMPEG", FF_DEFAULT)
TOOLS = Path(os.environ.get("SUNO_TOOLS", "/tmp/suno-tools"))
MM = TOOLS / "madmom-venv" / "bin" / "python"


# --------------------------------------------------------------------------- io
def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def to_wav(src, dst, sr=44100, mono=True, start=None, dur=None):
    cmd = [FF, "-y", "-v", "error"]
    if start is not None:
        cmd += ["-ss", str(start)]
    if dur is not None:
        cmd += ["-t", str(dur)]
    cmd += ["-i", str(src), "-vn"]
    if mono:
        cmd += ["-ac", "1"]
    cmd += ["-ar", str(sr), str(dst)]
    r = run(cmd)
    if not Path(dst).exists():
        raise RuntimeError(f"ffmpeg failed -> {dst}\n{r.stderr[:800]}")
    return dst


def duration(path):
    r = run([FF, "-hide_banner", "-i", str(path)])
    for line in r.stderr.splitlines():
        if "Duration:" in line:
            h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 0.0


# ------------------------------------------------------------- ffmpeg measures
def loudness_arc(path, win=5):
    """Mean/peak dBFS per window. Flat within ~2 dB = no crescendo."""
    total = duration(path)
    rows = []
    t = 0.0
    while t < total:
        r = run([FF, "-hide_banner", "-ss", str(t), "-t", str(win), "-i", str(path),
                 "-af", "volumedetect", "-f", "null", "-"])
        mean = peak = None
        for line in r.stderr.splitlines():
            if "mean_volume:" in line:
                mean = float(line.split("mean_volume:")[1].split("dB")[0])
            if "max_volume:" in line:
                peak = float(line.split("max_volume:")[1].split("dB")[0])
        if mean is not None:
            rows.append((t, mean, peak))
        t += win
    return rows


def crest(path, start, dur=5):
    r = run([FF, "-hide_banner", "-ss", str(start), "-t", str(dur), "-i", str(path),
             "-af", "astats", "-f", "null", "-"])
    for line in r.stderr.splitlines():
        if "Crest factor:" in line:
            try:
                return float(line.split("Crest factor:")[1].strip())
            except ValueError:
                pass
    return None


def band_energy(path, step=1):
    """4-band palette fingerprint per second. 4k+ column reveals palette swaps."""
    total = int(duration(path))
    bands = [("low", "lowpass=f=120:p=2"),
             ("mid", "bandpass=f=350:width_type=o:w=1.6"),
             ("hi", "bandpass=f=1200:width_type=o:w=1.6"),
             ("top", "highpass=f=4000:p=2")]
    rows = []
    for i in range(total):
        row = {"t": i}
        for name, f in bands:
            r = run([FF, "-hide_banner", "-ss", str(i), "-t", "1", "-i", str(path),
                     "-af", f"{f},volumedetect", "-f", "null", "-"])
            for line in r.stderr.splitlines():
                if "mean_volume:" in line:
                    row[name] = float(line.split("mean_volume:")[1].split("dB")[0])
                    break
        rows.append(row)
    return rows


# ------------------------------------------------------------------- madmom
MADMOM_SNIPPET = r'''
import sys, json, numpy as np
from madmom.audio.chroma import DeepChromaProcessor
from madmom.features.chords import (DeepChromaChordRecognitionProcessor,
                                    majmin_targets_to_chord_labels)
from madmom.features.key import CNNKeyRecognitionProcessor, key_prediction_to_label
from madmom.features.beats import RNNBeatProcessor, DBNBeatTrackingProcessor

path = sys.argv[1]
out = {}
try:
    c = DeepChromaProcessor()(path).astype(np.float32)
    crf = DeepChromaChordRecognitionProcessor().processors[0]
    labels = majmin_targets_to_chord_labels(crf.process(c), fps=10)
    out["chords"] = [[float(s), float(e), str(l)] for s, e, l in labels]
except Exception as e:
    out["chords_error"] = f"{type(e).__name__}: {e}"
try:
    out["key"] = key_prediction_to_label(CNNKeyRecognitionProcessor()(path))
except Exception as e:
    out["key_error"] = f"{type(e).__name__}: {e}"
try:
    b = DBNBeatTrackingProcessor(fps=100)(RNNBeatProcessor()(path))
    out["beats"] = [float(x) for x in b]
    if len(b) > 4:
        ibi = np.diff(b)
        out["tempo_bpm"] = float(60.0 / np.median(ibi))
except Exception as e:
    out["beats_error"] = f"{type(e).__name__}: {e}"
print(json.dumps(out))
'''


def madmom_analyze(wav):
    r = run([str(MM), "-c", MADMOM_SNIPPET, str(wav)])
    if r.returncode != 0:
        return {"error": r.stderr[-800:]}
    for line in reversed(r.stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return {"error": "no JSON in madmom output: " + r.stdout[-400:]}


# ------------------------------------------------------------------- demucs
def separate(src, outdir, model="htdemucs", device=None):
    import torch
    import demucs.api
    import soundfile as sf

    if device is None:
        device = "mps" if torch.backends.mps.is_available() else "cpu"
    sep = demucs.api.Separator(model=model, device=device, progress=False)
    _, stems = sep.separate_audio_file(str(src))
    outdir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, tensor in stems.items():
        p = outdir / f"{name}.wav"
        # soundfile, NOT torchaudio.save: torchaudio lost its encoder.
        sf.write(str(p), tensor.cpu().numpy().T, 44100)
        paths[name] = p
    return paths


# ------------------------------------------------------------------- librosa
def librosa_features(wav, stem_name="mix"):
    import librosa
    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    out = {"stem": stem_name, "duration": len(y) / sr}
    rms = float(np.sqrt(np.mean(y ** 2)))
    peak = float(np.max(np.abs(y))) if len(y) else 0.0
    out["crest_db"] = 20 * np.log10(peak / rms) if rms > 0 else None
    out["rms_db"] = 20 * np.log10(rms) if rms > 0 else None
    flat = librosa.feature.spectral_flatness(y=y)
    out["spectral_flatness"] = float(flat.mean())
    zcr = librosa.feature.zero_crossing_rate(y)
    out["zcr"] = float(zcr.mean())
    onsets = librosa.onset.onset_detect(y=y, sr=sr, units="time")
    out["onset_rate_per_sec"] = float(len(onsets) / (len(y) / sr)) if len(y) else 0.0

    # Gating / tremolo: envelope modulation spectrum. A wah pedal shows as a
    # moving bandpass peak; a rhythmic gate shows as a stable rate.
    if len(y) > sr:
        env = np.abs(librosa.stft(y, n_fft=1024, hop_length=256)).sum(axis=0)
        env = env - env.mean()
        spec = np.abs(np.fft.rfft(env))
        freqs = np.fft.rfftfreq(len(env), d=256 / sr)
        m = (freqs > 0.5) & (freqs < 20)
        if m.sum() > 6:
            idx = np.argsort(spec[m])[-5:][::-1]
            out["modulation_peaks_hz"] = [
                {"hz": round(float(freqs[m][i]), 2),
                 "per_min": round(float(freqs[m][i] * 60))}
                for i in idx
            ]
    return out


# --------------------------------------------------------------- basic-pitch
def basic_pitch_notes(wav, out_midi=None):
    bp = TOOLS / "basicpitch-venv" / "bin" / "python"
    if not bp.exists():
        return {"error": "basic-pitch venv missing"}
    snippet = (
        "import sys,json\n"
        "from basic_pitch.inference import predict\n"
        "m,_,_ = predict(sys.argv[1])\n"
        "notes=[[float(n.start), float(n.end), int(n.pitch)] for n in m.notes]\n"
        "print(json.dumps(notes[:4000]))\n"
    )
    r = run([str(bp), "-c", snippet, str(wav)])
    if r.returncode != 0:
        return {"error": r.stderr[-500:]}
    for line in reversed(r.stdout.strip().splitlines()):
        if line.startswith("["):
            return {"notes": json.loads(line)}
    return {"error": "no notes"}


# ------------------------------------------------------------------ sections
def find_sections(band, loud, total, smooth=5):
    """Heuristic boundaries from 4-band palette discontinuities.

    Compares the mean of a SHORT window against the mean of the PRECEDING
    window. Per-second comparison is far too noisy (it fires constantly);
    per-segment comparison is far too coarse (it merges the whole song).
    Smoothing first, then a windowed diff, was the version that actually
    produced usable boundaries on real material.
    """
    if not band:
        return []
    keys = ["low", "mid", "hi", "top"]
    series = {k: np.array([r.get(k, np.nan) for r in band], dtype=float) for k in keys}
    for k in keys:  # rolling median removes single-second dropouts
        arr = series[k]
        pad = smooth // 2
        padded = np.pad(arr, pad, mode="edge")
        series[k] = np.array([np.nanmedian(padded[i:i + smooth]) for i in range(len(arr))])

    w = 4  # 4-second windows
    # Collect every candidate diff first, then threshold RELATIVE to the
    # track's own distribution. A fixed dB threshold either fires constantly
    # on a dynamic track or never fires on a static one.
    cand = []
    for i in range(w, len(band) - w):
        a = {k: np.nanmean(series[k][i - w:i]) for k in keys}
        b = {k: np.nanmean(series[k][i:i + w]) for k in keys}
        d = sum(abs(b[k] - a[k]) for k in keys if not np.isnan(a[k]) and not np.isnan(b[k]))
        cand.append((d, i))
    pts = [0.0]
    if cand:
        vals = np.array([d for d, _ in cand])
        # peak strength = how far above the median the diff sits; take the
        # strongest transitions that are well separated in time
        order = sorted(cand, reverse=True)
        thresh = float(np.median(vals)) + 1.5 * float(np.std(vals))
        for d, i in order:
            if d < thresh:
                break
            if all(abs(i - p) >= 12 for p in pts):
                pts.append(float(i))
        pts.sort()
    pts.append(total)

    out = []
    for lo, hi in zip(pts, pts[1:]):
        seg = [r for r in band if lo <= r["t"] < hi]
        lw = [r for r in loud if lo <= r[0] < hi]
        out.append({
            "start": round(lo, 1),
            "end": round(hi, 1),
            "top_mean": round(float(np.mean([r["top"] for r in seg])), 1) if seg else None,
            "low_mean": round(float(np.mean([r["low"] for r in seg])), 1) if seg else None,
            "hi_mean": round(float(np.mean([r["hi"] for r in seg])), 1) if seg else None,
            "mean_db": round(float(np.mean([r[1] for r in lw])), 1) if lw else None,
        })
    return out


def vocal_free_stretches(wav, thresh_db=6.0, min_len=1.5):
    """Find stretches with little energy in the vocal band (300-3000 Hz).

    Full-band level does NOT work for this: a loud rock track stays loud while
    the singer is silent, so a level-drop search returns nothing but the final
    silence. The vocal band against its own median is the measure that finds
    real gaps (Velonica: the 0-8.2s filtered intro).

    Caveat to print alongside: a gap FILLED by lead guitar or a ringing chord
    keeps this band populated, so this under-reports. Cross-check with the
    omni model's YES/NO vocal question on overlapping chunks.
    """
    import librosa
    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
    f = librosa.fft_frequencies(sr=sr, n_fft=2048)
    m = (f >= 300) & (f <= 3000)
    v = 20 * np.log10(S[m].sum(axis=0) + 1e-10)
    vt = np.arange(len(v)) * 512 / sr
    k = max(1, int(sr / 512))
    vs = np.convolve(v, np.ones(k) / k, mode="same")
    med = float(np.median(vs))
    q = vs < (med - thresh_db)
    runs, st = [], None
    for i, x in enumerate(q):
        if x and st is None:
            st = i
        elif not x and st is not None:
            runs.append((float(vt[st]), float(vt[i - 1])))
            st = None
    if st is not None:
        runs.append((float(vt[st]), float(vt[-1])))
    return [(a, b, round(b - a, 1)) for a, b in runs if (b - a) >= min_len]


def section_budget(band, loud, total, bpm=None):
    """Bars per section, so the prompt can be budgeted instead of guessed."""
    secs = find_sections(band, loud, total)
    bpm = bpm or 120.0
    for s in secs:
        length = s["end"] - s["start"]
        s["seconds"] = round(length, 1)
        s["bars_4_4"] = round(length * bpm / 60 / 4, 1)
    return secs


def chord_summary(chords):
    if not chords:
        return {}
    dur = Counter()
    for s, e, l in chords:
        dur[l] += (e - s)
    total = sum(dur.values()) or 1
    seq, last = [], None
    for s, e, l in chords:
        if l != last:
            seq.append(l)
            last = l
    return {
        "time_share": {k: round(100 * v / total, 1) for k, v in dur.most_common(10)},
        "sequence": seq[:80],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--slug", default=None)
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--no-separate", action="store_true")
    ap.add_argument("--no-basicpitch", action="store_true")
    args = ap.parse_args()

    slug = args.slug or Path(args.audio).stem
    outdir = Path(args.outdir or f"/tmp/suno-{slug}-analysis")
    outdir.mkdir(parents=True, exist_ok=True)
    audio = Path(args.audio)
    total = duration(audio)
    L = []
    L.append(f"ANALYSIS: {slug}   duration {total:.1f}s ({int(total//60)}:{total%60:04.1f})")
    L.append("=" * 70)

    wav = outdir / "full.wav"
    to_wav(audio, wav)
    L.append(f"\n## MIX-LEVEL MEASURES")

    # loudness
    loud = loudness_arc(audio)
    if loud:
        vals = [r[1] for r in loud]
        intro = vals[:3]
        body = vals[3:]
        L.append(f"  loudness  start {np.mean(intro):.1f} dB -> body mean {np.mean(body):.1f} dB"
                 f"  range {min(vals):.1f}..{max(vals):.1f} dB")
        L.append(f"  arc: {'FLAT (no crescendo, build is layers)' if (max(vals)-min(vals))<3 else 'has a real dynamic move'}")
        L.append(f"  per-5s: " + " ".join(f"{r[0]:.0f}s={r[1]:.0f}" for r in loud[:40]))
    mix_f = librosa_features(wav, "mix")
    L.append(f"  crest {mix_f['crest_db']:.1f} dB | flatness {mix_f['spectral_flatness']:.4f}"
             f" | onset rate {mix_f['onset_rate_per_sec']:.1f}/s")
    if mix_f.get("modulation_peaks_hz"):
        L.append("  envelope modulation peaks (gating/tremolo candidates): " +
                 ", ".join(f"{m['hz']}Hz={m['per_min']}/min" for m in mix_f["modulation_peaks_hz"]))

    # bands + sections
    band = band_energy(audio)
    sections = find_sections(band, loud, total)
    # vocal-free stretches -- measure the vocal band, not overall level
    try:
        vf = vocal_free_stretches(wav)
    except Exception as e:
        vf = []
        L.append(f"  vocal-band scan FAILED: {type(e).__name__}: {e}")
    L.append("\n## VOCAL-FREE STRETCHES (300-3000 Hz band, >=1.5s)")
    if vf:
        for a, b, ln in vf:
            L.append(f"  {a:6.1f}-{b:6.1f}s  ({ln}s)  <-- likely instrumental / no lead vocal")
        L.append("  CAVEAT: a gap filled by lead guitar or a ringing chord still shows energy"
                 " here, so this UNDER-reports. Cross-check with the omni model's YES/NO"
                 " vocal question on overlapping chunks before writing 'no vocals' tags.")
    else:
        L.append("  none found at this threshold -- the track may be continuously voiced,"
                 " or the break is instrument-filled (see caveat above).")
    L.append("\n## SECTION MAP (4-band palette discontinuities, 4s windows -- heuristic)")
    L.append("  Read as: sections whose band profile differs from their neighbour.")
    L.append("  Bright 'top'/'hi' = cymbals/percussion active; a drop = filtered or thinner block.")
    L.append("  A 'mean' near -50 dB at the end = digital silence / hard cut, not a fade.")
    bpm_hint = None
    try:
        _tmp = madmom_analyze(wav)
        bpm_hint = _tmp.get("tempo_bpm")
    except Exception:
        pass
    budget = section_budget(band, [l for l in loud], total, bpm_hint)
    for s in budget:
        L.append(f"  {s['start']:6.1f}-{s['end']:6.1f}s  {s['seconds']:6.1f}s = {s['bars_4_4']:5.1f} bars"
                 f"  top={s['top_mean']}  hi={s['hi_mean']}  low={s['low_mean']}"
                 f"  mean={s['mean_db']} dB")
    if bpm_hint:
        L.append(f"  bars computed at {bpm_hint:.1f} BPM, 4/4. Budget lyric lines against these.")
    L.append("  REMINDER: Suno compresses described sections into available time. A long")
    L.append("  instrumental block needs its own section tag with 'instrumental' + a duration,")
    L.append("  and anything over ~2:30 needs Persona + Extend to survive at full length.")

    # madmom
    L.append("\n## HARMONY / KEY / TEMPO (madmom CNN, measured)")
    full_mm = madmom_analyze(wav)
    if "chords_error" in full_mm:
        L.append("  chords ERROR: " + full_mm["chords_error"])
    if full_mm.get("key"):
        L.append(f"  key estimate: {full_mm['key']}")
    if full_mm.get("tempo_bpm"):
        L.append(f"  tempo: {full_mm['tempo_bpm']:.1f} BPM (median inter-beat)")
    cs = chord_summary(full_mm.get("chords", []))
    if cs:
        L.append("  chord time share: " + ", ".join(f"{k} {v}%" for k, v in cs["time_share"].items()))
        L.append("  chord sequence:  " + " ".join(cs["sequence"]))
    (outdir / "chords.txt").write_text(
        "\n".join(f"{s:7.2f}\t{e:7.2f}\t{l}" for s, e, l in full_mm.get("chords", [])))

    # stems
    stems_dir = outdir / "stems"
    stem_feats = {}
    if not args.no_separate:
        L.append("\n## STEMS (demucs htdemucs) -- per-stem measures, then per-stem chords")
        try:
            paths = separate(wav, stems_dir)
        except Exception as e:
            L.append(f"  separation FAILED: {type(e).__name__}: {e}")
            paths = {}
        for name, p in paths.items():
            f = librosa_features(p, name)
            stem_feats[name] = f
            L.append(f"  {name:6s} crest {f['crest_db']:5.1f} dB | rms {f['rms_db']:6.1f} dB"
                     f" | flatness {f['spectral_flatness']:.4f} | onsets {f['onset_rate_per_sec']:.1f}/s"
                     + (f" | mod " + ",".join(str(m['hz']) for m in f['modulation_peaks_hz']) + " Hz"
                        if f.get("modulation_peaks_hz") else ""))
        # per-stem key/chords: catches tuning drift and disambiguates quality
        for name in ("bass", "other"):
            if name in paths:
                mm = madmom_analyze(paths[name])
                if mm.get("chords"):
                    c = chord_summary(mm["chords"])
                    L.append(f"  {name}-stem key={mm.get('key')}  seq: " +
                             " ".join(c["sequence"][:24]))
                    stem_feats.setdefault("_chords", {})[name] = c["sequence"][:24]
        # vocal pitch range
        if "vocals" in paths:
            bp = basic_pitch_notes(paths["vocals"])
            if bp.get("notes"):
                ps = [n[2] for n in bp["notes"]]
                L.append(f"  vocal MIDI pitch range: {min(ps)}..{max(ps)}"
                         f" (median {int(np.median(ps))}) -- basic-pitch, approximate")
        # full-mix melody
        if not args.no_basicpitch:
            bp = basic_pitch_notes(wav)
            if bp.get("notes"):
                ns = bp["notes"]
                L.append(f"  full-mix notes detected: {len(ns)}"
                         f"  (first 12: " + ", ".join(
                             f"{n[2]}" for n in ns[:12]) + ")")

    # agreement check -- the whole point of doing both
    L.append("\n## CROSS-CHECKS (read these, do not ignore them)")
    if stem_feats.get("_chords", {}).get("bass") and cs:
        bass_seq = stem_feats["_chords"]["bass"]
        overlap = len(set(bass_seq[:8]) & set(cs["sequence"][:8])) / 8
        L.append(f"  mix-vs-bass chord agreement on first 8 segments: {overlap*100:.0f}%")
        if overlap < 0.6:
            L.append("  !! DISAGREEMENT: chord recognition is unreliable here (likely heavy"
                     " distortion or dense voicing). Report the loop as uncertain.")
    L.append("  stem 'other' = guitars + keys + anything not drums/bass/vocals."
             " Do NOT call it 'guitar' without the listening model agreeing.")

    (outdir / "summary.txt").write_text("\n".join(L) + "\n")
    (outdir / "chords.json").write_text(json.dumps(
        {"full": full_mm, "stem_features": {k: v for k, v in stem_feats.items() if k != "_chords"}},
        indent=2))
    (outdir / "sections.txt").write_text("\n".join(
        f"{s['start']:.1f}-{s['end']:.1f}s top={s['top_mean']} low={s['low_mean']} mean={s['mean_db']}"
        for s in sections))
    print("\n".join(L))
    print(f"\n[written] {outdir}/summary.txt")


if __name__ == "__main__":
    main()
