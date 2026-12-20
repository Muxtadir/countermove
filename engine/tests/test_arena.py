"""Arena integration must stay fail-closed until the official schema is available."""

import json
from datetime import date

from countermove import arena_cli, bench
from countermove.adapters import kit_adapter


def test_arena_pending_leaves_no_answers(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert arena_cli.main([]) == 2
    status = json.loads(capsys.readouterr().out)
    assert status == kit_adapter.kit_status()
    assert status["arena_integration"] == "pending"
    assert not status["kit_available"]
    assert list(tmp_path.iterdir()) == []


def test_arena_inventory_does_not_trust_filenames_or_read_files(tmp_path, capsys):
    kit = tmp_path / "kit"
    data = kit / "data"
    data.mkdir(parents=True)
    (kit / "README.md").write_text("ignored")
    (kit / ".env").write_text("secret")
    (data / "examples.jsonl").write_text("secret")
    (kit / "symlink.csv").symlink_to(kit / ".env")
    (kit / "loop").symlink_to(kit, target_is_directory=True)
    out = data / "answers.json"
    out.write_text("leave this file alone")
    assert arena_cli.main(["--examples", str(kit), "--out", str(out)]) == 2
    captured = capsys.readouterr()
    status = json.loads(captured.out)
    assert "secret" not in captured.out + captured.err
    assert status["inventory"] == {
        "documentation": ["README.md"],
        "data": ["data/examples.jsonl"],
    }
    assert not status["kit_available"]
    assert out.read_text() == "leave this file alone"


def test_arena_missing_directory(tmp_path, capsys):
    assert arena_cli.main(["--examples", str(tmp_path / "missing")]) == 2
    assert "inventory_error" in json.loads(capsys.readouterr().out)


def test_benchmark_does_not_use_expected_values_as_predictions(monkeypatch, capsys):
    scenario = bench.Scenario(date(2027, 2, 15))
    monkeypatch.setattr(bench, "CASES", {scenario: 44})
    assert bench.main() == 1
    assert "expected 44 days, got 45" in capsys.readouterr().out


def test_regression_benchmark_is_always_offline(monkeypatch, capsys):
    monkeypatch.setenv("OPENAI_API_KEY", "deliberately-unused")
    assert bench.main() == 0
    output = capsys.readouterr().out
    assert "No model call or Arena score" in output
    assert "9/9 cases passed" in output
