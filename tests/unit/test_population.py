"""The checkout population is findable without a wheel."""

import json
from pathlib import Path

from tinytroupe.population import population_root


def test_population_root_finds_the_clinic_specs(monkeypatch):
    monkeypatch.delenv("PERSONA_POPULATION", raising=False)
    root = population_root()
    assert root is not None
    assert root.name == "populations"
    found = list(root.rglob("*.agent.json"))
    assert len(found) >= 33
    names = {path.name.removesuffix(".agent.json") for path in found}
    assert {"applikationsmanagerin", "bc_applikationsmanager", "it_service_manager", "it_leiter"} <= names


def test_population_root_prefers_the_env_dir(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("PERSONA_POPULATION", str(tmp_path))
    assert population_root() == tmp_path


def test_klinik_suedhang_personas_have_skill_categories():
    clinic_root = Path(__file__).resolve().parents[2] / "populations" / "klinik-suedhang"
    paths = sorted(clinic_root.rglob("*.agent.json"))
    assert paths, f"No persona files under {clinic_root}"

    for path in paths:
        skills = json.loads(path.read_text(encoding="utf-8"))["persona"]["skills"]
        assert isinstance(skills, list), path
        assert all(isinstance(skill, str) for skill in skills), path
        for prefix in ("Fach: ", "Werkzeug: ", "Sitzung: "):
            assert any(skill.startswith(prefix) for skill in skills), f"{path}: missing {prefix.strip()}"
