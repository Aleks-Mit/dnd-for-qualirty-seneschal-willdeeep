"""Character management blueprint for D&D character sheets."""

from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from sqlalchemy.exc import SQLAlchemyError
from project import db
from project.models import (
    Character,
    Proficiency,
    Language,
    Item,
    CharacterItem,
    Feature,
    Spell,
)

bp = Blueprint("characters", __name__, url_prefix="/characters")


@bp.route("/")
@login_required
def index():
    """Display all characters for the current user."""
    characters = Character.query.filter_by(user_id=current_user.id).all()
    return render_template("characters/index.html", characters=characters)

def _parse_int(form, key, default):
    """Parse an integer form field with a fallback default."""
    raw_value = form.get(key)
    if raw_value is None or raw_value == "":
        return default
    return int(raw_value)

def _extract_character_fields(form):
    """Extract character scalar, stat, and backstory fields from form data."""
    max_hp = _parse_int(form, "max_hp", 1)
    motivations = form.getlist("motivation")

    return {
        "name": form.get("name"),
        "player_name": form.get("player_name"),
        "race": form.get("race"),
        "character_class": form.get("character_class"),
        "level": _parse_int(form, "level", 1),
        "background": form.get("background"),
        "strength": _parse_int(form, "strength", 10),
        "dexterity": _parse_int(form, "dexterity", 10),
        "constitution": _parse_int(form, "constitution", 10),
        "intelligence": _parse_int(form, "intelligence", 10),
        "wisdom": _parse_int(form, "wisdom", 10),
        "charisma": _parse_int(form, "charisma", 10),
        "max_hp": max_hp,
        "current_hp": _parse_int(form, "current_hp", max_hp),
        "armor_class": _parse_int(form, "armor_class", 10),
        "initiative": _parse_int(form, "initiative", 0),
        "speed": _parse_int(form, "speed", 30),
        "gold_pieces": _parse_int(form, "gold_pieces", 0),
        "personality_traits": form.get("personality_traits"),
        "ideals": form.get("ideals"),
        "bonds": form.get("bonds"),
        "flaws": form.get("flaws"),
        "why_adventuring": form.get("why_adventuring"),
        "motivation": ",".join(motivations) if motivations else "",
        "origin": form.get("origin"),
        "class_origin": form.get("class_origin"),
        "attachments": form.get("attachments"),
        "secret": form.get("secret"),
        "attitude_origin": form.get("attitude_origin"),
    }

def _apply_character_fields(character, fields):
    """Assign extracted field values onto a Character instance."""
    for attr, value in fields.items():
        setattr(character, attr, value)

def _sync_related_items(target_list, form, field_name, model_cls, clear_first=False):
    """Sync a character many-to-many relationship from form IDs."""
    if clear_first:
        target_list.clear()

    for item_id in form.getlist(field_name):
        record = model_cls.query.get(int(item_id))
        if record:
            target_list.append(record)

def _commit_character_changes(character, success_msg, error_msg, add_new=False):
    """Persist character changes with rollback on SQLAlchemyError."""
    try:
        if add_new:
            db.session.add(character)
        db.session.commit()
        flash(success_msg, "success")
        return True
    except SQLAlchemyError:
        db.session.rollback()
        flash(error_msg, "error")
        return False

@bp.route("/create", methods=["GET", "POST"])
@login_required
def create():
    """Create a new character."""
    if request.method == "POST":
        fields = _extract_character_fields(request.form)

        if not all([fields["name"], fields["race"], fields["character_class"]]):
            flash("Name, race, and class are required.", "error")
            return render_template("characters/create.html")

        character = Character(user_id=current_user.id, **fields)

        relations = [
            ("proficiencies", Proficiency),
            ("languages", Language),
            ("features", Feature),
            ("spells", Spell),
        ]
        for field_name, model_cls in relations:
            _sync_related_items(
                getattr(character, field_name),
                request.form,
                field_name,
                model_cls,
            )

        if _commit_character_changes(
            character,
            f"Character {fields['name']} created successfully!",
            "An error occurred while creating the character.",
            add_new=True,
        ):
            return redirect(url_for("characters.view", character_id=character.id))

        return render_template("characters/create.html")

    return render_template("characters/create.html")


@bp.route("/<int:character_id>")
@login_required
def view(character_id):
    """View a specific character."""
    character = Character.query.filter_by(
        id=character_id, user_id=current_user.id
    ).first_or_404()
    return render_template("characters/view.html", character=character)


@bp.route("/<int:character_id>/edit", methods=["GET", "POST"])
@login_required
def edit(character_id):
    """Edit a character."""
    character = Character.query.filter_by(
        id=character_id, user_id=current_user.id
    ).first_or_404()

    if request.method == "POST":
        fields = _extract_character_fields(request.form)
        _apply_character_fields(character, fields)

        for field_name, model_cls in [
            ("proficiencies", Proficiency),
            ("languages", Language),
            ("features", Feature),
        ]:
            _sync_related_items(
                getattr(character, field_name),
                request.form,
                field_name,
                model_cls,
                clear_first=True,
            )

        if _commit_character_changes(
            character,
            f"Character {character.name} updated successfully!",
            "An error occurred while updating the character.",
        ):
            return redirect(url_for("characters.view", character_id=character.id))

    return render_template(
        "characters/edit.html",
        character=character,
        proficiencies=Proficiency.query.all(),
        languages=Language.query.all(),
        features=Feature.query.all(),
    )


@bp.route("/<int:character_id>/delete", methods=["POST"])
@login_required
def delete(character_id):
    """Delete a character."""
    character = Character.query.filter_by(
        id=character_id, user_id=current_user.id
    ).first_or_404()

    try:
        db.session.delete(character)
        db.session.commit()
        flash(f"Character {character.name} deleted successfully!", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("An error occurred while deleting the character.", "error")

    return redirect(url_for("characters.index"))


@bp.route("/<int:character_id>/inventory")
@login_required
def inventory(character_id):
    """Manage character inventory."""
    character = Character.query.filter_by(
        id=character_id, user_id=current_user.id
    ).first_or_404()
    items = Item.query.all()
    return render_template(
        "characters/inventory.html", character=character, items=items
    )


@bp.route("/<int:character_id>/inventory/add", methods=["POST"])
@login_required
def add_item(character_id):
    """Add item to character inventory."""
    character = Character.query.filter_by(
        id=character_id, user_id=current_user.id
    ).first_or_404()

    item_id = request.form.get("item_id")
    quantity = int(request.form.get("quantity", 1))
    equipped = bool(request.form.get("equipped"))

    if not item_id:
        flash("Please select an item.", "error")
        return redirect(url_for("characters.inventory", character_id=character_id))

    # Check if item already exists in inventory
    existing_item = CharacterItem.query.filter_by(
        character_id=character.id, item_id=item_id
    ).first()

    if existing_item:
        existing_item.quantity += quantity
    else:
        character_item = CharacterItem(
            character_id=character.id,
            item_id=item_id,
            quantity=quantity,
            equipped=equipped,
        )
        db.session.add(character_item)

    try:
        db.session.commit()
        flash("Item added to inventory!", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("An error occurred while adding the item.", "error")

    return redirect(url_for("characters.inventory", character_id=character_id))


@bp.route("/inventory/<int:item_id>/remove", methods=["POST"])
@login_required
def remove_item(item_id):
    """Remove item from character inventory."""
    character_item = CharacterItem.query.get_or_404(item_id)
    character = character_item.character

    # Verify ownership
    if character.user_id != current_user.id:
        flash("You can only modify your own characters.", "error")
        return redirect(url_for("characters.index"))

    try:
        db.session.delete(character_item)
        db.session.commit()
        flash("Item removed from inventory!", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("An error occurred while removing the item.", "error")

    return redirect(url_for("characters.inventory", character_id=character.id))


# API endpoints for dynamic character creation
@bp.route("/api/proficiencies")
@login_required
def get_available_proficiencies():
    """Get proficiencies available for a race/class combination."""
    race = request.args.get("race", "")
    character_class = request.args.get("class", "")
    proficiencies = []

    # Race-specific proficiencies
    race_proficiencies = {
        "Elf": ["Longsword", "Shortbow", "Longbow", "Perception"],
        "Dwarf": ["Battleaxe", "Handaxe", "Light Hammer", "Warhammer"],
        "Human": [],  # Humans get flexible proficiencies
        "Halfling": ["Sling"],
        "Dragonborn": [],
        "Gnome": [],
        "Half-Elf": [],
        "Half-Orc": [],
        "Tiefling": [],
    }

    # Class-specific proficiencies
    class_proficiencies = {
        "Fighter": [
            "Simple Weapons",
            "Martial Weapons",
            "Light Armor",
            "Medium Armor",
            "Heavy Armor",
            "Shields",
        ],
        "Wizard": ["Dagger", "Dart", "Sling", "Quarterstaff", "Light Crossbow"],
        "Rogue": [
            "Simple Weapons",
            "Hand Crossbow",
            "Longsword",
            "Rapier",
            "Shortsword",
            "Light Armor",
            "Thieves' Tools",
        ],
        "Cleric": ["Simple Weapons", "Light Armor", "Medium Armor", "Shields"],
        "Ranger": [
            "Simple Weapons",
            "Martial Weapons",
            "Light Armor",
            "Medium Armor",
            "Shields",
        ],
        "Paladin": [
            "Simple Weapons",
            "Martial Weapons",
            "Light Armor",
            "Medium Armor",
            "Heavy Armor",
            "Shields",
        ],
        "Barbarian": [
            "Simple Weapons",
            "Martial Weapons",
            "Light Armor",
            "Medium Armor",
            "Shields",
        ],
        "Bard": [
            "Simple Weapons",
            "Hand Crossbow",
            "Longsword",
            "Rapier",
            "Shortsword",
            "Light Armor",
        ],
        "Druid": [
            "Light Armor",
            "Medium Armor",
            "Shields",
            "Scimitar",
            "Shortsword",
            "Simple Weapons",
        ],
        "Monk": ["Simple Weapons", "Shortsword"],
        "Sorcerer": ["Dagger", "Dart", "Sling", "Quarterstaff", "Light Crossbow"],
        "Warlock": ["Simple Weapons", "Light Armor"],
    }

    # Combine race and class proficiencies
    available_names = set()
    available_names.update(race_proficiencies.get(race, []))
    available_names.update(class_proficiencies.get(character_class, []))

    # Get proficiencies from database that match available names
    if available_names:
        proficiencies = Proficiency.query.filter(
            Proficiency.name.in_(available_names)
        ).all()
    else:
        # If no specific restrictions, return all proficiencies
        proficiencies = Proficiency.query.all()

    return jsonify(
        {
            "proficiencies": [
                {
                    "id": prof.id,
                    "name": prof.name,
                    "type": prof.proficiency_type,
                    "description": prof.description,
                }
                for prof in proficiencies
            ]
        }
    )


@bp.route("/api/languages")
@login_required
def get_available_languages():
    """Get languages available for a race/class combination."""
    race = request.args.get("race", "")
    character_class = request.args.get("class", "")
    # Race-specific languages
    race_languages = {
        "Elf": ["Common", "Elvish"],
        "Dwarf": ["Common", "Dwarvish"],
        "Human": ["Common"],  # Humans get one additional language of choice
        "Halfling": ["Common", "Halfling"],
        "Dragonborn": ["Common", "Draconic"],
        "Gnome": ["Common", "Gnomish"],
        "Half-Elf": ["Common", "Elvish"],  # Plus one additional
        "Half-Orc": ["Common", "Orc"],
        "Tiefling": ["Common", "Infernal"],
    }

    # Some classes might provide additional languages
    class_languages = {
        "Druid": ["Druidic"],
        "Cleric": [],  # Depends on domain
        "Wizard": [],  # Can learn through study
    }

    base_languages = race_languages.get(race, ["Common"])
    class_bonus = class_languages.get(character_class, [])
    base_languages.extend(class_bonus)

    # Get all languages for selection (players can choose additional ones)
    all_languages = Language.query.all()

    return jsonify(
        {
            "base_languages": base_languages,
            "languages": [
                {"id": lang.id, "name": lang.name, "description": lang.description}
                for lang in all_languages
            ],
        }
    )


@bp.route("/api/features")
@login_required
def get_available_features():
    """Get features available for a race/class combination."""
    character_class = request.args.get("class", "")

    # Get racial features (for now, return all racial features)
    racial_features = Feature.query.filter(Feature.feature_type == "racial").all()

    # Get class features specific to the class
    class_features = Feature.query.filter(
        Feature.feature_type == "class",
        Feature.source_class.ilike(f"%{character_class}%") if character_class else True,
    ).all()

    # Get general features available to all
    general_features = Feature.query.filter(
        Feature.feature_type.in_(["general", "feat"])
    ).all()

    # Combine all available features
    features = racial_features + class_features + general_features

    return jsonify(
        {
            "features": [
                {
                    "id": feat.id,
                    "name": feat.name,
                    "source": feat.source_class or feat.feature_type.title(),
                    "description": feat.description,
                }
                for feat in features
            ]
        }
    )


@bp.route("/api/spells")
@login_required
def get_available_spells():
    """Get spells available for a class."""
    character_class = request.args.get("class", "")
    # Class spell lists
    class_spell_lists = {
        "Wizard": ["wizard"],
        "Sorcerer": ["sorcerer"],
        "Warlock": ["warlock"],
        "Bard": ["bard"],
        "Cleric": ["cleric"],
        "Druid": ["druid"],
        "Paladin": ["paladin"],
        "Ranger": ["ranger"],
    }

    # Non-spellcasting classes
    if character_class not in class_spell_lists:
        return jsonify({"spells": []})

    # Get spells available to this class (level 0-2 for character creation)
    spells = Spell.query.filter(Spell.level <= 2).all()

    return jsonify(
        {
            "spells": [
                {
                    "id": spell.id,
                    "name": spell.name,
                    "level": spell.level,
                    "school": spell.school,
                    "description": (
                        spell.description[:100] + "..."
                        if len(spell.description) > 100
                        else spell.description
                    ),
                }
                for spell in spells
            ]
        }
    )


@bp.route("/api/races")
@login_required
def get_races():
    """Get all available races."""
    races = [
        "Human",
        "Elf",
        "Dwarf",
        "Halfling",
        "Dragonborn",
        "Gnome",
        "Half-Elf",
        "Half-Orc",
        "Tiefling",
    ]
    return jsonify(races)


@bp.route("/api/classes")
@login_required
def get_classes():
    """Get all available classes."""
    classes = [
        "Barbarian",
        "Bard",
        "Cleric",
        "Druid",
        "Fighter",
        "Monk",
        "Paladin",
        "Ranger",
        "Rogue",
        "Sorcerer",
        "Warlock",
        "Wizard",
    ]
    return jsonify(classes)
