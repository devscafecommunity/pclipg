from click.testing import CliRunner

from rpg_cli.cli import main


def _run(args, cwd):
    runner = CliRunner()
    return runner.invoke(main, args, catch_exceptions=False)


def test_init_creates_campaign(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = _run(["init", "demo", "--genre", "noir", "--resolution-mode", "d100_under"], tmp_path)
    assert result.exit_code == 0
    assert "demo" in result.output
    assert (tmp_path / "saves" / "demo.sqlite3").exists()


def test_map_on_unknown_campaign_reports_not_found(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = _run(["map", "ghost_campaign"], tmp_path)
    assert result.exit_code == 0
    assert "not found" in result.output.lower() or "não encontrada" in result.output.lower()


def test_map_renders_ascii_after_init(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _run(["init", "demo", "--genre", "noir", "--resolution-mode", "d100_under"], tmp_path)
    result = _run(["map", "demo"], tmp_path)
    assert result.exit_code == 0
    assert "no locations yet" in result.output


def test_who_lists_entities(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _run(["init", "demo", "--genre", "noir", "--resolution-mode", "d100_under"], tmp_path)
    result = _run(["who", "demo"], tmp_path)
    assert result.exit_code == 0  # no entities yet, just no crash


def test_save_snapshot(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _run(["init", "demo", "--genre", "noir", "--resolution-mode", "d100_under"], tmp_path)
    result = _run(["save", "demo"], tmp_path)
    assert result.exit_code == 0
    assert "snapshot" in result.output.lower()


def test_language_config_changes_cli_messages(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.yaml").write_text("language: pt\n", encoding="utf-8")
    result = _run(["--config", "config.yaml", "map", "ghost"], tmp_path)
    assert "não encontrada" in result.output
