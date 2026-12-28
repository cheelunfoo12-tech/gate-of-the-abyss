"""Procedural loot items, rarities, and player inventory/equipment."""

from dataclasses import dataclass
import random
from typing import Dict, List, Optional

from src.config import RARITY_COLORS

WEAPON_PREFIXES = {
    "Common": ["Rusty", "Iron", "Worn", "Steel"],
    "Magic": ["Sharp", "Runed", "Vicious", "Frost-Edged"],
    "Rare": ["Doom", "Bloodforged", "Soulrender", "Hellfire"],
    "Legendary": ["Inarius'", "Lilith's", "Tyrael's", "Harbinger's"],
}
WEAPON_BASES = ["Shortsword", "Broadaxe", "Cleaver", "Mace", "Longsword"]

ARMOR_PREFIXES = {
    "Common": ["Leather", "Tattered", "Iron", "Studded"],
    "Magic": ["Reinforced", "Warded", "Shadow", "Blessed"],
    "Rare": ["Demonhide", "Archangel", "Abyssal", "Titan"],
    "Legendary": ["Sanctuary", "Hellplate", "Andariel's", "Sovereign"],
}
ARMOR_BASES = ["Jerkin", "Chainmail", "Plate", "Brigandine"]


@dataclass
class Item:
    """Equippable gear or consumable potion."""

    name: str
    slot: str  # "weapon", "armor", "potion"
    rarity: str  # "Common", "Magic", "Rare", "Legendary"
    damage_bonus: int = 0
    defense_bonus: int = 0
    hp_bonus: int = 0
    heal_amount: int = 0
    crit_bonus: float = 0.0
    life_on_hit: int = 0
    upgrade_level: int = 0
    special_effect: str = ""

    MAX_UPGRADE = 5

    @property
    def display_name(self) -> str:
        return f"{self.name} +{self.upgrade_level}" if self.upgrade_level > 0 else self.name

    def upgrade_cost(self) -> int:
        return 35 * (self.upgrade_level + 1)

    def can_upgrade(self) -> bool:
        return self.slot == "weapon" and self.upgrade_level < self.MAX_UPGRADE

    def upgrade(self) -> bool:
        if not self.can_upgrade():
            return False
        self.upgrade_level += 1
        self.damage_bonus += 4
        self.crit_bonus = round(self.crit_bonus + 0.01, 4)
        return True

    @property
    def color(self) -> tuple:
        return RARITY_COLORS.get(self.rarity, (210, 210, 210))

    def description(self) -> str:
        parts = []
        if self.damage_bonus:
            parts.append(f"+{self.damage_bonus} DMG")
        if self.defense_bonus:
            parts.append(f"+{self.defense_bonus} DEF")
        if self.hp_bonus:
            parts.append(f"+{self.hp_bonus} HP")
        if self.crit_bonus:
            parts.append(f"+{int(self.crit_bonus * 100)}% CRIT")
        if self.life_on_hit:
            parts.append(f"+{self.life_on_hit} LoH")
        if self.heal_amount:
            parts.append(f"Restores {self.heal_amount} HP")
        if self.special_effect:
            parts.append(self.special_effect)
        return ", ".join(parts) if parts else self.rarity

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "slot": self.slot,
            "rarity": self.rarity,
            "damage_bonus": self.damage_bonus,
            "defense_bonus": self.defense_bonus,
            "hp_bonus": self.hp_bonus,
            "heal_amount": self.heal_amount,
            "crit_bonus": self.crit_bonus,
            "life_on_hit": self.life_on_hit,
            "upgrade_level": self.upgrade_level,
            "special_effect": self.special_effect,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Item":
        return cls(
            name=data["name"],
            slot=data["slot"],
            rarity=data["rarity"],
            damage_bonus=data.get("damage_bonus", 0),
            defense_bonus=data.get("defense_bonus", 0),
            hp_bonus=data.get("hp_bonus", 0),
            heal_amount=data.get("heal_amount", 0),
            crit_bonus=data.get("crit_bonus", 0.0),
            life_on_hit=data.get("life_on_hit", 0),
            upgrade_level=data.get("upgrade_level", 0),
            special_effect=data.get("special_effect", ""),
        )


def generate_loot(level: int = 1, guaranteed_rare: bool = False) -> Item:
    """Generate a random weapon, armor, or potion scaled by dungeon/player level."""
    if not guaranteed_rare and random.random() < 0.30:
        return Item(
            name="Crimson Health Potion",
            slot="potion",
            rarity="Common",
            heal_amount=45 + level * 10,
        )

    if guaranteed_rare:
        rarity = "Rare"
    else:
        roll = random.random()
        if roll < 0.52:
            rarity = "Common"
        elif roll < 0.84:
            rarity = "Magic"
        elif roll < 0.96:
            rarity = "Rare"
        else:
            rarity = "Legendary"

    mult = {"Common": 1, "Magic": 2, "Rare": 3, "Legendary": 4}[rarity]
    crit_bonus = 0.08 if rarity == "Legendary" else (0.04 if rarity == "Rare" else 0.0)
    life_on_hit = (4 + level * 2) if rarity == "Legendary" else 0
    if random.random() < 0.55:
        prefix = random.choice(WEAPON_PREFIXES[rarity])
        base = random.choice(WEAPON_BASES)
        dmg = random.randint(3, 6) * mult + level * 2
        return Item(
            name=f"{prefix} {base}",
            slot="weapon",
            rarity=rarity,
            damage_bonus=dmg,
            crit_bonus=crit_bonus,
            life_on_hit=life_on_hit,
        )

    prefix = random.choice(ARMOR_PREFIXES[rarity])
    base = random.choice(ARMOR_BASES)
    defense = random.randint(2, 4) * mult + level
    hp = random.randint(10, 20) * mult + level * 5
    return Item(
        name=f"{prefix} {base}",
        slot="armor",
        rarity=rarity,
        defense_bonus=defense,
        hp_bonus=hp,
        crit_bonus=crit_bonus * 0.5,
    )


class Inventory:
    """Manages bag items, equipped weapon/armor, and potion count."""

    def __init__(self, capacity: int = 16) -> None:
        self.capacity = capacity
        self.items: List[Item] = [
            Item(
                name="Crimson Health Potion",
                slot="potion",
                rarity="Common",
                heal_amount=50,
            ),
            Item(
                name="Crimson Health Potion",
                slot="potion",
                rarity="Common",
                heal_amount=50,
            ),
        ]
        self.equipped: Dict[str, Optional[Item]] = {
            "weapon": None,
            "armor": None,
        }

    def add_item(self, item: Item) -> bool:
        """Add item to bag if space is available."""
        if len(self.items) >= self.capacity:
            return False
        self.items.append(item)
        return True

    def equip_item(self, index: int) -> Optional[Item]:
        """Equip weapon or armor at bag index, swapping any currently equipped item."""
        if index < 0 or index >= len(self.items):
            return None
        item = self.items[index]
        if item.slot not in ("weapon", "armor"):
            return None
        old = self.equipped[item.slot]
        self.equipped[item.slot] = item
        if old is not None:
            self.items[index] = old
        else:
            self.items.pop(index)
        return item

    def use_potion(self) -> Optional[Item]:
        """Consume the first potion in the bag and return it."""
        for idx, item in enumerate(self.items):
            if item.slot == "potion":
                return self.items.pop(idx)
        return None

    def potion_count(self) -> int:
        return sum(1 for item in self.items if item.slot == "potion")

    def discard_random_item(self) -> Optional[Item]:
        """Discard one randomly selected bag item."""
        if not self.items:
            return None
        index = random.randrange(len(self.items))
        return self.items.pop(index)

    def discard_item(self, index: int) -> Optional[Item]:
        """Discard a specific bag item by inventory index."""
        if index < 0 or index >= len(self.items):
            return None
        return self.items.pop(index)
