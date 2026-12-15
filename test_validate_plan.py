import copy
import json

import pytest

from validate_plan import validate


@pytest.fixture
def plan():
    with open("plan.json") as f:
        return json.load(f)


def test_valid_plan_has_no_errors(plan):
    assert validate(plan) == []


def test_missing_field(plan):
    del plan["doors"]
    assert "champ manquant : doors" in validate(plan)


def test_negative_size(plan):
    plan["rooms"][0]["w"] = -1
    assert any("taille nulle ou négative" in e for e in validate(plan))


def test_overlapping_rooms(plan):
    plan["rooms"][1]["x"] = 5
    assert any("se chevauchent" in e for e in validate(plan))


def test_door_not_on_wall(plan):
    plan["doors"][0]["x"] = 3
    assert any("pas sur un mur" in e for e in validate(plan))


def test_camera_outside_house(plan):
    plan["camera_path"].append([20, 20])
    assert any("en dehors de toute pièce" in e for e in validate(plan))


def test_camera_crosses_wall_without_door(plan):
    plan["doors"].pop(0)
    assert any("sans porte" in e for e in validate(plan))


def test_validate_does_not_modify_plan(plan):
    before = copy.deepcopy(plan)
    validate(plan)
    assert plan == before
