"""Unit tests for isometric math, dungeon generation, items, and player combat/leveling."""

import math
from pathlib import Path

from main import spawn_wave_enemies
from src.campaign import ACTS, Campaign
from src.classes import CLASS_ORDER
from src.dungeon import Dungeon, TILE_PORTAL
from src.entities import Enemy, Player
from src.iso import screen_to_world, world_to_screen
from src.items import Item, generate_loot
from src.save import load_player, save_player


def test_iso_round_trip() -> None:
    wx, wy = 12.5, 7.25
    sx, sy = world_to_screen(wx, wy, cam_x=120.0, cam_y=-45.0)
    rx, ry = screen_to_world(sx, sy, cam_x=120.0, cam_y=-45.0)
    assert abs(rx - wx) < 1e-6
    assert abs(ry - wy) < 1e-6


def test_dungeon_generation_and_walkability() -> None:
    dungeon = Dungeon(seed=42)
    assert len(dungeon.rooms) >= 2
    assert dungeon.is_walkable(*dungeon.spawn_pos)
    px, py = dungeon.portal_pos
    assert dungeon.tiles[py][px] == TILE_PORTAL
    assert dungeon.is_walkable(px + 0.5, py + 0.5)


def test_player_leveling_and_equipment() -> None:
    player = Player(5.5, 5.5)
    base_dmg = player.damage
    sword = Item(name="Doom Cleaver", slot="weapon", rarity="Rare", damage_bonus=15)
    assert player.inventory.add_item(sword)
    idx = len(player.inventory.items) - 1
    player.inventory.equip_item(idx)
    assert player.damage == int((player.base_damage + 15) * player.class_info.dmg_mult)

    leveled = player.gain_xp(100)
    assert leveled
    assert player.level == 2


def test_loot_generation() -> None:
    rare = generate_loot(level=2, guaranteed_rare=True)
    assert rare.rarity == "Rare"
    assert rare.slot in ("weapon", "armor")


def test_dash_and_crit_affixes() -> None:
    player = Player(5.5, 5.5)
    assert player.trigger_dash(1.0, 0.0)
    assert not player.trigger_dash(1.0, 0.0)  # on cooldown
    leg = Item(
        name="Inarius' Longsword",
        slot="weapon",
        rarity="Legendary",
        damage_bonus=20,
        crit_bonus=0.15,
        life_on_hit=8,
    )
    player.inventory.add_item(leg)
    player.inventory.equip_item(len(player.inventory.items) - 1)
    assert player.life_on_hit == 8
    assert player.crit_chance >= 0.27


def test_save_and_load_round_trip(tmp_path: Path) -> None:
    save_file = tmp_path / "savegame.json"
    p1 = Player(5.5, 5.5)
    p1.gain_xp(100)
    p1.inventory.add_item(Item(name="Tyrael's Mace", slot="weapon", rarity="Legendary", damage_bonus=25))
    save_player(p1, path=save_file)

    p2 = Player(5.5, 5.5)
    assert load_player(p2, path=save_file)
    assert p2.level == 2
    assert any(i.name == "Tyrael's Mace" for i in p2.inventory.items)


def test_class_selection_change_and_weapon_upgrade() -> None:
    player = Player(5.5, 5.5, hero_class="Demon Hunter")
    assert player.crit_chance >= 0.27
    assert player.change_class("Arcanist")
    assert player.hero_class == "Arcanist"
    assert player.max_mana > 60
    assert player.change_class("Barbarian")
    assert player.hero_class == "Barbarian"

    sword = Item(name="Iron Shortsword", slot="weapon", rarity="Common", damage_bonus=10)
    player.inventory.add_item(sword)
    player.inventory.equip_item(len(player.inventory.items) - 1)
    player.gold = 100
    assert player.upgrade_equipped_weapon()
    assert sword.upgrade_level == 1
    assert sword.display_name == "Iron Shortsword +1"
    assert sword.damage_bonus == 14


def test_weapon_upgrade_cost_and_max_level() -> None:
    player = Player(5.5, 5.5)
    sword = Item(name="Iron Shortsword", slot="weapon", rarity="Common", damage_bonus=10)
    player.inventory.add_item(sword)
    player.inventory.equip_item(len(player.inventory.items) - 1)

    player.gold = sword.upgrade_cost() - 1
    assert not player.upgrade_equipped_weapon()
    assert player.gold == sword.upgrade_cost() - 1
    assert sword.upgrade_level == 0

    player.gold = 10_000
    for _ in range(Item.MAX_UPGRADE):
        assert player.upgrade_equipped_weapon()
    assert sword.upgrade_level == Item.MAX_UPGRADE
    gold_at_max = player.gold
    assert not player.upgrade_equipped_weapon()
    assert player.gold == gold_at_max


def test_developer_mode_grants_unlimited_test_resources() -> None:
    player = Player(5.5, 5.5)

    assert player.toggle_developer_mode()
    assert player.developer_enemy_multiplier == 2
    assert player.gold >= 999_999
    assert player.hp == player.max_hp
    assert player.mana == player.max_mana
    assert player.take_damage(10_000) == 0
    assert player.hp == player.max_hp
    player.mana = 0
    assert player.cast_fireball(10.0, 10.0) is not None
    assert player.mana == player.max_mana
    assert player.inventory.equipped["weapon"] is not None
    assert player.inventory.equipped["weapon"].damage_bonus == 999

    gold = player.gold
    assert player.upgrade_equipped_weapon()
    assert player.gold == gold

    potion_count = player.inventory.potion_count()
    player.hp = player.max_hp / 2
    assert player.use_potion() > 0
    assert player.hp == player.max_hp
    assert player.inventory.potion_count() == potion_count

    player.hp = player.max_hp / 2
    assert player.use_potion() > 0
    assert player.inventory.potion_count() == potion_count
    assert not player.toggle_developer_mode()
    assert player.developer_enemy_multiplier == 1


def test_campaign_act_gates_rewards_and_transitions() -> None:
    campaign = Campaign()
    dungeon = Dungeon(seed=42)
    assert len(ACTS) == 20
    assert CLASS_ORDER == ("Barbarian", "Arcanist", "Demon Hunter")
    assert not campaign.boss_unlocked

    smith_marker = campaign.markers(dungeon)[0]
    assert smith_marker[0] == "smith"
    campaign.interact("smith")
    campaign.clear_wave()
    campaign.clear_wave()
    assert campaign.boss_unlocked
    assert campaign.reward_item("Barbarian").rarity == "Legendary"
    assert campaign.advance_act()
    assert campaign.act_number == 2
    assert not campaign.boss_unlocked


def test_campaign_objectives_gate_boss_and_final_seal() -> None:
    campaign = Campaign(2)
    dungeon = Dungeon(seed=7)
    for altar_id in ("altar_1", "altar_2", "altar_3"):
        assert campaign.interact(altar_id) is not None
    assert not campaign.boss_unlocked
    assert campaign.interact("scholar") is not None
    assert campaign.boss_unlocked

    final = Campaign(4)
    for _ in range(3):
        final.clear_wave()
    assert not final.boss_unlocked
    final.interact("tower_1")
    final.interact("tower_2")
    assert final.boss_unlocked
    final.boss_spawned = True
    final.boss_defeated = True
    final.heart_collected = True
    final.relic_collected = True
    assert final.markers(dungeon)[0][0] == "seal"
    assert final.interact("seal") is not None
    assert final.door_sealed


def test_campaign_final_boss_mechanics_and_class_skills() -> None:
    campaign = Campaign(4)
    dungeon = Dungeon(seed=9)
    line, meteor_hit, imp_spawn = campaign.update_boss_mechanics(
        0.1, 0.5, dungeon, True, dungeon.spawn_pos
    )
    assert line is None
    assert not meteor_hit
    assert not imp_spawn

    campaign.meteor_cooldown = 0.0
    line, meteor_hit, imp_spawn = campaign.update_boss_mechanics(
        0.1, 0.5, dungeon, True, dungeon.spawn_pos
    )
    assert line is not None
    assert not meteor_hit
    assert not imp_spawn
    assert len(campaign.meteor_safe_spots) == 3

    arcanist = Player(5.5, 5.5, hero_class="Arcanist")
    hunter = Player(5.5, 5.5, hero_class="Demon Hunter")
    barbarian = Player(5.5, 5.5, hero_class="Barbarian")
    assert len(arcanist.cast_class_skill(8.0, 5.5)) == 1
    assert len(hunter.cast_class_skill(8.0, 5.5)) == 2
    assert hunter.place_trap(7.0, 5.5) is not None
    barbarian.gain_rage(40)
    leap = barbarian.cast_class_skill(8.0, 5.5)
    assert len(leap) == 1
    assert leap[0].area_damage

    spider_queen = Enemy(8.0, 8.0, kind="boss", boss_name="剧毒女皇·阿拉克涅")
    assert spider_queen.speed > Enemy(8.0, 8.0, kind="boss").speed


def test_opening_wave_spawns_in_the_visible_starting_area() -> None:
    dungeon = Dungeon(seed=42)
    enemies = spawn_wave_enemies(dungeon, act_number=1, wave=1)
    dungeon.update_visibility(*dungeon.spawn_pos)

    assert len(enemies) == 4
    assert len({(enemy.wx, enemy.wy) for enemy in enemies}) == 4
    doubled = spawn_wave_enemies(dungeon, act_number=1, wave=1, enemy_multiplier=2)
    assert len(doubled) == 8
    assert all(
        math.hypot(first.wx - second.wx, first.wy - second.wy) >= 1.0
        for index, first in enumerate(enemies)
        for second in enemies[index + 1 :]
    )
    assert all(dungeon.is_walkable(enemy.wx, enemy.wy) for enemy in enemies)
    assert all((int(enemy.wx), int(enemy.wy)) in dungeon.visible for enemy in enemies)
