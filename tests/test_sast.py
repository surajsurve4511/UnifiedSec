import json
from pathlib import Path

from unifiedsec.sast import scan_python_path
import unifiedsec.sast.bandit as bandit_module


class Completed:
    returncode = 1
    stderr = ""

    def __init__(self, stdout: str):
        self.stdout = stdout


def test_scan_python_path_normalizes_bandit_json(monkeypatch, tmp_path: Path):
    target = tmp_path / "app.py"
    target.write_text("print('hello')\n", encoding="utf-8")

    payload = {
        "metrics": {"_totals": {"loc": 1}},
        "results": [
            {
                "filename": str(target),
                "line_number": 1,
                "issue_severity": "HIGH",
                "issue_confidence": "MEDIUM",
                "test_id": "B602",
                "test_name": "subprocess_popen_with_shell_equals_true",
                "issue_text": "subprocess call with shell=True identified",
                "code": "subprocess.call(cmd, shell=True)",
            }
        ],
    }

    def fake_run(command, capture_output, text, check):
        assert "-m" in command
        assert "bandit" in command
        assert check is False
        assert capture_output is True
        assert text is True
        return Completed(json.dumps(payload))

    monkeypatch.setattr(bandit_module.subprocess, "run", fake_run)

    report = scan_python_path(target)

    assert report.findings[0].test_id == "B602"
    assert report.blocking_findings("MEDIUM")[0].severity == "HIGH"
    assert report.passed("HIGH") is False
