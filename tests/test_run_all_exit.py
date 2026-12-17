"""Failure injection tests for the Run_Script exit status.

Validates: Requirements 9.7

Stages are replaced with trivial python -c commands, so no real artefact is touched.
"""
import subprocess
import sys
import textwrap
from pathlib import Path

from pipeline import run_all

ROOT = Path(__file__).resolve().parent.parent


def _ok(tag):
    return (tag, ["-c", "pass"])


def _fail(tag, code=3):
    return (tag, ["-c", f"import sys; sys.exit({code})"])


def test_all_stages_pass_returns_zero(monkeypatch):
    monkeypatch.setattr(run_all, "STAGES", [_ok("a"), _ok("b")])
    assert run_all.main([]) == 0


def test_failing_stage_returns_nonzero_and_stops(monkeypatch, capsys):
    monkeypatch.setattr(run_all, "STAGES", [_ok("a"), _fail("b", 3), _ok("c")])
    assert run_all.main([]) == 3
    out = capsys.readouterr()
    assert "stage c" not in out.out
    assert "pipeline failed at stage: b" in out.err


def test_raising_stage_command_is_nonzero(monkeypatch):
    monkeypatch.setattr(run_all, "STAGES", [("boom", ["-c", "raise RuntimeError('x')"])])
    assert run_all.main([]) != 0


def test_determinism_mode_propagates_failure(monkeypatch):
    monkeypatch.setattr(run_all, "STAGES", [_fail("a", 2)])
    assert run_all.main(["--check-determinism"]) == 2


def test_process_exit_status_is_nonzero(tmp_path):
    """Run the real entry point in a subprocess with an injected failing stage."""
    runner = tmp_path / "runner.py"
    runner.write_text(textwrap.dedent(f"""
        import sys
        sys.path.insert(0, {str(ROOT)!r})
        from pipeline import run_all
        run_all.STAGES = [("bad", ["-c", "import sys; sys.exit(1)"])]
        sys.exit(run_all.main([]))
    """))
    res = subprocess.run([sys.executable, str(runner)], capture_output=True, text=True)
    assert res.returncode != 0
