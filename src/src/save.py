"""Versioned JSON save/load for player progression and gear."""

import json
from pathlib import Path

from src.classes import HERO_CLASSES
from src.entities import Player
from src.items import Item

SAVE_VERSION = 1
DEFAULT_SAVE_PATH = Path(__file__).resolve().parent.parent / "savegame.json"


def save_player(player: Player, path: Path = DEFAULT_SAVE_PATH) -> None:
    """Persist player stats, inventory, and equipped gear to JSON."""
    data = {
        "version": SAVE_VERSION,
        "hero_class": player.hero_class,
        "gold": player.gold,
        "level": player.level,
        "xp": player.xp,
        "xp_to_next": player.xp_to_next,
        "base_max_hp": player.base_max_hp,
        "base_max_mana": player.base_max_mana,
        "base_damage": player.base_damage,
        "base_defense": player.base_defense,
        "hp": player.hp,
        "mana": player.mana,
        "inventory": [item.to_dict() for item in player.inventory.items],
        "equipped": {
            slot: (item.to_dict() if item is not None else None)
            for slot, item in player.inventory.equipped.items()
        },
    }
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_player(player: Player, path: Path = DEFAULT_SAVE_PATH) -> bool:
    """Load saved player progression into an existing Player instance."""
    if not path.exists():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False

    if not isinstance(data, dict) or data.get("version", 1) > SAVE_VERSION:
        return False

    saved_class = str(data.get("hero_class", player.hero_class))
    legacy_classes = {"Rogue": "Demon Hunter", "Sorcerer": "Arcanist"}
    saved_class = legacy_classes.get(saved_class, saved_class)
    player.hero_class = saved_class if saved_class in HERO_CLASSES else "Barbarian"
    player.gold = int(data.get("gold", 0))
    player.level = int(data.get("level", player.level))
    player.xp = int(data.get("xp", player.xp))
    player.xp_to_next = int(data.get("xp_to_next", player.xp_to_next))
    player.base_max_hp = int(data.get("base_max_hp", player.base_max_hp))
    player.base_max_mana = int(data.get("base_max_mana", player.base_max_mana))
    player.base_damage = int(data.get("base_damage", player.base_damage))
    player.base_defense = int(data.get("base_defense", player.base_defense))
    player.hp = min(float(player.max_hp), float(data.get("hp", player.max_hp)))
    player.mana = min(float(player.max_mana), float(data.get("mana", player.max_mana)))

    inv_data = data.get("inventory")
    if isinstance(inv_data, list):
        player.inventory.items = [Item.from_dict(d) for d in inv_data]

    eq_data = data.get("equipped")
    if isinstance(eq_data, dict):
        for slot in ("weapon", "armor"):
            raw = eq_data.get(slot)
            player.inventory.equipped[slot] = Item.from_dict(raw) if raw else None
    return True
