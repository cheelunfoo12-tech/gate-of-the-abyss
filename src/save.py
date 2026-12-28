"""Versioned JSON save/load for player progression and gear."""

import json
from pathlib import Path

from src.classes import HERO_CLASSES
from src.entities import Player
from src.items import Item

SAVE_VERSION = 1
DEFAULT_SAVE_PATH = Path(__file__).resolve().parent.parent / "savegame.json"


def save_game_exists(path: Path = DEFAULT_SAVE_PATH) -> bool:
    return path.is_file()


def save_player(player: Player, campaign=None, path: Path = DEFAULT_SAVE_PATH) -> None:
    """Persist player stats, inventory, and equipped gear to JSON."""
    data = {
        "version": SAVE_VERSION,
        "hero_class": player.hero_class,
        "position": {"wx": player.wx, "wy": player.wy},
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
    if campaign is not None:
        data["campaign"] = {
            "act_number": campaign.act_number,
            "smith_rescued": campaign.smith_rescued,
            "smith_defense_complete": campaign.smith_defense_complete,
            "altars_destroyed": sorted(campaign.altars_destroyed),
            "scholar_rescued": campaign.scholar_rescued,
            "valves_restarted": sorted(campaign.valves_restarted),
            "crystals_collected": sorted(campaign.crystals_collected),
            "waves_cleared": campaign.waves_cleared,
            "wave_active": campaign.wave_active,
            "towers_destroyed": sorted(campaign.towers_destroyed),
            "boss_spawned": campaign.boss_spawned,
            "boss_defeated": campaign.boss_defeated,
            "heart_collected": campaign.heart_collected,
            "relic_collected": campaign.relic_collected,
            "door_sealed": campaign.door_sealed,
            "phase_index": campaign.phase_index,
        }
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_player(player: Player, campaign=None, path: Path = DEFAULT_SAVE_PATH) -> bool:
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

    position = data.get("position")
    if isinstance(position, dict):
        player.wx = float(position.get("wx", player.wx))
        player.wy = float(position.get("wy", player.wy))

    campaign_data = data.get("campaign")
    if campaign is not None and isinstance(campaign_data, dict):
        campaign.act_number = int(campaign_data.get("act_number", 1))
        campaign.smith_rescued = bool(campaign_data.get("smith_rescued", False))
        campaign.smith_defense_complete = bool(campaign_data.get("smith_defense_complete", False))
        campaign.altars_destroyed = set(campaign_data.get("altars_destroyed", []))
        campaign.scholar_rescued = bool(campaign_data.get("scholar_rescued", False))
        campaign.valves_restarted = set(campaign_data.get("valves_restarted", []))
        campaign.crystals_collected = set(campaign_data.get("crystals_collected", []))
        campaign.waves_cleared = int(campaign_data.get("waves_cleared", 0))
        campaign.wave_active = bool(campaign_data.get("wave_active", campaign.act_number == 4))
        campaign.towers_destroyed = set(campaign_data.get("towers_destroyed", []))
        campaign.boss_spawned = bool(campaign_data.get("boss_spawned", False))
        campaign.boss_defeated = bool(campaign_data.get("boss_defeated", False))
        campaign.heart_collected = bool(campaign_data.get("heart_collected", False))
        campaign.relic_collected = bool(campaign_data.get("relic_collected", False))
        campaign.door_sealed = bool(campaign_data.get("door_sealed", False))
        campaign.phase_index = int(campaign_data.get("phase_index", 0))
    return True
