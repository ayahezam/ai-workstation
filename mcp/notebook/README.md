# Notebook MCP Server

MCP server for Jupyter notebook operations. Kernel runs inside a hardened sandbox container.

## Tools

| Tool | Description |
|------|-------------|
| `notebook.list_cells` | List all cells in a notebook with type and preview |
| `notebook.read_cell` | Read a specific cell's content and outputs |
| `notebook.edit_cell` | Edit or insert a cell (code/markdown/raw) |
| `notebook.run_cell` | Execute a single code cell in sandbox |
| `notebook.run_all` | Run all code cells sequentially in sandbox |
| `notebook.get_outputs` | Get all outputs from a cell including screenshots |

## Usage

```json
{
  "mcpServers": {
    "notebook": {
      "command": "python",
      "args": ["-m", "mcp.notebook.server"]
    }
  }
}
```

## Security

- Kernel executes in a Docker sandbox container (same hardening as `mcp/shell`):
  - Non-root user (host UID:GID)
  - Read-only root filesystem
  - No capabilities (`--cap-drop ALL`)
  - No new privileges
  - Network: none by default
  - CPU/memory limits
  - tmpfs for `/tmp` and `/var/run`
- Paths confined to workspace root with symlink-escape protection
- Output capped at 8 KB with full logs saved under `runs/<run_id>/logs/`
- Images saved to `runs/<run_id>/screenshots/` and referenced in evidence manifest

## Evidence

All operations record schema-valid steps to `runs/<run_id>/manifest.yaml` (C4).
Screenshots from cell outputs are saved and referenced in the manifest.
Claims can be added with `add_claim` referencing evidence paths.
Models used are tracked in `models_used` array.

## Example

```python
# List cells
result = notebook.list_cells("analysis.ipynb")

# Run a cell
result = notebook.run_cell("analysis.ipynb", 2)

# Get outputs including screenshots
result = notebook.get_outputs("analysis.ipynb", 2)
```