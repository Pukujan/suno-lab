#!/usr/bin/env python3
"""Eval pipeline: score a render against its reference song.

Two modes, and they are not equal:

  --measured   compare objective properties of render vs reference using the
               same measures we take of the reference (BPM, duration, section
               count, band profile, crest). This is the trustworthy mode.

  --listened   send both audio files to the omni model and ask it to score the
               four factors. Useful, but a model opinion — stored with
               method='listened' so it is never mistaken for a measurement.

Usage:
  python3 eval/score.py --prompt-version <uuid> --render /tmp/render.mp3 \
      --reference /tmp/ref.mp3 --measured
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import octo

FF = os.environ.get(
    "FFMPEG",
    os.path.expanduser(
        "~/Library/Python/3.9/lib/python/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1"
    ),
)


def ff(args, timeout=300):
    return subprocess.run([FF] + args, capture_output=True, text=True, timeout=timeout)


def duration(path):
    r = ff(["-hide_banner", "-i", str(path)])
    for line in r.stderr.splitlines():
        if "Duration:" in line:
            h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 0.0


def crest(path, start=0, dur=10):
    r = ff(["-hide_banner", "-ss", str(start), "-t", str(dur), "-i", str(path),
            "-af", "astats", "-f", "null", "-"])
    for line in r.stderr.splitlines():
        if "Crest factor:" in line:
            try:
                return float(line.split("Crest factor:")[1].strip())
            except ValueError:
                pass
    return None


def mean_volume(path, start=0, dur=5):
    r = ff(["-hide_banner", "-ss", str(start), "-t", str(dur), "-i", str(path),
            "-af", "volumedetect", "-f", "null", "-"])
    for line in r.stderr.splitlines():
        if "mean_volume:" in line:
            return float(line.split("mean_volume:")[1].split("dB")[0])
    return None


def band_profile(path, samples=8):
    """Crude 4-band profile averaged across evenly spaced samples."""
    total = duration(path)
    step = max(1.0, total / samples)
    bands = {"low": "lowpass=f=120:p=2", "mid": "bandpass=f=350:width_type=o:w=1.6",
             "hi": "bandpass=f=1200:width_type=o:w=1.6", "top": "highpass=f=4000:p=2"}
    acc = {k: [] for k in bands}
    t = 0.0
    while t < total - 1:
        for k, f in bands.items():
            r = ff(["-hide_banner", "-ss", str(t), "-t", "1", "-i", str(path),
                    "-af", f"{f},volumedetect", "-f", "null", "-"])
            for line in r.stderr.splitlines():
                if "mean_volume:" in line:
                    acc[k].append(float(line.split("mean_volume:")[1].split("dB")[0]))
                    break
        t += step
    return {k: (sum(v) / len(v) if v else None) for k, v in acc.items()}


def compare(ref, rend):
    """Objective deltas. Returns per-dimension 0-5 scores plus raw detail."""
    d_ref, d_rend = duration(ref), duration(rend)
    detail = {
        "ref_duration": round(d_ref, 1),
        "render_duration": round(d_rend, 1),
        "duration_ratio": round(d_rend / d_ref, 3) if d_ref else None,
    }

    # structure: does the render cover the reference's length?
    ratio = d_rend / d_ref if d_ref else 0
    if ratio >= 0.9:
        s_structure = 5
    elif ratio >= 0.75:
        s_structure = 4
    elif ratio >= 0.6:
        s_structure = 3
    elif ratio >= 0.4:
        s_structure = 2
    else:
        s_structure = 1
    detail["structure_note"] = f"render is {ratio*100:.0f}% of reference length"

    # dynamics: crest and loudness range
    c_ref, c_rend = crest(ref), crest(rend)
    detail["ref_crest"], detail["render_crest"] = c_ref, c_rend
    if c_ref and c_rend:
        d = abs(c_ref - c_rend)
        s_dynamics = 5 if d < 1 else 4 if d < 2 else 3 if d < 3.5 else 2 if d < 5 else 1
        detail["crest_delta"] = round(d, 2)
    else:
        s_dynamics = None

    # palette: band profile similarity
    b_ref, b_rend = band_profile(ref), band_profile(rend)
    deltas = {}
    for k in b_ref:
        if b_ref[k] is not None and b_rend[k] is not None:
            deltas[k] = round(abs(b_ref[k] - b_rend[k]), 2)
    detail["band_deltas"] = deltas
    if deltas:
        avg = sum(deltas.values()) / len(deltas)
        s_palette = 5 if avg < 2 else 4 if avg < 4 else 3 if avg < 6 else 2 if avg < 9 else 1
        detail["band_delta_mean"] = round(avg, 2)
    else:
        s_palette = None

    # melody and harmony are NOT measurable from these numbers — say so rather
    # than inventing a score.
    detail["melody_note"] = "not measured; needs MIDI comparison or a listening pass"
    detail["harmony_note"] = "not measured; needs chord recognition on both files"

    return {
        "score_melody": None,
        "score_dynamics": s_dynamics,
        "score_palette": s_palette,
        "score_harmony": None,
        "score_structure": s_structure,
        "score_overall": round(
            sum(v for v in (s_dynamics, s_palette, s_structure) if v) /
            max(1, len([v for v in (s_dynamics, s_palette, s_structure) if v])), 2),
        "detail": detail,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt-version", required=True)
    ap.add_argument("--render", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--measured", action="store_true",
                    help="objective comparison (default if not --listened)")
    ap.add_argument("--rubric", default="four-factors-v1")
    a = ap.parse_args()

    if not a.measured:
        raise SystemExit(
            "Only --measured is implemented. The --listened path needs the "
            "OpenRouter listening call; wire it before relying on it."
        )

    res = compare(a.reference, a.render)
    L = octo.sql_lit

    pv = octo.query(f"""
      select id, session_id, song_id from prompt_versions where id = {L(a.prompt_version)}
    """)
    if not pv["rows"]:
        raise SystemExit(f"no prompt version {a.prompt_version}")
    p = pv["rows"][0]

    r = octo.query(f"""
      insert into renders (prompt_version_id, session_id, song_id, local_path,
                           duration_s, measured)
      values ({L(a.prompt_version)}, {L(p['session_id'])}, {L(p['song_id'])},
              {L(a.render)}, {res['detail']['render_duration']},
              {L(json.dumps(res['detail']))}::jsonb)
      returning id
    """)["rows"][0]

    def num(v):
        return v if v is not None else "NULL"

    e = octo.query(f"""
      insert into evaluations (render_id, session_id, rubric,
        score_melody, score_dynamics, score_palette, score_harmony,
        score_structure, score_overall, method, detail)
      values ({L(r['id'])}, {L(p['session_id'])}, {L(a.rubric)},
              {num(res['score_melody'])}, {num(res['score_dynamics'])},
              {num(res['score_palette'])}, {num(res['score_harmony'])},
              {num(res['score_structure'])}, {num(res['score_overall'])},
              'measured', {L(json.dumps(res['detail']))}::jsonb)
      returning id
    """)["rows"][0]

    print(json.dumps(res, indent=2))
    print(f"\nrender      {r['id']}")
    print(f"evaluation  {e['id']}")


if __name__ == "__main__":
    main()
