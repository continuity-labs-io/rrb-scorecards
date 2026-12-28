import hashlib
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_registry  # noqa: E402
import records  # noqa: E402


def _sample_manifest(dataset_id, visibility, summary, gap_note):
    return {
        "id": dataset_id,
        "title": f"Sample {dataset_id}",
        "status": "intake",
        "visibility": visibility,
        "source": {"url": "https://example.org/dataset", "license": "CC0"},
        "tissue": "cortical culture",
        "modality": "MEA",
        "stimulation": {"protocol": "single pulse", "inter_stimulus_interval_s": 5},
        "triage": {"summary": summary},
        "gaps": [{"kind": "method", "rule": "triage", "note": gap_note}],
    }


def test_every_record_is_valid():
    assert records.all_errors() == []


def test_generated_files_are_current():
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "build_registry.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout


def test_run_input_checksums_match_committed_tables():
    for run_path in ROOT.glob("datasets/*/runs/*/run.yaml"):
        run = yaml.safe_load(run_path.read_text())
        for item in run.get("inputs") or []:
            path = run_path.parent.parent.parent / item["path"]
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest == item["sha256"], f"{run_path}: {item['path']}"


def test_templates_parse():
    for name in ("manifest.yaml", "run.yaml"):
        parsed = yaml.safe_load((ROOT / "template" / name).read_text())
        assert isinstance(parsed, dict)


def test_held_datasets_validate_but_stay_out_of_public_views(tmp_path, monkeypatch):
    public_dir = tmp_path / "datasets" / "public-demo"
    held_dir = tmp_path / "datasets" / "held-demo"
    held_run_dir = held_dir / "runs" / "2026-12-01_rrb-0.3.0_pilot"
    public_dir.mkdir(parents=True)
    held_run_dir.mkdir(parents=True)

    public_manifest = _sample_manifest(
        "public-demo", "public", "Public triage note.", "Public gap note."
    )
    held_manifest = _sample_manifest(
        "held-demo", "held", "Secret held pilot note.", "Secret held manifest gap."
    )
    held_run = {
        "run_id": "2026-12-01_rrb-0.3.0_pilot",
        "dataset_id": "held-demo",
        "date": "2026-12-01",
        "benchmark": {"package_version": "0.3.0"},
        "verdict": "not-scored",
        "waivers": [],
        "headline": [{"measure": "secret_metric", "reliability": 0.42}],
        "gaps": [
            {"kind": "dataset", "rule": "min-dataset-6", "note": "Secret run gap."}
        ],
        "limits": "Private pilot run.",
        "outputs_retained": False,
    }
    (public_dir / "manifest.yaml").write_text(yaml.safe_dump(public_manifest))
    (held_dir / "manifest.yaml").write_text(yaml.safe_dump(held_manifest))
    (held_run_dir / "run.yaml").write_text(yaml.safe_dump(held_run))

    monkeypatch.setattr(records, "ROOT", tmp_path)

    assert records.all_errors() == []

    rows = build_registry.registry_rows()
    assert [row["dataset"] for row in rows] == ["public-demo"]
    serialized_rows = yaml.safe_dump(rows)
    assert "held-demo" not in serialized_rows
    assert "Secret held pilot note." not in serialized_rows
    assert "secret_metric" not in serialized_rows

    gaps_output = build_registry.gaps_md()
    assert "public-demo" in gaps_output
    assert "Public gap note." in gaps_output
    assert "held-demo" not in gaps_output
    assert "Secret held manifest gap." not in gaps_output
    assert "Secret run gap." not in gaps_output

    # Confirm schema validation still inspects held manifests on disk.
    broken_held = {**held_manifest, "status": "not-a-valid-status"}
    (held_dir / "manifest.yaml").write_text(yaml.safe_dump(broken_held))
    errors = records.all_errors()
    assert any("datasets/held-demo/manifest.yaml" in err for err in errors)
