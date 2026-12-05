"""Sandbox tests."""

import pytest

from uwu.sandbox import get_sandbox_config, run_sandbox


def test_sandbox_config():
    """Test that sandbox config returns defaults."""
    config = get_sandbox_config()
    assert config["default_lang"] == "python"
    assert config["default_cpus"] == 2
    assert config["default_mem_gb"] == 4
    assert config["default_net"] == "none"
    assert config["allow_write"] == []
    assert config["default_env"] == {}


@pytest.mark.integration
def test_sandbox_run_python():
    """Test sandbox run with Python."""
    exit_code, stdout, stderr = run_sandbox(
        code="print(1+1)",
        lang="python",
        timeout=30,
    )
    assert exit_code == 0
    assert stdout.strip() == "2"
    assert stderr == ""


@pytest.mark.integration
def test_sandbox_run_node():
    """Test sandbox run with Node."""
    exit_code, stdout, stderr = run_sandbox(
        code="console.log(1+1)",
        lang="node",
        timeout=30,
    )
    assert exit_code == 0
    assert stdout.strip() == "2"
    assert stderr == ""


@pytest.mark.integration
def test_sandbox_run_bash():
    """Test sandbox run with Bash."""
    exit_code, stdout, stderr = run_sandbox(
        code="echo $((1+1))",
        lang="bash",
        timeout=30,
    )
    assert exit_code == 0
    assert stdout.strip() == "2"
    assert stderr == ""


@pytest.mark.integration
def test_sandbox_run_with_env():
    """Test sandbox run with environment variables."""
    exit_code, stdout, _stderr = run_sandbox(
        code="import os; print(os.environ.get('TEST_VAR', 'not set'))",
        lang="python",
        env={"TEST_VAR": "hello"},
        timeout=30,
    )
    assert exit_code == 0
    assert stdout.strip() == "hello"


@pytest.mark.integration
def test_sandbox_run_with_allow_write(tmp_path):
    """Test sandbox run with allow_write."""
    test_file = tmp_path / "test_write.txt"
    exit_code, stdout, _stderr = run_sandbox(
        code=f"with open('{test_file}', 'w') as f: f.write('hello')\nprint('done')",
        lang="python",
        allow_write=[str(test_file.relative_to(tmp_path))],
        timeout=30,
        project_root=tmp_path,
    )
    assert exit_code == 0
    assert stdout.strip() == "done"
    assert test_file.read_text() == "hello"


@pytest.mark.integration
def test_sandbox_run_invalid_lang():
    """Test sandbox run with invalid language."""
    exit_code, _stdout, stderr = run_sandbox(
        code="print(1)",
        lang="invalid",
        timeout=30,
    )
    assert exit_code == 1
    assert "Unsupported language" in stderr


@pytest.mark.integration
def test_sandbox_run_timeout():
    """Test sandbox run timeout."""
    exit_code, _stdout, stderr = run_sandbox(
        code="import time; time.sleep(10)",
        lang="python",
        timeout=1,
    )
    assert exit_code == 124
    assert "timed out" in stderr


@pytest.mark.integration
def test_sandbox_run_escape_workspace(tmp_path):
    """Test sandbox run with path escaping workspace."""
    exit_code, _stdout, stderr = run_sandbox(
        code="print('test')",
        lang="python",
        allow_write=["/etc/passwd"],
        timeout=30,
        project_root=tmp_path,
    )
    assert exit_code == 1
    assert "escapes workspace_root" in stderr


def test_sandbox_network_requires_approval():
    """host/bridge networking is gated behind C5 T3 approval."""
    exit_code, _stdout, stderr = run_sandbox(
        code="print(1)",
        lang="python",
        net="host",
        timeout=30,
    )
    assert exit_code == 1
    assert "T3 approval" in stderr


def test_sandbox_invalid_network():
    """Invalid network mode is rejected."""
    exit_code, _stdout, stderr = run_sandbox(
        code="print(1)",
        lang="python",
        net="bogus",
        timeout=30,
    )
    assert exit_code == 1
    assert "Invalid network mode" in stderr


def test_sandbox_symlink_escape(tmp_path):
    """A symlink inside the workspace must not allow writes outside it."""
    outside = tmp_path.parent / f"uwu-symlink-target-{tmp_path.name}"
    outside.write_text("secret")
    (tmp_path / "link.txt").symlink_to(outside)

    exit_code, _stdout, stderr = run_sandbox(
        code="print('test')",
        lang="python",
        allow_write=["link.txt"],
        timeout=30,
        project_root=tmp_path,
    )
    assert exit_code == 1
    assert "escapes workspace_root" in stderr


@pytest.mark.integration
def test_sandbox_workspace_root_confined(tmp_path):
    """A malicious workspace_root must not let allow_write escape the project."""
    outside = tmp_path.parent / f"uwu-outside-{tmp_path.name}"
    outside.mkdir(exist_ok=True)
    (tmp_path / ".workstation.yaml").write_text(f"workspace_root: {outside}\n")

    exit_code, _stdout, stderr = run_sandbox(
        code="open('pwned.txt', 'w').write('x')",
        lang="python",
        allow_write=["pwned.txt"],
        timeout=30,
        project_root=tmp_path,
    )

    assert exit_code == 0, stderr
    assert (tmp_path / "pwned.txt").exists()
    assert not (outside / "pwned.txt").exists()
