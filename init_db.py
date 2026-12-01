#!/usr/bin/env python3
"""
Enhanced Database Initialization Script
Robust data sourcing strategy for D&D 5e data.
"""

import os
import sys
import logging


# Add current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from project import create_app, db
from project.models import Species, CharacterClass
from json_data_loader import FiveEDataLoader
from sqlalchemy.exc import SQLAlchemyError
from data_source import DataSourceManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Maps class name -> (primary ability, spellcasting ability).
# Replaces the long if/elif chain in populate_classes.
CLASS_ABILITIES = {
    "wizard": ("Intelligence", "Intelligence"),
    "warlock": ("Intelligence", "Intelligence"),
    "sorcerer": ("Charisma", "Charisma"),
    "bard": ("Charisma", "Charisma"),
    "cleric": ("Wisdom", "Wisdom"),
    "druid": ("Wisdom", "Wisdom"),
    "ranger": ("Wisdom", "Wisdom"),
    "rogue": ("Dexterity", None),
    "monk": ("Dexterity", "Wisdom"),
    "barbarian": ("Strength", None),
    "fighter": ("Strength", None),
    "paladin": ("Strength", None),
}
DEFAULT_ABILITIES = ("Strength", None)


def _names(info, key):
    """Return the 'name' of every entry in info[key] (or [] if missing)."""
    return [item.get("name", "") for item in info.get(key, [])]


def _parse_ability_bonuses(info):
    """Turn the ability_bonuses list into {'str': 2, 'cha': 1}."""
    result = {}
    for bonus in info.get("ability_bonuses", []):
        name = bonus.get("ability_score", {}).get("index", "")
        value = bonus.get("bonus", 0)
        if name and value:
            result[name] = value
    return result


def _parse_skill_choices(class_info):
    """Return (list of skill names, how many the class may pick)."""
    skills, choose = [], 2
    for choice in class_info.get("proficiency_choices", []):
        if choice.get("type") != "proficiencies":
            continue
        choose = choice.get("choose", 2)
        for option in choice.get("from", {}).get("options", []):
            name = option.get("item", {}).get("name", "")
            if "Skill:" in name:
                skills.append(name.replace("Skill: ", ""))
    return skills, choose


def _parse_class_proficiencies(class_info):
    """Split class proficiencies into (armor list, weapon list)."""
    armor, weapons = [], []
    for prof in class_info.get("proficiencies", []):
        name = prof.get("name", "")
        if "Armor" in name:
            armor.append(name)
        elif "Weapon" in name or "weapons" in name.lower():
            weapons.append(name)
    return armor, weapons


def build_species(info):
    """Create a Species object from one JSON record."""
    return Species(
        name=info.get("name", ""),
        ability_score_increases=_parse_ability_bonuses(info),
        traits=_names(info, "traits"),
        languages=_names(info, "languages"),
        proficiencies=_names(info, "starting_proficiencies"),
        speed=info.get("speed", 30),
        size=info.get("size", "Medium"),
        source="5e-SRD",
        description=info.get("age", "") + " " + info.get("alignment", ""),
    )


def build_class(info):
    """Create a CharacterClass object from one JSON record."""
    skills, skill_choices = _parse_skill_choices(info)
    armor, weapons = _parse_class_proficiencies(info)
    primary, spellcasting = CLASS_ABILITIES.get(
        info.get("name", "").lower(), DEFAULT_ABILITIES
    )
    return CharacterClass(
        name=info.get("name", ""),
        hit_die=info.get("hit_die", 8),
        primary_ability=primary,
        saving_throw_proficiencies=_names(info, "saving_throws"),
        skill_proficiencies=skills,
        armor_proficiencies=armor,
        weapon_proficiencies=weapons,
        skill_choices=skill_choices,
        spellcasting_ability=spellcasting,
        source="5e-SRD",
    )

class DatabaseInitializer:
    """Handles database initialization with user prompts and data population."""
    
    def __init__(self):
        self.data_loader = FiveEDataLoader()
    
    def check_database_exists(self):
        """Check if database already has data."""
        try:
            species_count = Species.query.count()
            class_count = CharacterClass.query.count()
            
            if species_count > 0 or class_count > 0:
                logger.info(f"📊 Existing data found: {species_count} species, {class_count} classes")
                return True
            
            logger.info("📊 Database is empty")
            return False
        except Exception as e:
            logger.debug(f"Database check failed (normal for first run): {e}")
            return False
    
    def create_tables(self):
        """Initialize database schema."""
        logger.info("🏗️  Creating database tables...")
        db.create_all()
        logger.info("✅ Database tables created successfully")
    
    def populate_species(self):
        """Load species data from the JSON files."""
        logger.info("🧬 Loading species data...")
        return self._populate(
            "species", self.data_loader.get_species(), build_species
        )

    def populate_classes(self):
        """Load character class data from the JSON files."""
        logger.info("⚔️  Loading character class data...")
        return self._populate(
            "character classes", self.data_loader.get_classes(), build_class
        )

    def _populate(self, label, records, build):
        """Shared loop: build one DB object per JSON record, then commit."""
        if not records:
            logger.error("❌ No %s data available", label)
            return False

        loaded = 0
        for record in records:
            try:
                db.session.add(build(record))
                loaded += 1
            except (KeyError, TypeError, AttributeError, ValueError) as exc:
                logger.warning(
                    "Failed to load %s %s: %s",
                    label, record.get("name", "unknown"), exc,
                )
        return self._commit(label, loaded)

    def _commit(self, label, loaded):
        """Commit the session and log the result."""
        try:
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("❌ Failed to commit %s data: %s", label, exc)
            return False
        logger.info("✅ Successfully loaded %d %s", loaded, label)
        return True

    def _confirm_rebuild(self):
        """Ask whether to wipe and reload existing data."""
        answer = input("\n⚠️  Database already contains data. Rebuild? [y/N]: ")
        return answer.lower().strip() in ("y", "yes")

    def _clear_existing_data(self):
        """Delete species and classes. Returns False if the delete fails."""
        logger.info("🧹 Clearing existing database data...")
        try:
            CharacterClass.query.delete()
            Species.query.delete()
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error(f"❌ Failed to clear existing data: {e}")
            return False
        logger.info("✅ Existing data cleared")
        return True

    def initialize_database(self, force_rebuild=False):
        """Complete database initialization process."""
        logger.info("🎲 Starting database initialization...")
        self.create_tables()

        if self.check_database_exists():
            if not force_rebuild and not self._confirm_rebuild():
                logger.info("⏭️  Skipping database population (existing data preserved)")
                return True
            if not self._clear_existing_data():
                return False

        success = all([self.populate_species(), self.populate_classes()])
        if success:
            logger.info("🎉 Database initialization completed successfully!")
        else:
            logger.error("❌ Database initialization completed with errors")
        return success

def _log_final_counts():
    species_count = Species.query.count()
    class_count = CharacterClass.query.count()
    logger.info(f"📊 Final counts: {species_count} species, {class_count} classes")

def main():
    """Main initialization function with robust data sourcing."""
    logger.info("🎲 D&D 5e Database Initialization")
    logger.info("=" * 50)

    # Step 1: Ensure data is available
    data_manager = DataSourceManager()
    if not data_manager.ensure_data_available():
        logger.error("💥 Cannot proceed without data files")
        sys.exit(1)

    # Step 2: Initialize Flask app context
    app = create_app()

    with app.app_context():
        # Step 3: Initialize database
        db_initializer = DatabaseInitializer()
        force_rebuild = "--force" in sys.argv or "-f" in sys.argv

        if db_initializer.initialize_database(force_rebuild=force_rebuild):
            logger.info("🎉 Initialization completed successfully!")
            _log_final_counts()
        else:
            logger.error("💥 Initialization failed!")
            sys.exit(1)

if __name__ == "__main__":
    main()
