"""Database models, split by area. Everything is re-exported here so existing
``from project.models import X`` imports keep working."""
from project import db
from project.models.user import User, Post
from project.models.character import (
    Character,
    CharacterItem,
    SpellSlot,
    character_proficiencies,
    character_languages,
    character_features,
    character_spells,
)
from project.models.reference import Proficiency, Language, Item, Feature, Spell
from project.models.species import Species, SubSpecies, CharacterClass

__all__ = [
    "db",
    "User", "Post",
    "Character", "CharacterItem", "SpellSlot",
    "character_proficiencies", "character_languages",
    "character_features", "character_spells",
    "Proficiency", "Language", "Item", "Feature", "Spell",
    "Species", "SubSpecies", "CharacterClass",
]
