"""Write a validation report as JSON (for machines) and Markdown (for people)."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from popmap import __version__


def _git_commit() -> str:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607 - git from PATH is intended
            capture_output=True,
            text=True,
            check=True,
            cwd=Path(__file__).parent,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return completed.stdout.strip()


def _markdown(report: dict[str, Any], source_id: str) -> str:
    lines = [
        f"# Validation report: {source_id}",
        "",
        f"- Result: **{report['result']}**",
        f"- Run: {report['run_at']}",
        f"- Code: popmap {report['popmap_version']} @ {report['git_commit']}",
        f"- Unexplained findings: {report['unexplained_findings']}",
        f"- Stale explanations: {len(report['stale_explanations'])}",
        "",
        "| Check | What | Compared | Findings | Explained | Not evaluable |",
        "|---|---|---|---|---|---|",
    ]
    for check in report["checks"]:
        explained = sum(1 for item in check["findings"] if item["explained_by"])
        lines.append(
            f"| {check['check']} | {check['title']} | {check['compared']} | "
            f"{len(check['findings'])} | {explained} | {len(check['not_evaluable'])} |"
        )
    for check in report["checks"]:
        if not check["findings"]:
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
    return "\n".join(lines) + "\n"


def write_report(report: dict[str, Any], folder: Path, source_id: str) -> tuple[Path, Path]:
    report = {
        **report,
        "source_id": source_id,
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "popmap_version": __version__,
        "git_commit": _git_commit(),
    }
    folder.mkdir(parents=True, exist_ok=True)
    json_path, md_path = folder / "validation.json", folder / "validation.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(_markdown(report, source_id), encoding="utf-8")
    return json_path, md_path
