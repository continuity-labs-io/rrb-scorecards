"""Load and validate manifest.yaml and run.yaml records."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
STATUSES = ("intake", "triaged", "adapted", "scored", "blocked")
VERDICTS = ("conforms", "conforms-with-waiver", "does-not-conform", "not-scored")
GAP_KINDS = ("dataset", "benchmark", "method")
VISIBILITY = ("public", "held")
MANIFEST_KEYS = ("id", "title", "status", "visibility", "source", "tissue", "modality", "stimulation", "triage")
RUN_KEYS = ("run_id", "dataset_id", "date", "benchmark", "verdict", "waivers", "headline", "gaps", "limits",
            "outputs_retained")


def _load(path):
    with open(path) as f:
        return yaml.safe_load(f)


def _check_gaps(gaps, where):
    errors = []
    for g in gaps or []:
        if g.get("kind") not in GAP_KINDS:
            errors.append(f"{where}: gap kind {g.get('kind')!r} not in {GAP_KINDS}")
        if not g.get("note"):
            errors.append(f"{where}: gap without a note")
    return errors


def manifest_errors(path):
    m, where, errors = _load(path), str(path.relative_to(ROOT)), []
    errors += [f"{where}: missing key {k}" for k in MANIFEST_KEYS if k not in m]
    if m.get("id") != path.parent.name:
        errors.append(f"{where}: id must equal the folder name")
    if m.get("status") not in STATUSES:
        errors.append(f"{where}: status not in {STATUSES}")
    if m.get("visibility") not in VISIBILITY:
        errors.append(f"{where}: visibility not in {VISIBILITY}")
    if not (m.get("source") or {}).get("license"):
        errors.append(f"{where}: source.license is required (write 'unknown' if unchecked)")
    return errors + _check_gaps(m.get("gaps"), where)


def run_errors(path):
    r, where, errors = _load(path), str(path.relative_to(ROOT)), []
    errors += [f"{where}: missing key {k}" for k in RUN_KEYS if k not in r]
    if r.get("run_id") != path.parent.name:
        errors.append(f"{where}: run_id must equal the folder name")
    if r.get("dataset_id") != path.parent.parent.parent.name:
        errors.append(f"{where}: dataset_id must equal the dataset folder name")
    if r.get("verdict") not in VERDICTS:
        errors.append(f"{where}: verdict not in {VERDICTS}")
    if not (r.get("benchmark") or {}).get("package_version"):
        errors.append(f"{where}: benchmark.package_version is required")
    if r.get("verdict") == "conforms-with-waiver" and not r.get("waivers"):
        errors.append(f"{where}: conforms-with-waiver needs at least one waiver")
    for w in r.get("waivers") or []:
        errors += [f"{where}: waiver missing {k}" for k in ("rule", "released", "used", "reason") if k not in w]
    if r.get("outputs_retained") and not (path.parent / "evaluate.json").exists():
        errors.append(f"{where}: outputs_retained is true but evaluate.json is absent")
    return errors + _check_gaps(r.get("gaps"), where)


def datasets():
    """Yield (manifest dict, [run dicts]) for every dataset folder, sorted by id."""
    for mp in sorted((ROOT / "datasets").glob("*/manifest.yaml")):
        runs = [_load(p) for p in sorted(mp.parent.glob("runs/*/run.yaml"))]
        yield _load(mp), runs


def all_errors():
    errors = []
    for mp in sorted((ROOT / "datasets").glob("*/manifest.yaml")):
        errors += manifest_errors(mp)
        for rp in sorted(mp.parent.glob("runs/*/run.yaml")):
            errors += run_errors(rp)
    for d in sorted((ROOT / "datasets").iterdir()):
        if d.is_dir() and not (d / "manifest.yaml").exists():
            errors.append(f"datasets/{d.name}: no manifest.yaml")
    return errors
