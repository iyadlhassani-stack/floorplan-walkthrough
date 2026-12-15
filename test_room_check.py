import json

import pytest

from room_check import missing_rooms, wanted


@pytest.fixture
def plan():
    with open("plan.json") as f:
        return json.load(f)


def test_wanted_counts_rooms():
    w = wanted("une maison avec un salon, une cuisine et deux chambres")
    assert w == {"salon": 1, "cuisine": 1, "chambre": 2}


def test_wanted_handles_accents_and_digits():
    w = wanted("Entrée, 3 chambres et salle de bains")
    assert w == {"couloir": 1, "chambre": 3, "salle de bain": 1}


def test_all_requested_rooms_present(plan):
    assert missing_rooms("un salon, une cuisine, une chambre et une terrasse", plan) == []


def test_missing_room_is_reported(plan):
    errors = missing_rooms("un salon et un garage", plan)
    assert len(errors) == 1 and "garage" in errors[0]


def test_not_enough_bedrooms(plan):
    errors = missing_rooms("deux chambres", plan)
    assert len(errors) == 1 and "2" in errors[0]
