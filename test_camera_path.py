import json

import pytest

from camera_path import auto_path
from validate_plan import validate


@pytest.fixture
def plan():
    with open("plan.json") as f:
        return json.load(f)


def with_path(plan):
    plan["camera_path"] = auto_path(plan)
    return plan


def test_demo_plan_path_is_valid(plan):
    assert validate(with_path(plan)) == []


def test_path_starts_in_an_end_room_and_ends_in_the_last_one(plan):
    path = auto_path(plan)
    assert path[0] == [3.0, 2.0]       # centre du salon (une seule porte)
    assert path[-1] == [2.5, 5.75]     # centre de la chambre, dernière pièce


def test_branching_house_goes_back_and_stays_valid():
    # un couloir central avec 3 pièces autour
    plan = {
        "wall_height": 2.7, "wall_thickness": 0.15,
        "rooms": [
            {"name": "couloir", "x": 0, "y": 3, "w": 8, "d": 2},
            {"name": "salon", "x": 0, "y": 0, "w": 4, "d": 3},
            {"name": "cuisine", "x": 4, "y": 0, "w": 4, "d": 3},
            {"name": "chambre", "x": 0, "y": 5, "w": 8, "d": 3},
        ],
        "doors": [
            {"x": 2, "y": 3, "wall": "horizontal"},
            {"x": 6, "y": 3, "wall": "horizontal"},
            {"x": 4, "y": 5, "wall": "horizontal"},
        ],
    }
    assert validate(with_path(plan)) == []


def test_disconnected_room_is_reported(plan):
    plan["doors"].pop()    # la chambre n'a plus de porte
    errors = validate(with_path(plan))
    assert any("ne visite jamais" in e and "bedroom" in e for e in errors)


def test_single_room_gets_a_path():
    plan = {"wall_height": 2.7, "wall_thickness": 0.15,
            "rooms": [{"name": "studio", "x": 0, "y": 0, "w": 6, "d": 4}], "doors": []}
    assert validate(with_path(plan)) == []
