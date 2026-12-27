"""Procedural dungeon generator with rooms, corridors, pillars, portal, and fog-of-war."""

from dataclasses import dataclass
import math
import random
from typing import List, Optional, Set, Tuple

from src.config import (
    DUNGEON_HEIGHT,
    DUNGEON_WIDTH,
    MAX_ROOMS,
    ROOM_MAX_SIZE,
    ROOM_MIN_SIZE,
    VISION_RADIUS,
)

TILE_VOID = 0
TILE_FLOOR = 1
TILE_WALL = 2
TILE_PILLAR = 3
TILE_PORTAL = 4


@dataclass
class Room:
    """Rectangular dungeon room."""

    x: int
    y: int
    w: int
    h: int

    @property
    def center(self) -> Tuple[int, int]:
        """Return integer center coordinates of the room."""
        return (self.x + self.w // 2, self.y + self.h // 2)

    def intersects(self, other: "Room", padding: int = 1) -> bool:
        """Return True if this room overlaps another room (including padding)."""
        return (
            self.x - padding <= other.x + other.w
            and self.x + self.w + padding >= other.x
            and self.y - padding <= other.y + other.h
            and self.y + self.h + padding >= other.y
        )


class Dungeon:
    """Procedural isometric dungeon map."""

    def __init__(
        self,
        width: int = DUNGEON_WIDTH,
        height: int = DUNGEON_HEIGHT,
        seed: Optional[int] = None,
    ) -> None:
        self.width = width
        self.height = height
        self.rng = random.Random(seed)
        self.tiles: List[List[int]] = [
            [TILE_VOID for _ in range(width)] for _ in range(height)
        ]
        self.rooms: List[Room] = []
        self.explored: Set[Tuple[int, int]] = set()
        self.visible: Set[Tuple[int, int]] = set()
        self.spawn_pos: Tuple[float, float] = (0.0, 0.0)
        self.boss_pos: Tuple[float, float] = (0.0, 0.0)
        self.portal_pos: Tuple[int, int] = (0, 0)
        self.portal_unlocked: bool = False

        self._generate()

    def _generate(self) -> None:
        """Generate rooms, corridors, surrounding walls, pillars, and portal."""
        for _ in range(MAX_ROOMS * 4):
            if len(self.rooms) >= MAX_ROOMS:
                break
            w = self.rng.randint(ROOM_MIN_SIZE, ROOM_MAX_SIZE)
            h = self.rng.randint(ROOM_MIN_SIZE, ROOM_MAX_SIZE)
            x = self.rng.randint(2, self.width - w - 3)
            y = self.rng.randint(2, self.height - h - 3)
            new_room = Room(x, y, w, h)
            if any(new_room.intersects(r) for r in self.rooms):
                continue

            self._carve_room(new_room)
            if self.rooms:
                prev_cx, prev_cy = self.rooms[-1].center
                new_cx, new_cy = new_room.center
                if self.rng.random() < 0.5:
                    self._carve_h_corridor(prev_cx, new_cx, prev_cy)
                    self._carve_v_corridor(prev_cy, new_cy, new_cx)
                else:
                    self._carve_v_corridor(prev_cy, new_cy, prev_cx)
                    self._carve_h_corridor(prev_cx, new_cx, new_cy)
            self.rooms.append(new_room)

        self._build_walls()
        self._place_pillars()

        if self.rooms:
            sx, sy = self.rooms[0].center
            self.spawn_pos = (sx + 0.5, sy + 0.5)
            bx, by = self.rooms[-1].center
            self.boss_pos = (bx + 0.5, by + 0.5)
            self.portal_pos = (bx, by)
            self.tiles[by][bx] = TILE_PORTAL

    def _carve_room(self, room: Room) -> None:
        for y in range(room.y, room.y + room.h):
            for x in range(room.x, room.x + room.w):
                self.tiles[y][x] = TILE_FLOOR

    def _carve_h_corridor(self, x1: int, x2: int, y: int) -> None:
        for x in range(min(x1, x2), max(x1, x2) + 1):
            self.tiles[y][x] = TILE_FLOOR
            if y + 1 < self.height - 1:
                self.tiles[y + 1][x] = TILE_FLOOR

    def _carve_v_corridor(self, y1: int, y2: int, x: int) -> None:
        for y in range(min(y1, y2), max(y1, y2) + 1):
            self.tiles[y][x] = TILE_FLOOR
            if x + 1 < self.width - 1:
                self.tiles[y][x + 1] = TILE_FLOOR

    def _build_walls(self) -> None:
        """Place wall tiles around every floor tile adjacent to void."""
        for y in range(1, self.height - 1):
            for x in range(1, self.width - 1):
                if self.tiles[y][x] != TILE_VOID:
                    continue
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if self.tiles[y + dy][x + dx] == TILE_FLOOR:
                            self.tiles[y][x] = TILE_WALL
                            break
                    if self.tiles[y][x] == TILE_WALL:
                        break

    def _place_pillars(self) -> None:
        """Place decorative pillars in larger rooms (excluding spawn & boss rooms)."""
        for room in self.rooms[1:-1]:
            if room.w >= 7 and room.h >= 7 and self.rng.random() < 0.65:
                cx, cy = room.center
                offsets = [(-2, -2), (2, -2), (-2, 2), (2, 2)]
                for ox, oy in offsets:
                    px, py = cx + ox, cy + oy
                    if self.tiles[py][px] == TILE_FLOOR:
                        self.tiles[py][px] = TILE_PILLAR

    def is_walkable(self, wx: float, wy: float) -> bool:
        """Return True if world coordinate (wx, wy) is walkable."""
        tx, ty = int(math.floor(wx)), int(math.floor(wy))
        if tx < 0 or ty < 0 or tx >= self.width or ty >= self.height:
            return False
        return self.tiles[ty][tx] in (TILE_FLOOR, TILE_PORTAL)

    def update_visibility(self, px: float, py: float, radius: float = VISION_RADIUS) -> None:
        """Update visible and explored tile sets around player position."""
        self.visible.clear()
        r_int = int(math.ceil(radius))
        r_sq = radius * radius
        cx, cy = int(math.floor(px)), int(math.floor(py))
        for ty in range(max(0, cy - r_int), min(self.height, cy + r_int + 1)):
            for tx in range(max(0, cx - r_int), min(self.width, cx + r_int + 1)):
                if (tx - px + 0.5) ** 2 + (ty - py + 0.5) ** 2 <= r_sq:
                    if self.tiles[ty][tx] != TILE_VOID:
                        self.visible.add((tx, ty))
                        self.explored.add((tx, ty))
