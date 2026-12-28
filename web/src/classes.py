"""Playable warrior/hero classes and mid-game class-change definitions."""

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class HeroClass:
    """Defines class stat multipliers, visual accent, and lore."""

    name: str
    title: str
    hp_mult: float
    mana_mult: float
    dmg_mult: float
    speed_mult: float
    crit_bonus: float
    cloak_color: Tuple[int, int, int]
    lore: str


HERO_CLASSES: Dict[str, HeroClass] = {
    "Barbarian": HeroClass(
        name="野蛮人",
        title="怒火与钢铁",
        hp_mult=1.30,
        mana_mult=0.85,
        dmg_mult=1.20,
        speed_mult=1.00,
        crit_bonus=0.0,
        cloak_color=(140, 32, 38),
        lore="高生命与近战爆发；攻击和受伤积累怒气。",
    ),
    "Arcanist": HeroClass(
        name="秘术师",
        title="冰火雷三相",
        hp_mult=0.85,
        mana_mult=1.45,
        dmg_mult=1.25,
        speed_mult=1.00,
        crit_bonus=0.05,
        cloak_color=(42, 82, 165),
        lore="法力充沛，驾驭元素远程轰击；瞬移避险。",
    ),
    "Demon Hunter": HeroClass(
        name="猎魔人",
        title="双弩与陷阱",
        hp_mult=0.95,
        mana_mult=1.00,
        dmg_mult=1.05,
        speed_mult=1.18,
        crit_bonus=0.15,
        cloak_color=(36, 115, 72),
        lore="高机动双弩射击，以陷阱控制战场。",
    ),
}

CLASS_ORDER = ("Barbarian", "Arcanist", "Demon Hunter")
