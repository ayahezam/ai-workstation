"""`uwu init` tests."""

from __future__ import annotations

from uwu.init import init_project, templates_dir


def test_templates_dir_resolves():
    assert templates_dir().is_dir()
    assert (templates_dir() / "AGENTS.md").is_file()


def test_init_creates_files_and_dirs(tmp_path):
    actions = init_project(tmp_path)
    assert (tmp_path / ".workstation.yaml").is_file()
    assert (tmp_path / "AGENTS.md").is_file()
    assert (tmp_path / "runs").is_dir()
    assert (tmp_path / "evals" / "results").is_dir()
    assert (tmp_path / "local").is_dir()
    assert any(a.startswith("write .workstation.yaml") for a in actions)


def test_init_skips_existing_without_force(tmp_path):
    (tmp_path / "AGENTS.md").write_text("mine")
    init_project(tmp_path)
    assert (tmp_path / "AGENTS.md").read_text() == "mine"


def test_init_force_overwrites(tmp_path):
    (tmp_path / "AGENTS.md").write_text("mine")
    init_project(tmp_path, force=True)
    assert (tmp_path / "AGENTS.md").read_text() != "mine"
