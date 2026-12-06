"""Notebook MCP server tests."""

import json
import tempfile
from pathlib import Path

import pytest


def _create_test_notebook(path: Path) -> None:
    """Create a test notebook with some cells."""
    import uuid

    nb = {
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {"id": str(uuid.uuid4())[:8]},
                "source": ["# Test Notebook\n", "This is a test."],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {"id": str(uuid.uuid4())[:8]},
                "outputs": [],
                "source": ["x = 1 + 1\n", "print(x)"],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {"id": str(uuid.uuid4())[:8]},
                "outputs": [],
                "source": ["y = 2 * 3\n", "print(y)"],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {"id": str(uuid.uuid4())[:8]},
                "outputs": [],
                "source": ["raise ValueError('runtime error')"],
            },
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.12.0"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    path.write_text(json.dumps(nb))


def _set_root(d: str) -> None:
    import os

    os.environ["UWU_WORKSPACE_ROOT"] = d


def test_notebook_list_cells():
    """Test listing cells in a notebook."""
    from mcp.notebook.server import list_cells

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        result = list_cells("test.ipynb")
        assert "0: [markdown]" in result
        assert "1: [code]" in result
        assert "2: [code]" in result
        assert "3: [code]" in result
        assert "Test Notebook" in result
        assert "x = 1 + 1" in result


def test_notebook_read_cell():
    """Test reading a specific cell."""
    from mcp.notebook.server import read_cell

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        # Read markdown cell
        result = read_cell("test.ipynb", 0)
        assert "Cell 0 [markdown]" in result
        assert "Test Notebook" in result

        # Read code cell
        result = read_cell("test.ipynb", 1)
        assert "Cell 1 [code]" in result
        assert "x = 1 + 1" in result


def test_notebook_read_cell_invalid_index():
    """Test reading an invalid cell index."""
    from mcp.notebook.server import read_cell

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        with pytest.raises(ValueError, match="out of range"):
            read_cell("test.ipynb", 10)


def test_notebook_edit_cell_update():
    """Test updating an existing cell."""
    from mcp.notebook.server import edit_cell, read_cell

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        # Update cell 1
        result = edit_cell("test.ipynb", 1, "code", "x = 5 + 5\nprint(x)")
        assert "updated" in result

        # Verify update
        result = read_cell("test.ipynb", 1)
        assert "x = 5 + 5" in result


def test_notebook_edit_cell_insert():
    """Test inserting a new cell at the end."""
    from mcp.notebook.server import edit_cell, list_cells

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        # Insert new cell at index 4 (after last cell)
        result = edit_cell("test.ipynb", 4, "markdown", "# New Section")
        assert "inserted" in result

        # Verify insertion
        result = list_cells("test.ipynb")
        assert "4: [markdown]" in result
        assert "New Section" in result


def test_notebook_edit_cell_invalid_type():
    """Test editing with invalid cell type."""
    from mcp.notebook.server import edit_cell

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        with pytest.raises(ValueError, match="invalid cell_type"):
            edit_cell("test.ipynb", 0, "invalid", "test")


@pytest.mark.integration
def test_notebook_run_cell_success():
    """Test running a code cell that succeeds."""
    from mcp.notebook.server import read_cell, run_cell

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        result = run_cell("test.ipynb", 1)
        assert "exit=0" in result
        assert "2" in result  # 1+1=2

        # Verify outputs were saved
        result = read_cell("test.ipynb", 1)
        assert "Outputs" in result
        assert "execute_result" in result or "stream" in result


@pytest.mark.integration
def test_notebook_run_cell_error():
    """Test running a code cell that raises an error."""
    from mcp.notebook.server import run_cell

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        result = run_cell("test.ipynb", 3)
        assert "exit=1" in result
        assert "ERROR" in result or "ValueError" in result
        assert "runtime error" in result


@pytest.mark.integration
def test_notebook_run_cell_not_code():
    """Test running a non-code cell fails."""
    from mcp.notebook.server import run_cell

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        with pytest.raises(ValueError, match="not a code cell"):
            run_cell("test.ipynb", 0)


@pytest.mark.integration
def test_notebook_run_all():
    """Test running all code cells."""
    from mcp.notebook.server import run_all

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        result = run_all("test.ipynb")
        assert "Cell 1" in result
        assert "Cell 2" in result
        assert "Cell 3" in result

        # First two should succeed, third should fail
        assert "exit=0" in result
        assert "exit=1" in result


@pytest.mark.integration
def test_notebook_get_outputs():
    """Test getting outputs from a cell."""
    from mcp.notebook.server import get_outputs, run_cell

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        nb_path = Path(d) / "test.ipynb"
        _create_test_notebook(nb_path)

        # First run the cell
        run_cell("test.ipynb", 1)

        # Then get outputs
        result = get_outputs("test.ipynb", 1)
        assert "outputs" in result.lower()
        assert "stream" in result or "execute_result" in result


def test_notebook_path_escapes():
    """Test that path traversal is rejected."""
    from mcp.notebook.server import list_cells

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        with pytest.raises(ValueError, match="escapes workspace root"):
            list_cells("../etc/passwd")


def test_notebook_not_found():
    """Test that missing notebook raises error."""
    from mcp.notebook.server import list_cells

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        with pytest.raises(ValueError, match="notebook not found"):
            list_cells("nonexistent.ipynb")


def test_notebook_invalid_extension():
    """Test that non-.ipynb files are rejected."""
    from mcp.notebook.server import list_cells

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        txt_path = Path(d) / "test.txt"
        txt_path.write_text("not a notebook")

        with pytest.raises(ValueError, match="not a notebook file"):
            list_cells("test.txt")


def test_evidence_notebook_steps():
    """Test that notebook operations record schema-valid evidence steps."""
    from uwu.evidence import (
        load_evidence_schema,
        record_step,
        start_run,
        validate_manifest,
    )

    with tempfile.TemporaryDirectory() as d:
        project_root = Path(d)
        run_id = start_run(project_root, task="notebook test")

        record_step(
            project_root,
            run_id,
            tool="notebook.run_cell",
            inputs={"path": "test.ipynb", "index": 1},
            output="exit=0\nstdout:\n2\n",
            status="ok",
        )

        errors = validate_manifest(project_root, run_id, load_evidence_schema())
        assert errors == []


def test_evidence_screenshot_step():
    """Test recording a screenshot step."""
    from uwu.evidence import (
        load_evidence_schema,
        record_screenshot,
        start_run,
        validate_manifest,
    )

    with tempfile.TemporaryDirectory() as d:
        project_root = Path(d)
        run_id = start_run(project_root, task="screenshot test")

        record_screenshot(
            project_root,
            run_id,
            file="screenshots/cell-1-output-0.png",
            caption="Plot of x vs y",
            verified=True,
        )

        errors = validate_manifest(project_root, run_id, load_evidence_schema())
        assert errors == []


def test_evidence_claims():
    """Test adding claims with evidence."""
    from uwu.evidence import (
        add_claim,
        load_evidence_schema,
        start_run,
        validate_manifest,
    )

    with tempfile.TemporaryDirectory() as d:
        project_root = Path(d)
        run_id = start_run(project_root, task="claim test")

        add_claim(project_root, run_id, "Cell 1 computes 2", ["logs/step-1.log"])

        errors = validate_manifest(project_root, run_id, load_evidence_schema())
        assert errors == []


def test_evidence_models_used():
    """Test adding models_used."""
    from uwu.evidence import (
        add_models_used,
        load_evidence_schema,
        start_run,
        validate_manifest,
    )

    with tempfile.TemporaryDirectory() as d:
        project_root = Path(d)
        run_id = start_run(project_root, task="models test")

        add_models_used(project_root, run_id, ["coder", "fast"])

        errors = validate_manifest(project_root, run_id, load_evidence_schema())
        assert errors == []


def test_evidence_command_step():
    """Test recording a command step."""
    from uwu.evidence import (
        load_evidence_schema,
        record_step,
        start_run,
        validate_manifest,
    )

    with tempfile.TemporaryDirectory() as d:
        project_root = Path(d)
        run_id = start_run(project_root, task="command test")

        record_step(
            project_root,
            run_id,
            tool="shell.run",
            step_type="command",
            cmd="python -c 'print(1)'",
            output="exit=0\nstdout:\n1\n",
            status="ok",
        )

        errors = validate_manifest(project_root, run_id, load_evidence_schema())
        assert errors == []


def test_evidence_note_step():
    """Test recording a note step."""
    from uwu.evidence import (
        load_evidence_schema,
        record_step,
        start_run,
        validate_manifest,
    )

    with tempfile.TemporaryDirectory() as d:
        project_root = Path(d)
        run_id = start_run(project_root, task="note test")

        record_step(
            project_root,
            run_id,
            tool="note",
            step_type="note",
            output="This is a note about the run",
        )

        errors = validate_manifest(project_root, run_id, load_evidence_schema())
        assert errors == []


@pytest.mark.integration
def test_notebook_g2_fixture_end_to_end():
    """End-to-end test of G2 fixture: run buggy notebook, verify bugs, run fixed notebook."""
    import shutil

    from mcp.notebook.server import run_all

    with tempfile.TemporaryDirectory() as d:
        _set_root(d)
        
        # Test BUGGY version (g2.ipynb)
        shutil.copy("evals/golden/g2.ipynb", Path(d) / "g2.ipynb")
        
        # Run all cells - should hit both bugs
        result = run_all("g2.ipynb")
        
        # Cell 1 (imports): should succeed
        assert "Cell 1: exit=0" in result
        assert "Raw data:" in result
        
        # Cell 2 (clean_data): should succeed but show NaN fill
        assert "Cell 2: exit=0" in result
        assert "Price mean used for fillna: nan" in result
        
        # Cell 3 (compute): catches ZeroDivisionError and prints it, exits 0
        assert "Cell 3: exit=0" in result
        assert "ZeroDivisionError" in result
        
        # Verify kernel state persisted - df_clean from cell 2 available in cell 3
        # (the error message references df_clean)
        assert "df_clean" in result or "ERROR" in result
        
        # Now test FIXED version (g2_fixed.ipynb)
        shutil.copy("evals/golden/g2_fixed.ipynb", Path(d) / "g2_fixed.ipynb")
        
        result = run_all("g2_fixed.ipynb")
        
        # All cells should succeed
        assert "Cell 1: exit=0" in result
        assert "Cell 2: exit=0" in result
        assert "Cell 3: exit=0" in result
        
        # Verify fixes worked
        assert "Price median used for fillna: 200.0" in result
        assert "Success! No runtime errors." in result
        assert "NaN" in result  # avg_price_per_unit is NaN for zero quantities
