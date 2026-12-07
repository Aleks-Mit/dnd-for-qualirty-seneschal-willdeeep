"""Measuring operational efficiency (A. Mitiusiov) using pytest-benchmark.

Each action is measured with three different data volumes: 1, 100, and 1,000
entities in the database. Target: average time <= 200 ms.
"""
import itertools

import pytest

from project import db
from project.models import User, Character

THRESHOLD_MS = 200
CHARACTER_COUNTS = [1, 100, 1000]


def _character(name, user_id):
    return Character(
        name=name, level=5, strength=16, dexterity=14, constitution=15,
        intelligence=10, wisdom=13, charisma=12, max_hp=40, current_hp=40,
        armor_class=15, initiative=2, speed=30, user_id=user_id,
    )


@pytest.fixture(params=CHARACTER_COUNTS, ids=lambda n: f"{n}_characters")
def character_id(request, client, auth, test_user):
    user = User.query.filter_by(email="test@example.com").first()
    target = _character("Aragorn", user.id)
    fillers = [_character(f"Hero {i}", user.id) for i in range(request.param - 1)]
    db.session.add_all([target] + fillers)
    db.session.commit()
    auth.login()
    return target.id


def _form(current_hp):
    return {
        "name": "Aragorn", "player_name": "Aleksandr", "race": "Human",
        "character_class": "Ranger", "level": "5", "background": "Outlander",
        "strength": "16", "dexterity": "14", "constitution": "15",
        "intelligence": "10", "wisdom": "13", "charisma": "12",
        "max_hp": "40", "current_hp": str(current_hp), "armor_class": "15",
        "initiative": "2", "speed": "30", "gold_pieces": "100",
    }


def test_character_data_load_time(benchmark, client, character_id):
    """Veikejo duomenu uzkrovimas (GET /characters/<id>)."""
    def load():
        response = client.get(f"/characters/{character_id}")
        assert response.status_code == 200

    benchmark(load)
    assert benchmark.stats.stats.mean * 1000 <= THRESHOLD_MS


def test_combat_state_rerender_time(benchmark, client, character_id):
    """Kovos busenos (HP) atnaujinimas ir puslapio perpiesimas."""
    hp_values = itertools.cycle(range(1, 41))

    def update_and_rerender():
        response = client.post(
            f"/characters/{character_id}/edit",
            data=_form(next(hp_values)),
            follow_redirects=True,
        )
        assert response.status_code == 200

    benchmark(update_and_rerender)
    assert benchmark.stats.stats.mean * 1000 <= THRESHOLD_MS