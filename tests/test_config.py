from pathlib import Path

from hide_duck.config import load_config, resolve_from_root


def test_relative_paths_resolve_from_repository_root() -> None:
    assert resolve_from_root("data").name == "data"
    assert resolve_from_root("data").is_absolute()


def test_load_config_adds_runtime_paths(tmp_path: Path, monkeypatch) -> None:
    config_file = tmp_path / "config.yaml"
    config_file.write_text("experiment:\n  name: smoke\n", encoding="utf-8")
    env_file = tmp_path / ".env"
    env_file.write_text("HIDE_DUCK_DATA_DIR=sample-data\n", encoding="utf-8")
    monkeypatch.delenv("HIDE_DUCK_DATA_DIR", raising=False)
    config = load_config(config_file, env_file)
    assert config["experiment"]["name"] == "smoke"
    assert Path(config["runtime"]["data_dir"]).name == "sample-data"

