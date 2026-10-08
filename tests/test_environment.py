from hide_duck.environment import inspect_environment


def test_environment_report_is_serialisable() -> None:
    report = inspect_environment().as_dict()
    assert report["python"]
    assert report["platform"]
    assert report["wandb_project"]


def test_placeholder_wandb_entity_is_not_configured(monkeypatch) -> None:
    monkeypatch.setenv("WANDB_ENTITY", "replace-with-team-or-username")
    assert inspect_environment().wandb_entity_set is False
