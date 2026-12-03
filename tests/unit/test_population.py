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


def test_klinik_suedhang_personas_keep_existing_names():
    clinic_root = Path(__file__).resolve().parents[2] / "populations" / "klinik-suedhang"
    expected_names = [
        "Adrian Moser",
        "Andreas Ammann",
        "Corinne Loosli",
        "Dr. Laura Keller",
        "Dr. Markus Brunner",
        "Dr. iur. Katrin Vogel",
        "Dr. med. Daniel Wyss",
        "Elena Marti",
        "Eva Stettler",
        "Fabian Bühler",
        "Florian Egger",
        "Joëlle Aebi",
        "Lars Blaser",
        "Lea Guggisberg",
        "Lukas Schär",
        "M.Sc. Claire Rochat",
        "Martin Künzi",
        "Matthias Haldemann",
        "Mirjam Wenger",
        "Monika Steiner",
        "Nadine Roth",
        "Nathalie Lüthi",
        "Nils Bärtschi",
        "Pascal Imhof",
        "Petra Zimmermann",
        "Rahel Burkhalter",
        "Ramona Jakob",
        "Reto Hofer",
        "Sandra Meier",
        "Selina Widmer",
        "Silvan Zbinden",
        "Simon Rüfenacht",
        "Thomas Gerber",
        "Tobias Gasser",
        "Vera Aeschlimann",
        "Yvonne Maurer",
        "lic. phil. Judith Frei",
    ]
    actual_names = sorted(
        json.loads(path.read_text(encoding="utf-8"))["persona"]["name"]
        for path in clinic_root.rglob("*.agent.json")
    )
    assert actual_names == expected_names
