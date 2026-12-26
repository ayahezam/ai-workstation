"""Reports MCP server (C2).

Tool: reports.build(run_id, format) — reads the run manifest (only) and renders
a PDF or DOCX report. Rejects claims without evidence and screenshots without
caption/verified flag. Output written to evals/results/<run_id>.<format>.
All paths are confined to runs/<run_id>/ and evals/results/ to prevent
traversal and symlink escape.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from uwu.evidence import load_evidence_schema, validate_manifest

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover
    FastMCP = None

mcp = FastMCP("reports") if FastMCP else None

try:
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm, inch
    from reportlab.platypus import (
        Image as RLImage,
    )
    from reportlab.platypus import (
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    _REPORTLAB_AVAILABLE = True
except Exception:  # pragma: no cover
    _REPORTLAB_AVAILABLE = False

try:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt

    _DOCX_AVAILABLE = True
except Exception:  # pragma: no cover
    _DOCX_AVAILABLE = False


_RUN_ID: str | None = None


def _root() -> Path:
    return Path(os.environ.get("UWU_WORKSPACE_ROOT", os.getcwd())).resolve()


def _validate_run_id(run_id: str) -> None:
    """Reject run_id values that could escape the runs/ directory."""
    if not run_id or not isinstance(run_id, str):
        raise ValueError("run_id must be a non-empty string")
    if "/" in run_id or "\\" in run_id or run_id in (".", ".."):
        raise ValueError(f"run_id must not contain path separators: {run_id!r}")
    if run_id.startswith(".") or run_id.startswith("-"):
        raise ValueError(f"run_id must not start with '.' or '-': {run_id!r}")


def _confined_path(base: Path, *parts: str) -> Path:
    """Join *base* with *parts* and return a path confined under *base*.

    Raises ValueError if the resolved path escapes *base*.
    """
    resolved = (base / Path(*parts)).resolve()
    base_resolved = base.resolve()
    try:
        resolved.relative_to(base_resolved)
    except ValueError as exc:
        raise ValueError(f"path escapes {base}: {resolved}") from exc
    return resolved


def _run_dir(run_id: str) -> Path:
    _validate_run_id(run_id)
    return _confined_path(_root(), "runs", run_id)


def _results_dir() -> Path:
    d = _root() / "evals" / "results"
    d.mkdir(parents=True, exist_ok=True)
    return d.resolve()


def _manifest_path(run_id: str) -> Path:
    return _confined_path(_run_dir(run_id), "manifest.yaml")


def _load_manifest(run_id: str) -> dict[str, Any]:
    """Load and validate the manifest for a run."""
    manifest_path = _manifest_path(run_id)
    if not manifest_path.exists():
        raise ValueError(f"manifest not found: {manifest_path}")
    import yaml

    manifest = yaml.safe_load(manifest_path.read_text())
    # Confirm the manifest's own run_id matches the requested one
    manifest_run_id = manifest.get("run_id", "") if isinstance(manifest, dict) else ""
    if manifest_run_id != run_id:
        raise ValueError(
            f"manifest run_id mismatch: requested {run_id!r}, manifest declares {manifest_run_id!r}"
        )
    return manifest


def _validate_run(manifest: dict[str, Any]) -> list[str]:
    """Validate run manifest against evidence schema and report-specific rules.

    Returns list of error messages (empty if valid).
    """
    errors = []

    # Schema validation
    schema = load_evidence_schema()
    for e in validate_manifest(_root(), manifest["run_id"], schema):
        errors.append(f"schema: {e}")

    run_dir = _run_dir(manifest["run_id"])

    # Report-specific: every claim must have at least one evidence path that
    # exists and is confined under runs/<run_id>/.
    for claim in manifest.get("claims", []):
        evidence = claim.get("evidence", [])
        if not evidence:
            errors.append(f"claim '{claim.get('text', '')[:60]}...' has no evidence")
            continue
        for ev in evidence:
            try:
                ev_path = _confined_path(_root(), ev)
            except ValueError as exc:
                errors.append(f"claim evidence escapes runs dir: {ev} ({exc})")
                continue
            if not ev_path.exists():
                errors.append(f"claim evidence not found: {ev}")
                continue
            # Evidence must be under the run's directory
            if not ev_path.is_relative_to(run_dir):
                errors.append(f"claim evidence not under runs/<run_id>/: {ev}")

    # Report-specific: screenshot steps must have caption and verified=true,
    # and their file paths must be confined under runs/<run_id>/screenshots/.
    screenshots_dir = _confined_path(_root(), "runs", manifest["run_id"], "screenshots")
    runs_dir = _confined_path(_root(), "runs")
    for step in manifest.get("steps", []):
        if step.get("type") == "screenshot":
            if not step.get("caption"):
                errors.append(f"screenshot step {step.get('n')} missing caption")
            if step.get("verified") is not True:
                errors.append(f"screenshot step {step.get('n')} not verified")
            file_rel = step.get("file", "")
            if file_rel:
                try:
                    img_path = _confined_path(_root(), file_rel)
                except ValueError as exc:
                    errors.append(
                        f"screenshot step {step.get('n')} file escapes runs dir: {file_rel} ({exc})"
                    )
                    continue
                # Symlink target may escape the runs dir even though the path
                # string is under root; reject anything outside runs/.
                if not img_path.is_relative_to(runs_dir):
                    errors.append(
                        f"screenshot step {step.get('n')} file escapes runs dir: {file_rel}"
                    )
                    continue
                # Screenshot must be under the run's screenshots directory
                if not img_path.is_relative_to(screenshots_dir):
                    errors.append(
                        f"screenshot step {step.get('n')} file not under "
                        f"runs/<run_id>/screenshots/: {file_rel}"
                    )
                    continue
                if not img_path.exists():
                    errors.append(f"screenshot image not found: {file_rel}")

    return errors


def _build_pdf(manifest: dict[str, Any], output_path: Path) -> None:
    """Build PDF report from manifest using reportlab."""
    if not _REPORTLAB_AVAILABLE:
        raise RuntimeError("reportlab not installed (extra 'reports')")

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TitleCenter", parent=styles["Title"], alignment=TA_CENTER))
    styles.add(ParagraphStyle(name="Heading2Custom", parent=styles["Heading2"], spaceAfter=6))
    styles.add(ParagraphStyle(name="BodyCustom", parent=styles["Normal"], spaceAfter=6, leading=14))
    styles.add(ParagraphStyle(name="CodeCustom", parent=styles["Code"], fontSize=8, leading=10))
    styles.add(
        ParagraphStyle(
            name="Caption",
            parent=styles["Normal"],
            fontSize=9,
            textColor=HexColor("#555555"),
            alignment=TA_CENTER,
            spaceAfter=12,
        )
    )

    story = []

    # Title page
    story.append(Spacer(1, 5 * cm))
    story.append(Paragraph("Evidence Report", styles["TitleCenter"]))
    story.append(Spacer(1, 1 * cm))
    story.append(Paragraph(f"Run ID: {manifest['run_id']}", styles["BodyCustom"]))
    story.append(Paragraph(f"Task: {manifest['task']}", styles["BodyCustom"]))
    if manifest.get("client"):
        client = manifest["client"]
        story.append(
            Paragraph(
                f"Client: {client.get('name', '')} v{client.get('version', '')}",
                styles["BodyCustom"],
            )
        )
    if manifest.get("models_used"):
        story.append(
            Paragraph(f"Models: {', '.join(manifest['models_used'])}", styles["BodyCustom"])
        )
    story.append(PageBreak())

    # Steps table
    story.append(Paragraph("Execution Steps", styles["Heading2Custom"]))
    if manifest.get("steps"):
        step_data = [["#", "Type", "Details"]]
        for step in manifest["steps"]:
            n = str(step.get("n", ""))
            stype = step.get("type", "")
            if stype == "command":
                details = f"cmd: {step.get('cmd', '')}\nexit: {step.get('exit', '')}"
                if step.get("log"):
                    details += f"\nlog: {step['log']}"
            elif stype == "screenshot":
                details = f"file: {step.get('file', '')}\ncaption: {step.get('caption', '')}\nverified: {step.get('verified', False)}"
            elif stype == "tool":
                details = step.get("text", "")
                if step.get("log"):
                    details += f"\nlog: {step['log']}"
                details += f"\nverified: {step.get('verified', False)}"
            elif stype == "note":
                details = step.get("text", "")
            else:
                details = str(step)
            step_data.append([n, stype, details])

        table = Table(step_data, colWidths=[0.5 * inch, 1 * inch, 5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), HexColor("#2c3e50")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), HexColor("#ffffff")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#cccccc")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [HexColor("#fafafa"), HexColor("#ffffff")],
                    ),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 12))

    # Screenshots section
    screenshot_steps = [s for s in manifest.get("steps", []) if s.get("type") == "screenshot"]
    if screenshot_steps:
        story.append(Paragraph("Screenshots", styles["Heading2Custom"]))
        for step in screenshot_steps:
            file_rel = step.get("file", "")
            caption = step.get("caption", "")
            verified = step.get("verified", False)
            try:
                img_path = _confined_path(_root(), file_rel)
            except ValueError:
                story.append(Paragraph(f"[Invalid image path: {file_rel}]", styles["CodeCustom"]))
                continue
            if img_path.exists():
                try:
                    rl_img = RLImage(str(img_path), width=6 * inch, height=4 * inch)
                    story.append(rl_img)
                    story.append(
                        Paragraph(
                            f"Figure: {caption} {'✓ Verified' if verified else '✗ Not verified'}",
                            styles["Caption"],
                        )
                    )
                except Exception:
                    story.append(
                        Paragraph(
                            f"[Image could not be embedded: {file_rel}]", styles["CodeCustom"]
                        )
                    )
            else:
                story.append(Paragraph(f"[Missing image: {file_rel}]", styles["CodeCustom"]))
        story.append(Spacer(1, 12))

    # Claims section
    story.append(Paragraph("Claims & Evidence", styles["Heading2Custom"]))
    if manifest.get("claims"):
        claim_data = [["Claim", "Evidence"]]
        for claim in manifest["claims"]:
            text = claim.get("text", "")
            evidence = claim.get("evidence", [])
            ev_text = "\n".join(evidence)
            claim_data.append([text, ev_text])

        table = Table(claim_data, colWidths=[3 * inch, 3.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), HexColor("#2c3e50")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), HexColor("#ffffff")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#cccccc")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [HexColor("#fafafa"), HexColor("#ffffff")],
                    ),
                ]
            )
        )
        story.append(table)
    else:
        story.append(Paragraph("No claims recorded.", styles["BodyCustom"]))

    doc.build(story)


def _build_docx(manifest: dict[str, Any], output_path: Path) -> None:
    """Build DOCX report from manifest using python-docx."""
    if not _DOCX_AVAILABLE:
        raise RuntimeError("python-docx not installed (extra 'reports')")

    doc = Document()

    # Styles
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    # Title
    title = doc.add_heading("Evidence Report", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Metadata
    doc.add_paragraph(f"Run ID: {manifest['run_id']}")
    doc.add_paragraph(f"Task: {manifest['task']}")
    if manifest.get("client"):
        client = manifest["client"]
        doc.add_paragraph(f"Client: {client.get('name', '')} v{client.get('version', '')}")
    if manifest.get("models_used"):
        doc.add_paragraph(f"Models: {', '.join(manifest['models_used'])}")

    doc.add_page_break()

    # Steps
    doc.add_heading("Execution Steps", level=1)
    if manifest.get("steps"):
        table = doc.add_table(rows=1, cols=3)
        table.style = "Light Grid Accent 1"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        hdr = table.rows[0].cells
        hdr[0].text = "#"
        hdr[1].text = "Type"
        hdr[2].text = "Details"
        for step in manifest["steps"]:
            row = table.add_row().cells
            row[0].text = str(step.get("n", ""))
            row[1].text = step.get("type", "")
            stype = step.get("type", "")
            if stype == "command":
                details = f"cmd: {step.get('cmd', '')}\nexit: {step.get('exit', '')}"
                if step.get("log"):
                    details += f"\nlog: {step['log']}"
            elif stype == "screenshot":
                details = f"file: {step.get('file', '')}\ncaption: {step.get('caption', '')}\nverified: {step.get('verified', False)}"
            elif stype == "tool":
                details = step.get("text", "")
                if step.get("log"):
                    details += f"\nlog: {step['log']}"
                details += f"\nverified: {step.get('verified', False)}"
            elif stype == "note":
                details = step.get("text", "")
            else:
                details = str(step)
            row[2].text = details

    # Screenshots
    screenshot_steps = [s for s in manifest.get("steps", []) if s.get("type") == "screenshot"]
    if screenshot_steps:
        doc.add_page_break()
        doc.add_heading("Screenshots", level=1)
        for step in screenshot_steps:
            file_rel = step.get("file", "")
            caption = step.get("caption", "")
            verified = step.get("verified", False)
            try:
                img_path = _confined_path(_root(), file_rel)
            except ValueError:
                doc.add_paragraph(f"[Invalid image path: {file_rel}]")
                continue
            if img_path.exists():
                try:
                    doc.add_picture(str(img_path), width=Inches(6))
                    p = doc.add_paragraph(
                        f"Figure: {caption} {'✓ Verified' if verified else '✗ Not verified'}"
                    )
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                except Exception:
                    doc.add_paragraph(f"[Image could not be embedded: {file_rel}]")
            else:
                doc.add_paragraph(f"[Missing image: {file_rel}]")

    # Claims
    doc.add_page_break()
    doc.add_heading("Claims & Evidence", level=1)
    if manifest.get("claims"):
        table = doc.add_table(rows=1, cols=2)
        table.style = "Light Grid Accent 1"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        hdr = table.rows[0].cells
        hdr[0].text = "Claim"
        hdr[1].text = "Evidence"
        for claim in manifest["claims"]:
            row = table.add_row().cells
            row[0].text = claim.get("text", "")
            evidence = claim.get("evidence", [])
            row[1].text = "\n".join(evidence)
    else:
        doc.add_paragraph("No claims recorded.")

    doc.save(str(output_path))


def build(run_id: str, format: str) -> str:
    """Build a report from a run manifest.

    Args:
        run_id: The run ID (directory under runs/).
        format: Output format: "pdf" or "docx".

    Returns:
        Path to the generated report file.
    """
    if format not in ("pdf", "docx"):
        raise ValueError(f"format must be 'pdf' or 'docx', got: {format}")

    manifest = _load_manifest(run_id)

    errors = _validate_run(manifest)
    if errors:
        raise ValueError("Validation failed:\n" + "\n".join(f"  - {e}" for e in errors))

    output_dir = _results_dir()
    output_path = _confined_path(output_dir, f"{run_id}.{format}")

    if format == "pdf":
        _build_pdf(manifest, output_path)
    else:
        _build_docx(manifest, output_path)

    return str(output_path.relative_to(_root()))


if mcp is not None:
    mcp.tool()(build)

if __name__ == "__main__":
    if mcp is not None:
        mcp.run()
