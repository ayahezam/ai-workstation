"""Knowledge MCP server (C2)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from uwu.evidence import cap_output, record_step, start_run

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover
    FastMCP = None

mcp = FastMCP("knowledge") if FastMCP else None

_RUN_ID: str | None = None
_DIM = 256
try:
    from mcp.workspace.server import _has_secret
except Exception:
    import re as _re

    def _has_secret(text):
        return any(
            _re.search(p, text)
            for p in [
                r"AKIA[0-9A-Z]{16}",
                r"AIza[0-9A-Za-z_-]{35}",
                r"sk-[A-Za-z0-9]{20,}",
                r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----",
                r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[:=]\s*\S{8,}",
            ]
        )


def _root() -> Path:
    return Path(os.environ.get("UWU_WORKSPACE_ROOT", os.getcwd())).resolve()


def _run_dir() -> Path:
    global _RUN_ID
    root = _root()
    if _RUN_ID is None or not (root / "runs" / _RUN_ID).exists():
        _RUN_ID = start_run(root, task="knowledge session")
    return root / "runs" / _RUN_ID


def _record(tool: str, inputs: dict, output: str | None = None, status: str = "ok") -> None:
    record_step(_root(), _run_dir().name, tool=tool, inputs=inputs, output=output, status=status)


def _db_path() -> Path:
    d = _root() / ".uwu" / "knowledge"
    d.mkdir(parents=True, exist_ok=True)
    return d / "index.sqlite"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(_db_path()))
    conn.execute(
        "CREATE TABLE IF NOT EXISTS chunks (id TEXT PRIMARY KEY, doc_id TEXT, path TEXT, "
        "chunk_index INTEGER, line_start INTEGER, text TEXT, embedding TEXT)"
    )
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(id, text, content='chunks', content_rowid='rowid')"
    )
    # triggers to keep fts in sync
    conn.execute(
        "CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN "
        "INSERT INTO chunks_fts(rowid, id, text) VALUES (new.rowid, new.id, new.text); END"
    )
    conn.execute(
        "CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN "
        "INSERT INTO chunks_fts(chunks_fts, rowid, id, text) VALUES('delete', old.rowid, old.id, old.text); END"
    )
    conn.commit()
    return conn


def _embed(text: str) -> list[float]:
    vec = [0.0] * _DIM
    for tok in re.findall(r"\w+", text.lower()):
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        vec[h % _DIM] += 1.0
    # normalize
    norm = sum(v * v for v in vec) ** 0.5
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def _cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=False))


def _chunk_with_lines(text: str, size: int, overlap: int) -> list[tuple[str, int]]:
    if size <= 0:
        size = 500
    if overlap < 0:
        overlap = 0
    words: list[str] = []
    lines: list[int] = []
    for i, line in enumerate(text.splitlines(), 1):
        for w in line.split():
            words.append(w)
            lines.append(i)
    if not words:
        return []
    chunks = []
    i = 0
    n = len(words)
    while i < n:
        chunk_words = words[i : i + size]
        start_line = lines[i] if i < n else 1
        chunks.append((" ".join(chunk_words), start_line))
        if i + size >= n:
            break
        i += size - overlap if overlap < size else size
    return chunks


def _chunk_text(text: str, size: int, overlap: int) -> list[str]:
    return [c for c, _ in _chunk_with_lines(text, size, overlap)]


def _read_file(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        return ""  # PDF parsing not supported; reject explicitly
    try:
        return path.read_text(errors="replace")
    except Exception:
        return ""


def index_path(paths: list[str], chunk_size: int = 500, overlap: int = 50) -> str:
    root = _root()
    conn = _connect()
    total = 0
    doc_ids = []
    for p in paths:
        target = Path(p).resolve() if Path(p).is_absolute() else (root / p).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            continue
        files = []
        if target.is_dir():
            for f in target.rglob("*"):
                if f.is_file() and f.suffix.lower() in {
                    ".md",
                    ".py",
                    ".ts",
                    ".js",
                    ".txt",
                    ".pdf",
                    ".rst",
                }:
                    files.append(f)
        elif target.is_file():
            files.append(target)
        for f in files:
            if f.suffix.lower() == ".pdf":
                continue  # reject PDFs (no parser)
            text = _read_file(f)
            if not text.strip():
                continue
            if _has_secret(text):
                continue
            rel = str(f.relative_to(root)) if f.is_relative_to(root) else str(f)
            conn.execute("DELETE FROM chunks WHERE path = ?", (rel,))
            doc_id = str(uuid.uuid4())
            doc_ids.append(doc_id)
            for idx, (ch, line) in enumerate(_chunk_with_lines(text, chunk_size, overlap)):
                cid = f"{doc_id}:{idx}"
                emb = json.dumps(_embed(ch))
                conn.execute(
                    "INSERT INTO chunks(id, doc_id, path, chunk_index, line_start, text, embedding) VALUES (?,?,?,?,?,?,?)",
                    (cid, doc_id, rel, idx, line, ch, emb),
                )
                total += 1
    conn.commit()
    conn.close()
    msg = f"Indexed {len(doc_ids)} docs, {total} chunks"
    _record(
        "knowledge.index_path",
        {"paths": paths, "chunk_size": chunk_size, "overlap": overlap},
        output=msg,
    )
    return cap_output(msg, run_dir=_run_dir(), name="index_path")


def search(query: str, top_k: int = 5, filter: str | None = None) -> str:
    conn = _connect()
    qemb = _embed(query)
    # keyword candidates via FTS
    try:
        rows = conn.execute(
            "SELECT c.id, c.doc_id, c.path, c.chunk_index, c.line_start, c.text, c.embedding FROM chunks c "
            "JOIN chunks_fts f ON f.rowid = c.rowid WHERE chunks_fts MATCH ?",
            (query,),
        ).fetchall()
    except Exception:
        rows = conn.execute(
            "SELECT id, doc_id, path, chunk_index, line_start, text, embedding FROM chunks"
        ).fetchall()
    if not rows:
        rows = conn.execute(
            "SELECT id, doc_id, path, chunk_index, line_start, text, embedding FROM chunks"
        ).fetchall()
    # filter
    if filter:
        rows = [r for r in rows if filter in r[2]]
    # score hybrid
    scored = []
    for r in rows:
        emb = json.loads(r[6])
        score = _cos(qemb, emb)
        # keyword boost
        if query.lower() in r[5].lower():
            score += 0.1
        scored.append((score, r))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:top_k]
    lines = []
    for score, r in top:
        _cid, doc_id, path, _idx, line, text, _ = r
        snippet = text[:300].replace("\n", " ")
        lines.append(f"[{score:.3f}] {path}:{line} (doc={doc_id})\n  {snippet}")
    out = "\n".join(lines) if lines else "No results"
    conn.close()
    _record("knowledge.search", {"query": query, "top_k": top_k, "filter": filter}, output=out)
    return cap_output(out, run_dir=_run_dir(), name="search")


def get_chunk(doc_id: str) -> str:
    conn = _connect()
    rows = conn.execute(
        "SELECT id, path, chunk_index, text FROM chunks WHERE doc_id = ? ORDER BY chunk_index",
        (doc_id,),
    ).fetchall()
    if not rows:
        # maybe doc_id is chunk id
        rows = conn.execute(
            "SELECT id, path, chunk_index, text FROM chunks WHERE id = ?", (doc_id,)
        ).fetchall()
    conn.close()
    if not rows:
        out = f"Not found: {doc_id}"
    else:
        out = "\n\n".join(f"[{r[0]}] {r[1]} (chunk {r[2]}):\n{r[3]}" for r in rows)
    _record("knowledge.get_chunk", {"doc_id": doc_id}, output=out)
    return cap_output(out, run_dir=_run_dir(), name="get")


def delete(doc_ids: list[str]) -> str:
    conn = _connect()
    n = 0
    for did in doc_ids:
        cur = conn.execute("DELETE FROM chunks WHERE doc_id = ?", (did,))
        n += cur.rowcount
        # also try chunk id
        cur2 = conn.execute("DELETE FROM chunks WHERE id = ?", (did,))
        n += cur2.rowcount
    conn.commit()
    conn.close()
    msg = f"Deleted {n} chunks"
    _record("knowledge.delete", {"doc_ids": doc_ids}, output=msg)
    return cap_output(msg, run_dir=_run_dir(), name="delete")


def repo_map(path: str = ".") -> str:
    root = _root()
    target = Path(path).resolve() if Path(path).is_absolute() else (root / path).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return "path escapes workspace root"
    lines = []
    if target.is_file():
        lines.append(str(target.relative_to(root)))
    else:
        for f in sorted(target.rglob("*")):
            if f.is_file():
                lines.append(str(f.relative_to(root)))
    out = "\n".join(lines) if lines else "No files"
    _record("knowledge.repo_map", {"path": path}, output=out)
    return cap_output(out, run_dir=_run_dir(), name="repo_map")


if mcp is not None:
    mcp.tool()(index_path)
    mcp.tool()(search)
    mcp.tool()(repo_map)
    mcp.tool()(get_chunk)
    mcp.tool()(delete)

if __name__ == "__main__":
    if mcp is not None:
        mcp.run()
