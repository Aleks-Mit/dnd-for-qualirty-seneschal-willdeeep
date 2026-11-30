"""Characterization tests for project/characters.py.

They describe what the code does TODAY, so they must pass before AND
after refactoring.
"""
from unittest.mock import patch

import pytest
from sqlalchemy.exc import SQLAlchemyError

from project import db
from project.models import (
    Character,
    CharacterItem,
    Feature,
    Item,
    Language,
    Proficiency,
    Spell,
    User,
)

pytestmark = pytest.mark.unit

EMAIL = "test@example.com"


# ----------------------------------------------------------------- helpers
def _user_id():
    return User.query.filter_by(email=EMAIL).first().id


def _other_user_id():
    other = User(email="other@example.com", name="Other User")
    other.set_password("secret")
    db.session.add(other)
    db.session.commit()
    return other.id


def _make_character(user_id, name="Aragorn", **overrides):
    data = dict(
        name=name, level=1, strength=10, dexterity=10, constitution=10,
        intelligence=10, wisdom=10, charisma=10, user_id=user_id,
    )
    data.update(overrides)
    character = Character(**data)
    db.session.add(character)
    db.session.commit()
    return character


def _flashes(client):
    with client.session_transaction() as sess:
        return [message for _category, message in sess.get("_flashes", [])]


def _form(**overrides):
    data = {
        "name": "Aragorn", "player_name": "Gabija", "race": "Human",
        "character_class": "Ranger", "level": "5", "background": "Outlander",
        "strength": "16", "dexterity": "14", "constitution": "15",
        "intelligence": "10", "wisdom": "13", "charisma": "12",
        "max_hp": "40", "current_hp": "35", "armor_class": "15",
        "initiative": "2", "speed": "35", "gold_pieces": "100",
        "personality_traits": "Brave", "ideals": "Duty", "bonds": "Rangers",
        "flaws": "Brooding", "why_adventuring": "Reclaim throne",
        "motivation": ["power", "love"], "origin": "Rivendell",
        "class_origin": "Trained", "attachments": "Sword", "secret": "Heir",
        "attitude_origin": "Stoic",
    }
    data.update(overrides)
    return data


def _failing_commit():
    return patch.object(db.session, "commit", side_effect=SQLAlchemyError("boom"))


def _api(client, name, params=None):
    response = client.get(f"/characters/api/{name}", query_string=params or {})
    assert response.status_code == 200
    return response.get_json()


@pytest.fixture
def logged_in(client, auth, test_user):
    auth.login()
    return client


@pytest.fixture
def render_mock():
    with patch("project.characters.render_template", return_value="rendered") as m:
        yield m


# ------------------------------------------------------ login protection
class TestLoginRequired:
    @pytest.mark.parametrize("url", [
        "/characters/", "/characters/create", "/characters/1",
        "/characters/1/edit", "/characters/1/inventory",
        "/characters/api/proficiencies", "/characters/api/languages",
        "/characters/api/features", "/characters/api/spells",
        "/characters/api/races", "/characters/api/classes",
    ])
    def test_get_routes_redirect_to_login(self, client, url):
        response = client.get(url)
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]

    @pytest.mark.parametrize("url", [
        "/characters/create", "/characters/1/edit", "/characters/1/delete",
        "/characters/1/inventory/add", "/characters/inventory/1/remove",
    ])
    def test_post_routes_redirect_to_login(self, client, url):
        response = client.post(url, data={})
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]


# ------------------------------------------------------------ index / view
class TestIndexAndView:
    def test_index_lists_only_own_characters(self, logged_in, render_mock):
        uid = _user_id()
        _make_character(uid, name="Mine 1")
        _make_character(uid, name="Mine 2")
        _make_character(_other_user_id(), name="Not mine")

        response = logged_in.get("/characters/")

        assert response.status_code == 200
        args, kwargs = render_mock.call_args
        assert args[0] == "characters/index.html"
        assert {c.name for c in kwargs["characters"]} == {"Mine 1", "Mine 2"}

    def test_view_own_character(self, logged_in, render_mock):
        cid = _make_character(_user_id()).id

        response = logged_in.get(f"/characters/{cid}")

        assert response.status_code == 200
        args, kwargs = render_mock.call_args
        assert args[0] == "characters/view.html"
        assert kwargs["character"].id == cid

    def test_view_other_users_character_is_404(self, logged_in, render_mock):
        cid = _make_character(_other_user_id(), name="Theirs").id
        assert logged_in.get(f"/characters/{cid}").status_code == 404

    def test_view_missing_character_is_404(self, logged_in, render_mock):
        assert logged_in.get("/characters/9999").status_code == 404


# ------------------------------------------------------------------ create
class TestCreate:
    @pytest.fixture
    def fakes(self):
        """Mock Character + db (see note about the TypeError bug below)."""
        with patch("project.characters.Character") as char_cls, \
                patch("project.characters.db") as fake_db:
            char_cls.return_value.id = 7
            yield char_cls, fake_db

    def test_get_shows_form(self, logged_in, render_mock):
        response = logged_in.get("/characters/create")
        assert response.status_code == 200
        render_mock.assert_called_once_with("characters/create.html")

    @pytest.mark.parametrize("missing", ["name", "race", "character_class"])
    def test_missing_required_field_rerenders_form(
        self, logged_in, render_mock, missing
    ):
        response = logged_in.post("/characters/create", data=_form(**{missing: ""}))

        assert response.status_code == 200
        render_mock.assert_called_once_with("characters/create.html")
        assert "Name, race, and class are required." in _flashes(logged_in)
        assert Character.query.count() == 0

    def test_non_numeric_level_currently_raises_value_error(
        self, logged_in, render_mock
    ):
        # Documents current behaviour: no validation of numeric input.
        with pytest.raises(ValueError):
            logged_in.post("/characters/create", data=_form(level="abc"))

    def test_form_is_mapped_to_character_kwargs(self, logged_in, fakes):
        char_cls, _fake_db = fakes
        uid = _user_id()

        logged_in.post("/characters/create", data=_form())

        assert char_cls.call_args.kwargs == dict(
            name="Aragorn", player_name="Gabija", race="Human",
            character_class="Ranger", level=5, background="Outlander",
            strength=16, dexterity=14, constitution=15, intelligence=10,
            wisdom=13, charisma=12, max_hp=40, current_hp=35, armor_class=15,
            initiative=2, speed=35, gold_pieces=100,
            personality_traits="Brave", ideals="Duty", bonds="Rangers",
            flaws="Brooding", why_adventuring="Reclaim throne",
            motivation="power,love", origin="Rivendell",
            class_origin="Trained", attachments="Sword", secret="Heir",
            attitude_origin="Stoic", user_id=uid,
        )

    def test_defaults_used_when_optional_fields_missing(self, logged_in, fakes):
        char_cls, _fake_db = fakes

        logged_in.post(
            "/characters/create",
            data={"name": "Bare", "race": "Elf", "character_class": "Wizard"},
        )

        kwargs = char_cls.call_args.kwargs
        assert kwargs["level"] == 1
        assert kwargs["strength"] == 10
        assert kwargs["charisma"] == 10
        assert kwargs["max_hp"] == 1
        assert kwargs["current_hp"] == 1  # defaults to max_hp
        assert kwargs["armor_class"] == 10
        assert kwargs["initiative"] == 0
        assert kwargs["speed"] == 30
        assert kwargs["gold_pieces"] == 0
        assert kwargs["motivation"] == ""
        assert kwargs["player_name"] is None
        assert kwargs["secret"] is None

    def test_current_hp_defaults_to_max_hp(self, logged_in, fakes):
        char_cls, _fake_db = fakes
        form = _form(max_hp="25")
        form.pop("current_hp")

        logged_in.post("/characters/create", data=form)

        assert char_cls.call_args.kwargs["current_hp"] == 25

    def test_relationships_are_attached_and_unknown_ids_ignored(
        self, logged_in, fakes
    ):
        char_cls, _fake_db = fakes
        prof = Proficiency(name="Sling", proficiency_type="weapon")
        lang = Language(name="Elvish")
        feat = Feature(name="Darkvision", description="See", feature_type="racial")
        spell = Spell(name="Fire Bolt", level=0, school="evocation", description="x")
        db.session.add_all([prof, lang, feat, spell])
        db.session.commit()

        logged_in.post("/characters/create", data=_form(
            proficiencies=[str(prof.id), "9999"],
            languages=[str(lang.id), "9999"],
            features=[str(feat.id), "9999"],
            spells=[str(spell.id), "9999"],
        ))

        character = char_cls.return_value
        character.proficiencies.append.assert_called_once_with(prof)
        character.languages.append.assert_called_once_with(lang)
        character.features.append.assert_called_once_with(feat)
        character.spells.append.assert_called_once_with(spell)

    def test_success_commits_flashes_and_redirects(self, logged_in, fakes):
        _char_cls, fake_db = fakes

        response = logged_in.post("/characters/create", data=_form())

        fake_db.session.add.assert_called_once()
        fake_db.session.commit.assert_called_once()
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/characters/7")
        assert "Character Aragorn created successfully!" in _flashes(logged_in)

    def test_database_error_rolls_back_and_rerenders(
        self, logged_in, fakes, render_mock
    ):
        _char_cls, fake_db = fakes
        fake_db.session.commit.side_effect = SQLAlchemyError("boom")

        response = logged_in.post("/characters/create", data=_form())

        fake_db.session.rollback.assert_called_once()
        assert response.status_code == 200
        render_mock.assert_called_once_with("characters/create.html")
        assert "An error occurred while creating the character." in _flashes(logged_in)

    @pytest.mark.xfail(
        raises=TypeError, strict=False,
        reason="Character has no 'race'/'character_class' columns, so create() "
               "raises TypeError against a real database (found while writing tests).",
    )
    def test_create_with_real_database_persists_character(self, logged_in):
        response = logged_in.post("/characters/create", data=_form())
        assert response.status_code == 302
        assert Character.query.filter_by(name="Aragorn").count() == 1


# -------------------------------------------------------------------- edit
class TestEdit:
    def test_edit_other_users_character_is_404(self, logged_in, render_mock):
        cid = _make_character(_other_user_id()).id
        assert logged_in.get(f"/characters/{cid}/edit").status_code == 404
        assert logged_in.post(f"/characters/{cid}/edit", data=_form()).status_code == 404

    def test_edit_missing_character_is_404(self, logged_in, render_mock):
        assert logged_in.get("/characters/9999/edit").status_code == 404

    def test_get_renders_form_with_reference_data(self, logged_in, render_mock):
        cid = _make_character(_user_id()).id
        db.session.add_all([
            Proficiency(name="Sling", proficiency_type="weapon"),
            Language(name="Elvish"),
            Feature(name="Darkvision", description="See", feature_type="racial"),
        ])
        db.session.commit()

        response = logged_in.get(f"/characters/{cid}/edit")

        assert response.status_code == 200
        args, kwargs = render_mock.call_args
        assert args[0] == "characters/edit.html"
        assert kwargs["character"].id == cid
        assert [p.name for p in kwargs["proficiencies"]] == ["Sling"]
        assert [l.name for l in kwargs["languages"]] == ["Elvish"]
        assert [f.name for f in kwargs["features"]] == ["Darkvision"]

    def test_post_updates_fields_and_replaces_relationships(self, logged_in):
        character = _make_character(_user_id(), level=7, strength=18)
        old_prof = Proficiency(name="Old", proficiency_type="skill")
        new_prof = Proficiency(name="New", proficiency_type="skill")
        lang = Language(name="Elvish")
        feat = Feature(name="Darkvision", description="See", feature_type="racial")
        db.session.add_all([old_prof, new_prof, lang, feat])
        character.proficiencies.append(old_prof)
        db.session.commit()
        cid = character.id
        ids = (new_prof.id, lang.id, feat.id)

        response = logged_in.post(f"/characters/{cid}/edit", data=_form(
            proficiencies=[str(ids[0])], languages=[str(ids[1])],
            features=[str(ids[2])],
        ))

        assert response.status_code == 302
        assert response.headers["Location"].endswith(f"/characters/{cid}")
        assert "Character Aragorn updated successfully!" in _flashes(logged_in)

        db.session.expire_all()
        updated = db.session.get(Character, cid)
        expected = dict(
            name="Aragorn", player_name="Gabija", level=5,
            background="Outlander", strength=16, dexterity=14,
            constitution=15, intelligence=10, wisdom=13, charisma=12,
            max_hp=40, current_hp=35, armor_class=15, initiative=2, speed=35,
            gold_pieces=100, personality_traits="Brave", ideals="Duty",
            bonds="Rangers", flaws="Brooding",
            why_adventuring="Reclaim throne", motivation="power,love",
            origin="Rivendell", class_origin="Trained", attachments="Sword",
            secret="Heir", attitude_origin="Stoic",
        )
        for field, value in expected.items():
            assert getattr(updated, field) == value, field
        assert [p.name for p in updated.proficiencies] == ["New"]
        assert [l.name for l in updated.languages] == ["Elvish"]
        assert [f.name for f in updated.features] == ["Darkvision"]

    def test_post_with_missing_fields_overwrites_with_defaults(self, logged_in):
        character = _make_character(_user_id(), level=7, strength=18, speed=40)
        cid = character.id

        response = logged_in.post(f"/characters/{cid}/edit", data={"name": "Bare"})

        assert response.status_code == 302
        db.session.expire_all()
        updated = db.session.get(Character, cid)
        assert updated.name == "Bare"
        assert updated.level == 1
        assert updated.strength == 10
        assert updated.max_hp == 1
        assert updated.current_hp == 1
        assert updated.armor_class == 10
        assert updated.initiative == 0
        assert updated.speed == 30
        assert updated.gold_pieces == 0
        assert updated.motivation == ""
        assert updated.proficiencies == []

    def test_post_without_name_hits_db_error_and_rolls_back(
        self, logged_in, render_mock
    ):
        cid = _make_character(_user_id(), name="Original").id
        form = _form()
        form.pop("name")

        response = logged_in.post(f"/characters/{cid}/edit", data=form)

        assert response.status_code == 200
        assert render_mock.call_args.args[0] == "characters/edit.html"
        assert "An error occurred while updating the character." in _flashes(logged_in)
        db.session.expire_all()
        assert db.session.get(Character, cid).name == "Original"


# ------------------------------------------------------------------ delete
class TestDelete:
    def test_get_not_allowed(self, logged_in):
        assert logged_in.get("/characters/1/delete").status_code == 405

    def test_delete_own_character(self, logged_in):
        cid = _make_character(_user_id(), name="Doomed").id

        response = logged_in.post(f"/characters/{cid}/delete")

        assert response.status_code == 302
        assert response.headers["Location"].endswith("/characters/")
        assert "Character Doomed deleted successfully!" in _flashes(logged_in)
        db.session.expire_all()
        assert db.session.get(Character, cid) is None

    def test_delete_other_users_character_is_404(self, logged_in):
        cid = _make_character(_other_user_id()).id
        assert logged_in.post(f"/characters/{cid}/delete").status_code == 404
        assert db.session.get(Character, cid) is not None

    def test_delete_database_error_keeps_character(self, logged_in):
        cid = _make_character(_user_id()).id

        with _failing_commit():
            response = logged_in.post(f"/characters/{cid}/delete")

        assert response.status_code == 302
        assert "An error occurred while deleting the character." in _flashes(logged_in)
        db.session.expire_all()
        assert db.session.get(Character, cid) is not None


# --------------------------------------------------------------- inventory
class TestInventory:
    def test_inventory_page_gets_character_and_items(self, logged_in, render_mock):
        cid = _make_character(_user_id()).id
        db.session.add(Item(name="Rope", item_type="gear"))
        db.session.commit()

        response = logged_in.get(f"/characters/{cid}/inventory")

        assert response.status_code == 200
        args, kwargs = render_mock.call_args
        assert args[0] == "characters/inventory.html"
        assert kwargs["character"].id == cid
        assert [i.name for i in kwargs["items"]] == ["Rope"]

    def test_inventory_other_users_character_is_404(self, logged_in, render_mock):
        cid = _make_character(_other_user_id()).id
        assert logged_in.get(f"/characters/{cid}/inventory").status_code == 404

    def test_add_item_without_item_id_flashes_error(self, logged_in):
        cid = _make_character(_user_id()).id

        response = logged_in.post(f"/characters/{cid}/inventory/add", data={})

        assert response.status_code == 302
        assert response.headers["Location"].endswith(f"/characters/{cid}/inventory")
        assert "Please select an item." in _flashes(logged_in)
        assert CharacterItem.query.count() == 0

    def test_add_new_item_uses_defaults(self, logged_in):
        character = _make_character(_user_id())
        item = Item(name="Rope", item_type="gear")
        db.session.add(item)
        db.session.commit()
        cid, iid = character.id, item.id

        response = logged_in.post(
            f"/characters/{cid}/inventory/add", data={"item_id": str(iid)}
        )

        assert response.status_code == 302
        entry = CharacterItem.query.filter_by(character_id=cid, item_id=iid).one()
        assert (entry.quantity, entry.equipped) == (1, False)
        assert "Item added to inventory!" in _flashes(logged_in)

    def test_add_new_item_with_quantity_and_equipped(self, logged_in):
        character = _make_character(_user_id())
        item = Item(name="Sword", item_type="weapon")
        db.session.add(item)
        db.session.commit()
        cid, iid = character.id, item.id

        logged_in.post(f"/characters/{cid}/inventory/add", data={
            "item_id": str(iid), "quantity": "3", "equipped": "on",
        })

        entry = CharacterItem.query.filter_by(character_id=cid, item_id=iid).one()
        assert (entry.quantity, entry.equipped) == (3, True)

    def test_add_existing_item_increases_quantity_only(self, logged_in):
        character = _make_character(_user_id())
        item = Item(name="Arrow", item_type="ammo")
        db.session.add(item)
        db.session.commit()
        db.session.add(CharacterItem(
            character_id=character.id, item_id=item.id, quantity=2, equipped=False
        ))
        db.session.commit()
        cid, iid = character.id, item.id

        logged_in.post(f"/characters/{cid}/inventory/add", data={
            "item_id": str(iid), "quantity": "3", "equipped": "on",
        })

        entries = CharacterItem.query.filter_by(character_id=cid, item_id=iid).all()
        assert len(entries) == 1
        assert entries[0].quantity == 5
        assert entries[0].equipped is False

    def test_add_item_database_error(self, logged_in):
        character = _make_character(_user_id())
        item = Item(name="Rope", item_type="gear")
        db.session.add(item)
        db.session.commit()
        cid, iid = character.id, item.id

        with _failing_commit():
            response = logged_in.post(
                f"/characters/{cid}/inventory/add", data={"item_id": str(iid)}
            )

        assert response.status_code == 302
        assert "An error occurred while adding the item." in _flashes(logged_in)

    def test_add_item_other_users_character_is_404(self, logged_in):
        cid = _make_character(_other_user_id()).id
        response = logged_in.post(
            f"/characters/{cid}/inventory/add", data={"item_id": "1"}
        )
        assert response.status_code == 404

    def _inventory_entry(self, owner_id):
        character = _make_character(owner_id)
        item = Item(name="Rope", item_type="gear")
        db.session.add(item)
        db.session.commit()
        entry = CharacterItem(character_id=character.id, item_id=item.id)
        db.session.add(entry)
        db.session.commit()
        return character.id, entry.id

    def test_remove_own_item(self, logged_in):
        cid, entry_id = self._inventory_entry(_user_id())

        response = logged_in.post(f"/characters/inventory/{entry_id}/remove")

        assert response.status_code == 302
        assert response.headers["Location"].endswith(f"/characters/{cid}/inventory")
        assert "Item removed from inventory!" in _flashes(logged_in)
        assert db.session.get(CharacterItem, entry_id) is None

    def test_remove_other_users_item_is_refused(self, logged_in):
        _cid, entry_id = self._inventory_entry(_other_user_id())

        response = logged_in.post(f"/characters/inventory/{entry_id}/remove")

        assert response.status_code == 302
        assert response.headers["Location"].endswith("/characters/")
        assert "You can only modify your own characters." in _flashes(logged_in)
        assert db.session.get(CharacterItem, entry_id) is not None

    def test_remove_missing_item_is_404(self, logged_in):
        assert logged_in.post("/characters/inventory/9999/remove").status_code == 404

    def test_remove_item_database_error(self, logged_in):
        _cid, entry_id = self._inventory_entry(_user_id())

        with _failing_commit():
            response = logged_in.post(f"/characters/inventory/{entry_id}/remove")

        assert response.status_code == 302
        assert "An error occurred while removing the item." in _flashes(logged_in)


# ------------------------------------------------------------- API: proficiencies
PROFICIENCY_NAMES = {
    "Longsword", "Shortbow", "Sling", "Simple Weapons", "Dagger", "Unrelated",
}


class TestProficienciesApi:
    @pytest.fixture(autouse=True)
    def seed(self, logged_in):
        db.session.add_all([
            Proficiency(name=n, proficiency_type="weapon", description=f"{n} desc")
            for n in sorted(PROFICIENCY_NAMES)
        ])
        db.session.commit()

    @pytest.mark.parametrize("params, expected", [
        ({"race": "Elf"}, {"Longsword", "Shortbow"}),
        ({"class": "Fighter"}, {"Simple Weapons"}),
        ({"race": "Elf", "class": "Wizard"},
         {"Longsword", "Shortbow", "Dagger", "Sling"}),
        ({"race": "Halfling", "class": "Wizard"}, {"Sling", "Dagger"}),
        ({"race": "Halfling"}, {"Sling"}),
        # known race/class whose names are not in the DB -> empty list
        ({"race": "Dwarf"}, set()),
        # nothing restrictive known -> ALL proficiencies are returned
        ({"race": "Human"}, PROFICIENCY_NAMES),
        ({}, PROFICIENCY_NAMES),
        ({"race": "Nope", "class": "Nope"}, PROFICIENCY_NAMES),
    ])
    def test_filtering_by_race_and_class(self, logged_in, params, expected):
        data = _api(logged_in, "proficiencies", params)
        assert {p["name"] for p in data["proficiencies"]} == expected

    def test_entry_structure(self, logged_in):
        data = _api(logged_in, "proficiencies", {"race": "Halfling"})
        entry = data["proficiencies"][0]
        assert set(entry) == {"id", "name", "type", "description"}
        assert entry["name"] == "Sling"
        assert entry["type"] == "weapon"
        assert entry["description"] == "Sling desc"

    def test_no_duplicates_when_race_and_class_share_a_name(self, logged_in):
        data = _api(logged_in, "proficiencies", {"race": "Halfling", "class": "Wizard"})
        names = [p["name"] for p in data["proficiencies"]]
        assert names.count("Sling") == 1


# ------------------------------------------------------------- API: languages
class TestLanguagesApi:
    @pytest.mark.parametrize("params, expected", [
        ({"race": "Elf"}, ["Common", "Elvish"]),
        ({"race": "Dragonborn"}, ["Common", "Draconic"]),
        ({"race": "Half-Orc", "class": "Cleric"}, ["Common", "Orc"]),
        ({"race": "Elf", "class": "Wizard"}, ["Common", "Elvish"]),
        ({"race": "Human", "class": "Druid"}, ["Common", "Druidic"]),
        ({"race": "Dwarf", "class": "Druid"}, ["Common", "Dwarvish", "Druidic"]),
        ({"race": "Unknown"}, ["Common"]),
        ({}, ["Common"]),
    ])
    def test_base_languages(self, logged_in, params, expected):
        assert _api(logged_in, "languages", params)["base_languages"] == expected

    def test_returns_all_languages_from_database(self, logged_in):
        db.session.add_all([
            Language(name="Common", description="Everyone"),
            Language(name="Elvish", description="Elves"),
        ])
        db.session.commit()

        data = _api(logged_in, "languages", {"race": "Elf"})

        assert {l["name"] for l in data["languages"]} == {"Common", "Elvish"}
        assert set(data["languages"][0]) == {"id", "name", "description"}

    def test_repeated_calls_do_not_leak_class_bonus(self, logged_in):
        _api(logged_in, "languages", {"race": "Elf", "class": "Druid"})
        data = _api(logged_in, "languages", {"race": "Elf"})
        assert data["base_languages"] == ["Common", "Elvish"]


# -------------------------------------------------------------- API: features
class TestFeaturesApi:
    @pytest.fixture(autouse=True)
    def seed(self, logged_in):
        def feat(name, ftype, source_class=None):
            return Feature(name=name, description=f"{name} desc",
                           feature_type=ftype, source_class=source_class)
        db.session.add_all([
            feat("Darkvision", "racial"),
            feat("Second Wind", "class", "Fighter"),
            feat("Sneak Attack", "class", "Rogue"),
            feat("Lucky", "general"),
            feat("Alert", "feat"),
            feat("Acolyte", "background"),
        ])
        db.session.commit()

    @pytest.mark.parametrize("params, expected", [
        ({"class": "Fighter"}, {"Darkvision", "Second Wind", "Lucky", "Alert"}),
        ({"class": "Rogue"}, {"Darkvision", "Sneak Attack", "Lucky", "Alert"}),
        ({"class": "fight"}, {"Darkvision", "Second Wind", "Lucky", "Alert"}),
        ({"class": "Bard"}, {"Darkvision", "Lucky", "Alert"}),
        # no class given -> every class feature is returned
        ({}, {"Darkvision", "Second Wind", "Sneak Attack", "Lucky", "Alert"}),
    ])
    def test_features_by_class(self, logged_in, params, expected):
        data = _api(logged_in, "features", params)
        assert {f["name"] for f in data["features"]} == expected

    def test_source_label_and_structure(self, logged_in):
        data = _api(logged_in, "features", {"class": "Fighter"})
        by_name = {f["name"]: f for f in data["features"]}
        assert by_name["Second Wind"]["source"] == "Fighter"
        assert by_name["Darkvision"]["source"] == "Racial"
        assert by_name["Lucky"]["source"] == "General"
        assert by_name["Alert"]["source"] == "Feat"
        assert set(by_name["Lucky"]) == {"id", "name", "source", "description"}


# ---------------------------------------------------------------- API: spells
class TestSpellsApi:
    @pytest.fixture(autouse=True)
    def seed(self, logged_in):
        db.session.add_all([
            Spell(name="Fire Bolt", level=0, school="evocation",
                  description="x" * 150),
            Spell(name="Shield", level=1, school="abjuration",
                  description="y" * 100),
            Spell(name="Misty Step", level=2, school="conjuration",
                  description="Teleport"),
            Spell(name="Fireball", level=3, school="evocation",
                  description="Boom"),
        ])
        db.session.commit()

    @pytest.mark.parametrize("caster", [
        "Wizard", "Sorcerer", "Warlock", "Bard", "Cleric", "Druid",
        "Paladin", "Ranger",
    ])
    def test_spellcasting_classes_get_level_0_to_2_spells(self, logged_in, caster):
        data = _api(logged_in, "spells", {"class": caster})
        assert {s["name"] for s in data["spells"]} == {
            "Fire Bolt", "Shield", "Misty Step",
        }

    @pytest.mark.parametrize("params", [
        {"class": "Fighter"}, {"class": "Monk"}, {"class": "Unknown"}, {},
    ])
    def test_non_casters_get_empty_list(self, logged_in, params):
        assert _api(logged_in, "spells", params) == {"spells": []}

    def test_description_truncation(self, logged_in):
        data = _api(logged_in, "spells", {"class": "Wizard"})
        by_name = {s["name"]: s for s in data["spells"]}
        assert by_name["Fire Bolt"]["description"] == "x" * 100 + "..."
        assert by_name["Shield"]["description"] == "y" * 100  # exactly 100
        assert by_name["Misty Step"]["description"] == "Teleport"

    def test_entry_structure(self, logged_in):
        data = _api(logged_in, "spells", {"class": "Wizard"})
        spell = next(s for s in data["spells"] if s["name"] == "Shield")
        assert set(spell) == {"id", "name", "level", "school", "description"}
        assert spell["level"] == 1
        assert spell["school"] == "abjuration"


# ----------------------------------------------------- API: races and classes
class TestStaticLists:
    def test_races(self, logged_in):
        assert _api(logged_in, "races") == [
            "Human", "Elf", "Dwarf", "Halfling", "Dragonborn", "Gnome",
            "Half-Elf", "Half-Orc", "Tiefling",
        ]

    def test_classes(self, logged_in):
        assert _api(logged_in, "classes") == [
            "Barbarian", "Bard", "Cleric", "Druid", "Fighter", "Monk",
            "Paladin", "Ranger", "Rogue", "Sorcerer", "Warlock", "Wizard",
        ]