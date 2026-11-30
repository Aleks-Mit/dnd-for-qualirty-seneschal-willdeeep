"""Characterization tests for the logic in project/models.py."""
import pytest

from project.models import (
    Character,
    CharacterClass,
    CharacterItem,
    Item,
    Language,
    Proficiency,
    Species,
    SpellSlot,
    SubSpecies,
)

pytestmark = pytest.mark.unit


def make_character(**overrides):
    data = dict(
        name="Test", level=1, strength=10, dexterity=10, constitution=10,
        intelligence=10, wisdom=10, charisma=10, proficiency_bonus=2,
    )
    data.update(overrides)
    return Character(**data)


def make_species(**overrides):
    data = dict(
        name="Elf", ability_score_increases={}, traits=[], languages=[],
        proficiencies=[], speed=30, size="Medium",
    )
    data.update(overrides)
    return Species(**data)


def make_subspecies(**overrides):
    data = dict(
        name="High Elf", additional_traits=[], additional_ability_increases={},
        additional_proficiencies=[], additional_languages=[],
        speed_modifier=0, size_override=None,
    )
    data.update(overrides)
    return SubSpecies(**data)


def make_class(**overrides):
    data = dict(
        name="Rogue", hit_die=8, primary_ability="Dexterity",
        skill_proficiencies=[],
    )
    data.update(overrides)
    return CharacterClass(**data)


# ------------------------------------------------- proficiency bonus by level
class TestProficiencyBonus:
    @pytest.mark.parametrize("level, bonus", [
        (1, 2), (4, 2), (5, 3), (8, 3), (9, 4), (12, 4),
        (13, 5), (16, 5), (17, 6), (20, 6),
    ])
    def test_bonus_boundaries(self, level, bonus):
        character = make_character(level=level)
        character.update_proficiency_bonus()
        assert character.proficiency_bonus == bonus


# ------------------------------------------------------------ saving throws
class TestSavingThrowBonus:
    @pytest.mark.parametrize("ability, score_attr, flag_attr", [
        ("strength", "strength", "str_save_proficient"),
        ("dexterity", "dexterity", "dex_save_proficient"),
        ("constitution", "constitution", "con_save_proficient"),
        ("intelligence", "intelligence", "int_save_proficient"),
        ("wisdom", "wisdom", "wis_save_proficient"),
        ("charisma", "charisma", "cha_save_proficient"),
    ])
    def test_proficient_adds_proficiency_bonus(self, ability, score_attr, flag_attr):
        character = make_character(
            **{score_attr: 16, flag_attr: True}, proficiency_bonus=3
        )
        assert character.get_saving_throw_bonus(ability) == 3 + 3

    @pytest.mark.parametrize("ability", [
        "strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma",
    ])
    def test_not_proficient_is_just_the_modifier(self, ability):
        character = make_character(**{ability: 8}, proficiency_bonus=3)
        assert character.get_saving_throw_bonus(ability) == -1

    def test_unknown_ability_raises_attribute_error(self):
        with pytest.raises(AttributeError):
            make_character().get_saving_throw_bonus("luck")


# ---------------------------------------------------- effective ability scores
class TestEffectiveAbilityScores:
    def test_without_species_returns_base_scores(self):
        character = make_character(
            strength=8, dexterity=9, constitution=10,
            intelligence=11, wisdom=12, charisma=13,
        )
        assert character.effective_ability_scores == {
            "str": 8, "dex": 9, "con": 10, "int": 11, "wis": 12, "cha": 13,
        }

    def test_species_bonuses_applied(self):
        character = make_character(dexterity=14)
        character.species = make_species(ability_score_increases={"dex": 2, "int": 1})
        scores = character.effective_ability_scores
        assert scores["dex"] == 16
        assert scores["int"] == 11
        assert scores["str"] == 10

    def test_unknown_ability_key_is_ignored(self):
        character = make_character()
        character.species = make_species(ability_score_increases={"luck": 5})
        assert "luck" not in character.effective_ability_scores

    def test_subspecies_bonuses_stack_with_species(self):
        character = make_character(dexterity=14)
        character.species = make_species(ability_score_increases={"dex": 2})
        character.subspecies = make_subspecies(
            additional_ability_increases={"dex": 1, "wis": 1}
        )
        scores = character.effective_ability_scores
        assert scores["dex"] == 17
        assert scores["wis"] == 11

    def test_subspecies_with_none_increases_is_skipped(self):
        character = make_character()
        character.subspecies = make_subspecies(additional_ability_increases=None)
        assert character.effective_ability_scores["dex"] == 10

    def test_species_with_none_increases_currently_raises(self):
        # Documents current behaviour (ND1 suggestion 6.2.5). Flip this test
        # if you decide to add a None-check.
        character = make_character()
        character.species = make_species(ability_score_increases=None)
        with pytest.raises(AttributeError):
            character.effective_ability_scores


# -------------------------------------------------------------- proficiencies
class TestAllProficiencies:
    def test_empty_when_no_sources(self):
        assert make_character().all_proficiencies == []

    def test_species_proficiencies(self):
        character = make_character()
        character.species = make_species(proficiencies=["Perception"])
        assert character.all_proficiencies == ["Perception"]

    def test_species_with_none_proficiencies_is_skipped(self):
        character = make_character()
        character.species = make_species(proficiencies=None)
        assert character.all_proficiencies == []

    def test_subspecies_proficiencies(self):
        character = make_character()
        character.subspecies = make_subspecies(additional_proficiencies=["Stealth"])
        assert character.all_proficiencies == ["Stealth"]

    def test_class_skill_proficiencies(self):
        character = make_character()
        character.char_class = make_class(skill_proficiencies=["Acrobatics", "Stealth"])
        assert sorted(character.all_proficiencies) == ["Acrobatics", "Stealth"]

    def test_individual_proficiencies(self):
        character = make_character()
        character.proficiencies.append(
            Proficiency(name="Thieves' Tools", proficiency_type="tool")
        )
        assert character.all_proficiencies == ["Thieves' Tools"]

    def test_all_sources_combined_without_duplicates(self):
        character = make_character()
        character.species = make_species(proficiencies=["Stealth", "Perception"])
        character.subspecies = make_subspecies(additional_proficiencies=["Arcana"])
        character.char_class = make_class(skill_proficiencies=["Stealth", "Acrobatics"])
        character.proficiencies.append(Proficiency(name="Stealth", proficiency_type="skill"))
        character.proficiencies.append(Proficiency(name="Lockpicking", proficiency_type="tool"))

        result = character.all_proficiencies

        assert len(result) == len(set(result))
        assert set(result) == {
            "Stealth", "Perception", "Arcana", "Acrobatics", "Lockpicking",
        }


# ------------------------------------------------------------------ languages
class TestAllLanguages:
    def test_empty_when_no_sources(self):
        assert make_character().all_languages == []

    def test_all_sources_combined_without_duplicates(self):
        character = make_character()
        character.species = make_species(languages=["Common", "Elvish"])
        character.subspecies = make_subspecies(additional_languages=["Elvish", "Sylvan"])
        character.languages.append(Language(name="Draconic"))
        character.languages.append(Language(name="Common"))

        result = character.all_languages

        assert len(result) == len(set(result))
        assert set(result) == {"Common", "Elvish", "Sylvan", "Draconic"}

    def test_none_additional_languages_is_skipped(self):
        character = make_character()
        character.subspecies = make_subspecies(additional_languages=None)
        assert character.all_languages == []


# --------------------------------------------------------------------- traits
class TestAllTraits:
    def test_empty_when_no_species(self):
        assert make_character().all_traits == []

    def test_species_traits_come_before_subspecies_traits(self):
        character = make_character()
        character.species = make_species(traits=["Darkvision", "Fey Ancestry"])
        character.subspecies = make_subspecies(additional_traits=["Cantrip"])
        assert character.all_traits == ["Darkvision", "Fey Ancestry", "Cantrip"]

    def test_does_not_mutate_species_traits(self):
        character = make_character()
        species = make_species(traits=["Darkvision"])
        character.species = species
        character.subspecies = make_subspecies(additional_traits=["Cantrip"])
        _ = character.all_traits
        assert species.traits == ["Darkvision"]

    def test_subspecies_none_traits_is_skipped(self):
        character = make_character()
        character.species = make_species(traits=["Darkvision"])
        character.subspecies = make_subspecies(additional_traits=None)
        assert character.all_traits == ["Darkvision"]


# ------------------------------------------------------------ speed and size
class TestEffectiveSpeed:
    def test_default_is_30(self):
        assert make_character().effective_speed == 30

    def test_species_speed(self):
        character = make_character()
        character.species = make_species(speed=25)
        assert character.effective_speed == 25

    def test_subspecies_modifier_added(self):
        character = make_character()
        character.species = make_species(speed=30)
        character.subspecies = make_subspecies(speed_modifier=5)
        assert character.effective_speed == 35

    def test_subspecies_without_species_modifies_default(self):
        character = make_character()
        character.subspecies = make_subspecies(speed_modifier=-5)
        assert character.effective_speed == 25


class TestEffectiveSize:
    def test_default_is_medium(self):
        assert make_character().effective_size == "Medium"

    def test_species_size(self):
        character = make_character()
        character.species = make_species(size="Small")
        assert character.effective_size == "Small"

    def test_subspecies_override_wins(self):
        character = make_character()
        character.species = make_species(size="Medium")
        character.subspecies = make_subspecies(size_override="Large")
        assert character.effective_size == "Large"

    @pytest.mark.parametrize("override", [None, ""])
    def test_empty_override_falls_back_to_species(self, override):
        character = make_character()
        character.species = make_species(size="Small")
        character.subspecies = make_subspecies(size_override=override)
        assert character.effective_size == "Small"

    def test_subspecies_override_without_species(self):
        character = make_character()
        character.subspecies = make_subspecies(size_override="Tiny")
        assert character.effective_size == "Tiny"


# ----------------------------------------------------------------- spell slots
class TestSpellSlot:
    def make(self, total=2, used=0):
        return SpellSlot(level=1, total_slots=total, used_slots=used)

    def test_remaining_slots(self):
        assert self.make(total=3, used=1).remaining_slots == 2

    def test_remaining_slots_never_negative(self):
        assert self.make(total=1, used=5).remaining_slots == 0

    def test_use_slot_success(self):
        slot = self.make(total=2, used=0)
        assert slot.use_slot() is True
        assert slot.used_slots == 1

    def test_use_slot_when_none_left(self):
        slot = self.make(total=1, used=1)
        assert slot.use_slot() is False
        assert slot.used_slots == 1

    def test_restore_slot_success(self):
        slot = self.make(total=2, used=2)
        assert slot.restore_slot() is True
        assert slot.used_slots == 1

    def test_restore_slot_when_none_used(self):
        slot = self.make(total=2, used=0)
        assert slot.restore_slot() is False
        assert slot.used_slots == 0

    def test_long_rest_restores_everything(self):
        slot = self.make(total=4, used=3)
        slot.long_rest()
        assert slot.used_slots == 0
        assert slot.remaining_slots == 4

    def test_repr(self):
        assert repr(self.make(total=3, used=1)) == "<SpellSlot Level 1: 2/3>"


# ----------------------------------------------------------------------- reprs
class TestReprs:
    def test_character_repr(self):
        assert repr(make_character(name="Aragorn")) == "<Character Aragorn>"

    def test_character_item_repr_with_item(self):
        entry = CharacterItem(quantity=2, item=Item(name="Rope", item_type="gear"))
        assert repr(entry) == "<CharacterItem 2x Rope>"

    def test_character_item_repr_without_item(self):
        assert repr(CharacterItem(quantity=1)) == "<CharacterItem 1x Unknown>"