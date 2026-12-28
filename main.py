"""Main entry point and game loop for Gate of the Abyss."""

import math
import random
import sys
import asyncio
from collections import deque
from typing import List, Tuple
import pygame

from src.audio import SoundManager
from src.campaign import ACTS, Campaign, CampaignLine
from src.classes import CLASS_ORDER, HERO_CLASSES
from src.config import (
    COLOR_BG,
    COLOR_FLOOR_BORDER,
    COLOR_FLOOR_DARK,
    COLOR_FLOOR_LIGHT,
    COLOR_PILLAR,
    COLOR_PORTAL_LOCKED,
    COLOR_PORTAL_OPEN,
    COLOR_WALL_LEFT,
    COLOR_WALL_RIGHT,
    COLOR_WALL_TOP,
    FPS,
    MELEE_RANGE,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TILE_H,
    TILE_W,
    TITLE,
    WALL_HEIGHT,
)
from src.dungeon import Dungeon, TILE_FLOOR, TILE_PILLAR, TILE_PORTAL, TILE_WALL
from src.entities import Enemy, FloatingText, LootDrop, Particle, Player, Projectile
from src.iso import depth_key, screen_to_world, world_to_screen
from src.items import Item
from src.save import load_player, save_game_exists, save_player
from src.sprites import draw_enemy_sprite, draw_loot_drop, draw_player_sprite
from src.story import StoryBanner
from src.ui import GameUI


def find_path_step(dungeon: Dungeon, start: Tuple[float, float], target: Tuple[float, float]) -> Tuple[float, float] | None:
    """BFS one-step path around walls and other blocked dungeon tiles."""
    start_tile = (int(math.floor(start[0])), int(math.floor(start[1])))
    target_tile = (int(math.floor(target[0])), int(math.floor(target[1])))
    if start_tile == target_tile:
        return None

    queue = deque([start_tile])
    came_from = {start_tile: None}
    target_reached = target_tile if dungeon.is_walkable(target[0], target[1]) else None
    if target_reached is None:
        target_reached = min(
            (
                (tx, ty)
                for ty in range(dungeon.height)
                for tx in range(dungeon.width)
                if dungeon.is_walkable(tx + 0.5, ty + 0.5)
            ),
            key=lambda tile: math.hypot(tile[0] - target_tile[0], tile[1] - target_tile[1]),
            default=None,
        )
    if target_reached is None:
        return None

    while queue:
        current = queue.popleft()
        if current == target_reached:
            break
        cx, cy = current
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1),
                       (cx + 1, cy + 1), (cx - 1, cy - 1), (cx + 1, cy - 1), (cx - 1, cy + 1)):
            if (nx, ny) in came_from:
                continue
            if dungeon.is_walkable(nx + 0.5, ny + 0.5):
                came_from[(nx, ny)] = current
                queue.append((nx, ny))

    if target_reached not in came_from:
        return None
    step = target_reached
    while came_from[step] != start_tile:
        previous = came_from.get(step)
        if previous is None:
            return None
        step = previous
    return (step[0] + 0.5, step[1] + 0.5)


def spawn_enemies(dungeon: Dungeon, act_number: int, enemy_multiplier: int = 1) -> List[Enemy]:
    """Populate non-boss rooms with enemies scaled to the current act."""
    enemies: List[Enemy] = []
    for room in dungeon.rooms[1:-1]:
        count = random.randint(2, 4) * enemy_multiplier
        for _ in range(count):
            ex = random.uniform(room.x + 1, room.x + room.w - 1)
            ey = random.uniform(room.y + 1, room.y + room.h - 1)
            if dungeon.is_walkable(ex, ey):
                kind = "imp" if random.random() < 0.35 else "skeleton"
                enemies.append(Enemy(ex, ey, kind=kind, level=act_number))
    return enemies


def spawn_wave_enemies(dungeon: Dungeon, act_number: int, wave: int, enemy_multiplier: int = 1) -> List[Enemy]:
    """Spawn an encounter with enemies spread around the entrance room."""
    enemies: List[Enemy] = []
    sx, sy = dungeon.spawn_pos
    room = dungeon.rooms[0]
    candidates = [
        (tx + 0.5, ty + 0.5)
        for ty in range(room.y, room.y + room.h)
        for tx in range(room.x, room.x + room.w)
        if dungeon.is_walkable(tx + 0.5, ty + 0.5)
        and 1.0 <= math.hypot(tx + 0.5 - sx, ty + 0.5 - sy) <= 4.0
    ]
    random.shuffle(candidates)
    count = (3 + wave) * enemy_multiplier
    positions: List[Tuple[float, float]] = []
    for index in range(count):
        angle = math.tau * index / count
        target = (sx + math.cos(angle) * 2.2, sy + math.sin(angle) * 2.2)
        available = [
            point
            for point in candidates
            if all(math.hypot(point[0] - x, point[1] - y) >= 1.0 for x, y in positions)
        ]
        if not available:
            available = [point for point in candidates if point not in positions]
        if not available:
            break
        position = min(available, key=lambda point: math.hypot(point[0] - target[0], point[1] - target[1]))
        positions.append(position)

    for index, (ex, ey) in enumerate(positions):
        kind = "imp" if index % 3 == 0 else "skeleton"
        enemies.append(Enemy(ex, ey, kind=kind, level=act_number + wave - 1))
    return enemies


def create_boss(dungeon: Dungeon, campaign: Campaign) -> Enemy:
    bx, by = dungeon.boss_pos
    return Enemy(
        bx,
        by,
        kind="boss",
        level=campaign.act_number,
        boss_name=campaign.act.boss_name,
    )


def draw_iso_diamond(
    surface: pygame.Surface,
    sx: float,
    sy: float,
    fill: Tuple[int, int, int],
    border: Tuple[int, int, int],
) -> None:
    pts = [
        (sx, sy),
        (sx + TILE_W * 0.5, sy + TILE_H * 0.5),
        (sx, sy + TILE_H),
        (sx - TILE_W * 0.5, sy + TILE_H * 0.5),
    ]
    pygame.draw.polygon(surface, fill, pts)
    pygame.draw.polygon(surface, border, pts, 1)


def draw_iso_block(
    surface: pygame.Surface,
    sx: float,
    sy: float,
    height: int,
    top_col: Tuple[int, int, int],
    left_col: Tuple[int, int, int],
    right_col: Tuple[int, int, int],
) -> None:
    hw, hh = TILE_W * 0.5, TILE_H * 0.5
    top = [(sx, sy - height), (sx + hw, sy + hh - height), (sx, sy + TILE_H - height), (sx - hw, sy + hh - height)]
    left = [(sx - hw, sy + hh - height), (sx, sy + TILE_H - height), (sx, sy + TILE_H), (sx - hw, sy + hh)]
    right = [(sx + hw, sy + hh - height), (sx, sy + TILE_H - height), (sx, sy + TILE_H), (sx + hw, sy + hh)]
    pygame.draw.polygon(surface, left_col, left)
    pygame.draw.polygon(surface, right_col, right)
    pygame.draw.polygon(surface, top_col, top)


def voxel_color(seed: int, base: Tuple[int, int, int], variation: int) -> Tuple[int, int, int]:
    """Create deterministic, blocky color variation for Minecraft-style terrain."""
    delta = ((seed * 37) % (variation * 2 + 1)) - variation
    return tuple(max(0, min(255, channel + delta)) for channel in base)


def draw_voxel_floor(
    surface: pygame.Surface,
    sx: float,
    sy: float,
    tx: int,
    ty: int,
) -> None:
    """Draw a thick, textured grass/stone block rather than a flat diamond."""
    hw, hh = TILE_W * 0.5, TILE_H * 0.5
    block_height = 10
    top = [
        (sx, sy - block_height),
        (sx + hw, sy + hh - block_height),
        (sx, sy + TILE_H - block_height),
        (sx - hw, sy + hh - block_height),
    ]
    left = [
        (sx - hw, sy + hh - block_height),
        (sx, sy + TILE_H - block_height),
        (sx, sy + TILE_H),
        (sx - hw, sy + hh),
    ]
    right = [
        (sx + hw, sy + hh - block_height),
        (sx, sy + TILE_H - block_height),
        (sx, sy + TILE_H),
        (sx + hw, sy + hh),
    ]
    pygame.draw.polygon(surface, (70, 78, 62), left)
    pygame.draw.polygon(surface, (55, 63, 52), right)

    base = (91, 116, 68) if (tx + ty) % 2 == 0 else (82, 107, 63)
    pygame.draw.polygon(surface, base, top)
    pygame.draw.polygon(surface, (48, 58, 44), top, 1)

    seed = tx * 73856093 ^ ty * 19349663
    for i in range(5):
        px = sx + ((seed >> (i * 3)) % 29) - 14
        py = sy - block_height + ((seed >> (i * 5)) % 14) + 4
        color = voxel_color(seed + i, base, 12)
        pygame.draw.rect(surface, color, (int(px), int(py), 3, 2))


def draw_voxel_block(
    surface: pygame.Surface,
    sx: float,
    sy: float,
    height: int,
    tx: int,
    ty: int,
    pillar: bool = False,
) -> None:
    """Draw a Minecraft-inspired stone/soil block with visible seams."""
    hw, hh = TILE_W * 0.5, TILE_H * 0.5
    top = [
        (sx, sy - height),
        (sx + hw, sy + hh - height),
        (sx, sy + TILE_H - height),
        (sx - hw, sy + hh - height),
    ]
    left = [
        (sx - hw, sy + hh - height),
        (sx, sy + TILE_H - height),
        (sx, sy + TILE_H),
        (sx - hw, sy + hh),
    ]
    right = [
        (sx + hw, sy + hh - height),
        (sx, sy + TILE_H - height),
        (sx, sy + TILE_H),
        (sx + hw, sy + hh),
    ]
    top_col = (112, 108, 91) if pillar else (105, 102, 88)
    left_col = (75, 73, 64) if pillar else (82, 79, 70)
    right_col = (58, 57, 51) if pillar else (64, 62, 55)
    pygame.draw.polygon(surface, left_col, left)
    pygame.draw.polygon(surface, right_col, right)
    pygame.draw.polygon(surface, top_col, top)

    seed = tx * 73856093 ^ ty * 19349663
    for i in range(7):
        px = sx + ((seed >> (i * 2)) % 45) - 22
        py = sy - height + 8 + ((seed >> (i * 3)) % max(8, height - 12))
        col = voxel_color(seed + i, top_col if py < sy - height + 16 else right_col, 9)
        pygame.draw.rect(surface, col, (int(px), int(py), 4, 3))

    pygame.draw.polygon(surface, (42, 41, 38), top, 2)
    pygame.draw.line(surface, (45, 44, 40), (sx - hw, sy + hh), (sx, sy + TILE_H), 1)
    pygame.draw.line(surface, (45, 44, 40), (sx + hw, sy + hh), (sx, sy + TILE_H), 1)


def spawn_hit_particles(
    particles: List[Particle],
    wx: float,
    wy: float,
    color: Tuple[int, int, int],
    count: int = 8,
) -> None:
    for _ in range(count):
        ang = random.uniform(0, math.tau)
        spd = random.uniform(1.5, 4.5)
        particles.append(
            Particle(wx, wy, math.cos(ang) * spd, math.sin(ang) * spd, color, size=3, lifetime=0.32)
        )


def perform_melee(
    player: Player,
    enemies: List[Enemy],
    loot_drops: List[LootDrop],
    floating_texts: List[FloatingText],
    particles: List[Particle],
    dungeon: Dungeon,
    sfx: SoundManager,
) -> None:
    if not player.can_melee():
        return
    player.trigger_melee()
    sfx.play("slash")
    for enemy in list(enemies):
        dist = math.hypot(enemy.wx - player.wx, enemy.wy - player.wy)
        if dist <= MELEE_RANGE + (0.4 if enemy.kind == "boss" else 0.0):
            dmg, is_crit = player.roll_damage(1.0)
            player.gain_rage(12.0)
            enemy.hp -= dmg
            enemy.hit_flash_timer = 0.12
            if player.life_on_hit > 0:
                player.hp = min(float(player.max_hp), player.hp + player.life_on_hit)
            txt = f"{dmg}!" if is_crit else f"{dmg}"
            col = (255, 195, 45) if is_crit else (255, 230, 120)
            floating_texts.append(FloatingText(enemy.wx, enemy.wy - 0.3, txt, col))
            spawn_hit_particles(particles, enemy.wx, enemy.wy, (220, 45, 45), count=10 if is_crit else 6)
            sfx.play("hit")
            if enemy.hp <= 0:
                enemies.remove(enemy)
                gold_gain = 100 if enemy.kind == "boss" else random.randint(12, 24)
                player.gold += gold_gain
                if player.gain_xp(enemy.xp_value):
                    floating_texts.append(FloatingText(player.wx, player.wy - 0.7, "LEVEL UP!", (255, 215, 60)))
                    spawn_hit_particles(particles, player.wx, player.wy, (255, 215, 60), count=18)
                    sfx.play("level_up")
                drop = enemy.maybe_drop_loot()
                if drop:
                    loot_drops.append(drop)
                if enemy.kind == "boss":
                    dungeon.portal_unlocked = True


async def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption(TITLE)
    clock = pygame.time.Clock()
    ui = GameUI()
    sfx = SoundManager()

    state = "MENU"
    selected_class = "Barbarian"
    menu_choice = "continue" if save_game_exists() else "new"
    class_key_bindings = dict(
        zip((pygame.K_1, pygame.K_2, pygame.K_3), CLASS_ORDER)
    )
    campaign = Campaign()
    dungeon = Dungeon()
    player = Player(*dungeon.spawn_pos, hero_class=selected_class)
    enemies: List[Enemy] = []
    projectiles: List[Projectile] = []
    loot_drops: List[LootDrop] = []
    floating_texts: List[FloatingText] = []
    particles: List[Particle] = []
    story_banner: StoryBanner | None = None
    boss_taunted = False
    time_sec = 0.0
    voxel_style = False
    town_weapon_offer = Item(
        name="镇上锻造剑",
        slot="weapon",
        rarity="Magic",
        damage_bonus=12,
        crit_bonus=0.04,
    )
    hired_assistants: List[dict] = []
    developer_panel_open = False
    developer_selected_act = 1

    def load_campaign_act() -> None:
        nonlocal dungeon, enemies, boss_taunted
        dungeon = Dungeon()
        player.wx, player.wy = dungeon.spawn_pos
        player.hp = float(player.max_hp)
        player.mana = float(player.max_mana)
        enemy_multiplier = player.developer_enemy_multiplier
        enemies = (
            spawn_enemies(dungeon, campaign.act_number, enemy_multiplier)
            if campaign.act_number in (2, 3)
            else []
        )
        if campaign.act_number == 4:
            enemies = spawn_wave_enemies(dungeon, campaign.act_number, 1, enemy_multiplier)
        elif campaign.act_number >= 5:
            enemies = spawn_enemies(dungeon, campaign.act_number, enemy_multiplier)
            sync_boss_spawn()
        boss_taunted = False

    def reset_game() -> None:
        nonlocal campaign, dungeon, player, enemies, projectiles, loot_drops, floating_texts, particles, story_banner, state
        hired_assistants.clear()
        campaign = Campaign()
        dungeon = Dungeon()
        player = Player(*dungeon.spawn_pos, hero_class=selected_class)
        enemies = []
        projectiles.clear()
        loot_drops.clear()
        floating_texts.clear()
        particles.clear()
        ui.show_inventory = False
        ui.show_class_panel = False
        story_banner = StoryBanner(campaign.initial_line().banner, duration=6.0)
        state = "PLAYING"

    def sync_boss_spawn() -> None:
        nonlocal boss_taunted, story_banner
        if campaign.boss_unlocked and not campaign.boss_spawned:
            enemies.append(create_boss(dungeon, campaign))
            campaign.boss_spawned = True
            boss_taunted = False

    def show_line(line: CampaignLine) -> None:
        nonlocal story_banner
        story_banner = StoryBanner(line.banner, duration=5.5)

    def continue_game() -> None:
        nonlocal campaign, dungeon, enemies, story_banner, state
        campaign = Campaign()
        if not load_player(player, campaign):
            reset_game()
            return
        saved_x, saved_y = player.wx, player.wy
        dungeon = Dungeon()
        player.hp = float(player.max_hp)
        player.mana = float(player.max_mana)
        enemies = []
        load_campaign_act()
        if dungeon.is_walkable(saved_x, saved_y):
            player.wx, player.wy = saved_x, saved_y
        hired_assistants.clear()
        story_banner = StoryBanner(campaign.initial_line().banner, duration=6.0)
        state = "PLAYING"

    def interact_campaign() -> None:
        nonlocal enemies, state
        markers = campaign.markers(dungeon)
        if not markers:
            floating_texts.append(
                FloatingText(player.wx, player.wy - 0.4, "当前没有可用交互，请先完成当前目标", (255, 215, 60))
            )
            return
        marker = min(markers, key=lambda m: math.hypot(m[2] - player.wx, m[3] - player.wy))
        marker_distance = math.hypot(marker[2] - player.wx, marker[3] - player.wy)
        if marker_distance > 1.5:
            floating_texts.append(
                FloatingText(player.wx, player.wy - 0.4, f"靠近「{marker[1]}」标记后按 E", (255, 215, 60))
            )
            return
        line = campaign.interact(marker[0])
        if line is None:
            return
        show_line(line)
        if marker[0] == "smith" and campaign.act_number == 1:
            enemies = spawn_wave_enemies(
                dungeon,
                campaign.act_number,
                1,
                player.developer_enemy_multiplier,
            )
        if marker[0].startswith("crystal_") and len(campaign.crystals_collected) == 3:
            loot_drops.append(LootDrop(player.wx, player.wy, campaign.reward_item(player.hero_class)))
        sync_boss_spawn()
        if marker[0] == "seal" and campaign.door_sealed:
            state = "VICTORY"

    def enter_town() -> None:
        nonlocal state, town_weapon_offer
        level = campaign.act_number
        rarity = "Rare" if level >= 7 else ("Magic" if level >= 3 else "Common")
        town_weapon_offer = Item(
            name=f"{campaign.act.region.split('与')[0]}锻造武器",
            slot="weapon",
            rarity=rarity,
            damage_bonus=8 + level * 3,
            crit_bonus=0.04 + level * 0.004,
        )
        player.hp = float(player.max_hp)
        player.mana = float(player.max_mana)
        ui.show_inventory = False
        ui.show_class_panel = False
        state = "TOWN"

    def hire_assistant(hero_class: str) -> None:
        cost = 180
        if hero_class == player.hero_class:
            floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "不能雇佣与玩家相同职业", (255, 100, 100)))
            return
        if len(hired_assistants) >= 2:
            floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "最多雇佣两名助手", (255, 100, 100)))
            return
        if any(assistant["class"] == hero_class for assistant in hired_assistants):
            floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "该助手已在队伍中", (255, 100, 100)))
            return
        if player.gold < cost:
            floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "金币不足", (255, 100, 100)))
            return
        if not player.developer_mode:
            player.gold -= cost
        index = len(hired_assistants)
        hired_assistants.append({
            "class": hero_class,
            "wx": player.wx + 0.8 + index,
            "wy": player.wy + 0.8,
            "hp": 160,
            "max_hp": 160,
            "cooldown": 0.0,
            "hit_timer": 0.0,
            "path_timer": 0.0,
            "path_step": None,
            "stuck_timer": 0.0,
            "stuck_x": player.wx + 0.8 + index,
            "stuck_y": player.wy + 0.8,
        })
        sfx.play("level_up")
        floating_texts.append(FloatingText(player.wx, player.wy - 0.4, f"已聘请{HERO_CLASSES[hero_class].name}", (180, 220, 150)))

    def buy_potion() -> None:
        cost = 50
        if player.gold < cost:
            floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "金币不足", (255, 100, 100)))
            return
        potion = Item(
            name="镇上治疗药水",
            slot="potion",
            rarity="Common",
            heal_amount=75 + campaign.act_number * 10,
        )
        if not player.inventory.add_item(potion):
            floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "背包已满", (255, 100, 100)))
            return
        if not player.developer_mode:
            player.gold -= cost
        floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "已购买恢复药", (100, 230, 130)))

    def buy_town_weapon() -> None:
        cost = 120 + campaign.act_number * 30
        if player.gold < cost:
            floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "金币不足", (255, 100, 100)))
            return
        from copy import deepcopy
        if not player.inventory.add_item(deepcopy(town_weapon_offer)):
            floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "背包已满", (255, 100, 100)))
            return
        if not player.developer_mode:
            player.gold -= cost
        floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "武器已购买", (255, 210, 60)))

    def sell_town_gear() -> None:
        weapon = player.inventory.equipped["weapon"]
        armor = player.inventory.equipped["armor"]
        if weapon is not None:
            player.inventory.equipped["weapon"] = None
            payout = 50 + weapon.upgrade_level * 35 + weapon.damage_bonus * 2
        elif armor is not None:
            player.inventory.equipped["armor"] = None
            payout = 45 + armor.hp_bonus + armor.defense_bonus * 3
        else:
            sold_index = next(
                (
                    index
                    for index, item in enumerate(player.inventory.items)
                    if item.slot in ("weapon", "armor")
                ),
                None,
            )
            if sold_index is None:
                floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "没有可出售装备", (255, 100, 100)))
                return
            item = player.inventory.items.pop(sold_index)
            payout = 40 + item.damage_bonus * 2 + item.defense_bonus * 3 + item.hp_bonus
        player.gold += payout
        floating_texts.append(FloatingText(player.wx, player.wy - 0.4, f"出售获得 {payout} 金币", (220, 170, 110)))

    def handle_town_action(action: str) -> None:
        nonlocal enemies, dungeon, loot_drops, state, story_banner
        if action == "buy_weapon":
            buy_town_weapon()
        elif action == "buy_potion":
            buy_potion()
        elif action == "sell":
            sell_town_gear()
        elif action == "hire_barbarian":
            hire_assistant("Barbarian")
        elif action == "hire_arcanist":
            hire_assistant("Arcanist")
        elif action == "hire_hunter":
            hire_assistant("Demon Hunter")
        elif action == "dismiss_assistant":
            if hired_assistants:
                dismissed = hired_assistants.pop()
                floating_texts.append(FloatingText(player.wx, player.wy - 0.4, f"已解雇{HERO_CLASSES[dismissed['class']].name}", (200, 180, 150)))
            else:
                floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "当前没有助手", (255, 100, 100)))
        elif action == "upgrade":
            if player.upgrade_equipped_weapon():
                sfx.play("level_up")
                floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "武器强化成功", (255, 210, 60)))
            else:
                floating_texts.append(FloatingText(player.wx, player.wy - 0.4, "金币不足或武器已满级", (255, 100, 100)))
        elif action in ("leave", "leave_town"):
            if campaign.act_number < len(ACTS):
                campaign.advance_act()
                load_campaign_act()
                loot_drops = []
                story_banner = StoryBanner(campaign.initial_line().banner, duration=6.0)
                state = "PLAYING"
            elif campaign.door_sealed:
                state = "VICTORY"
            else:
                dungeon.portal_unlocked = True
                player.wx, player.wy = dungeon.spawn_pos
                state = "PLAYING"

    def toggle_developer_tools() -> None:
        nonlocal developer_panel_open, developer_selected_act
        enabled = player.toggle_developer_mode()
        if enabled:
            developer_selected_act = campaign.act_number
            developer_panel_open = True
        else:
            developer_panel_open = False
        message = (
            "开发者模式已开启：无限生命/法力/金币/药水，敌人数量 2x"
            if enabled
            else "开发者模式已关闭"
        )
        floating_texts.append(FloatingText(player.wx, player.wy - 0.6, message, (120, 220, 255)))

    def jump_to_developer_act() -> None:
        nonlocal campaign, dungeon, enemies, story_banner, state, developer_panel_open
        campaign = Campaign(developer_selected_act)
        load_campaign_act()
        projectiles.clear()
        loot_drops.clear()
        particles.clear()
        hired_assistants.clear()
        story_banner = StoryBanner(campaign.initial_line().banner, duration=6.0)
        developer_panel_open = False
        state = "PLAYING"

    running = True
    while running:
        dt = min(0.05, clock.tick(FPS) / 1000.0)
        await asyncio.sleep(0)
        time_sec += dt
        cam_x, cam_y = world_to_screen(player.wx, player.wy, 0.0, 0.0)
        cam_x -= SCREEN_WIDTH * 0.5
        cam_y -= SCREEN_HEIGHT * 0.45

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F10 and state in ("PLAYING", "TOWN"):
                    toggle_developer_tools()
                elif developer_panel_open:
                    if event.key == pygame.K_ESCAPE:
                        developer_panel_open = False
                    elif event.key in (pygame.K_LEFT, pygame.K_DOWN, pygame.K_PAGEUP):
                        developer_selected_act = max(
                            1,
                            developer_selected_act - (5 if event.key == pygame.K_PAGEUP else 1),
                        )
                    elif event.key in (pygame.K_RIGHT, pygame.K_UP, pygame.K_PAGEDOWN):
                        developer_selected_act = min(
                            len(ACTS),
                            developer_selected_act + (5 if event.key == pygame.K_PAGEDOWN else 1),
                        )
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        jump_to_developer_act()
                elif state == "MENU":
                    if event.key in (pygame.K_n, pygame.K_1):
                        if event.key == pygame.K_n:
                            menu_choice = "new"
                        else:
                            selected_class = "Barbarian"
                            menu_choice = "new"
                    elif event.key in (pygame.K_c, pygame.K_2) and save_game_exists():
                        if event.key == pygame.K_c:
                            menu_choice = "continue"
                        else:
                            selected_class = "Arcanist"
                            menu_choice = "new"
                    elif event.key == pygame.K_3:
                        selected_class = "Demon Hunter"
                        menu_choice = "new"
                    elif event.key in class_key_bindings:
                        selected_class = class_key_bindings[event.key]
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        if menu_choice == "continue" and save_game_exists():
                            continue_game()
                        else:
                            reset_game()
                elif state in ("GAME_OVER", "VICTORY") and event.key == pygame.K_r:
                    reset_game()
                elif state == "TOWN":
                    if event.key in (pygame.K_e, pygame.K_RETURN):
                        handle_town_action("leave")
                    elif event.key == pygame.K_b:
                        handle_town_action("buy_weapon")
                    elif event.key == pygame.K_p:
                        handle_town_action("buy_potion")
                    elif event.key == pygame.K_u:
                        handle_town_action("upgrade")
                    elif event.key == pygame.K_s:
                        handle_town_action("sell")
                    elif event.key == pygame.K_1:
                        handle_town_action("hire_barbarian")
                    elif event.key == pygame.K_2:
                        handle_town_action("hire_arcanist")
                    elif event.key == pygame.K_3:
                        handle_town_action("hire_hunter")
                    elif event.key == pygame.K_x:
                        handle_town_action("dismiss_assistant")
                elif state == "PLAYING":
                    if event.key == pygame.K_ESCAPE:
                        state = "PAUSED"
                    elif event.key == pygame.K_i:
                        ui.show_inventory = not ui.show_inventory
                        ui.show_class_panel = False
                    elif ui.show_inventory and event.key == pygame.K_d:
                        discarded = player.inventory.discard_random_item()
                        if discarded is not None:
                            drop_x, drop_y = player.wx, player.wy
                            for distance in (1.0, 1.25, 0.75):
                                angle = random.uniform(0.0, math.tau)
                                candidate_x = player.wx + math.cos(angle) * distance
                                candidate_y = player.wy + math.sin(angle) * distance
                                if dungeon.is_walkable(candidate_x, candidate_y):
                                    drop_x, drop_y = candidate_x, candidate_y
                                    break
                            loot_drops.append(
                                LootDrop(
                                    drop_x,
                                    drop_y,
                                    discarded,
                                )
                            )
                            floating_texts.append(
                                FloatingText(player.wx, player.wy - 0.6, f"抛弃：{discarded.display_name}", (255, 170, 130))
                            )
                        else:
                            floating_texts.append(FloatingText(player.wx, player.wy - 0.6, "背包已空", (255, 170, 130)))
                    elif event.key == pygame.K_c:
                        ui.show_class_panel = not ui.show_class_panel
                        ui.show_inventory = False
                    elif event.key == pygame.K_e:
                        interact_campaign()
                    elif event.key == pygame.K_v:
                        voxel_style = not voxel_style
                        floating_texts.append(
                            FloatingText(
                                player.wx,
                                player.wy - 0.6,
                                "方块地形视角" if voxel_style else "暗黑地牢视角",
                                (180, 220, 150) if voxel_style else (210, 200, 180),
                            )
                        )
                    elif ui.show_class_panel and event.key in class_key_bindings:
                        if player.change_class(class_key_bindings[event.key]):
                            sfx.play("level_up")
                            floating_texts.append(FloatingText(player.wx, player.wy - 0.6, f"职业：{player.class_info.name}", (255, 215, 60)))
                        ui.show_class_panel = False
                    elif event.key == pygame.K_m:
                        sfx.toggle_mute()
                    elif event.key == pygame.K_F5:
                        save_player(player, campaign)
                        floating_texts.append(FloatingText(player.wx, player.wy - 0.6, "SAVED", (120, 220, 255)))
                    elif event.key == pygame.K_F9:
                        if load_player(player, campaign):
                            floating_texts.append(FloatingText(player.wx, player.wy - 0.6, "LOADED", (120, 220, 255)))
                    elif event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                        keys = pygame.key.get_pressed()
                        mdx = (keys[pygame.K_d] - keys[pygame.K_a]) + (keys[pygame.K_s] - keys[pygame.K_w])
                        mdy = (keys[pygame.K_s] - keys[pygame.K_w]) - (keys[pygame.K_d] - keys[pygame.K_a])
                        if player.trigger_dash(float(mdx), float(mdy)):
                            sfx.play("dash")
                    elif event.key == pygame.K_1:
                        healed = player.use_potion()
                        if healed > 0:
                            sfx.play("potion")
                            floating_texts.append(FloatingText(player.wx, player.wy - 0.3, f"+{healed}", (80, 235, 110)))
                    elif event.key == pygame.K_t:
                        mx, my = pygame.mouse.get_pos()
                        twx, twy = screen_to_world(mx, my, cam_x, cam_y)
                        trap = player.place_trap(twx, twy)
                        if trap is not None:
                            projectiles.append(trap)
                            sfx.play("fireball")
                    elif event.key == pygame.K_SPACE:
                        perform_melee(player, enemies, loot_drops, floating_texts, particles, dungeon, sfx)
                    elif event.key == pygame.K_q:
                        mx, my = pygame.mouse.get_pos()
                        twx, twy = screen_to_world(mx, my, cam_x, cam_y)
                        skill_projectiles = player.cast_class_skill(twx, twy)
                        if skill_projectiles:
                            sfx.play("fireball")
                            projectiles.extend(skill_projectiles)
                elif state == "PAUSED" and event.key == pygame.K_ESCAPE:
                    state = "PLAYING"
            elif event.type == pygame.MOUSEBUTTONDOWN and state == "TOWN":
                town_action = ui.handle_town_click(event.pos)
                if town_action is not None:
                    handle_town_action(town_action)
            elif event.type == pygame.MOUSEBUTTONDOWN and state == "PLAYING":
                if ui.handle_inventory_click(event.pos, player, loot_drops, dungeon, event.button):
                    continue
                twx, twy = screen_to_world(event.pos[0], event.pos[1], cam_x, cam_y)
                if event.button == 1:
                    hit_near = any(math.hypot(e.wx - player.wx, e.wy - player.wy) <= MELEE_RANGE for e in enemies)
                    if hit_near:
                        perform_melee(player, enemies, loot_drops, floating_texts, particles, dungeon, sfx)
                    else:
                        player.move_target = (twx, twy)
                elif event.button == 3:
                    skill_projectiles = player.cast_class_skill(twx, twy)
                    if skill_projectiles:
                        sfx.play("fireball")
                        projectiles.extend(skill_projectiles)

        if state == "PLAYING":
            keys = pygame.key.get_pressed()
            mdx = (keys[pygame.K_d] - keys[pygame.K_a]) + (keys[pygame.K_s] - keys[pygame.K_w])
            mdy = (keys[pygame.K_s] - keys[pygame.K_w]) - (keys[pygame.K_d] - keys[pygame.K_a])
            player.update(dt, float(mdx), float(mdy), dungeon)
            dungeon.update_visibility(player.wx, player.wy)

            for assistant in list(hired_assistants):
                assistant["cooldown"] = max(0.0, assistant["cooldown"] - dt)
                assistant["hit_timer"] = max(0.0, assistant["hit_timer"] - dt)
                if assistant["hp"] <= 0:
                    hired_assistants.remove(assistant)
                    floating_texts.append(FloatingText(assistant["wx"], assistant["wy"] - 0.5, "助手阵亡", (255, 120, 100)))
                    continue

                nearest = min(
                    enemies,
                    key=lambda enemy: math.hypot(enemy.wx - assistant["wx"], enemy.wy - assistant["wy"]),
                    default=None,
                )
                player_dx = player.wx - assistant["wx"]
                player_dy = player.wy - assistant["wy"]
                player_dist = math.hypot(player_dx, player_dy)
                assistant_index = hired_assistants.index(assistant)
                angle = (-0.75 + assistant_index * 1.5)
                follow_x = player.wx - player_dx / (player_dist or 1.0) * 0.5 + math.cos(angle) * (1.0 + assistant_index * 0.25)
                follow_y = player.wy - player_dy / (player_dist or 1.0) * 0.5 + math.sin(angle) * (1.0 + assistant_index * 0.25)

                if player_dist > 4.2:
                    nearest = None
                elif nearest is not None and math.hypot(nearest.wx - player.wx, nearest.wy - player.wy) > 8.5:
                    nearest = None

                if nearest is None:
                    target_x, target_y = follow_x, follow_y
                    preferred_range = 0.85
                else:
                    target_x, target_y = nearest.wx, nearest.wy
                    preferred_range = 0.9 if assistant["class"] == "Barbarian" else 3.8

                dx = target_x - assistant["wx"]
                dy = target_y - assistant["wy"]
                dist = math.hypot(dx, dy) or 1.0
                if dist > preferred_range:
                    assistant["path_timer"] = max(0.0, assistant["path_timer"] - dt)
                    if assistant["path_timer"] <= 0.0 or assistant["path_step"] is None:
                        assistant["path_step"] = find_path_step(dungeon, (assistant["wx"], assistant["wy"]), (target_x, target_y))
                        assistant["path_timer"] = 0.22
                    waypoint = assistant["path_step"]
                    if waypoint is not None:
                        wx, wy = waypoint
                        pdx = wx - assistant["wx"]
                        pdy = wy - assistant["wy"]
                        pdist = math.hypot(pdx, pdy) or 1.0
                        speed = 4.2
                        step = min(speed * dt, pdist)
                        old_x, old_y = assistant["wx"], assistant["wy"]
                        next_x = old_x + pdx / pdist * step
                        next_y = old_y + pdy / pdist * step
                        if dungeon.is_walkable(next_x, old_y):
                            assistant["wx"] = next_x
                        if dungeon.is_walkable(assistant["wx"], next_y):
                            assistant["wy"] = next_y
                        if pdist < 0.18:
                            assistant["path_step"] = None
                            assistant["path_timer"] = 0.0

                    assistant["stuck_timer"] += dt
                    if assistant["stuck_timer"] >= 0.5:
                        moved = math.hypot(assistant["wx"] - assistant["stuck_x"], assistant["wy"] - assistant["stuck_y"])
                        if moved < 0.10:
                            assistant["path_step"] = None
                            assistant["path_timer"] = 0.0
                            for ox, oy in ((0.0, 0.0), (1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0),
                                           (1.2, 1.2), (-1.2, 1.2), (1.2, -1.2), (-1.2, -1.2)):
                                rescue_x = player.wx + ox
                                rescue_y = player.wy + oy
                                if dungeon.is_walkable(rescue_x, rescue_y):
                                    assistant["wx"] = rescue_x
                                    assistant["wy"] = rescue_y
                                    break
                        assistant["stuck_x"] = assistant["wx"]
                        assistant["stuck_y"] = assistant["wy"]
                        assistant["stuck_timer"] = 0.0

                if nearest is not None and assistant["cooldown"] <= 0.0:
                    dx = nearest.wx - assistant["wx"]
                    dy = nearest.wy - assistant["wy"]
                    dist = math.hypot(dx, dy) or 1.0
                    if assistant["class"] == "Arcanist" and dist <= 7.0:
                        assistant["cooldown"] = 0.72
                        projectiles.append(Projectile(
                            assistant["wx"], assistant["wy"],
                            dx / dist * 9.5, dy / dist * 9.5,
                            18 + campaign.act_number * 3,
                            color=(90, 150, 255),
                        ))
                    elif assistant["class"] == "Demon Hunter" and dist <= 6.0:
                        assistant["cooldown"] = 0.55
                        for angle_offset in (-0.06, 0.06):
                            cos_a, sin_a = math.cos(angle_offset), math.sin(angle_offset)
                            vx = (dx / dist * cos_a - dy / dist * sin_a) * 12.0
                            vy = (dx / dist * sin_a + dy / dist * cos_a) * 12.0
                            projectiles.append(Projectile(
                                assistant["wx"], assistant["wy"], vx, vy,
                                12 + campaign.act_number * 2,
                                color=(130, 235, 150),
                                radius=0.16,
                            ))
                    elif assistant["class"] == "Barbarian" and dist <= 1.5:
                        assistant["cooldown"] = 0.65
                        nearest.hp -= 20 + campaign.act_number * 4
                        spawn_hit_particles(particles, nearest.wx, nearest.wy, (255, 150, 70), count=5)
                        if nearest.hp <= 0:
                            enemies.remove(nearest)
                            if player.gain_xp(nearest.xp_value):
                                floating_texts.append(FloatingText(player.wx, player.wy - 0.7, "升级！", (255, 215, 60)))
                            drop = nearest.maybe_drop_loot()
                            if drop:
                                loot_drops.append(drop)

            for enemy in enemies:
                enemy.hit_flash_timer = max(0.0, enemy.hit_flash_timer - dt)
                enemy.update(dt, player, dungeon, projectiles, floating_texts)
                if enemy.kind == "boss" and not boss_taunted:
                    if math.hypot(enemy.wx - player.wx, enemy.wy - player.wy) <= enemy.aggro_range:
                        boss_taunted = True
                        show_line(campaign.act.boss_intro)
                if enemy.kind == "boss":
                    phase_line = campaign.phase_line(enemy.hp / enemy.max_hp)
                    if phase_line is not None:
                        show_line(phase_line)

            final_boss = next(
                (
                    enemy
                    for enemy in enemies
                    if enemy.kind == "boss" and enemy.name == "毁灭领主·巴尔萨泽"
                ),
                None,
            )
            mechanic_line, meteor_hit, imp_spawn = campaign.update_boss_mechanics(
                dt,
                final_boss.hp / final_boss.max_hp if final_boss else 1.0,
                dungeon,
                final_boss is not None,
                (player.wx, player.wy),
            )
            if mechanic_line is not None:
                show_line(mechanic_line)
            if imp_spawn and final_boss is not None:
                enemies.append(
                    Enemy(
                        final_boss.wx + 0.7,
                        final_boss.wy + 0.7,
                        kind="imp",
                        level=campaign.act_number,
                    )
                )
                show_line(
                    CampaignLine(
                        "BOSS_BAAL_P1_002",
                        "系统",
                        "自爆小鬼出现！击杀它们，或在引爆前拉开距离。",
                    )
                )
            if meteor_hit:
                dealt = player.take_damage(70)
                floating_texts.append(
                    FloatingText(player.wx, player.wy - 0.4, f"末日流星 -{dealt}", (255, 75, 55))
                )
            if final_boss is not None and final_boss.hp / final_boss.max_hp <= 0.20:
                campaign.blackfire_damage_timer -= dt
                distance_to_boss = math.hypot(
                    player.wx - final_boss.wx,
                    player.wy - final_boss.wy,
                )
                if distance_to_boss > campaign.blackfire_radius and campaign.blackfire_damage_timer <= 0.0:
                    dealt = player.take_damage(18)
                    floating_texts.append(
                        FloatingText(player.wx, player.wy - 0.4, f"黑火 -{dealt}", (255, 75, 55))
                    )
                    campaign.blackfire_damage_timer = 0.8

            for proj in list(projectiles):
                if not proj.update(dt, dungeon):
                    projectiles.remove(proj)
                    continue
                if proj.from_player:
                    for enemy in list(enemies):
                        if math.hypot(enemy.wx - proj.wx, enemy.wy - proj.wy) < proj.radius + 0.45:
                            enemy.hp -= proj.damage
                            floating_texts.append(FloatingText(enemy.wx, enemy.wy - 0.3, f"{proj.damage}", (255, 160, 60)))
                            if proj in projectiles and not proj.area_damage:
                                projectiles.remove(proj)
                            if enemy.hp <= 0:
                                enemies.remove(enemy)
                                if player.gain_xp(enemy.xp_value):
                                    floating_texts.append(FloatingText(player.wx, player.wy - 0.7, "升级！", (255, 215, 60)))
                                drop = enemy.maybe_drop_loot()
                                if drop:
                                    loot_drops.append(drop)
                            if not proj.area_damage:
                                break
                    if proj.area_damage and proj in projectiles:
                        projectiles.remove(proj)
                else:
                    hit_target = None
                    if math.hypot(player.wx - proj.wx, player.wy - proj.wy) < proj.radius + 0.35:
                        hit_target = ("player", player)
                    else:
                        for assistant in hired_assistants:
                            if assistant["hp"] > 0 and math.hypot(assistant["wx"] - proj.wx, assistant["wy"] - proj.wy) < proj.radius + 0.35:
                                hit_target = ("assistant", assistant)
                                break
                    if hit_target is not None:
                        target_type, target = hit_target
                        if target_type == "player":
                            dealt = player.take_damage(proj.damage)
                            floating_texts.append(FloatingText(player.wx, player.wy - 0.3, f"-{dealt}", (235, 65, 65)))
                        else:
                            actual = max(1, proj.damage - 4)
                            target["hp"] = max(0.0, target["hp"] - actual)
                            target["hit_timer"] = 0.12
                            floating_texts.append(FloatingText(target["wx"], target["wy"] - 0.3, f"-{actual}", (235, 150, 100)))
                        projectiles.remove(proj)

            if campaign.wave_active and not enemies:
                show_line(campaign.clear_wave())
                if campaign.wave_active:
                    enemies = spawn_wave_enemies(
                        dungeon,
                        campaign.act_number,
                        campaign.waves_cleared + 1,
                        player.developer_enemy_multiplier,
                    )
                else:
                    sync_boss_spawn()

            if (
                campaign.boss_spawned
                and not campaign.boss_defeated
                and not any(enemy.kind == "boss" for enemy in enemies)
            ):
                campaign.boss_defeated = True
                dungeon.portal_unlocked = True
                show_line(campaign.act.boss_defeat)
                boss_x, boss_y = dungeon.boss_pos
                if campaign.act_number == len(ACTS):
                    loot_drops.append(
                        LootDrop(
                            boss_x,
                            boss_y,
                            Item(
                                name="地狱火之心",
                                slot="relic",
                                rarity="Legendary",
                                special_effect="封闭地狱之门的核心战利品。",
                            ),
                        )
                    )
                else:
                    loot_drops.append(
                        LootDrop(boss_x, boss_y, campaign.reward_item(player.hero_class))
                    )
                    if campaign.act_number == 1:
                        loot_drops.append(
                            LootDrop(
                                boss_x,
                                boss_y,
                                Item(name="圣物徽记", slot="relic", rarity="Rare"),
                            )
                        )

            for drop in list(loot_drops):
                if math.hypot(drop.wx - player.wx, drop.wy - player.wy) < 0.75:
                    if player.inventory.add_item(drop.item):
                        sfx.play("loot")
                        floating_texts.append(FloatingText(player.wx, player.wy - 0.5, drop.item.name, drop.item.color))
                        if drop.item.name == "地狱火之心":
                            campaign.heart_collected = True
                        elif drop.item.name == "圣物徽记":
                            campaign.relic_collected = True
                        loot_drops.remove(drop)

            floating_texts = [ft for ft in floating_texts if ft.update(dt)]
            particles = [p for p in particles if p.update(dt)]
            if story_banner is not None and not story_banner.update(dt):
                story_banner = None

            if player.hp <= 0:
                state = "GAME_OVER"
            elif dungeon.portal_unlocked:
                px, py = dungeon.portal_pos
                if math.hypot(player.wx - (px + 0.5), player.wy - (py + 0.5)) < 0.85:
                    enter_town()

        screen.fill(COLOR_BG)
        for ty in range(dungeon.height):
            for tx in range(dungeon.width):
                if (tx, ty) not in dungeon.explored:
                    continue
                tile = dungeon.tiles[ty][tx]
                sx, sy = world_to_screen(tx, ty, cam_x, cam_y)
                if sx < -TILE_W or sx > SCREEN_WIDTH + TILE_W or sy < -TILE_H - WALL_HEIGHT or sy > SCREEN_HEIGHT + TILE_H:
                    continue
                if tile == TILE_FLOOR:
                    if voxel_style:
                        draw_voxel_floor(screen, sx, sy, tx, ty)
                    else:
                        col = COLOR_FLOOR_LIGHT if (tx + ty) % 2 == 0 else COLOR_FLOOR_DARK
                        draw_iso_diamond(screen, sx, sy, col, COLOR_FLOOR_BORDER)
                elif tile == TILE_PORTAL:
                    if voxel_style:
                        draw_voxel_floor(screen, sx, sy, tx, ty)
                        pygame.draw.circle(
                            screen,
                            COLOR_PORTAL_OPEN if dungeon.portal_unlocked else COLOR_PORTAL_LOCKED,
                            (int(sx), int(sy - 15)),
                            9,
                            2,
                        )
                    else:
                        pcol = COLOR_PORTAL_OPEN if dungeon.portal_unlocked else COLOR_PORTAL_LOCKED
                        draw_iso_diamond(screen, sx, sy, pcol, (200, 240, 255))

        renderables = []
        for ty in range(dungeon.height):
            for tx in range(dungeon.width):
                if (tx, ty) not in dungeon.explored:
                    continue
                tile = dungeon.tiles[ty][tx]
                if tile in (TILE_WALL, TILE_PILLAR):
                    renderables.append((depth_key(tx, ty), "tile", (tx, ty, tile)))

        for drop in loot_drops:
            if (int(drop.wx), int(drop.wy)) in dungeon.visible:
                renderables.append((depth_key(drop.wx, drop.wy), "loot", drop))

        for enemy in enemies:
            if (int(enemy.wx), int(enemy.wy)) in dungeon.visible:
                renderables.append((depth_key(enemy.wx, enemy.wy), "enemy", enemy))

        for assistant in hired_assistants:
            if (int(assistant["wx"]), int(assistant["wy"])) in dungeon.visible:
                renderables.append((depth_key(assistant["wx"], assistant["wy"]), "assistant", assistant))

        renderables.append((depth_key(player.wx, player.wy), "player", player))
        renderables.sort(key=lambda item: item[0])

        for _, kind, obj in renderables:
            if kind == "tile":
                tx, ty, tile = obj
                sx, sy = world_to_screen(tx, ty, cam_x, cam_y)
                if voxel_style:
                    draw_voxel_block(
                        screen,
                        sx,
                        sy,
                        WALL_HEIGHT if tile == TILE_WALL else WALL_HEIGHT + 8,
                        tx,
                        ty,
                        pillar=tile == TILE_PILLAR,
                    )
                elif tile == TILE_WALL:
                    draw_iso_block(screen, sx, sy, WALL_HEIGHT, COLOR_WALL_TOP, COLOR_WALL_LEFT, COLOR_WALL_RIGHT)
                else:
                    draw_iso_block(screen, sx, sy, WALL_HEIGHT + 8, COLOR_PILLAR, COLOR_WALL_LEFT, COLOR_WALL_RIGHT)
            elif kind == "loot":
                sx, sy = world_to_screen(obj.wx, obj.wy, cam_x, cam_y)
                draw_loot_drop(screen, sx, sy, obj, time_sec)
            elif kind == "enemy":
                sx, sy = world_to_screen(obj.wx, obj.wy, cam_x, cam_y)
                draw_enemy_sprite(screen, sx, sy, obj)
            elif kind == "player":
                sx, sy = world_to_screen(player.wx, player.wy, cam_x, cam_y)
                draw_player_sprite(screen, sx, sy, player, time_sec)
            elif kind == "assistant":
                sx, sy = world_to_screen(obj["wx"], obj["wy"], cam_x, cam_y)
                color = HERO_CLASSES[obj["class"]].cloak_color
                ix, iy = int(sx), int(sy)
                pygame.draw.ellipse(screen, (10, 8, 14), (ix - 12, iy + 5, 24, 10))
                pygame.draw.rect(screen, color, (ix - 7, iy - 12, 14, 18), border_radius=4)
                pygame.draw.circle(screen, (175, 180, 190), (ix, iy - 18), 6)
                bw = 30
                pygame.draw.rect(screen, (35, 12, 12), (ix - bw // 2, iy - 31, bw, 4))
                ratio = max(0.0, obj["hp"] / max(1.0, obj["max_hp"]))
                pygame.draw.rect(screen, (90, 210, 120), (ix - bw // 2, iy - 31, int(bw * ratio), 4))

        for p in particles:
            sx, sy = world_to_screen(p.wx, p.wy, cam_x, cam_y)
            pygame.draw.circle(screen, p.color, (int(sx), int(sy)), p.size)

        for proj in projectiles:
            sx, sy = world_to_screen(proj.wx, proj.wy, cam_x, cam_y)
            pygame.draw.circle(screen, proj.color, (int(sx), int(sy)), 6)

        for ft in floating_texts:
            sx, sy = world_to_screen(ft.wx, ft.wy, cam_x, cam_y)
            txt = ui.font_sm.render(ft.text, True, ft.color)
            screen.blit(txt, (int(sx - txt.get_width() // 2), int(sy - 20)))

        boss_alive = any(e.kind == "boss" for e in enemies)
        ui.draw_hud(
            screen,
            player,
            boss_alive,
            campaign.act.title + " · " + campaign.act.region,
            campaign.objective,
            campaign.act.boss_name,
        )
        ui.draw_minimap(screen, dungeon, player, enemies)
        ui.draw_inventory(screen, player)
        ui.draw_class_panel(screen, player)
        visible_markers = [
            marker
            for marker in campaign.markers(dungeon)
            if (int(marker[2]), int(marker[3])) in dungeon.explored
        ]
        ui.draw_campaign_markers(screen, visible_markers, cam_x, cam_y)
        ui.draw_boss_mechanics(
            screen,
            campaign.meteor_safe_spots if campaign.meteor_warning > 0 else [],
            cam_x,
            cam_y,
            dungeon.boss_pos,
            campaign.blackfire_radius,
            campaign.act_number == 4 and campaign.phase_index >= 2 and campaign.boss_spawned,
        )
        ui.draw_story_banner(screen, story_banner)
        style_hint = ui.font_sm.render(
            "方块地形：开" if voxel_style else "方块地形：关（按 V 切换）",
            True,
            (180, 220, 150) if voxel_style else (155, 148, 140),
        )
        screen.blit(style_hint, (SCREEN_WIDTH - style_hint.get_width() - 20, SCREEN_HEIGHT - 32))

        if state == "MENU":
            ui.draw_menu_with_classes(screen, selected_class, menu_choice, save_game_exists())
        elif state == "TOWN":
            ui.draw_town_shop(
                screen,
                player,
                town_weapon_offer,
                [assistant["class"] for assistant in hired_assistants],
            )
        elif state == "PAUSED":
            ui.draw_overlay(screen, "PAUSED", "Press ESC to Resume")
        elif state == "GAME_OVER":
            ui.draw_overlay(screen, "YOU DIED", "Press R to Descend Again")
        elif state == "VICTORY":
            ui.draw_overlay(screen, "战役完成", "晨光重现。深处……还有别的东西在醒来。按 R 重新开始")

        if developer_panel_open:
            ui.draw_developer_panel(
                screen,
                developer_selected_act,
                player.developer_enemy_multiplier,
            )

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
