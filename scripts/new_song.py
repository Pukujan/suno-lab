#!/usr/bin/env python3
"""Create a song and open a session against it.

Usage:
  python3 scripts/new_song.py --slug velonica --title "Velonica" --artist "Aqua Timez" \
      --url 'https://www.youtube.com/watch?v=...' --bpm 136.4 --key "E minor" \
      --session "bars-vs-lyric-budget" --hypothesis "adding lyric lines fixes compression"

If the song slug already exists it is reused; only a new session is created.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import octo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--title")
    ap.add_argument("--artist")
    ap.add_argument("--url")
    ap.add_argument("--duration", type=float)
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--key")
    ap.add_argument("--session", required=True, help="session label")
    ap.add_argument("--hypothesis")
    ap.add_argument("--parent-session", help="session uuid to fork from")
    ap.add_argument("--skill-version")
    ap.add_argument("--toolchain-version")
    a = ap.parse_args()

    L = octo.sql_lit

    # upsert the song
    octo.query(f"""
      insert into songs (slug, title, artist, source_url, duration_s, bpm, key_name)
      values ({L(a.slug)}, {L(a.title)}, {L(a.artist)}, {L(a.url)},
              {a.duration if a.duration is not None else 'NULL'},
              {a.bpm if a.bpm is not None else 'NULL'}, {L(a.key)})
      on conflict (slug) do update set
        title      = coalesce(excluded.title, songs.title),
        artist     = coalesce(excluded.artist, songs.artist),
        source_url = coalesce(excluded.source_url, songs.source_url),
        duration_s = coalesce(excluded.duration_s, songs.duration_s),
        bpm        = coalesce(excluded.bpm, songs.bpm),
        key_name   = coalesce(excluded.key_name, songs.key_name),
        updated_at = now()
    """)

    song = octo.query(f"select id, slug from songs where slug = {L(a.slug)}")["rows"][0]

    res = octo.query(f"""
      insert into sessions (song_id, label, parent_session_id, hypothesis,
                            skill_version, toolchain_version)
      values ({L(song['id'])}, {L(a.session)}, {L(a.parent_session)},
              {L(a.hypothesis)}, {L(a.skill_version)}, {L(a.toolchain_version)})
      returning id, label, created_at
    """)
    s = res["rows"][0]

    print(f"song     {song['id']}  ({song['slug']})")
    print(f"session  {s['id']}  ({s['label']})")
    print(f"\nexport SESSION_ID={s['id']}")
    print(f"export SONG_ID={song['id']}")


if __name__ == "__main__":
    main()
