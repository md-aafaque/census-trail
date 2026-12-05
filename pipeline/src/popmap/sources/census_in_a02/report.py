"""Write a validation report as JSON (for machines) and Markdown (for people)."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from popmap import __version__


def _git_version() -> str:
    """Commit of the running code; ends in '-dirty' if the working tree has changes."""
    try:
        completed = subprocess.run(
            ["git", "describe", "--always", "--dirty", "--abbrev=7"],  # noqa: S607 - git on PATH
            capture_output=True,
            text=True,
            check=True,
            cwd=Path(__file__).parent,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return completed.stdout.strip()


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Validation report: {report['source_id']}",
        "",
        f"- Result: **{report['result']}**",
        f"- Run: {report['run_at']}",
        f"- Code: popmap {report['popmap_version']} @ {report['git_commit']}",
        f"- Input: staged table SHA-256 `{report['staged_sha256']}`",
        f"- Unexplained findings: {report['unexplained_findings']}",
        f"- Stale explanations: {len(report['stale_explanations'])}",
        "",
        "| Check | What | Compared | Findings | Explained | Not evaluable | Notes |",
        "|---|---|---|---|---|---|---|",
    ]
    for check in report["checks"]:
        explained = sum(1 for item in check["findings"] if item["explained_by"])
        lines.append(
            f"| {check['check']} | {check['title']} | {check['compared']} | "
            f"{len(check['findings'])} | {explained} | {len(check['not_evaluable'])} | "
            f"{len(check['notes'])} |"
        )
    for stale in report["stale_explanations"]:
        lines.append(f"\n**Stale explanation** (matches no finding): {stale}")
    for check in report["checks"]:
        if not check["findings"] and not check["notes"]:
            continue
        lines += ["", f"## {check['check']}: {check['title']}", ""]
        for item in check["findings"]:
            status = "explained" if item["explained_by"] else "**UNEXPLAINED**"
            lines.append(
                f"- {status}: {item['file']} area {item['area']} {item['measure']} "
                f"{item['year']}: {item['detail']} (diff {item['diff']:g})"
            )
            if item["explained_by"]:
                lines.append(f"  - {item['explained_by']}")
        if check["notes"]:
            lines += ["", "Notes:"]
            lines += [f"- {note}" for note in check["notes"]]
    return "\n".join(lines) + "\n"


def write_report(
    report: dict[str, Any], folder: Path, source_id: str, staged_sha256: str
) -> tuple[Path, Path]:
    report = {
        **report,
        "source_id": source_id,
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "popmap_version": __version__,
        "git_commit": _git_version(),
        "staged_sha256": staged_sha256,
    }
    folder.mkdir(parents=True, exist_ok=True)
    json_path, md_path = folder / "validation.json", folder / "validation.md"
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    json_path.write_text(text, encoding="utf-8", newline="\n")
    md_path.write_text(_markdown(report), encoding="utf-8", newline="\n")
    return json_path, md_path
