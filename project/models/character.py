# pylint: disable=too-few-public-methods
"""Character, inventory and spell slot models, plus association tables."""
from project import db


# Association tables for many-to-many relationships
character_proficiencies = db.Table(
    "character_proficiencies",
    db.Column(
        "character_id", db.Integer, db.ForeignKey("character.id"), primary_key=True
    ),
    db.Column(
        "proficiency_id", db.Integer, db.ForeignKey("proficiency.id"), primary_key=True
    ),
)

character_languages = db.Table(
    "character_languages",
    db.Column(
        "character_id", db.Integer, db.ForeignKey("character.id"), primary_key=True
    ),
    db.Column(
        "language_id", db.Integer, db.ForeignKey("language.id"), primary_key=True
    ),
)

character_features = db.Table(
    "character_features",
    db.Column(
        "character_id", db.Integer, db.ForeignKey("character.id"), primary_key=True
    ),
    db.Column("feature_id", db.Integer, db.ForeignKey("feature.id"), primary_key=True),
)

character_spells = db.Table(
    "character_spells",
    db.Column(
        "character_id", db.Integer, db.ForeignKey("character.id"), primary_key=True
    ),
    db.Column("spell_id", db.Integer, db.ForeignKey("spell.id"), primary_key=True),
)


class Character(db.Model):
    """Character model for D&D character sheets."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    player_name = db.Column(db.String(100), nullable=True)
    level = db.Column(db.Integer, default=1, nullable=False)
    background = db.Column(db.String(100), nullable=True)
    alignment = db.Column(db.String(30), nullable=True)  # e.g., "Chaotic Good"

    # Experience and advancement
    experience_points = db.Column(db.Integer, default=0, nullable=False)
    proficiency_bonus = db.Column(
        db.Integer, default=2, nullable=False
    )  # Calculated from level

    # Core stats
    strength = db.Column(db.Integer, nullable=False)
    dexterity = db.Column(db.Integer, nullable=False)
    constitution = db.Column(db.Integer, nullable=False)
    intelligence = db.Column(db.Integer, nullable=False)
    wisdom = db.Column(db.Integer, nullable=False)
    charisma = db.Column(db.Integer, nullable=False)

    # Saving throws (track proficiencies)
    str_save_proficient = db.Column(db.Boolean, default=False, nullable=False)
    dex_save_proficient = db.Column(db.Boolean, default=False, nullable=False)
    con_save_proficient = db.Column(db.Boolean, default=False, nullable=False)
    int_save_proficient = db.Column(db.Boolean, default=False, nullable=False)
    wis_save_proficient = db.Column(db.Boolean, default=False, nullable=False)
    cha_save_proficient = db.Column(db.Boolean, default=False, nullable=False)

    # Combat stats
    current_hp = db.Column(db.Integer, nullable=True)
    max_hp = db.Column(db.Integer, nullable=True)
    # Temporary hit points
    temp_hp = db.Column(db.Integer, default=0, nullable=False)
    # e.g., "3d8" for level 3 fighter
    hit_dice = db.Column(db.String(20), nullable=True)
    armor_class = db.Column(db.Integer, nullable=True)
    initiative = db.Column(db.Integer, nullable=True)
    speed = db.Column(db.Integer, default=30, nullable=False)

    # Death saves
    death_save_successes = db.Column(db.Integer, default=0, nullable=False)
    death_save_failures = db.Column(db.Integer, default=0, nullable=False)

    # Resources and currencies
    gold_pieces = db.Column(db.Integer, default=0, nullable=False)
    silver_pieces = db.Column(db.Integer, default=0, nullable=False)
    copper_pieces = db.Column(db.Integer, default=0, nullable=False)
    platinum_pieces = db.Column(db.Integer, default=0, nullable=False)
    electrum_pieces = db.Column(db.Integer, default=0, nullable=False)

    # Character details and roleplay
    age = db.Column(db.Integer, nullable=True)
    height = db.Column(db.String(20), nullable=True)  # e.g., "5'8\""
    weight = db.Column(db.String(20), nullable=True)  # e.g., "150 lbs"
    eyes = db.Column(db.String(30), nullable=True)
    skin = db.Column(db.String(30), nullable=True)
    hair = db.Column(db.String(30), nullable=True)
    personality_traits = db.Column(db.Text, nullable=True)
    ideals = db.Column(db.Text, nullable=True)
    bonds = db.Column(db.Text, nullable=True)
    flaws = db.Column(db.Text, nullable=True)
    backstory = db.Column(db.Text, nullable=True)

    # Extended backstory fields
    # Why is your character adventuring?
    why_adventuring = db.Column(db.Text, nullable=True)
    # What motivates your character? (comma-separated)
    motivation = db.Column(db.Text, nullable=True)
    # Where did your character grow up?
    origin = db.Column(db.Text, nullable=True)
    # Why is your character their current class?
    class_origin = db.Column(db.Text, nullable=True)
    # Special attachments to people, places, things
    attachments = db.Column(db.Text, nullable=True)
    # Does your character have a secret?
    secret = db.Column(db.Text, nullable=True)
    # What is your character like and why?
    attitude_origin = db.Column(db.Text, nullable=True)

    # Additional notes and tracking
    other_proficiencies = db.Column(db.Text, nullable=True)  # Any special proficiencies
    attacks_spellcasting = db.Column(db.Text, nullable=True)  # Attack descriptions
    # Additional features not in features table
    features_traits = db.Column(db.Text, nullable=True)

    # Foreign key to user
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    # Enhanced character creation foreign keys
    species_id = db.Column(db.Integer, db.ForeignKey("species.id"), nullable=True)
    subspecies_id = db.Column(
        db.Integer, db.ForeignKey("sub_species.id"), nullable=True
    )
    class_id = db.Column(db.Integer, db.ForeignKey("character_class.id"), nullable=True)

    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(
        db.DateTime,
        default=db.func.current_timestamp(),
        onupdate=db.func.current_timestamp(),
    )

    # Many-to-many relationships
    proficiencies = db.relationship(
        "Proficiency",
        secondary=character_proficiencies,
        lazy="subquery",
        backref=db.backref("characters", lazy=True),
    )
    languages = db.relationship(
        "Language",
        secondary=character_languages,
        lazy="subquery",
        backref=db.backref("characters", lazy=True),
    )
    features = db.relationship(
        "Feature",
        secondary=character_features,
        lazy="subquery",
        backref=db.backref("characters", lazy=True),
    )
    spells = db.relationship(
        "Spell",
        secondary=character_spells,
        lazy="subquery",
        backref=db.backref("characters", lazy=True),
    )

    # One-to-many relationship with inventory
    inventory = db.relationship(
        "CharacterItem", backref="character", lazy=True, cascade="all, delete-orphan"
    )

    # One-to-many relationship with spell slots
    spell_slots = db.relationship(
        "SpellSlot", backref="character", lazy=True, cascade="all, delete-orphan"
    )

    def get_ability_modifier(self, score):
        """Calculate ability modifier from ability score."""
        return (score - 10) // 2

    def get_saving_throw_bonus(self, ability):
        """Calculate saving throw bonus for a given ability."""
        base_modifier = self.get_ability_modifier(getattr(self, ability))
        if getattr(self, f"{ability[:3]}_save_proficient", False):
            return base_modifier + self.proficiency_bonus
        return base_modifier

    def update_proficiency_bonus(self):
        """Update proficiency bonus based on character level."""
        self.proficiency_bonus = 2 + (self.level - 1) // 4

    @property
    def effective_ability_scores(self):
        """Calculate ability scores with species bonuses applied."""
        scores = {
            "str": self.strength,
            "dex": self.dexterity,
            "con": self.constitution,
            "int": self.intelligence,
            "wis": self.wisdom,
            "cha": self.charisma,
        }
        sources = (
            getattr(self.species, "ability_score_increases", None) or {},
            getattr(self.subspecies, "additional_ability_increases", None) or {},
        )
        for increases in sources:
            for ability, bonus in increases.items():
                if ability in scores:
                    scores[ability] += bonus
        return scores


    def _parent_values(self, species_attr, subspecies_attr):
        """Collect one list-type field from the species and the subspecies."""
        values = []
        for parent, attr in (
            (self.species, species_attr),
            (self.subspecies, subspecies_attr),
        ):
            values.extend(getattr(parent, attr, None) or [])
        return values

    @property
    def all_proficiencies(self):
        """Get all proficiencies from species, class, and individual sources."""
        names = set(
            self._parent_values("proficiencies", "additional_proficiencies")
        )
        names.update(getattr(self.char_class, "skill_proficiencies", None) or [])
        names.update(prof.name for prof in self.proficiencies)
        return list(names)

    @property
    def all_languages(self):
        """Get all languages from species, subspecies, and individual sources."""
        names = set(self._parent_values("languages", "additional_languages"))
        names.update(lang.name for lang in self.languages)
        return list(names)

    @property
    def all_traits(self):
        """Get all traits from species and subspecies."""
        return self._parent_values("traits", "additional_traits")

    @property
    def effective_speed(self):
        """Calculate effective speed with subspecies modifiers."""
        base_speed = self.species.speed if self.species else 30

        # Apply subspecies speed modifier
        if self.subspecies:
            base_speed += self.subspecies.speed_modifier

        return base_speed

    @property
    def effective_size(self):
        """Get effective size with subspecies override."""
        if self.subspecies and self.subspecies.size_override:
            return self.subspecies.size_override
        if self.species:
            return self.species.size
        return "Medium"

    def __repr__(self):
        return f"<Character {self.name}>"


class CharacterItem(db.Model):
    """Association model for character inventory with quantity and equipment details."""

    id = db.Column(db.Integer, primary_key=True)
    character_id = db.Column(db.Integer, db.ForeignKey("character.id"), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey("item.id"), nullable=False)
    quantity = db.Column(db.Integer, default=1, nullable=False)
    equipped = db.Column(db.Boolean, default=False, nullable=False)

    # Equipment slot tracking for armor and accessories
    # "main_hand", "off_hand", "armor", "helmet", etc.
    equipment_slot = db.Column(db.String(30), nullable=True)

    # Condition and customization
    # "broken", "damaged", "good", "excellent"
    condition = db.Column(db.String(20), default="good", nullable=False)
    # Custom notes about this specific item
    notes = db.Column(db.Text, nullable=True)

    # Attunement tracking for magic items
    attuned = db.Column(db.Boolean, default=False, nullable=False)

    # Charges tracking for items with limited uses
    current_charges = db.Column(db.Integer, nullable=True)

    # Relationships
    item = db.relationship("Item", backref="character_items")

    def __repr__(self):
        return f'<CharacterItem {self.quantity}x {self.item.name if self.item else "Unknown"}>'


class SpellSlot(db.Model):
    """Model for tracking character spell slots."""

    id = db.Column(db.Integer, primary_key=True)
    character_id = db.Column(db.Integer, db.ForeignKey("character.id"), nullable=False)
    level = db.Column(db.Integer, nullable=False)  # Spell slot level (1-9)
    # Total slots available
    total_slots = db.Column(db.Integer, nullable=False)
    used_slots = db.Column(
        db.Integer, default=0, nullable=False
    )  # Slots currently used

    @property
    def remaining_slots(self):
        """Calculate remaining spell slots."""
        return max(0, self.total_slots - self.used_slots)

    def use_slot(self):
        """Use one spell slot if available."""
        if self.used_slots < self.total_slots:
            self.used_slots += 1
            return True
        return False

    def restore_slot(self):
        """Restore one spell slot if any are used."""
        if self.used_slots > 0:
            self.used_slots -= 1
            return True
        return False

    def long_rest(self):
        """Restore all spell slots after a long rest."""
        self.used_slots = 0

    def __repr__(self):
        return (
            f"<SpellSlot Level {self.level}: {self.remaining_slots}/{self.total_slots}>"
        )
