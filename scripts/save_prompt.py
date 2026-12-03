#!/usr/bin/env python3
"""Save a new prompt version. Prompts are immutable — this always inserts.

Usage:
  python3 scripts/save_prompt.py --session <uuid> \
      --style-file style.txt --lyrics-file lyrics.txt \
      --model v6 --weirdness 35 --style-influence strong \
      --vocal-gender female --exclude "no distorted guitar, no drum kit" \
      --rationale "female part kept rendering male" \
      --diff "moved density out of style box, band drops for her"

Writes the prompt to prompts/<song-slug>/v<N>/ as files too, so the git history
and the DB stay in step.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import octo

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--style-file")
    ap.add_argument("--style")
    ap.add_argument("--lyrics-file")
    ap.add_argument("--lyrics")
    ap.add_argument("--model")
    ap.add_argument("--weirdness", type=float)
    ap.add_argument("--style-influence")
    ap.add_argument("--exclude")
    ap.add_argument("--vocal-gender")
    ap.add_argument("--rationale")
    ap.add_argument("--diff")
    a = ap.parse_args()

    style = a.style if a.style is not None else Path(a.style_file).read_text()
    lyrics = a.lyrics if a.lyrics is not None else Path(a.lyrics_file).read_text()
    if not style.strip():
        raise SystemExit("empty style box")

    L = octo.sql_lit
    sess = octo.query(f"""
      select s.id, s.song_id, so.slug
        from sessions s join songs so on so.id = s.song_id
       where s.id = {L(a.session)}
    """)
    if not sess["rows"]:
        raise SystemExit(f"no session {a.session}")
    s = sess["rows"][0]

    nxt = octo.query(f"""
      select coalesce(max(version_no), 0) + 1 as v
        from prompt_versions where session_id = {L(a.session)}
    """)["rows"][0]["v"]

    prev = octo.query(f"""
      select id from prompt_versions
       where session_id = {L(a.session)} order by version_no desc limit 1
    """)
    parent = prev["rows"][0]["id"] if prev["rows"] else None

    res = octo.query(f"""
      insert into prompt_versions
        (session_id, song_id, version_no, parent_version_id, style_box, lyrics_box,
         model, weirdness, style_influence, exclude_field, vocal_gender,
         rationale, diff_note)
      values
        ({L(a.session)}, {L(s['song_id'])}, {nxt}, {L(parent)},
         {L(style)}, {L(lyrics)}, {L(a.model)},
         {a.weirdness if a.weirdness is not None else 'NULL'},
         {L(a.style_influence)}, {L(a.exclude)}, {L(a.vocal_gender)},
         {L(a.rationale)}, {L(a.diff)})
      returning id, version_no
    """)["rows"][0]

    d = ROOT / "prompts" / s["slug"] / f"v{res['version_no']}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "style.txt").write_text(style)
    (d / "lyrics.txt").write_text(lyrics)
    (d / "meta.json").write_text(
        __import__("json").dumps({
            "prompt_version_id": res["id"],
            "session_id": a.session,
            "version_no": res["version_no"],
            "parent_version_id": parent,
            "model": a.model, "weirdness": a.weirdness,
            "style_influence": a.style_influence,
            "vocal_gender": a.vocal_gender,
            "exclude": a.exclude,
            "rationale": a.rationale, "diff": a.diff,
        }, indent=2))

    print(f"saved v{res['version_no']}  id={res['id']}")
    print(f"files: {d}")


if __name__ == "__main__":
    main()
