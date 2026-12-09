import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "reconcile_rules.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True)


def test_clean_example_passes():
    result = run(str(ROOT / "examples" / "clean"))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "consistent" in result.stdout.lower()


def test_messy_example_fails_json_report():
    result = run(str(ROOT / "examples" / "messy"), "--json")
    assert result.returncode == 1
    report = json.loads(result.stdout)
    assert report["rules"] > 0
    assert len(report["duplicates"]) >= 2
    # "always add a dependency" vs "never add a dependency" style clash
    assert len(report["conflicts"]) >= 1


def test_missing_rule_files_is_not_an_error(tmp_path):
    result = run(str(tmp_path))
    assert result.returncode == 0
    assert "0 rules" in result.stdout
