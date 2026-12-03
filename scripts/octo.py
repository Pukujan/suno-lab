#!/usr/bin/env python3
"""Minimal Octo client for suno-lab. No dependencies beyond stdlib."""

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env():
    """Read .env into os.environ without overwriting anything already set."""
    env = ROOT / ".env"
    if not env.exists():
        raise SystemExit(f"missing {env} — copy .env.example and fill it in")
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


load_env()

API = os.environ["OCTO_API"].rstrip("/")
WS = os.environ["OCTO_WORKSPACE_ID"]
KEY = os.environ["OCTO_API_KEY"]


def _req(method, path, body=None, timeout=120):
    url = f"{API}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {KEY}")
    # Cloudflare in front of Octo rejects the default Python-urllib UA with a
    # 403 "error code: 1010". Any conventional UA passes.
    req.add_header("User-Agent", "suno-lab/1.0 (+octo-client)")
    req.add_header("Accept", "application/json")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode()[:500]
        raise RuntimeError(f"{method} {path} -> {e.code}: {detail}") from None


# ───────────────────────────────────────────────────────────────────── database
def query(sql, params=None):
    """Run SQL against the workspace Postgres. Supports multiple statements.

    NOTE: this endpoint takes raw SQL, not bound parameters. Callers must
    escape. `sql_lit()` below is the helper for that — always use it for
    user-supplied strings.
    """
    body = {"sql": sql}
    if params:
        body["params"] = params
    return _req("POST", f"/api/workspaces/{WS}/query", body)


def sql_lit(value):
    """Quote a value as a SQL literal. Returns NULL for None."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (dict, list)):
        return sql_lit(json.dumps(value))
    return "'" + str(value).replace("'", "''") + "'"


# ───────────────────────────────────────────────────────────────────────── rag
def rag_ingest(title, text, metadata=None):
    body = {"workspaceId": WS, "title": title, "text": text}
    if metadata:
        body["metadata"] = metadata
    return _req("POST", "/api/rag/documents", body)


def rag_list():
    return _req("GET", f"/api/rag/documents?workspaceId={WS}")


def rag_query(q, top_k=5):
    """Hybrid semantic + lexical search over indexed docs, reranked."""
    return _req("POST", "/api/rag/query", {
        "workspaceId": WS, "query": q, "topK": top_k,
    })


def rag_link(from_doc, to_doc, relation):
    return _req("POST", "/api/rag/links", {
        "workspaceId": WS,
        "fromDocumentId": from_doc,
        "toDocumentId": to_doc,
        "relation": relation,
    })


# ─────────────────────────────────────────────────────────────────── epistemic
def claim(statement, evidence=None, scope=None, confidence=None):
    body = {"workspaceId": WS, "statement": statement}
    if evidence:
        body["evidence"] = evidence
    if scope:
        body["scope"] = scope
    if confidence:
        body["confidence"] = confidence
    return _req("POST", "/api/epistemic/record", body)


# ─────────────────────────────────────────────────────────────────────── files
def file_upload(path, name=None):
    """Multipart upload. Kept simple: single file field."""
    import mimetypes
    import uuid

    path = Path(path)
    boundary = "----sunoLab" + uuid.uuid4().hex
    ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    body = b""
    body += f"--{boundary}\r\n".encode()
    body += f'Content-Disposition: form-data; name="workspaceId"\r\n\r\n{WS}\r\n'.encode()
    body += f"--{boundary}\r\n".encode()
    body += (f'Content-Disposition: form-data; name="file"; filename="{name or path.name}"\r\n'
             f"Content-Type: {ctype}\r\n\r\n").encode()
    body += path.read_bytes()
    body += f"\r\n--{boundary}--\r\n".encode()

    req = urllib.request.Request(f"{API}/api/files/upload", data=body, method="POST")
    req.add_header("Authorization", f"Bearer {KEY}")
    req.add_header("User-Agent", "suno-lab/1.0 (+octo-client)")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode())


def files_list():
    return _req("GET", f"/api/files?workspaceId={WS}")


if __name__ == "__main__":
    print(json.dumps(query("select 1 as ok"), indent=2))
