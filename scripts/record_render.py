#!/usr/bin/env python3
"""Record a render and score it. See docs/workflow.md for the rubric.

Usage:
  python3 scripts/record_render.py --prompt-version <uuid> --duration 168 \
      --suno-url 'https://suno.com/song/...' --local-path /tmp/render.mp3 \
      --human-verdict close \
      --score-melody 3 --score-dynamics 2 --score-palette 4 \
      --score-harmony 4 --score-structure 2 --score-overall 3 \
      --method listened --note "verse compressed to 20s again"
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import octo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt-version", required=True)
    ap.add_argument("--suno-url")
    ap.add_argument("--local-path")
    ap.add_argument("--duration", type=float)
    ap.add_argument("--human-verdict", choices=["good", "close", "off", "bad"])
    ap.add_argument("--note")
    ap.add_argument("--measured", help="JSON string of measured properties")
    ap.add_argument("--rubric", default="four-factors-v1")
    for d in ("melody", "dynamics", "palette", "harmony", "structure", "overall"):
        ap.add_argument(f"--score-{d}", type=float)
    ap.add_argument("--method", default="listened",
                    choices=["measured", "listened", "guessed"])
    a = ap.parse_args()

    L = octo.sql_lit
    pv = octo.query(f"""
      select id, session_id, song_id from prompt_versions
       where id = {L(a.prompt_version)}
    """)
    if not pv["rows"]:
        raise SystemExit(f"no prompt version {a.prompt_version}")
    p = pv["rows"][0]

    measured = a.measured if a.measured else "{}"
    try:
        json.loads(measured)
    except json.JSONDecodeError:
        raise SystemExit("--measured must be valid JSON")

    r = octo.query(f"""
      insert into renders (prompt_version_id, session_id, song_id, suno_url,
                           local_path, duration_s, measured, human_verdict)
      values ({L(a.prompt_version)}, {L(p['session_id'])}, {L(p['song_id'])},
              {L(a.suno_url)}, {L(a.local_path)},
              {a.duration if a.duration is not None else 'NULL'},
              {L(measured)}::jsonb, {L(a.human_verdict)})
      returning id
    """)["rows"][0]

    def num(v):
        return v if v is not None else "NULL"

    e = octo.query(f"""
      insert into evaluations (render_id, session_id, rubric,
        score_melody, score_dynamics, score_palette, score_harmony,
        score_structure, score_overall, method, detail)
      values ({L(r['id'])}, {L(p['session_id'])}, {L(a.rubric)},
              {num(a.score_melody)}, {num(a.score_dynamics)}, {num(a.score_palette)},
              {num(a.score_harmony)}, {num(a.score_structure)}, {num(a.score_overall)},
              {L(a.method)}, {L(json.dumps({'note': a.note}))}::jsonb)
      returning id
    """)["rows"][0]

    print(f"render      {r['id']}")
    print(f"evaluation  {e['id']}")


if __name__ == "__main__":
    main()
