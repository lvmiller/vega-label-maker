from __future__ import annotations

import pytest

from labelmaker import settings


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))


def test_save_then_load_round_trips(tmp_path):
    path = tmp_path / "labels" / "out.csv"
    settings.save_output_path(path)
    assert settings.load_output_path() == path


@pytest.mark.parametrize("content", [
    "{not json", '{"output_path": 5}', '{"output_path": ""}', "[]",
])
def test_corrupt_or_wrong_settings_fall_back_to_default(content):
    path = settings.settings_file()
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")
    assert settings.load_output_path() == settings.default_output_path()
