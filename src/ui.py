"""Diablo-style HUD, Health/Mana Orbs, Minimap, Inventory Panel, and Overlays."""

from pathlib import Path
import math
import random
from typing import List, Tuple
import pygame

from src.classes import CLASS_ORDER, HERO_CLASSES
from src.config import (
    COLOR_HP_GLOW,
    COLOR_HP_ORB,
    COLOR_HUD_BG,
    COLOR_HUD_BORDER,
    COLOR_MANA_GLOW,
    COLOR_MANA_ORB,
    COLOR_TEXT,
    COLOR_TEXT_DIM,
    COLOR_XP_BAR,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from src.dungeon import Dungeon, TILE_FLOOR, TILE_PILLAR, TILE_PORTAL, TILE_WALL
from src.entities import Enemy, LootDrop, Player
from src.items import Item
from src.iso import world_to_screen
from src.story import StoryBanner


class GameUI:
    """Renders HUD, minimap, inventory panel, and state overlays."""

    def __init__(self) -> None:
        font_path = Path(__file__).resolve().parent / "fonts" / "NotoSansSC.ttf"
        self.font_sm = pygame.font.Font(str(font_path), 15)
        self.font_md = pygame.font.Font(str(font_path), 20)
        self.font_lg = pygame.font.Font(str(font_path), 44)
        self.show_inventory = False
        self.show_class_panel = False
        self.inv_rects: List[Tuple[int, pygame.Rect]] = []
        self.discard_rect: pygame.Rect | None = None
        self.town_rects: List[Tuple[str, pygame.Rect]] = []

    def draw_town_shop(
        self,
        surface: pygame.Surface,
        player: Player,
        weapon_offer: Item,
        hired_classes: List[str] | None = None,
    ) -> None:
        """Draw the town weapon and potion shops."""
        self.town_rects.clear()
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((8, 6, 12, 210))
        surface.blit(dim, (0, 0))

        pw, ph = 760, 620
        px = (SCREEN_WIDTH - pw) // 2
        py = (SCREEN_HEIGHT - ph) // 2
        pygame.draw.rect(surface, (25, 21, 30), (px, py, pw, ph), border_radius=8)
        pygame.draw.rect(surface, COLOR_HUD_BORDER, (px, py, pw, ph), 2, border_radius=8)
        title = self.font_lg.render("守夜人镇", True, COLOR_XP_BAR)
        surface.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, py + 18))

        gold_amount = "∞" if player.developer_mode else player.gold
        gold = self.font_md.render(f"持有金币：{gold_amount}", True, COLOR_TEXT)
        surface.blit(gold, (px + 24, py + 82))

        weapon = player.inventory.equipped["weapon"]
        weapon_text = weapon.display_name if weapon else "未装备武器"
        weapon_info = self.font_sm.render(
            f"当前武器：{weapon_text}",
            True,
            weapon.color if weapon else COLOR_TEXT_DIM,
        )
        surface.blit(weapon_info, (px + 24, py + 118))

        actions = [
            ("buy_weapon", f"[B] 武器店购买：{weapon_offer.display_name}", weapon_offer.color),
            ("buy_potion", "[P] 药店购买：恢复药（50 金币）", (100, 230, 130)),
            ("upgrade", "[U] 武器强化（升级费用）", COLOR_XP_BAR),
            ("sell", "[S] 出售武器或护甲", (220, 170, 110)),
            ("hire_barbarian", "[1] 聘请野蛮人（180 金币）", (180, 80, 80)),
            ("hire_arcanist", "[2] 聘请秘术师（180 金币）", (80, 150, 230)),
            ("hire_hunter", "[3] 聘请猎魔人（180 金币）", (80, 190, 120)),
            ("dismiss_assistant", "[X] 解雇最近助手", (180, 180, 180)),
            ("leave", "[E / Enter] 离开镇上，继续冒险", COLOR_TEXT),
        ]
        y = py + 152
        for action_id, text, color in actions:
            rect = pygame.Rect(px + 24, y, pw - 48, 54)
            pygame.draw.rect(surface, (38, 33, 44), rect, border_radius=5)
            pygame.draw.rect(surface, (82, 72, 84), rect, 1, border_radius=5)
            label = self.font_md.render(text, True, color)
            surface.blit(label, (rect.x + 14, rect.y + 13))
            self.town_rects.append((action_id, rect))
            y += 46

        shop_hint = self.font_sm.render(
            f"武器提供：+{weapon_offer.damage_bonus} 伤害、{int(weapon_offer.crit_bonus * 100)}% 暴击",
            True,
            COLOR_TEXT_DIM,
        )
        surface.blit(shop_hint, (px + 24, py + ph - 34))

    def handle_town_click(self, pos: Tuple[int, int]) -> str | None:
        for action_id, rect in self.town_rects:
            if rect.collidepoint(pos):
                return action_id
        return None

    def draw_hud(
        self,
        surface: pygame.Surface,
        player: Player,
        boss_alive: bool,
        act_title: str = "",
        objective: str = "",
        boss_name: str = "",
    ) -> None:
        """Draw bottom Diablo-style HUD with Health/Mana orbs, hotbar, and XP bar."""
        bar_h = 84
        bar_y = SCREEN_HEIGHT - bar_h
        pygame.draw.rect(surface, COLOR_HUD_BG, (0, bar_y, SCREEN_WIDTH, bar_h))
        pygame.draw.line(surface, COLOR_HUD_BORDER, (0, bar_y), (SCREEN_WIDTH, bar_y), 2)

        self._draw_orb(
            surface,
            center=(76, SCREEN_HEIGHT - 54),
            radius=44,
            ratio=player.hp / max(1, player.max_hp),
            fill_color=COLOR_HP_ORB,
            glow_color=COLOR_HP_GLOW,
            label="∞" if player.developer_mode else f"{int(player.hp)}/{player.max_hp}",
        )

        self._draw_orb(
            surface,
            center=(SCREEN_WIDTH - 76, SCREEN_HEIGHT - 54),
            radius=44,
            ratio=player.mana / max(1, player.max_mana),
            fill_color=COLOR_MANA_ORB,
            glow_color=COLOR_MANA_GLOW,
            label="∞" if player.developer_mode else f"{int(player.mana)}/{player.max_mana}",
        )

        xp_w = 520
        xp_x = (SCREEN_WIDTH - xp_w) // 2
        xp_y = SCREEN_HEIGHT - 20
        pygame.draw.rect(surface, (14, 12, 18), (xp_x, xp_y, xp_w, 10))
        xp_ratio = min(1.0, player.xp / max(1, player.xp_to_next))
        pygame.draw.rect(surface, COLOR_XP_BAR, (xp_x, xp_y, int(xp_w * xp_ratio), 10))
        pygame.draw.rect(surface, COLOR_HUD_BORDER, (xp_x, xp_y, xp_w, 10), 1)

        potions = "∞" if player.developer_mode else str(player.inventory.potion_count())
        dash_ready = "Ready" if player.dash_cooldown_timer <= 0 else f"{player.dash_cooldown_timer:.1f}s"
        skill_label = {
            "Barbarian": "跳劈（35 怒气）",
            "Arcanist": "元素火球（15 法力）",
            "Demon Hunter": "双弩齐射（8 法力）",
        }[player.hero_class]
        if player.hero_class == "Demon Hunter":
            skill_label += " [T陷阱]"
        slots = [
            ("左键 / Space", "近战攻击"),
            ("右键 / Q", skill_label),
            ("Shift", f"闪避（{dash_ready}）"),
            ("1", f"药水（{potions}）"),
            ("I", "背包"),
        ]
        slot_w = 145
        start_x = (SCREEN_WIDTH - len(slots) * (slot_w + 8)) // 2
        for i, (key, desc) in enumerate(slots):
            rx = start_x + i * (slot_w + 8)
            ry = SCREEN_HEIGHT - 74
            pygame.draw.rect(surface, (32, 28, 38), (rx, ry, slot_w, 46), border_radius=4)
            pygame.draw.rect(surface, COLOR_HUD_BORDER, (rx, ry, slot_w, 46), 1, border_radius=4)
            k_surf = self.font_sm.render(key, True, COLOR_XP_BAR)
            d_surf = self.font_sm.render(desc, True, COLOR_TEXT)
            surface.blit(k_surf, (rx + 8, ry + 5))
            surface.blit(d_surf, (rx + 8, ry + 24))

        crit_pct = int(player.crit_chance * 100)
        status = (
            f"{player.class_info.name}  |  LVL {player.level}  |  "
            f"GOLD {'∞' if player.developer_mode else player.gold}  |  "
            f"DMG {player.damage}  |  DEF {player.defense}  |  CRIT {crit_pct}%  |  [F10] 开发者工具"
        )
        if player.hero_class == "Barbarian":
            status += f"  |  怒气 {int(player.rage)}/100"
        if boss_alive:
            status += f"  |  [C] 职业  |  击败{boss_name}"
        else:
            status += "  |  [E] 互动  |  [C] 职业"
        st_surf = self.font_sm.render(status, True, COLOR_TEXT)
        surface.blit(st_surf, (16, 14))
        if act_title:
            chapter = self.font_sm.render(f"{act_title} — {objective}", True, COLOR_XP_BAR)
            surface.blit(chapter, (16, 34))

    def _draw_orb(
        self,
        surface: pygame.Surface,
        center: Tuple[int, int],
        radius: int,
        ratio: float,
        fill_color: Tuple[int, int, int],
        glow_color: Tuple[int, int, int],
        label: str,
    ) -> None:
        cx, cy = center
        pygame.draw.circle(surface, (15, 12, 18), (cx, cy), radius)
        ratio = max(0.0, min(1.0, ratio))
        if ratio > 0:
            orb_surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            fill_top = int(radius * 2 * (1.0 - ratio))
            pygame.draw.circle(orb_surf, fill_color, (radius, radius), radius - 2)
            pygame.draw.circle(orb_surf, glow_color, (radius - 8, radius - 10), radius // 3)
            if fill_top > 0:
                orb_surf.fill((0, 0, 0, 0), (0, 0, radius * 2, fill_top))
            surface.blit(orb_surf, (cx - radius, cy - radius))
        pygame.draw.circle(surface, COLOR_HUD_BORDER, (cx, cy), radius, 3)
        txt = self.font_sm.render(label, True, COLOR_TEXT)
        surface.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2))

    def draw_minimap(
        self,
        surface: pygame.Surface,
        dungeon: Dungeon,
        player: Player,
        enemies: List[Enemy],
    ) -> None:
        """Draw top-right minimap of explored tiles."""
        scale = 3
        map_w = dungeon.width * scale
        map_h = dungeon.height * scale
        ox = SCREEN_WIDTH - map_w - 14
        oy = 14
        bg = pygame.Surface((map_w, map_h), pygame.SRCALPHA)
        bg.fill((12, 10, 16, 185))
        surface.blit(bg, (ox, oy))
        pygame.draw.rect(surface, COLOR_HUD_BORDER, (ox, oy, map_w, map_h), 1)

        for tx, ty in dungeon.explored:
            tile = dungeon.tiles[ty][tx]
            if tile == TILE_FLOOR:
                col = (72, 68, 86)
            elif tile in (TILE_WALL, TILE_PILLAR):
                col = (125, 118, 138)
            elif tile == TILE_PORTAL:
                col = (90, 210, 255) if dungeon.portal_unlocked else (130, 75, 175)
            else:
                continue
            pygame.draw.rect(surface, col, (ox + tx * scale, oy + ty * scale, scale, scale))

        for e in enemies:
            etx, ety = int(e.wx), int(e.wy)
            if (etx, ety) in dungeon.visible:
                ecol = (255, 210, 60) if e.kind == "boss" else (225, 65, 65)
                pygame.draw.rect(surface, ecol, (ox + etx * scale, oy + ety * scale, scale, scale))

        px, py = int(player.wx), int(player.wy)
        pygame.draw.rect(surface, (80, 240, 120), (ox + px * scale, oy + py * scale, scale + 1, scale + 1))

    def draw_inventory(self, surface: pygame.Surface, player: Player) -> None:
        """Draw toggleable inventory & equipment panel."""
        self.inv_rects.clear()
        self.discard_rect = None
        if not self.show_inventory:
            return
        pw, ph = 420, 440
        px = (SCREEN_WIDTH - pw) // 2
        py = (SCREEN_HEIGHT - ph) // 2 - 20
        pygame.draw.rect(surface, (24, 20, 30), (px, py, pw, ph), border_radius=6)
        pygame.draw.rect(surface, COLOR_HUD_BORDER, (px, py, pw, ph), 2, border_radius=6)

        title = self.font_md.render("背包与装备（点击穿戴/使用）", True, COLOR_XP_BAR)
        surface.blit(title, (px + 16, py + 14))

        weapon = player.inventory.equipped["weapon"]
        armor = player.inventory.equipped["armor"]
        w_txt = f"武器：{weapon.display_name}（{weapon.description()}）" if weapon else "武器：无"
        a_txt = f"护甲：{armor.display_name}（{armor.description()}）" if armor else "护甲：无"
        surface.blit(self.font_sm.render(w_txt, True, weapon.color if weapon else COLOR_TEXT_DIM), (px + 16, py + 48))
        surface.blit(self.font_sm.render(a_txt, True, armor.color if armor else COLOR_TEXT_DIM), (px + 16, py + 70))

        surface.blit(
            self.font_sm.render("武器强化只能在传送门的镇上商店进行", True, COLOR_TEXT_DIM),
            (px + 16, py + 92),
        )

        pygame.draw.line(surface, COLOR_HUD_BORDER, (px + 14, py + 114), (px + pw - 14, py + 114), 1)

        y_cursor = py + 124
        for idx, item in enumerate(player.inventory.items[:9]):
            rect = pygame.Rect(px + 16, y_cursor, pw - 32, 28)
            pygame.draw.rect(surface, (36, 32, 44), rect, border_radius=4)
            pygame.draw.rect(surface, (65, 58, 72), rect, 1, border_radius=4)
            lbl = self.font_sm.render(f"{item.display_name} — {item.description()}", True, item.color)
            surface.blit(lbl, (rect.x + 8, rect.y + 6))
            self.inv_rects.append((idx, rect))
            y_cursor += 32

        self.discard_rect = pygame.Rect(px + 16, py + ph - 38, pw - 32, 26)
        pygame.draw.rect(surface, (70, 42, 42), self.discard_rect, border_radius=4)
        pygame.draw.rect(surface, (150, 85, 75), self.discard_rect, 1, border_radius=4)
        discard_text = self.font_sm.render("[D] 随机抛弃  |  右键丢弃选中物品", True, (255, 180, 150))
        surface.blit(discard_text, (self.discard_rect.x + 8, self.discard_rect.y + 4))

    def draw_class_panel(self, surface: pygame.Surface, player: Player) -> None:
        """Draw mid-game Class Altar panel (C key)."""
        if not self.show_class_panel:
            return
        pw, ph = 500, 310
        px = (SCREEN_WIDTH - pw) // 2
        py = (SCREEN_HEIGHT - ph) // 2 - 20
        pygame.draw.rect(surface, (24, 20, 30), (px, py, pw, ph), border_radius=6)
        pygame.draw.rect(surface, COLOR_HUD_BORDER, (px, py, pw, ph), 2, border_radius=6)
        surface.blit(
            self.font_md.render(f"职业祭坛（按 1-{len(CLASS_ORDER)} 切换）", True, COLOR_XP_BAR),
            (px + 18, py + 16),
        )
        for i, cname in enumerate(CLASS_ORDER):
            hc = HERO_CLASSES[cname]
            active = " [当前]" if cname == player.hero_class else ""
            col = COLOR_XP_BAR if cname == player.hero_class else COLOR_TEXT
            surface.blit(
                self.font_sm.render(f"[{i + 1}] {hc.name}{active} — {hc.lore}", True, col),
                (px + 18, py + 60 + i * 58),
            )
            surface.blit(
                self.font_sm.render(f"    {hc.title}", True, COLOR_TEXT_DIM),
                (px + 18, py + 80 + i * 58),
            )

    def draw_campaign_markers(
        self,
        surface: pygame.Surface,
        markers: List[Tuple[str, str, float, float]],
        cam_x: float,
        cam_y: float,
    ) -> None:
        for _, label, wx, wy in markers:
            sx, sy = world_to_screen(wx, wy, cam_x, cam_y)
            pygame.draw.circle(surface, COLOR_XP_BAR, (int(sx), int(sy)), 9, 2)
            label_surf = self.font_sm.render(f"[E] {label}", True, COLOR_TEXT)
            surface.blit(label_surf, (int(sx - label_surf.get_width() // 2), int(sy - 30)))

    def draw_boss_mechanics(
        self,
        surface: pygame.Surface,
        safe_spots: List[Tuple[float, float]],
        cam_x: float,
        cam_y: float,
        boss_pos: Tuple[float, float],
        blackfire_radius: float,
        show_blackfire: bool,
    ) -> None:
        for wx, wy in safe_spots:
            sx, sy = world_to_screen(wx, wy, cam_x, cam_y)
            pygame.draw.circle(surface, (205, 235, 255), (int(sx), int(sy)), 22, 3)
            pygame.draw.circle(surface, (110, 180, 255), (int(sx), int(sy)), 15, 1)
            label = self.font_sm.render("圣光护盾", True, (220, 240, 255))
            surface.blit(label, (int(sx - label.get_width() // 2), int(sy - 34)))
        if show_blackfire:
            sx, sy = world_to_screen(*boss_pos, cam_x, cam_y)
            rect = pygame.Rect(
                int(sx - blackfire_radius * 32),
                int(sy - blackfire_radius * 16),
                int(blackfire_radius * 64),
                int(blackfire_radius * 32),
            )
            pygame.draw.ellipse(surface, (255, 45, 28), rect, 3)

    def draw_story_banner(self, surface: pygame.Surface, banner: StoryBanner) -> None:
        """Draw fading narrative banner at top-center."""
        if banner is None:
            return
        bw = 760
        max_text_width = bw - 32
        words = banner.text.split()
        lines = []
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if line and self.font_sm.size(candidate)[0] > max_text_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        bh = max(44, len(lines) * 20 + 16)
        bx = (SCREEN_WIDTH - bw) // 2
        by = 46
        bg = pygame.Surface((bw, bh), pygame.SRCALPHA)
        bg.fill((14, 10, 18, 205))
        surface.blit(bg, (bx, by))
        pygame.draw.rect(surface, COLOR_HUD_BORDER, (bx, by, bw, bh), 1)
        for i, text in enumerate(lines):
            txt = self.font_sm.render(text, True, COLOR_XP_BAR)
            surface.blit(txt, (SCREEN_WIDTH // 2 - txt.get_width() // 2, by + 8 + i * 20))

    def draw_menu_with_classes(
        self,
        surface: pygame.Surface,
        selected_class: str,
        menu_choice: str = "new",
        save_exists: bool = False,
    ) -> None:
        """Draw title screen with warrior/class selection."""
        self.draw_overlay(
            surface,
            "深渊之门",
            "[N] 新游戏  |  [C] 继续上次存档" if save_exists else "[N] 新游戏",
        )
        if save_exists:
            choice_text = "新游戏" if menu_choice == "new" else "继续上次存档"
            selected = self.font_md.render(f"已选择：{choice_text}", True, COLOR_XP_BAR)
            surface.blit(
                selected,
                (SCREEN_WIDTH // 2 - selected.get_width() // 2, SCREEN_HEIGHT // 2 + 38),
            )
        choices = "  ".join(
            f"[{i + 1}] {HERO_CLASSES[name].name}" for i, name in enumerate(CLASS_ORDER)
        )
        choices_surf = self.font_sm.render(choices, True, COLOR_XP_BAR)
        surface.blit(
            choices_surf,
            (SCREEN_WIDTH // 2 - choices_surf.get_width() // 2, SCREEN_HEIGHT // 2 + 44),
        )
        hc = HERO_CLASSES[selected_class]
        info = self.font_sm.render(
            f"已选：{CLASS_ORDER.index(selected_class) + 1}. {hc.name}（{hc.title}）— {hc.lore}",
            True,
            COLOR_TEXT,
        )
        surface.blit(info, (SCREEN_WIDTH // 2 - info.get_width() // 2, SCREEN_HEIGHT // 2 + 66))

    def handle_inventory_click(
        self,
        pos: Tuple[int, int],
        player: Player,
        loot_drops: List[LootDrop] | None = None,
        dungeon: Dungeon | None = None,
        mouse_button: int = 1,
    ) -> bool:
        """Handle clicks inside the inventory panel. Returns True if consumed."""
        if not self.show_inventory:
            return False
        if self.discard_rect is not None and self.discard_rect.collidepoint(pos):
            discarded = player.inventory.discard_random_item()
            if discarded is not None and loot_drops is not None:
                drop_x, drop_y = player.wx, player.wy
                for distance in (1.0, 1.25, 0.75):
                    angle = random.uniform(0.0, math.tau)
                    candidate_x = player.wx + math.cos(angle) * distance
                    candidate_y = player.wy + math.sin(angle) * distance
                    if dungeon is None or dungeon.is_walkable(candidate_x, candidate_y):
                        drop_x, drop_y = candidate_x, candidate_y
                        break
                loot_drops.append(
                    LootDrop(
                        drop_x,
                        drop_y,
                        discarded,
                    )
                )
            return True
        for idx, rect in self.inv_rects:
            if rect.collidepoint(pos):
                item = player.inventory.items[idx]
                if mouse_button == 3:
                    discarded = player.inventory.discard_item(idx)
                    if discarded is not None and loot_drops is not None:
                        drop_x, drop_y = player.wx, player.wy
                        for distance in (1.0, 1.25, 0.75):
                            angle = random.uniform(0.0, math.tau)
                            candidate_x = player.wx + math.cos(angle) * distance
                            candidate_y = player.wy + math.sin(angle) * distance
                            if dungeon is None or dungeon.is_walkable(candidate_x, candidate_y):
                                drop_x, drop_y = candidate_x, candidate_y
                                break
                        loot_drops.append(LootDrop(drop_x, drop_y, discarded))
                elif item.slot == "potion":
                    player.use_potion()
                else:
                    player.inventory.equip_item(idx)
                return True
        return False

    def draw_developer_panel(
        self,
        surface: pygame.Surface,
        selected_act: int,
        enemy_multiplier: int,
    ) -> None:
        """Draw the opt-in developer mode level selector."""
        pw, ph = 560, 220
        px = (SCREEN_WIDTH - pw) // 2
        py = (SCREEN_HEIGHT - ph) // 2
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((8, 6, 12, 170))
        surface.blit(dim, (0, 0))
        pygame.draw.rect(surface, (25, 21, 30), (px, py, pw, ph), border_radius=8)
        pygame.draw.rect(surface, COLOR_HUD_BORDER, (px, py, pw, ph), 2, border_radius=8)

        title = self.font_lg.render("开发者模式", True, COLOR_XP_BAR)
        surface.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, py + 18))
        level_text = self.font_md.render(
            f"目标幕：第 {selected_act} / 20幕",
            True,
            COLOR_TEXT,
        )
        surface.blit(level_text, (px + 24, py + 92))
        enemy_text = self.font_md.render(
            f"敌人数量：{enemy_multiplier}x",
            True,
            (120, 220, 255),
        )
        surface.blit(enemy_text, (px + 24, py + 128))
        hint = self.font_sm.render(
            "左右：±1幕  |  上下/Page：大幅调整  |  Enter：前往  |  ESC：关闭",
            True,
            COLOR_TEXT_DIM,
        )
        surface.blit(hint, (px + 24, py + 178))

    def draw_overlay(self, surface: pygame.Surface, title: str, subtitle: str) -> None:
        """Draw centered modal overlay for MENU, PAUSED, GAME_OVER, VICTORY."""
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((8, 6, 12, 185))
        surface.blit(dim, (0, 0))
        t_surf = self.font_lg.render(title, True, COLOR_XP_BAR)
        s_surf = self.font_md.render(subtitle, True, COLOR_TEXT)
        surface.blit(t_surf, (SCREEN_WIDTH // 2 - t_surf.get_width() // 2, SCREEN_HEIGHT // 2 - 55))
        surface.blit(s_surf, (SCREEN_WIDTH // 2 - s_surf.get_width() // 2, SCREEN_HEIGHT // 2 + 12))
