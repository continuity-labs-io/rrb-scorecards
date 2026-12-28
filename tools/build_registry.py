"""Regenerate REGISTRY.csv, GAPS.md, and the README.md registry table from records.

Usage: python tools/build_registry.py [--check]
  --check  exit 1 if the generated files are out of date (used by the tests)
"""

import csv
import io
import sys
from collections import defaultdict

import records

BEGIN, END = "<!-- registry:begin -->", "<!-- registry:end -->"
REGISTRY_COLUMNS = (
    "dataset",
    "tissue",
    "license",
    "status",
    "visibility",
    "run",
    "benchmark",
    "verdict",
    "headline",
)


def headline_text(run):
    """Format a semicolon-separated summary of measure reliabilities for a run.

    Args:
        run: Parsed ``run.yaml`` dictionary containing an optional ``headline`` list.

    Returns:
        Formatted headline string, or ``"none"`` when no headline entries are present.
    """
    entries = [
        f"{item['measure']} {item['reliability']}" for item in run.get("headline") or []
    ]
    return "; ".join(entries) or "none"


def public_datasets(dataset_records=None):
    """Yield non-held dataset manifests and runs eligible for public registry views.

    Args:
        dataset_records: Optional iterable of ``(manifest, runs)`` tuples to filter.
            Defaults to reading all dataset records on disk via ``records.datasets()``.

    Yields:
        ``(manifest, runs)`` tuples whose manifest ``visibility`` is not ``"held"``.
    """
    source_records = records.datasets() if dataset_records is None else dataset_records
    for manifest, runs in source_records:
        # Exclude held datasets so unshared lab records and pilot notes stay private.
        if manifest.get("visibility") == "held":
            continue
        yield manifest, runs


def registry_rows(dataset_records=None):
    """Build flattened registry row dictionaries for all non-held datasets and runs.

    Args:
        dataset_records: Optional iterable of ``(manifest, runs)`` tuples to summarize.
            Defaults to reading all dataset records on disk via ``records.datasets()``.

    Returns:
        List of row dictionaries ordered by dataset ID and run ID, excluding datasets
        marked with ``visibility: held``.
    """
    rows = []
    # Skip held datasets when assembling public rows for REGISTRY.csv and README.md.
    for manifest, runs in public_datasets(dataset_records):
        base_row = {
            "dataset": manifest["id"],
            "tissue": manifest["tissue"],
            "license": manifest["source"]["license"],
            "status": manifest["status"],
            "visibility": manifest["visibility"],
        }
        if not runs:
            triage = manifest["triage"]
            rows.append(
                {
                    **base_row,
                    "run": "",
                    "benchmark": "",
                    "verdict": triage.get("verdict", "not-scored"),
                    "headline": triage.get("summary", ""),
                }
            )
        for run in runs:
            rows.append(
                {
                    **base_row,
                    "run": run["run_id"],
                    "benchmark": run["benchmark"]["package_version"],
                    "verdict": run["verdict"],
                    "headline": headline_text(run),
                }
            )
    return rows


def registry_csv(rows):
    """Serialize registry row dictionaries to CSV text.

    Args:
        rows: Sequence of registry row dictionaries matching ``REGISTRY_COLUMNS``.

    Returns:
        CSV string with LF line endings including the header row.
    """
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer, fieldnames=list(REGISTRY_COLUMNS), lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def registry_md(rows):
    """Render the Markdown registry table placed inside ``README.md``.

    Args:
        rows: Sequence of registry row dictionaries to display.

    Returns:
        GitHub-flavored Markdown table string without trailing newline.
    """
    columns = ["dataset", "tissue", "status", "benchmark", "verdict", "headline"]
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    lines += [
        "| " + " | ".join(str(row[column]) for column in columns) + " |" for row in rows
    ]
    return "\n".join(lines)


def gaps_md(dataset_records=None):
    """Render the Markdown gap rollup across all non-held datasets and runs.

    Args:
        dataset_records: Optional iterable of ``(manifest, runs)`` tuples to aggregate.
            Defaults to reading all dataset records on disk via ``records.datasets()``.

    Returns:
        Formatted Markdown string for ``GAPS.md``, grouped by gap kind and rule while
        omitting datasets marked with ``visibility: held``.
    """
    grouped_gaps = defaultdict(list)
    # Skip held datasets so private gap notes and dataset IDs do not appear in GAPS.md.
    for manifest, runs in public_datasets(dataset_records):
        seen_gaps = set()
        manifest_gaps = manifest.get("gaps") or []
        run_gaps = [gap for run in runs for gap in (run.get("gaps") or [])]
        for gap in manifest_gaps + run_gaps:
            dedup_key = (gap["kind"], gap.get("rule") or "none", gap["note"])
            if dedup_key not in seen_gaps:
                seen_gaps.add(dedup_key)
                rule_label = gap.get("rule") or "no specific rule"
                grouped_gaps[(gap["kind"], rule_label)].append(
                    (manifest["id"], gap["note"])
                )
    lines = [
        "# Gaps",
        "",
        "Generated by tools/build_registry.py. Do not edit by hand.",
        "",
        "- `benchmark`: the benchmark cannot yet express this tissue or protocol.",
        "- `dataset`: the lab would need to collect something differently.",
        "- `method`: our own wrangling is unvalidated.",
        "",
    ]
    for kind in records.GAP_KINDS:
        lines += [f"## {kind}", ""]
        matching_keys = sorted(key for key in grouped_gaps if key[0] == kind)
        if not matching_keys:
            lines += ["None recorded.", ""]
        for group_key in matching_keys:
            dataset_ids = sorted(
                {dataset_id for dataset_id, _ in grouped_gaps[group_key]}
            )
            suffix = "s" if len(dataset_ids) != 1 else ""
            lines += [
                f"### {group_key[1]} ({len(dataset_ids)} dataset{suffix})",
                "",
            ]
            lines += [
                f"- **{dataset_id}**: {note}"
                for dataset_id, note in sorted(grouped_gaps[group_key])
            ]
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(check):
    """Validate records and regenerate or check public registry artifacts.

    Args:
        check: When ``True``, leave files untouched and return non-zero if any
            generated target on disk differs from the current records.

    Returns:
        Process exit code (``0`` on success, ``1`` on validation or freshness failure).
    """
    errors = records.all_errors()
    if errors:
        print("\n".join(errors))
        return 1
    rows = registry_rows()
    readme_path = records.ROOT / "README.md"
    readme = readme_path.read_text()
    head, rest = readme.split(BEGIN)
    new_readme = (
        head + BEGIN + "\n" + registry_md(rows) + "\n" + END + rest.split(END)[1]
    )
    targets = {
        records.ROOT / "REGISTRY.csv": registry_csv(rows),
        records.ROOT / "GAPS.md": gaps_md(),
        readme_path: new_readme,
    }
    stale = [
        path.name
        for path, text in targets.items()
        if not path.exists() or path.read_text() != text
    ]
    if check:
        if stale:
            print("out of date:", ", ".join(stale))
        return 1 if stale else 0
    for path, text in targets.items():
        path.write_text(text)
    print(f"{len(rows)} registry rows; updated: {', '.join(stale) or 'nothing'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--check" in sys.argv))
