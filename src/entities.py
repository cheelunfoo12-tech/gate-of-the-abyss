"""Player, Enemy, Projectile, LootDrop, Particle, and FloatingText entities."""

from dataclasses import dataclass
import math
import random
from typing import List, Optional, Tuple

from src.classes import HERO_CLASSES, HeroClass
from src.config import (
    CRIT_MULTIPLIER,
    DASH_COOLDOWN,
    DASH_DURATION,
    DASH_SPEED,
    FIREBALL_COST,
    FIREBALL_DAMAGE_MULT,
    FIREBALL_SPEED,
    HP_REGEN_PER_SEC,
    MANA_REGEN_PER_SEC,
    MELEE_COOLDOWN,
    PLAYER_BASE_CRIT,
    PLAYER_BASE_DAMAGE,
    PLAYER_BASE_HP,
    PLAYER_BASE_MANA,
    PLAYER_SPEED,
)
from src.dungeon import Dungeon
from src.items import Inventory, Item, generate_loot


@dataclass
class Particle:
    """Short-lived visual spark or ember in world space."""

    wx: float
    wy: float
    vx: float
    vy: float
    color: Tuple[int, int, int]
    size: int = 3
    lifetime: float = 0.4
    age: float = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.wx += self.vx * dt
        self.wy += self.vy * dt
        return self.age < self.lifetime


@dataclass
class FloatingText:
    """Rising combat or XP text."""

    wx: float
    wy: float
    text: str
    color: Tuple[int, int, int]
    lifetime: float = 0.85
    age: float = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.wy -= 0.45 * dt
        return self.age < self.lifetime


@dataclass
class LootDrop:
    """Item dropped on the dungeon floor."""

    wx: float
    wy: float
    item: Item


@dataclass
class Projectile:
    """Fireball or enemy bolt."""

    wx: float
    wy: float
    vx: float
    vy: float
    damage: int
    from_player: bool = True
    color: Tuple[int, int, int] = (255, 130, 40)
    radius: float = 0.28
    lifetime: float = 1.6
    age: float = 0.0
    area_damage: bool = False

    def update(self, dt: float, dungeon: Dungeon) -> bool:
        self.age += dt
        if self.age >= self.lifetime:
            return False
        nx = self.wx + self.vx * dt
        ny = self.wy + self.vy * dt
        if not dungeon.is_walkable(nx, ny):
            return False
        self.wx = nx
        self.wy = ny
        return True


class Player:
    """Hero controlled by the player."""

    def __init__(self, wx: float, wy: float, hero_class: str = "Barbarian") -> None:
        self.wx = wx
        self.wy = wy
        self.hero_class = hero_class if hero_class in HERO_CLASSES else "Barbarian"
        self.gold = 0
        self.developer_mode = False
        self.developer_enemy_multiplier = 1
        self.level = 1
        self.xp = 0
        self.xp_to_next = 100
        self.base_max_hp = PLAYER_BASE_HP
        self.base_max_mana = PLAYER_BASE_MANA
        self.base_damage = PLAYER_BASE_DAMAGE
        self.base_defense = 2
        self.hp = float(self.base_max_hp)
        self.mana = float(self.base_max_mana)
        self.inventory = Inventory()
        self.facing_x = 1.0
        self.facing_y = 0.0
        self.melee_timer = 0.0
        self.fireball_timer = 0.0
        self.trap_timer = 0.0
        self.rage = 0.0
        self.slash_visual_timer = 0.0
        self.dash_timer = 0.0
        self.dash_cooldown_timer = 0.0
        self.dash_dir = (1.0, 0.0)
        self.hit_flash_timer = 0.0
        self.move_target: Optional[Tuple[float, float]] = None

    @property
    def class_info(self) -> HeroClass:
        return HERO_CLASSES[self.hero_class]

    @property
    def max_hp(self) -> int:
        armor = self.inventory.equipped["armor"]
        raw = self.base_max_hp + (armor.hp_bonus if armor else 0)
        return int(raw * self.class_info.hp_mult)

    @property
    def max_mana(self) -> int:
        return int(self.base_max_mana * self.class_info.mana_mult)

    @property
    def damage(self) -> int:
        weapon = self.inventory.equipped["weapon"]
        raw = self.base_damage + (weapon.damage_bonus if weapon else 0)
        return int(raw * self.class_info.dmg_mult)

    @property
    def defense(self) -> int:
        armor = self.inventory.equipped["armor"]
        return self.base_defense + (armor.defense_bonus if armor else 0)

    @property
    def crit_chance(self) -> float:
        weapon = self.inventory.equipped["weapon"]
        armor = self.inventory.equipped["armor"]
        return min(
            0.75,
            PLAYER_BASE_CRIT
            + self.class_info.crit_bonus
            + (weapon.crit_bonus if weapon else 0.0)
            + (armor.crit_bonus if armor else 0.0),
        )

    def change_class(self, new_class: str) -> bool:
        """Switch hero class mid-game while preserving level, XP, and gear."""
        if new_class not in HERO_CLASSES or new_class == self.hero_class:
            return False
        self.hero_class = new_class
        self.hp = min(float(self.max_hp), self.hp)
        self.mana = min(float(self.max_mana), self.mana)
        return True

    def upgrade_equipped_weapon(self) -> bool:
        """Spend gold to upgrade the currently equipped weapon."""
        weapon = self.inventory.equipped["weapon"]
        if weapon is None or not weapon.can_upgrade():
            return False
        cost = weapon.upgrade_cost()
        if self.gold < cost:
            return False
        if not self.developer_mode:
            self.gold -= cost
        return weapon.upgrade()

    def toggle_developer_mode(self) -> bool:
        """Toggle test cheats and equip an overpowered weapon when enabled."""
        self.developer_mode = not self.developer_mode
        self.developer_enemy_multiplier = 2 if self.developer_mode else 1
        if self.developer_mode:
            self.gold = max(self.gold, 999_999)
            self.hp = float(self.max_hp)
            self.mana = float(self.max_mana)
            self.inventory.equipped["weapon"] = Item(
                name="开发者测试巨剑",
                slot="weapon",
                rarity="Legendary",
                damage_bonus=999,
                crit_bonus=0.75,
                life_on_hit=999,
                special_effect="开发者测试武器",
            )
        return self.developer_mode

    @property
    def life_on_hit(self) -> int:
        weapon = self.inventory.equipped["weapon"]
        return weapon.life_on_hit if weapon else 0

    def roll_damage(self, multiplier: float = 1.0) -> Tuple[int, bool]:
        is_crit = random.random() < self.crit_chance
        dmg = self.damage * multiplier
        if is_crit:
            dmg *= CRIT_MULTIPLIER
        return max(1, int(dmg)), is_crit

    def trigger_dash(self, dx: float = 0.0, dy: float = 0.0) -> bool:
        if self.dash_cooldown_timer > 0.0 or self.dash_timer > 0.0:
            return False
        if dx == 0.0 and dy == 0.0:
            dx, dy = self.facing_x, self.facing_y
        length = math.hypot(dx, dy) or 1.0
        self.dash_dir = (dx / length, dy / length)
        self.dash_timer = DASH_DURATION
        self.dash_cooldown_timer = DASH_COOLDOWN
        self.move_target = None
        return True

    def update(self, dt: float, move_dx: float, move_dy: float, dungeon: Dungeon) -> None:
        self.melee_timer = max(0.0, self.melee_timer - dt)
        self.fireball_timer = max(0.0, self.fireball_timer - dt)
        self.trap_timer = max(0.0, self.trap_timer - dt)
        self.slash_visual_timer = max(0.0, self.slash_visual_timer - dt)
        self.dash_cooldown_timer = max(0.0, self.dash_cooldown_timer - dt)
        self.hit_flash_timer = max(0.0, self.hit_flash_timer - dt)

        if self.developer_mode:
            self.hp = float(self.max_hp)
            self.mana = float(self.max_mana)
        self.hp = min(float(self.max_hp), self.hp + HP_REGEN_PER_SEC * dt)
        self.mana = min(float(self.max_mana), self.mana + MANA_REGEN_PER_SEC * dt)

        if self.dash_timer > 0.0:
            self.dash_timer = max(0.0, self.dash_timer - dt)
            self._try_move(
                self.dash_dir[0] * DASH_SPEED * dt,
                self.dash_dir[1] * DASH_SPEED * dt,
                dungeon,
            )
            return

        if move_dx != 0.0 or move_dy != 0.0:
            self.move_target = None
            length = math.hypot(move_dx, move_dy)
            dx, dy = move_dx / length, move_dy / length
            self.facing_x, self.facing_y = dx, dy
            speed = PLAYER_SPEED * self.class_info.speed_mult
            self._try_move(dx * speed * dt, dy * speed * dt, dungeon)
        elif self.move_target is not None:
            tx, ty = self.move_target
            dx, dy = tx - self.wx, ty - self.wy
            dist = math.hypot(dx, dy)
            if dist < 0.15:
                self.move_target = None
            else:
                dx /= dist
                dy /= dist
                self.facing_x, self.facing_y = dx, dy
                speed = PLAYER_SPEED * self.class_info.speed_mult
                self._try_move(dx * speed * dt, dy * speed * dt, dungeon)

    def _try_move(self, step_x: float, step_y: float, dungeon: Dungeon) -> None:
        if dungeon.is_walkable(self.wx + step_x, self.wy):
            self.wx += step_x
        if dungeon.is_walkable(self.wx, self.wy + step_y):
            self.wy += step_y

    def take_damage(self, raw_damage: int) -> int:
        if self.developer_mode:
            self.hp = float(self.max_hp)
            return 0
        actual = max(1, raw_damage - self.defense // 2)
        self.hp = max(0.0, self.hp - actual)
        self.gain_rage(actual * 0.6)
        self.hit_flash_timer = 0.14
        return actual

    def gain_xp(self, amount: int) -> bool:
        self.xp += amount
        leveled = False
        while self.xp >= self.xp_to_next:
            self.xp -= self.xp_to_next
            self.level += 1
            self.xp_to_next = int(self.xp_to_next * 1.45)
            self.base_max_hp += 20
            self.base_max_mana += 10
            self.base_damage += 4
            self.base_defense += 1
            self.hp = float(self.max_hp)
            self.mana = float(self.max_mana)
            leveled = True
        return leveled

    def can_melee(self) -> bool:
        return self.melee_timer <= 0.0

    def trigger_melee(self) -> None:
        self.melee_timer = MELEE_COOLDOWN
        self.slash_visual_timer = 0.16

    def cast_fireball(self, target_wx: float, target_wy: float) -> Optional[Projectile]:
        if self.fireball_timer > 0.0 or (not self.developer_mode and self.mana < FIREBALL_COST):
            return None
        dx = target_wx - self.wx
        dy = target_wy - self.wy
        dist = math.hypot(dx, dy)
        if dist < 0.01:
            dx, dy = self.facing_x, self.facing_y
            dist = math.hypot(dx, dy) or 1.0
        dx /= dist
        dy /= dist
        self.facing_x, self.facing_y = dx, dy
        if not self.developer_mode:
            self.mana -= FIREBALL_COST
        else:
            self.mana = float(self.max_mana)
        self.fireball_timer = 0.55
        return Projectile(
            wx=self.wx,
            wy=self.wy,
            vx=dx * FIREBALL_SPEED,
            vy=dy * FIREBALL_SPEED,
            damage=int(self.damage * FIREBALL_DAMAGE_MULT),
            from_player=True,
        )

    def cast_class_skill(self, target_wx: float, target_wy: float) -> List[Projectile]:
        """Cast the selected hero's ranged skill, if its resource and cooldown allow."""
        if self.hero_class == "Arcanist":
            projectile = self.cast_fireball(target_wx, target_wy)
            return [projectile] if projectile is not None else []

        dx = target_wx - self.wx
        dy = target_wy - self.wy
        dist = math.hypot(dx, dy)
        if dist < 0.01:
            dx, dy = self.facing_x, self.facing_y
            dist = math.hypot(dx, dy) or 1.0
        dx /= dist
        dy /= dist
        self.facing_x, self.facing_y = dx, dy

        if self.hero_class == "Barbarian":
            if self.fireball_timer > 0.0 or self.rage < 35.0:
                return []
            self.rage -= 35.0
            self.fireball_timer = 0.8
            return [
                Projectile(
                    target_wx,
                    target_wy,
                    0.0,
                    0.0,
                    int(self.damage * 1.5),
                    color=(255, 105, 42),
                    radius=1.2,
                    lifetime=0.2,
                    area_damage=True,
                )
            ]

        if self.fireball_timer > 0.0 or (not self.developer_mode and self.mana < 8):
            return []
        if self.developer_mode:
            self.mana = float(self.max_mana)
        else:
            self.mana -= 8
        self.fireball_timer = 0.38
        spread = 0.075
        projectiles = []
        for angle in (-spread, spread):
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            vx = (dx * cos_a - dy * sin_a) * FIREBALL_SPEED * 1.35
            vy = (dx * sin_a + dy * cos_a) * FIREBALL_SPEED * 1.35
            projectiles.append(
                Projectile(
                    self.wx,
                    self.wy,
                    vx,
                    vy,
                    max(1, int(self.damage * 0.72)),
                    color=(160, 235, 150),
                    radius=0.16,
                )
            )
        return projectiles

    def place_trap(self, target_wx: float, target_wy: float) -> Optional[Projectile]:
        """Place a Demon Hunter trap that damages the first enemy entering its radius."""
        if self.hero_class != "Demon Hunter" or self.trap_timer > 0.0 or (not self.developer_mode and self.mana < 12):
            return None
        if self.developer_mode:
            self.mana = float(self.max_mana)
        else:
            self.mana -= 12
        self.trap_timer = 4.0
        return Projectile(
            target_wx,
            target_wy,
            0.0,
            0.0,
            max(1, int(self.damage * 1.4)),
            color=(90, 230, 120),
            radius=0.58,
            lifetime=6.0,
            area_damage=True,
        )

    def gain_rage(self, amount: float) -> None:
        if self.hero_class == "Barbarian":
            self.rage = min(100.0, self.rage + amount)

    def use_potion(self) -> int:
        if self.developer_mode:
            before = self.hp
            self.hp = float(self.max_hp)
            return int(self.hp - before)
        potion = self.inventory.use_potion()
        if potion is None:
            return 0
        before = self.hp
        self.hp = min(float(self.max_hp), self.hp + potion.heal_amount)
        return int(self.hp - before)


class Enemy:
    """Dungeon monster (Skeleton, Imp, or Boss)."""

    def __init__(
        self,
        wx: float,
        wy: float,
        kind: str = "skeleton",
        level: int = 1,
        boss_name: str = "The Butcher",
    ) -> None:
        self.wx = wx
        self.wy = wy
        self.kind = kind
        self.level = level
        if kind == "boss":
            self.name = boss_name
            self.max_hp = 260 + level * 80
            self.damage = 22 + level * 6
            self.speed = 2.2
            self.aggro_range = 9.0
            self.attack_range = 1.8
            self.attack_cooldown = 1.15
            if boss_name == "剧毒女皇·阿拉克涅":
                self.speed = 3.4
                self.attack_range = 4.5
            self.base_attack_cooldown = self.attack_cooldown
            self.base_speed = self.speed
            self.base_damage = self.damage
            self.xp_value = 180 + level * 35
            self.color = (195, 45, 55)
            self.size = 1.45
        elif kind == "imp":
            self.name = "Hell Imp"
            self.max_hp = 42 + level * 10
            self.damage = 10 + level * 2
            self.speed = 3.2
            self.aggro_range = 7.5
            self.attack_range = 4.5
            self.attack_cooldown = 1.6
            self.xp_value = 35
            self.color = (220, 95, 45)
            self.size = 0.8
        else:
            self.name = "Skeleton"
            self.max_hp = 58 + level * 12
            self.damage = 12 + level * 2
            self.speed = 2.3
            self.aggro_range = 6.5
            self.attack_range = 1.15
            self.attack_cooldown = 1.2
            self.xp_value = 30
            self.color = (205, 200, 185)
            self.size = 1.0

        self.hp = float(self.max_hp)
        self.attack_timer = random.uniform(0.2, 0.8)
        self.hit_flash_timer = 0.0

    def update(
        self,
        dt: float,
        player: Player,
        dungeon: Dungeon,
        projectiles: List[Projectile],
        floating_texts: List[FloatingText],
    ) -> None:
        self.attack_timer = max(0.0, self.attack_timer - dt)
        if self.kind == "boss":
            hp_ratio = self.hp / max(1.0, self.max_hp)
            if hp_ratio <= 0.20:
                self.attack_cooldown = self.base_attack_cooldown * 0.5
                self.speed = self.base_speed * 1.6
                self.damage = int(self.base_damage * 1.5)
            elif hp_ratio <= 0.60:
                self.attack_cooldown = self.base_attack_cooldown * 0.72
                self.speed = self.base_speed * 1.25
                self.damage = self.base_damage
        dx = player.wx - self.wx
        dy = player.wy - self.wy
        dist = math.hypot(dx, dy)
        if dist > self.aggro_range or dist < 0.01:
            return

        if dist > self.attack_range:
            nx = (dx / dist) * self.speed * dt
            ny = (dy / dist) * self.speed * dt
            if dungeon.is_walkable(self.wx + nx, self.wy):
                self.wx += nx
            if dungeon.is_walkable(self.wx, self.wy + ny):
                self.wy += ny
        elif self.attack_timer <= 0.0:
            self.attack_timer = self.attack_cooldown
            if self.kind == "imp" or (
                self.kind == "boss" and self.name in ("剧毒女皇·阿拉克涅", "毁灭领主·巴尔萨泽")
            ):
                projectiles.append(
                    Projectile(
                        wx=self.wx,
                        wy=self.wy,
                        vx=(dx / dist) * 7.5,
                        vy=(dy / dist) * 7.5,
                        damage=self.damage,
                        from_player=False,
                        color=(95, 220, 80) if self.name == "剧毒女皇·阿拉克涅" else (255, 80, 120),
                        radius=0.28 if self.kind == "boss" else 0.22,
                    )
                )
                if self.kind == "boss" and self.hp / self.max_hp <= 0.60:
                    for index in range(10):
                        angle = math.tau * index / 10 + self.attack_timer
                        projectiles.append(
                            Projectile(
                                wx=self.wx,
                                wy=self.wy,
                                vx=math.cos(angle) * 4.5,
                                vy=math.sin(angle) * 4.5,
                                damage=max(8, self.damage // 2),
                                from_player=False,
                                color=(255, 65, 50),
                                radius=0.25,
                            )
                        )
            elif self.kind == "boss" and self.name == "熔岩泰坦·赫菲斯托斯":
                if self.hp / self.max_hp <= 0.70:
                    for index in range(12):
                        angle = math.tau * index / 12
                        projectiles.append(
                            Projectile(
                                wx=self.wx,
                                wy=self.wy,
                                vx=math.cos(angle) * 5.0,
                                vy=math.sin(angle) * 5.0,
                                damage=self.damage,
                                from_player=False,
                                color=(255, 105, 35),
                                radius=0.3,
                            )
                        )
                else:
                    projectiles.append(
                        Projectile(
                            wx=self.wx,
                            wy=self.wy,
                            vx=(dx / dist) * 9.0,
                            vy=(dy / dist) * 9.0,
                            damage=self.damage,
                            from_player=False,
                            color=(255, 105, 35),
                            radius=0.42,
                        )
                    )
            elif self.kind == "boss" and self.name == "堕落大主教·马修":
                for index in range(8):
                    angle = math.tau * index / 8
                    projectiles.append(
                        Projectile(
                            wx=self.wx,
                            wy=self.wy,
                            vx=math.cos(angle) * 5.2,
                            vy=math.sin(angle) * 5.2,
                            damage=max(6, self.damage // 2),
                            from_player=False,
                            color=(155, 75, 220),
                            radius=0.23,
                        )
                    )
            else:
                dealt = player.take_damage(self.damage)
                floating_texts.append(
                    FloatingText(player.wx, player.wy - 0.3, f"-{dealt}", (235, 65, 65))
                )

    def maybe_drop_loot(self) -> Optional[LootDrop]:
        if self.kind == "boss":
            return LootDrop(self.wx, self.wy, generate_loot(self.level, guaranteed_rare=True))
        if random.random() < 0.42:
            return LootDrop(self.wx, self.wy, generate_loot(self.level))
        return None
