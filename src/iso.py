"""Isometric projection and depth-sorting utilities."""

from typing import Tuple

from src.config import TILE_H, TILE_W


def world_to_screen(
    wx: float,
    wy: float,
    cam_x: float = 0.0,
    cam_y: float = 0.0,
) -> Tuple[float, float]:
    """Convert 2D world tile coordinates (wx, wy) to 2.5D isometric screen coordinates."""
    sx = (wx - wy) * (TILE_W * 0.5) - cam_x
    sy = (wx + wy) * (TILE_H * 0.5) - cam_y
    return sx, sy


def screen_to_world(
    sx: float,
    sy: float,
    cam_x: float = 0.0,
    cam_y: float = 0.0,
) -> Tuple[float, float]:
    """Convert 2.5D isometric screen coordinates back to 2D world tile coordinates."""
    ax = sx + cam_x
    ay = sy + cam_y
    half_w = TILE_W * 0.5
    half_h = TILE_H * 0.5
    wx = (ax / half_w + ay / half_h) * 0.5
    wy = (ay / half_h - ax / half_w) * 0.5
    return wx, wy


def depth_key(wx: float, wy: float) -> float:
    """Return painter's algorithm sort key for isometric depth."""
    return wx + wy
