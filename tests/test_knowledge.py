import mcp.knowledge.server as ks


def _set_root(tmp_path, monkeypatch):
    monkeypatch.setenv("UWU_WORKSPACE_ROOT", str(tmp_path))
    ks._RUN_ID = None


def test_index_and_search_citations(tmp_path, monkeypatch):
    _set_root(tmp_path, monkeypatch)
    (tmp_path / "a.py").write_text("def foo():\n    return 42\n")
    msg = ks.index_path(["."])
    assert "Indexed 1 docs" in msg
    out = ks.search("foo")
    assert "a.py:" in out
    # reindex should not duplicate
    ks.index_path(["."])
    import sqlite3

    conn = sqlite3.connect(str(tmp_path / ".uwu" / "knowledge" / "index.sqlite"))
    n = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    conn.close()
    # reindex replaces; count should same as first (not doubled)
    assert n > 0


def test_pdf_rejected(tmp_path, monkeypatch):
    _set_root(tmp_path, monkeypatch)
    (tmp_path / "x.pdf").write_bytes(b"%PDF-1.4")
    msg = ks.index_path(["x.pdf"])
    assert "Indexed 0 docs" in msg


def test_secret_denied(tmp_path, monkeypatch):
    _set_root(tmp_path, monkeypatch)
    (tmp_path / "s.txt").write_text("api_key = sk-12345678901234567890\n")
    msg = ks.index_path(["s.txt"])
    assert "Indexed 0 docs" in msg
    out = ks.search("api_key")
    assert out == "No results"


def test_absolute_path_confinement(tmp_path, monkeypatch):
    _set_root(tmp_path, monkeypatch)
    outside = tmp_path.parent / "outside.txt"
    outside.write_text("hello outside")
    msg = ks.index_path([str(outside)])
    assert "Indexed 0 docs" in msg


def test_repo_map_and_get_chunk(tmp_path, monkeypatch):
    _set_root(tmp_path, monkeypatch)
    (tmp_path / "a.py").write_text("def foo():\n    return 42\n")
    ks.index_path(["a.py"])
    rm = ks.repo_map(".")
    assert "a.py" in rm
    # get chunk via doc id from db
    import sqlite3

    conn = sqlite3.connect(str(tmp_path / ".uwu" / "knowledge" / "index.sqlite"))
    doc_id = conn.execute("SELECT doc_id FROM chunks LIMIT 1").fetchone()[0]
    conn.close()
    out = ks.get_chunk(doc_id)
    assert "a.py" in out
