#!/usr/bin/env bash
# Apply db/schema.sql to the Octo workspace database. Idempotent.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 - <<'PY'
import sys, pathlib
sys.path.insert(0, "scripts")
import octo

sql = pathlib.Path("db/schema.sql").read_text()
res = octo.query(sql)
print(f"applied schema: {res.get('statementCount')} statements")

tables = octo.query("""
  select table_name from information_schema.tables
   where table_schema = 'public' order by 1
""")
print("tables:", ", ".join(r["table_name"] for r in tables["rows"]))
PY
