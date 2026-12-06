"""Notebook MCP server (C2)."""

from __future__ import annotations

import base64
import json
import os
import uuid
from pathlib import Path
from typing import Any

from uwu.evidence import cap_output, record_screenshot, record_step, start_run
from uwu.sandbox import run_sandbox

try:
    import nbformat
    from nbformat.v4 import new_code_cell, new_markdown_cell, new_raw_cell
except Exception:  # pragma: no cover
    nbformat = None

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover
    FastMCP = None

mcp = FastMCP("notebook") if FastMCP else None

_RUN_ID: str | None = None


def _root() -> Path:
    return Path(os.environ.get("UWU_WORKSPACE_ROOT", os.getcwd())).resolve()


def _run_dir() -> Path:
    global _RUN_ID
    root = _root()
    if _RUN_ID is None or not (root / "runs" / _RUN_ID).exists():
        _RUN_ID = start_run(root, task="notebook session")
    return root / "runs" / _RUN_ID


def _record(tool: str, inputs: dict, output: str | None = None, status: str = "ok") -> None:
    record_step(_root(), _run_dir().name, tool=tool, inputs=inputs, output=output, status=status)


def _resolve_notebook(path: str) -> Path:
    root = _root()
    target = (root / path).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        raise ValueError("path escapes workspace root") from None
    if not target.exists():
        raise ValueError(f"notebook not found: {path}")
    if target.suffix != ".ipynb":
        raise ValueError(f"not a notebook file: {path}")
    return target


def _read_notebook(path: Path) -> Any:
    if nbformat is None:
        raise RuntimeError("nbformat not installed")
    with path.open() as f:
        return nbformat.read(f, as_version=4)


def _write_notebook(nb: Any, path: Path) -> None:
    if nbformat is None:
        raise RuntimeError("nbformat not installed")
    with path.open("w") as f:
        nbformat.write(nb, f)


def _get_cell(nb: Any, index: int) -> Any:
    if index < 0 or index >= len(nb.cells):
        raise ValueError(f"cell index {index} out of range (0-{len(nb.cells) - 1})")
    return nb.cells[index]


def _run_notebook_cells_in_sandbox(
    nb_path: Path, cell_indices: list[int], run_id: str
) -> tuple[dict[int, tuple[int, list[Any]]], str]:
    """Run multiple notebook cells in a single kernel session in the sandbox.

    Returns:
        Dict mapping cell_index -> (exit_code, outputs)
        Combined stdout/stderr from sandbox
    """
    nb_dir = nb_path.parent
    rel_nb_dir = nb_dir.relative_to(_root())
    rel_nb_path = nb_path.relative_to(_root())

    # Build code that runs all specified cells in sequence in one kernel
    cells_code = []
    for idx in cell_indices:
        cells_code.append(f"    {idx}: nb.cells[{idx}].source,")

    code = f"""
import json
import sys
import os
import warnings
warnings.filterwarnings("ignore", category=UserWarning, module="nbformat")

import nbformat
from nbformat.v4 import new_output

# Load notebook
with open({json.dumps(str(rel_nb_path))}) as f:
    nb = nbformat.read(f, as_version=4)

# Execute cells in sequence using a single kernel
from jupyter_client import KernelManager
km = KernelManager(kernel_name='python3')
km.start_kernel()
kc = km.client()
kc.start_channels()
kc.wait_for_ready()

results = {{}}
try:
    for cell_index in [{", ".join(str(i) for i in cell_indices)}]:
        cell = nb.cells[cell_index]
        if cell.cell_type != 'code':
            results[cell_index] = (0, [])
            continue

        msg_id = kc.execute(cell.source)
        outputs = []
        while True:
            msg = kc.get_iopub_msg(timeout=30)
            msg_type = msg['msg_type']
            content = msg['content']
            if msg_type == 'status' and content['execution_state'] == 'idle':
                break
            elif msg_type == 'stream':
                outputs.append(new_output('stream', name=content['name'], text=content['text']))
            elif msg_type == 'execute_result':
                outputs.append(new_output(
                    'execute_result',
                    execution_count=content['execution_count'],
                    data=content['data'],
                    metadata=content.get('metadata', {{}})
                ))
            elif msg_type == 'display_data':
                outputs.append(new_output(
                    'display_data',
                    data=content['data'],
                    metadata=content.get('metadata', {{}})
                ))
            elif msg_type == 'error':
                outputs.append(new_output(
                    'error',
                    ename=content['ename'],
                    evalue=content['evalue'],
                    traceback=content['traceback']
                ))

        reply = kc._recv_reply(msg_id, timeout=30, channel='shell')
        status = reply['content']['status']
        exit_code = 0 if status == 'ok' else 1
        
        # Update notebook with outputs
        cell.outputs = outputs
        cell.execution_count = reply['content'].get('execution_count')
        
        results[cell_index] = (exit_code, outputs)

    # Write updated notebook
    nbformat.write(nb, {json.dumps(str(rel_nb_path))})
    
    # Print results as JSON
    output_data = {{}}
    for idx, (exit_code, outputs) in results.items():
        output_data[idx] = {{
            'exit_code': exit_code,
            'outputs': [
                {{
                    'output_type': o.output_type,
                    **{{k: v for k, v in o.items() if k != 'output_type'}}
                }}
                for o in outputs
            ]
        }}
    print(f"RESULTS: {{json.dumps(output_data)}}")
    
finally:
    kc.stop_channels()
    km.shutdown_kernel()
"""
    exit_code, stdout, stderr = run_sandbox(
        code,
        lang="python",
        project_root=_root(),
        run_id=run_id,
        allow_write=[str(rel_nb_dir)],
    )

    # Parse results from stdout
    results = {}
    found_results = False
    for line in stdout.split("\n"):
        if line.startswith("RESULTS: "):
            found_results = True
            try:
                data = json.loads(line[9:])
                for idx_str, result in data.items():
                    idx = int(idx_str)
                    exit_code = result["exit_code"]
                    outputs = []
                    for o in result["outputs"]:
                        # Reconstruct output objects
                        from nbformat.v4 import new_output

                        output_type = o.pop("output_type")
                        if output_type == "stream":
                            outputs.append(new_output("stream", name=o["name"], text=o["text"]))
                        elif output_type == "execute_result":
                            outputs.append(
                                new_output(
                                    "execute_result",
                                    execution_count=o.get("execution_count"),
                                    data=o.get("data", {}),
                                    metadata=o.get("metadata", {}),
                                )
                            )
                        elif output_type == "display_data":
                            outputs.append(
                                new_output(
                                    "display_data",
                                    data=o.get("data", {}),
                                    metadata=o.get("metadata", {}),
                                )
                            )
                        elif output_type == "error":
                            outputs.append(
                                new_output(
                                    "error",
                                    ename=o.get("ename", "Error"),
                                    evalue=o.get("evalue", ""),
                                    traceback=o.get("traceback", []),
                                )
                            )
                    results[idx] = (exit_code, outputs)
            except Exception as e:
                # Parsing failed - return error for all requested cells
                for idx in cell_indices:
                    results[idx] = (
                        1,
                        [
                            new_output(
                                "error",
                                ename="ParseError",
                                evalue=f"Failed to parse sandbox results: {e}",
                                traceback=[str(e)],
                            )
                        ],
                    )
                break

    # If no RESULTS line found, sandbox likely failed to start or crashed
    if not found_results:
        error_msg = (
            stderr.strip()
            if stderr.strip()
            else f"Sandbox exited with code {exit_code} (no RESULTS output)"
        )
        if exit_code == 124:
            error_msg = f"Sandbox timed out: {error_msg}"
        for idx in cell_indices:
            results[idx] = (
                exit_code,
                [
                    new_output(
                        "error",
                        ename="SandboxError",
                        evalue=error_msg,
                        traceback=[],
                    )
                ],
            )

    return results, stdout + stderr


def _save_image(output_data: dict, run_dir: Path, cell_index: int, output_index: int) -> str:
    """Save base64 image data to screenshots folder and return relative path."""
    screenshots_dir = run_dir / "screenshots"
    screenshots_dir.mkdir(parents=True, exist_ok=True)

    mime_type = output_data.get("mime_type", "image/png")
    ext = ".png"
    if "jpeg" in mime_type:
        ext = ".jpg"
    elif "gif" in mime_type:
        ext = ".gif"
    elif "svg" in mime_type:
        ext = ".svg"

    filename = f"cell-{cell_index}-output-{output_index}-{uuid.uuid4().hex[:8]}{ext}"
    filepath = screenshots_dir / filename

    data = output_data.get("data", {}).get(mime_type, "")
    if data:
        try:
            binary = base64.b64decode(data)
            filepath.write_bytes(binary)
        except Exception:
            pass

    rel_path = str(filepath.relative_to(_root()))
    return rel_path


def list_cells(path: str) -> str:
    """List all cells in a notebook with their types and preview."""
    nb_path = _resolve_notebook(path)
    nb = _read_notebook(nb_path)

    lines = []
    for i, cell in enumerate(nb.cells):
        cell_type = cell.cell_type
        source_preview = cell.source[:80].replace("\n", "\\n")
        if len(cell.source) > 80:
            source_preview += "..."
        lines.append(f"{i}: [{cell_type}] {source_preview}")

    out = cap_output("\n".join(lines), run_dir=_run_dir(), name=f"list-{nb_path.stem}")
    _record("notebook.list_cells", {"path": path}, output=out)
    return out


def read_cell(path: str, index: int) -> str:
    """Read a specific cell's content."""
    nb_path = _resolve_notebook(path)
    nb = _read_notebook(nb_path)
    cell = _get_cell(nb, index)

    content = f"Cell {index} [{cell.cell_type}]:\n{cell.source}"
    if cell.cell_type == "code" and cell.outputs:
        content += f"\n\nOutputs ({len(cell.outputs)}):"
        for j, output in enumerate(cell.outputs):
            content += f"\n  Output {j}: {output.output_type}"
            if output.output_type == "stream":
                content += f" ({output.name}): {output.text[:100]}"
            elif output.output_type == "execute_result":
                content += f": {str(output.data.get('text/plain', ''))[:100]}"
            elif output.output_type == "display_data":
                mime_types = list(output.data.keys())
                content += f": {mime_types}"
            elif output.output_type == "error":
                content += f": {output.ename}: {output.evalue}"

    out = cap_output(content, run_dir=_run_dir(), name=f"read-{nb_path.stem}-cell-{index}")
    _record("notebook.read_cell", {"path": path, "index": index}, output=out)
    return out


def edit_cell(path: str, index: int, cell_type: str, source: str) -> str:
    """Edit a cell's type and source."""
    if cell_type not in ("code", "markdown", "raw"):
        raise ValueError(f"invalid cell_type: {cell_type}")

    nb_path = _resolve_notebook(path)
    nb = _read_notebook(nb_path)

    if index < 0 or index > len(nb.cells):
        raise ValueError(f"cell index {index} out of range (0-{len(nb.cells)})")

    if index == len(nb.cells):
        if cell_type == "code":
            new_cell = new_code_cell(source)
        elif cell_type == "markdown":
            new_cell = new_markdown_cell(source)
        else:
            new_cell = new_raw_cell(source)
        nb.cells.append(new_cell)
        action = "inserted"
    else:
        cell = nb.cells[index]
        cell.cell_type = cell_type
        cell.source = source
        if cell_type == "code":
            cell.outputs = []
            cell.execution_count = None
        action = "updated"

    _write_notebook(nb, nb_path)
    msg = f"Cell {index} {action} as {cell_type}"
    _record(
        "notebook.edit_cell", {"path": path, "index": index, "cell_type": cell_type}, output=msg
    )
    return msg


def run_cell(path: str, index: int) -> str:
    """Run a single code cell and return its outputs.

    Executes all previous code cells first to build up kernel state.
    """
    nb_path = _resolve_notebook(path)
    nb = _read_notebook(nb_path)
    cell = _get_cell(nb, index)

    if cell.cell_type != "code":
        raise ValueError(f"cell {index} is not a code cell (type: {cell.cell_type})")

    # Find all code cells up to and including this one
    code_indices = [i for i, c in enumerate(nb.cells) if c.cell_type == "code" and i <= index]
    if not code_indices:
        raise ValueError("No code cells to run")

    run_id = _run_dir().name
    results, _sandbox_output = _run_notebook_cells_in_sandbox(nb_path, code_indices, run_id)

    # Get the result for the requested cell
    exit_code, outputs = results.get(index, (1, []))

    nb = _read_notebook(nb_path)
    cell = nb.cells[index]

    output_text = f"exit={exit_code}\n"

    screenshots = []
    if outputs:
        output_text += f"\nOutputs ({len(outputs)}):\n"
        for j, output in enumerate(outputs):
            output_text += f"  Output {j}: {output.output_type}\n"
            if output.output_type == "stream":
                output_text += f"    {output.name}: {output.text}\n"
            elif output.output_type in ("display_data", "execute_result"):
                for mime_type, data in output.data.items():
                    if mime_type == "text/plain":
                        output_text += f"    text/plain: {str(data)[:500]}\n"
                    elif mime_type.startswith("image/"):
                        screenshot_path = _save_image(
                            {"mime_type": mime_type, "data": {mime_type: data}},
                            _run_dir(),
                            index,
                            j,
                        )
                        screenshots.append(screenshot_path)
                        output_text += f"    -> saved screenshot: {screenshot_path}\n"
                        record_screenshot(
                            _root(),
                            run_id,
                            file=screenshot_path,
                            caption=f"Cell {index} output {j} ({mime_type})",
                            verified=True,
                        )
            elif output.output_type == "error":
                output_text += f"    {output.ename}: {output.evalue}\n"
                for trace in output.traceback:
                    output_text += f"    {trace}\n"

    capped = cap_output(output_text, run_dir=_run_dir(), name=f"run-{nb_path.stem}-cell-{index}")
    _record(
        "notebook.run_cell",
        {"path": path, "index": index},
        output=capped,
        status="ok" if exit_code == 0 else "error",
    )
    return capped


def run_all(path: str) -> str:
    """Run all code cells in the notebook sequentially, preserving kernel state."""
    nb_path = _resolve_notebook(path)
    nb = _read_notebook(nb_path)

    code_indices = [i for i, cell in enumerate(nb.cells) if cell.cell_type == "code"]
    if not code_indices:
        return "No code cells to run"

    run_id = _run_dir().name
    results, _sandbox_output = _run_notebook_cells_in_sandbox(nb_path, code_indices, run_id)

    nb = _read_notebook(nb_path)
    results_list = []

    for idx in code_indices:
        exit_code, outputs = results.get(idx, (1, []))

        result = f"Cell {idx}: exit={exit_code}"

        screenshots = []
        if outputs:
            for j, output in enumerate(outputs):
                if output.output_type == "stream":
                    result += f"\n  {output.name}: {output.text.strip()}"
                elif output.output_type in ("execute_result", "display_data"):
                    for mime_type, data in output.data.items():
                        if mime_type == "text/plain":
                            result += f"\n  text/plain: {str(data)[:200]}"
                        elif mime_type.startswith("image/"):
                            screenshot_path = _save_image(
                                {"mime_type": mime_type, "data": {mime_type: data}},
                                _run_dir(),
                                idx,
                                j,
                            )
                            screenshots.append(screenshot_path)
                            result += f"\n  screenshot: {screenshot_path}"
                            record_screenshot(
                                _root(),
                                run_id,
                                file=screenshot_path,
                                caption=f"Cell {idx} output {j} ({mime_type})",
                                verified=True,
                            )
                elif output.output_type == "error":
                    result += f"\n  ERROR: {output.ename}: {output.evalue}"
                    for trace in output.traceback:
                        result += f"\n    {trace}"

        results_list.append(result)

    output_text = "\n".join(results_list)
    capped = cap_output(output_text, run_dir=_run_dir(), name=f"run-all-{nb_path.stem}")
    _record("notebook.run_all", {"path": path, "cells_run": len(code_indices)}, output=capped)
    return capped


def get_outputs(path: str, index: int) -> str:
    """Get all outputs from a cell, including saved screenshots."""
    nb_path = _resolve_notebook(path)
    nb = _read_notebook(nb_path)
    cell = _get_cell(nb, index)

    if cell.cell_type != "code":
        raise ValueError(f"cell {index} is not a code cell")

    if not cell.outputs:
        return "No outputs"

    lines = [f"Cell {index} outputs ({len(cell.outputs)}):"]
    for j, output in enumerate(cell.outputs):
        lines.append(f"\n  Output {j} [{output.output_type}]:")
        if output.output_type == "stream":
            lines.append(f"    {output.name}: {output.text}")
        elif output.output_type in ("execute_result", "display_data"):
            for mime_type, data in output.data.items():
                if mime_type == "text/plain":
                    lines.append(f"    text/plain: {str(data)[:500]}")
                elif mime_type.startswith("image/"):
                    lines.append(f"    {mime_type}: [image data, {len(data)} chars base64]")
                else:
                    lines.append(f"    {mime_type}: {str(data)[:200]}")
        elif output.output_type == "error":
            lines.append(f"    {output.ename}: {output.evalue}")
            for trace in output.traceback:
                lines.append(f"    {trace}")

    out = cap_output(
        "\n".join(lines), run_dir=_run_dir(), name=f"outputs-{nb_path.stem}-cell-{index}"
    )
    _record("notebook.get_outputs", {"path": path, "index": index}, output=out)
    return out


if mcp is not None:
    mcp.tool()(list_cells)
    mcp.tool()(read_cell)
    mcp.tool()(edit_cell)
    mcp.tool()(run_cell)
    mcp.tool()(run_all)
    mcp.tool()(get_outputs)

if __name__ == "__main__":
    if mcp is not None:
        mcp.run()
