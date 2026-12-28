"""Run a released benchmark command with one rule relaxed, without editing the benchmark.

Usage: rrb_waived.py {check|evaluate|report} MD6_SECONDS [benchmark arguments...]

Only min-dataset-6 (minimum post-stimulus window, 2.0 s as released) can be waived here.
Every use must be written into the run's run.yaml under `waivers`.
"""
import sys

from recovery_reliability_benchmark import cli, contract, report

contract.MD6_MUST = float(sys.argv[2])
fn = {"check": cli.check_main, "evaluate": cli.evaluate_main, "report": report.main}[sys.argv[1]]
raise SystemExit(fn(sys.argv[3:]))
