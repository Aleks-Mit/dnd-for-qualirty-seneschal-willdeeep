# pylint: disable=too-few-public-methods
"""Reference data models: proficiencies, languages, items, features, spells."""
from project import db


class Proficiency(db.Model):
    """Model for character proficiencies (skills, weapons, tools, etc.)."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    # 'skill', 'weapon', 'tool', 'armor', etc.
    proficiency_type = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=True)
    # For skills: 'strength', 'dexterity', etc.
    associated_ability = db.Column(db.String(20), nullable=True)

    def __repr__(self):
        return f"<Proficiency {self.name}>"


class Language(db.Model):
    """Model for character languages."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    # 'Standard', 'Exotic', 'Dialect'
    language_type = db.Column(db.String(50), nullable=True)
    description = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return f"<Language {self.name}>"


class Item(db.Model):
    """Model for equipment and inventory items."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    # 'weapon', 'armor', 'tool', 'consumable', etc.
    item_type = db.Column(db.String(50), nullable=False)
    cost_gp = db.Column(db.Integer, default=0, nullable=False)
    weight_lbs = db.Column(db.Float, default=0.0, nullable=False)
    description = db.Column(db.Text, nullable=True)

    # Weapon-specific properties
    damage_dice = db.Column(db.String(20), nullable=True)  # e.g., "1d8", "2d6"
    # "slashing", "piercing", "bludgeoning", etc.
    damage_type = db.Column(db.String(30), nullable=True)
    # "melee", "ranged", "5/10" for thrown
    weapon_range = db.Column(db.String(50), nullable=True)
    # "finesse, light, versatile" etc.
    weapon_properties = db.Column(db.Text, nullable=True)
    # For versatile weapons like longsword
    versatile_damage = db.Column(db.String(20), nullable=True)

    # Armor-specific properties
    armor_class = db.Column(db.Integer, nullable=True)  # Base AC for armor
    # Max Dex bonus for medium armor
    max_dex_bonus = db.Column(db.Integer, nullable=True)
    # Minimum strength requirement
    min_strength = db.Column(db.Integer, nullable=True)
    stealth_disadvantage = db.Column(db.Boolean, default=False, nullable=False)

    # Magic item properties
    is_magical = db.Column(db.Boolean, default=False, nullable=False)
    # "common", "uncommon", "rare", "very rare", "legendary"
    rarity = db.Column(db.String(20), nullable=True)
    requires_attunement = db.Column(db.Boolean, default=False, nullable=False)
    # For items with limited uses
    charges = db.Column(db.Integer, nullable=True)

    # General properties
    # Can multiple be in one inventory slot
    stackable = db.Column(db.Boolean, default=True, nullable=False)
    consumable = db.Column(
        db.Boolean, default=False, nullable=False
    )  # Gets used up when used

    def __repr__(self):
        return f"<Item {self.name}>"


class Feature(db.Model):
    """Model for character features from race, class, background, etc."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    # 'racial', 'class', 'background', 'feat', etc.
    feature_type = db.Column(db.String(50), nullable=False)

    # Usage and limitations
    # How many times per short/long rest
    uses_per_rest = db.Column(db.Integer, nullable=True)
    # "short", "long", "none" (unlimited)
    rest_type = db.Column(db.String(20), nullable=True)
    # Minimum level to get this feature
    level_required = db.Column(db.Integer, nullable=True)

    # Class/subclass specific
    # Which class grants this feature
    source_class = db.Column(db.String(50), nullable=True)
    # Which subclass grants this feature
    source_subclass = db.Column(db.String(50), nullable=True)

    # Prerequisites and conditions
    # Any requirements to use this feature
    prerequisites = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return f"<Feature {self.name}>"


class Spell(db.Model):
    """Model for D&D spells."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    level = db.Column(db.Integer, nullable=False)  # 0-9, where 0 is cantrips
    # "evocation", "illusion", etc.
    school = db.Column(db.String(30), nullable=False)

    # Casting details
    # "1 action", "1 bonus action", "10 minutes"
    casting_time = db.Column(db.String(50), nullable=True)
    # "60 feet", "Touch", "Self"
    spell_range = db.Column(db.String(50), nullable=True)
    # "V, S, M (a tiny bell)"
    components = db.Column(db.String(100), nullable=True)
    # "Instantaneous", "Concentration, up to 1 hour"
    duration = db.Column(db.String(50), nullable=True)

    # Spell description and mechanics
    description = db.Column(db.Text, nullable=False)
    # Description of casting at higher levels
    higher_level = db.Column(db.Text, nullable=True)

    # Spell lists (which classes can learn this spell)
    # Comma-separated: "wizard,sorcerer,bard"
    class_lists = db.Column(db.Text, nullable=True)

    # Source and references
    source = db.Column(db.String(50), nullable=True)  # "PHB", "XGE", etc.

    # Ritual and concentration
    is_ritual = db.Column(db.Boolean, default=False, nullable=False)
    requires_concentration = db.Column(db.Boolean, default=False, nullable=False)

    def __repr__(self):
        return f"<Spell {self.name} (Level {self.level})>"
