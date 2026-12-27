"""Procedural dark-fantasy isometric sprites, loot beams, and torchlight."""

import math
import pygame

from src.entities import Enemy, LootDrop, Player


def draw_player_sprite(
    surface: pygame.Surface,
    sx: float,
    sy: float,
    player: Player,
    time_sec: float,
) -> None:
    """Draw armored dark-fantasy hero with cloak, helm, weapon, and cleave arc."""
    ix, iy = int(sx), int(sy)
    bob = int(math.sin(time_sec * 8.0) * 1.5) if player.move_target else 0

    pygame.draw.ellipse(surface, (12, 10, 16), (ix - 14, iy + 6, 28, 12))

    if player.dash_timer > 0:
        pygame.draw.circle(surface, (120, 200, 255), (ix, iy - 6), 20, 2)

    body_col = (245, 245, 245) if player.hit_flash_timer > 0 else (62, 74, 108)
    cloak_col = player.class_info.cloak_color
    helm_col = (155, 165, 185)

    pygame.draw.polygon(
        surface,
        cloak_col,
        [(ix - 11, iy + 6), (ix + 11, iy + 6), (ix + 7, iy - 10 + bob), (ix - 7, iy - 10 + bob)],
    )
    pygame.draw.rect(surface, body_col, (ix - 8, iy - 12 + bob, 16, 16), border_radius=4)
    pygame.draw.circle(surface, helm_col, (ix, iy - 17 + bob), 7)
    pygame.draw.line(surface, (30, 30, 40), (ix - 4, iy - 17 + bob), (ix + 4, iy - 17 + bob), 2)

    fx, fy = player.facing_x, player.facing_y
    wx_tip = ix + int((fx - fy) * 14)
    wy_tip = iy - 6 + bob + int((fx + fy) * 7)
    pygame.draw.line(surface, (215, 225, 240), (ix + 4, iy - 6 + bob), (wx_tip, wy_tip), 3)

    if player.slash_visual_timer > 0:
        pygame.draw.circle(surface, (255, 225, 130), (ix, iy - 4), 34, 2)


def draw_enemy_sprite(
    surface: pygame.Surface,
    sx: float,
    sy: float,
    enemy: Enemy,
) -> None:
    """Draw distinct procedural silhouettes for Skeleton, Hell Imp, and The Butcher."""
    ix, iy = int(sx), int(sy)
    flash = enemy.hit_flash_timer > 0
    scale = enemy.size

    sw = int(26 * scale)
    pygame.draw.ellipse(surface, (12, 10, 16), (ix - sw // 2, iy + 5, sw, int(11 * scale)))

    if enemy.kind == "boss":
        col = (255, 230, 230) if flash else (165, 32, 42)
        pygame.draw.circle(surface, (95, 15, 20), (ix, iy - 6), int(24 * scale), 2)
        pygame.draw.rect(surface, col, (ix - 15, iy - 22, 30, 28), border_radius=6)
        pygame.draw.polygon(surface, (220, 200, 175), [(ix - 10, iy - 24), (ix - 18, iy - 38), (ix - 4, iy - 26)])
        pygame.draw.polygon(surface, (220, 200, 175), [(ix + 10, iy - 24), (ix + 18, iy - 38), (ix + 4, iy - 26)])
        pygame.draw.circle(surface, (255, 210, 50), (ix - 5, iy - 16), 2)
        pygame.draw.circle(surface, (255, 210, 50), (ix + 5, iy - 16), 2)
    elif enemy.kind == "imp":
        col = (255, 230, 220) if flash else (210, 82, 38)
        pygame.draw.polygon(surface, col, [(ix, iy - 18), (ix - 10, iy + 4), (ix + 10, iy + 4)])
        pygame.draw.circle(surface, (255, 220, 70), (ix - 3, iy - 10), 2)
        pygame.draw.circle(surface, (255, 220, 70), (ix + 3, iy - 10), 2)
    else:
        col = (255, 255, 255) if flash else (200, 195, 180)
        pygame.draw.rect(surface, col, (ix - 6, iy - 12, 12, 15), border_radius=3)
        pygame.draw.circle(surface, col, (ix, iy - 17), 6)
        pygame.draw.circle(surface, (20, 18, 24), (ix - 2, iy - 17), 1)
        pygame.draw.circle(surface, (20, 18, 24), (ix + 2, iy - 17), 1)

    bw = int(30 * scale)
    bh = 4
    bx = ix - bw // 2
    by = iy - int(28 * scale) - 6
    pygame.draw.rect(surface, (25, 10, 12), (bx, by, bw, bh))
    ratio = max(0.0, enemy.hp / max(1.0, enemy.max_hp))
    pygame.draw.rect(surface, (215, 42, 48), (bx, by, int(bw * ratio), bh))


def draw_loot_drop(
    surface: pygame.Surface,
    sx: float,
    sy: float,
    drop: LootDrop,
    time_sec: float,
) -> None:
    """Draw ground item with Diablo-style vertical loot beam for Rare/Legendary."""
    ix, iy = int(sx), int(sy + 8)
    col = drop.item.color
    if drop.item.rarity in ("Rare", "Legendary"):
        beam_h = 54 if drop.item.rarity == "Legendary" else 36
        beam_surf = pygame.Surface((12, beam_h), pygame.SRCALPHA)
        alpha = int(110 + 35 * math.sin(time_sec * 5.0))
        beam_surf.fill((*col, alpha))
        surface.blit(beam_surf, (ix - 6, iy - beam_h))
    pygame.draw.circle(surface, col, (ix, iy), 6)
    pygame.draw.circle(surface, (255, 255, 255), (ix, iy), 6, 1)
