"""Transparent, code-native neon illustrations and a cached PNG asset library.

The shipped PNGs are used at runtime. Rebuild: python -B -m game.ui.ui_assets --build
Missing files fall back to the same native artwork without writing to disk.
"""
import argparse
import math
from pathlib import Path
from game import RESOURCE_ROOT
import pygame
from game.systems.progression import UPGRADES, PART_TYPES
from game.entities.ships import SHIPS, SILHOUETTES, SHIP_SHAPES

V = pygame.Vector2
ROOT = RESOURCE_ROOT / "assets" / "images" / "ui"
WHITE = (228, 248, 255)
SCALE = 6


class Painter:
    def __init__(self, color):
        self.color = color
        self.ink = pygame.Surface((128 * SCALE, 128 * SCALE), pygame.SRCALPHA)
        self.light = pygame.Surface(self.ink.get_size(), pygame.SRCALPHA)

    def points(self, values):
        return [(round(x * SCALE), round(y * SCALE)) for x, y in values]

    def line(self, points, color=None, width=2, glow=False):
        color = color or self.color
        coords = self.points(points)
        if glow:
            for extra, alpha in ((8, 10), (5, 22), (2, 45)):
                pygame.draw.lines(self.light, (*color[:3], alpha), False, coords, max(1, round((width + extra) * SCALE)))
        pygame.draw.lines(self.ink, color, False, coords, max(1, round(width * SCALE)))

    def poly(self, points, color=None, fill=None, width=2):
        color = color or self.color
        coords = self.points(points)
        if fill is not False:
            pygame.draw.polygon(self.ink, fill or tuple(max(9, c // 6) for c in color[:3]), coords)
        pygame.draw.polygon(self.ink, color, coords, max(1, round(width * SCALE)))

    def circle(self, center, radius, color=None, width=2, fill=None, glow=False):
        color = color or self.color
        point = self.points([center])[0]
        if glow:
            for extra, alpha in ((8, 9), (5, 22), (2, 50)):
                pygame.draw.circle(self.light, (*color[:3], alpha), point, round((radius + extra) * SCALE))
        if fill is not None:
            pygame.draw.circle(self.ink, fill, point, round(radius * SCALE))
        pygame.draw.circle(self.ink, color, point, round(radius * SCALE), max(0, round(width * SCALE)))

    def arc(self, center, radius, start, end, color=None, width=2):
        color = color or self.color
        x, y = center
        rect = pygame.Rect(round((x - radius) * SCALE), round((y - radius) * SCALE),
                           round(radius * 2 * SCALE), round(radius * 2 * SCALE))
        pygame.draw.arc(self.ink, color, rect, start, end, max(1, round(width * SCALE)))

    def plate(self, x, y, w, h, color=None):
        color = color or self.color
        points = [(x + 7, y), (x + w - 7, y), (x + w, y + 7), (x + w, y + h - 7),
                  (x + w - 7, y + h), (x + 7, y + h), (x, y + h - 7), (x, y + 7)]
        self.poly(points, color)
        self.line([(x + 9, y + 5), (x + w - 10, y + 5)], WHITE, 1)
        self.line([(x + w - 5, y + 12), (x + w - 5, y + h - 12)], tuple(c // 2 for c in color), 1)

    def crystal(self, center, radius=14, color=None):
        color = color or self.color
        x, y = center
        self.poly([(x, y - radius), (x + radius * .72, y), (x, y + radius), (x - radius * .72, y)], color)
        self.line([(x, y - radius + 3), (x, y + radius - 3)], WHITE, 1, True)
        self.line([(x - radius * .5, y), (x, y - radius + 3), (x + radius * .5, y)], color, 1)

    def result(self, size=128):
        image = pygame.Surface(self.ink.get_size(), pygame.SRCALPHA)
        image.blit(self.light, (0, 0))
        image.blit(self.ink, (0, 0))
        return pygame.transform.smoothscale(image, (size, size))


def regular(center, radius, sides, angle=-math.pi / 2):
    return [V(center) + V(math.cos(angle + i * math.tau / sides), math.sin(angle + i * math.tau / sides)) * radius
            for i in range(sides)]


def engine(p, center=(64, 56), color=None):
    c = color or p.color
    x, y = center
    p.poly([(x - 20, y - 27), (x + 20, y - 27), (x + 28, y + 12), (x + 16, y + 24),
            (x - 16, y + 24), (x - 28, y + 12)], c)
    for offset in (-10, 0, 10):
        p.line([(x + offset, y - 17), (x + offset, y + 9)], WHITE if offset == 0 else c, 2)
    p.plate(x - 20, y + 13, 40, 13, c)
    p.poly([(x - 12, y + 28), (x, y + 55), (x + 12, y + 28)], c, fill=(c[0] // 3, c[1] // 3, c[2] // 3))
    p.line([(x, y + 27), (x, y + 44)], WHITE, 3, True)


def drone(p, ranged=False):
    p.poly(regular((64, 61), 23, 6), width=2)
    p.circle((64, 61), 10, WHITE, 2, glow=True)
    p.circle((64, 61), 4, p.color, 0)
    p.line([(64, 37), (64, 22), (72, 17)], p.color, 2)
    p.circle((73, 17), 3, WHITE, 0, glow=True)
    for sign in (-1, 1):
        p.poly([(64 + sign * 23, 51), (64 + sign * 43, 38), (64 + sign * 41, 72), (64 + sign * 23, 78)])
        if ranged:
            p.plate(64 + sign * 36 - 5, 34, 10, 43)
            p.line([(64 + sign * 36, 15), (64 + sign * 36, 34)], WHITE, 2, True)
        else:
            p.poly([(64 + sign * 23, 77), (64 + sign * 48, 96), (64 + sign * 27, 91), (64 + sign * 9, 81)], WHITE)
    p.line([(55, 88), (64, 97), (73, 88)], p.color, 2, True)


def render_upgrade(key, size=128):
    p = Painter(UPGRADES[key]["color"])
    if key == "damage":
        for x in (43, 81):
            p.plate(x - 11, 51, 22, 57)
            p.plate(x - 7, 25, 14, 38)
            p.line([(x, 17), (x, 5)], WHITE, 2, True)
            p.line([(x - 12, 18), (x + 12, 18)], p.color, 2, True)
        p.poly([(27, 89), (97, 89), (104, 108), (20, 108)])
    elif key == "firerate":
        p.poly(regular((64, 70), 36, 8))
        p.circle((64, 70), 24, WHITE, 2)
        for angle in range(0, 360, 60):
            q = V(64, 70) + V(15, 0).rotate(angle)
            p.circle(q, 5, p.color, 2, fill=(18, 29, 43))
        p.circle((64, 70), 5, p.color, 0, glow=True)
        for x, y in ((24, 24), (48, 16), (72, 10)):
            p.line([(x, y), (x + 15, y + 9), (x + 5, y + 17)], WHITE, 2, True)
        p.line([(102, 47), (112, 57), (112, 92)], p.color, 3)
    elif key == "speed":
        engine(p)
        for x in (20, 108):
            p.line([(x, 61), (x, 88), (x + (-5 if x < 64 else 5), 99)], p.color, 2, True)
    elif key == "hull":
        p.poly([(64, 15), (108, 40), (101, 88), (64, 113), (27, 88), (20, 40)])
        p.poly([(64, 29), (91, 46), (87, 80), (64, 96), (41, 80), (37, 46)], WHITE, fill=(17, 48, 44), width=1)
        p.line([(64, 43), (64, 81)], p.color, 10, True)
        p.line([(45, 62), (83, 62)], p.color, 10, True)
    elif key == "armor":
        for shift in (13, 5, -4):
            p.poly([(64, 16 + shift), (106, 34 + shift), (98, 77 + shift), (64, 109 + shift),
                    (30, 77 + shift), (22, 34 + shift)], width=2)
        p.line([(64, 28), (64, 91)], WHITE, 2)
        p.line([(34, 46), (64, 58), (94, 46)], p.color, 2, True)
    elif key == "magnet":
        p.plate(24, 31, 23, 53)
        p.plate(81, 31, 23, 53)
        p.line([(35, 83), (35, 99), (93, 99), (93, 83)], p.color, 13, True)
        p.line([(26, 45), (45, 45)], WHITE, 4)
        p.line([(83, 45), (102, 45)], WHITE, 4)
        p.crystal((64, 24), 12)
        p.crystal((62, 59), 8)
        p.arc((64, 61), 48, .25, 1.0, p.color, 1)
        p.arc((64, 61), 48, 2.1, 2.9, p.color, 1)
    elif key == "melee_drone":
        drone(p)
    elif key == "ranged_drone":
        drone(p, True)
    elif key == "missiles":
        for x, shift in ((43, 11), (85, -8)):
            p.poly([(x, 15 + shift), (x + 10, 34 + shift), (x + 10, 81 + shift),
                    (x + 17, 98 + shift), (x, 90 + shift), (x - 17, 98 + shift),
                    (x - 10, 81 + shift), (x - 10, 34 + shift)])
            p.line([(x - 7, 39 + shift), (x + 7, 39 + shift)], WHITE, 2)
            p.line([(x, 94 + shift), (x, 110 + shift)], WHITE, 3, True)
    elif key == "laser":
        p.plate(34, 69, 60, 36)
        p.poly([(29, 67), (47, 44), (81, 44), (99, 67), (81, 85), (47, 85)])
        p.circle((64, 64), 15, WHITE, 2, glow=True)
        for x in (60, 64, 68):
            p.line([(x, 48), (x, 8)], WHITE if x == 64 else p.color, 2, True)
        p.line([(43, 18), (52, 22)], p.color, 2)
        p.line([(76, 22), (85, 18)], p.color, 2)
    elif key == "orbs":
        p.circle((64, 64), 36, tuple(c // 2 for c in p.color), 2)
        p.circle((64, 64), 19, WHITE, 1)
        p.circle((64, 64), 9, p.color, 0, glow=True)
        for angle in (-90, 30, 150):
            q = V(64, 64) + V(39, 0).rotate(angle)
            p.circle(q, 12, p.color, 2, fill=(45, 24, 68), glow=True)
            p.circle(q, 5, WHITE, 0)
    elif key == "shield":
        p.poly(regular((64, 99), 27, 6))
        p.circle((64, 62), 41, p.color, 2, glow=True)
        for center in ((64, 38), (43, 53), (85, 53), (64, 69)):
            p.poly(regular(center, 12, 6), fill=False, width=1)
        p.line([(45, 100), (83, 100)], WHITE, 3)
        p.line([(64, 91), (64, 77)], WHITE, 2, True)
    elif key == "cloak":
        p.poly([(64, 20), (98, 97), (64, 79), (30, 97)], color=tuple(c // 2 for c in p.color))
        for y, left, right in ((38, 57, 71), (52, 51, 78), (66, 45, 84), (80, 39, 90), (94, 32, 97)):
            p.line([(left, y), (right, y)], WHITE if y == 66 else p.color, 3, True)
        p.arc((64, 63), 49, -.3, 1.0, p.color, 2)
        p.arc((64, 63), 49, 2.0, 3.4, p.color, 2)
        for q in ((18, 33), (111, 89), (20, 103)):
            p.circle(q, 3, p.color, 1, glow=True)
    elif key == "lifesteal":
        p.poly(regular((64, 66), 40, 6), width=2)
        p.poly([(64, 27), (87, 63), (88, 79), (77, 94), (51, 94), (40, 79), (41, 63)], width=2)
        p.line([(64, 53), (64, 81)], WHITE, 7, True)
        p.line([(50, 67), (78, 67)], WHITE, 7, True)
        for x, sign in ((18, 1), (110, -1)):
            p.line([(x, 45), (x + sign * 16, 57), (x + sign * 16, 48)], width=3, glow=True)
        p.arc((64, 66), 49, .3, 1.3, width=2)
        p.arc((64, 66), 49, 3.4, 4.5, width=2)
    elif key == "repair":
        p.plate(34, 35, 60, 60)
        p.line([(64, 44), (64, 84)], WHITE, 10, True)
        p.line([(44, 64), (84, 64)], WHITE, 10, True)
        for angle in range(0, 360, 60):
            q = V(64, 64) + V(48, 0).rotate(angle)
            p.poly(regular(q, 6, 6), width=1)
            p.line([q, V(64, 64) + V(36, 0).rotate(angle)], p.color, 1, True)
    elif key == "crit":
        p.circle((64, 64), 38, p.color, 2)
        p.circle((64, 64), 22, WHITE, 2)
        for angle in range(0, 360, 90):
            d = V(1, 0).rotate(angle)
            p.line([V(64, 64) + d * 24, V(64, 64) + d * 50], p.color, 3, True)
        p.poly([(64, 44), (72, 60), (88, 64), (72, 68), (64, 84), (56, 68), (40, 64), (56, 60)], WHITE, fill=p.color, width=2)
    elif key == "crit_damage":
        p.poly([(64, 16), (78, 50), (112, 64), (78, 78), (64, 112), (50, 78), (16, 64), (50, 50)], p.color, width=3)
        p.poly([(64, 34), (73, 55), (94, 64), (73, 73), (64, 94), (55, 73), (34, 64), (55, 55)], WHITE, fill=p.color, width=2)
        p.circle((64, 64), 9, WHITE, 2, glow=True)
    elif key == "pierce":
        for offset in (-18, 0, 18):
            p.poly([(24 + offset, 26), (34 + offset, 26), (34 + offset, 102), (24 + offset, 102)], tuple(c // 2 for c in p.color), width=1)
        p.line([(16, 64), (104, 64)], p.color, 6, True)
        p.line([(16, 64), (108, 64)], WHITE, 2, True)
        p.poly([(114, 64), (88, 48), (94, 64), (88, 80)], WHITE, fill=p.color, width=2)
    elif key == "energy_core":
        p.poly(regular((64, 64), 44, 6), width=3)
        p.circle((64, 64), 28, p.color, 2, glow=True)
        p.poly([(69, 30), (49, 64), (63, 64), (58, 98), (79, 60), (65, 60)], WHITE, fill=p.color, width=2)
    elif key == "heavy_amp":
        p.poly([(64, 16), (92, 46), (82, 46), (96, 86), (64, 112), (32, 86), (46, 46), (36, 46)], width=3)
        p.poly([(64, 34), (78, 64), (64, 94), (50, 64)], WHITE, fill=p.color, width=2)
        for sign in (-1, 1):
            p.line([(64 + sign * 42, 32), (64 + sign * 48, 64), (64 + sign * 42, 96)], p.color, 3, True)
    elif key == "nova_burst":
        for r in (44, 30, 16):
            p.circle((64, 64), r, p.color if r != 16 else WHITE, 3 if r == 44 else 2, glow=(r != 30))
        for angle in range(0, 360, 45):
            d = V(1, 0).rotate(angle)
            p.line([V(64, 64) + d * 22, V(64, 64) + d * 50], WHITE if angle % 90 == 0 else p.color, 2, True)
    elif key == "chain_lightning":
        p.circle((26, 32), 11, p.color, 2, glow=True)
        p.circle((102, 36), 11, p.color, 2, glow=True)
        p.circle((64, 98), 12, p.color, 2, glow=True)
        p.line([(34, 36), (56, 44), (68, 28), (92, 36)], WHITE, 3, True)
        p.line([(96, 46), (76, 66), (84, 74), (70, 88)], p.color, 3, True)
        p.line([(30, 42), (46, 68), (38, 76), (56, 90)], p.color, 3, True)
    elif key == "thorns":
        p.circle((64, 64), 24, p.color, 3, glow=True)
        for angle in range(0, 360, 45):
            d = V(1, 0).rotate(angle)
            s = d.rotate(90)
            p.poly([V(64, 64) + d * 24 + s * 7, V(64, 64) + d * 52, V(64, 64) + d * 24 - s * 7], WHITE, fill=p.color, width=2)
        p.circle((64, 64), 10, WHITE, 2)
    elif key == "bounty":
        p.poly(regular((64, 64), 40, 8), width=3)
        p.circle((64, 64), 26, WHITE, 2)
        p.crystal((64, 64), 18, p.color)
        for angle in (-45, 45, 135, 225):
            d = V(1, 0).rotate(angle)
            p.line([V(64, 64) + d * 34, V(64, 64) + d * 50], p.color, 3, True)
    else:
        raise KeyError(key)
    return p.result(size)


def render_component(key, size=128):
    ship_id, kind = key.split(":")
    ship = SHIPS[ship_id]
    p = Painter(ship["color"])
    tier = ship["tier"]
    number = list(SHIPS).index(ship_id)
    if kind == "chassis":
        points = [(64 + y * 1.05, 68 - x * 1.2) for x, y in SHIP_SHAPES.get(ship_id,SILHOUETTES[ship["branch"]])]
        p.poly(points, width=3)
        p.line([(64, 25), (64, 88)], WHITE, 2)
        p.poly([(64, 42), (76, 68), (64, 82), (52, 68)], WHITE, width=1)
        for sign in (-1, 1):
            p.line([(64 + sign * 9, 67), (64 + sign * (28 + tier * 4), 85),
                    (64 + sign * (24 + tier * 4), 99)], p.color, 3, True)
            p.circle((64 + sign * 31, 100), 4, WHITE, 1)
        if tier == 2:
            p.arc((64, 68), 46, .2, 2.9, p.color, 1)
        p.line([(43, 112), (85, 112)], p.color, 2)
        for index in range(tier + 1):
            p.circle((59 + index * 10, 112), 2, WHITE, 0)
    elif kind == "weapon":
        mode = ship["mode"]
        if mode in ("melee", "fan"):
            p.poly(regular((64, 65), 20, 6))
            blades = 3 if mode == "fan" else 2
            for index in range(blades):
                direction = V(1, 0).rotate(index * 360 / blades - 90)
                side = direction.rotate(90)
                p.poly([V(64, 65) + direction * 19, V(64, 65) + direction * 49 + side * 20,
                        V(64, 65) + direction * 37 - side * 5], WHITE, width=2)
                p.arc((64, 65), 45, index * math.tau / blades, index * math.tau / blades + .8, width=2)
        elif mode == "dash":
            engine(p, (64, 53))
            for sign in (-1, 1):
                p.poly([(64 + sign * 24, 37), (64 + sign * 46, 19), (64 + sign * 38, 83),
                        (64 + sign * 24, 67)], WHITE)
        elif mode in ("laser","pulse_laser"):
            p.poly(regular((64, 75), 36, 6))
            p.crystal((64, 71), 22, WHITE)
            p.line([(64, 48), (64, 9)], p.color, 6, True)
            p.line([(64, 48), (64, 9)], WHITE, 2)
            if mode=="pulse_laser":
                for x in (18,34,94,110):
                    p.poly([(x,53),(x+5,68),(x+5,100),(x-5,100),(x-5,68)])
        elif mode == "charge":
            for x in (42, 86):
                p.plate(x - 7, 21, 14, 75)
                for y in (32, 49, 66):
                    p.line([(x - 10, y), (x + 10, y)], WHITE, 2)
            p.circle((64, 32), 12, p.color, 2, glow=True)
            p.line([(37, 102), (91, 102)], p.color, 5)
        else:
            count = min(5, ship["shots"])
            for index in range(count):
                x = 64 + (index - (count - 1) / 2) * (19 if count >= 3 else 30)
                offset = abs(index - (count - 1) / 2) * 8
                p.plate(x - 7, 19 + offset, 14, 65)
                p.line([(x - 5, 31 + offset), (x + 5, 31 + offset)], WHITE, 2)
                p.line([(x, 13 + offset), (x, 5 + offset)], WHITE, 2, True)
            p.plate(28, 80, 72, 27)
            if ship_id == "tempest":
                p.circle((64, 56), 24, WHITE, 2)
                for angle in range(0, 360, 60):
                    p.circle(V(64, 56) + V(15, 0).rotate(angle), 4, p.color, 1)
            if ship.get("missiles"):
                for x in (20, 108):
                    p.poly([(x, 56), (x + 5, 70), (x + 5, 100), (x - 5, 100), (x - 5, 70)])
    elif kind == "core":
        sides = {"single": 8, "twin": 6, "spread": 5, "melee": 4}[ship["branch"]]
        p.poly(regular((64, 64), 42, sides), width=3)
        p.poly(regular((64, 64), 30, sides, angle=-math.pi / 2 + .18), WHITE, width=1)
        ports = 3 + number % 3
        for index in range(ports):
            direction = V(1, 0).rotate(index * 360 / ports - 90)
            q = V(64, 64) + direction * 47
            p.circle(q, 5, p.color, 2)
            p.line([q, V(64, 64) + direction * 28], p.color, 2, True)
        p.crystal((64, 64), 22 if tier == 2 else 17, WHITE)
        p.circle((64, 64), 7, p.color, 0, glow=True)
        if tier == 2:
            p.arc((64, 64), 54, -.3, 2.1, p.color, 1)
    else:
        raise KeyError(key)
    return p.result(size)


def render_utility(key, size=128):
    p = Painter((255, 214, 108) if key == "credits" else (96, 222, 235))
    if key == "credits":
        for x, y in ((45, 80), (66, 60), (86, 40)):
            p.poly(regular((x, y), 25, 6))
            p.poly(regular((x, y), 17, 6), WHITE, fill=False, width=1)
            p.line([(x - 7, y - 7), (x + 7, y - 7), (x + 7, y + 7), (x - 7, y + 7)], p.color, 3)
    elif key == "cargo":
        p.poly([(20, 45), (64, 21), (108, 45), (108, 93), (64, 114), (20, 93)])
        p.line([(20, 45), (64, 68), (108, 45)], WHITE, 2)
        p.line([(64, 68), (64, 112)], p.color, 3)
        p.line([(42, 34), (86, 56), (86, 84)], p.color, 5, True)
        p.line([(32, 69), (51, 80), (51, 92), (32, 81)], WHITE, 2)
    else:
        raise KeyError(key)
    return p.result(size)


def render_support(key, size=128):
    """World-size pieces use the same shapes/colors as their upgrade card."""
    if key == "orb":
        p = Painter(UPGRADES["orbs"]["color"])
        p.circle((64, 64), 35, p.color, 4, fill=(45, 24, 68), glow=True)
        p.circle((64, 64), 14, WHITE, 0)
    elif key == "missile":
        p = Painter(UPGRADES["missiles"]["color"])
        p.poly([(64, 13), (77, 36), (77, 82), (89, 103), (64, 93),
                (39, 103), (51, 82), (51, 36)])
        p.line([(54, 42), (74, 42)], WHITE, 3)
        p.line([(64, 98), (64, 116)], WHITE, 4, True)
    else:
        raise KeyError(key)
    return p.result(size)


class IconLibrary:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.originals = {}
        self.scaled = {}

    def path(self, group, key):
        return self.root / group / (key.replace(":", "_") + ".png")

    def get(self, group, key, size=64, dim=False):
        size = max(8, int(size))
        cache_key = (group, key, size, bool(dim))
        if cache_key not in self.scaled:
            original_key = (group, key)
            if original_key not in self.originals:
                try:
                    self.originals[original_key] = pygame.image.load(str(self.path(group, key)))
                except (OSError, pygame.error):
                    renderer = {"upgrades": render_upgrade, "components": render_component, "utility": render_utility, "support": render_support}[group]
                    self.originals[original_key] = renderer(key)
            image = pygame.transform.smoothscale(self.originals[original_key], (size, size))
            if dim:
                image.set_alpha(60)
            self.scaled[cache_key] = image
        return self.scaled[cache_key]

    def draw(self, surface, group, key, center, size=64, dim=False, angle=None):
        image = self.get(group, key, size, dim)
        if angle is not None:
            image = pygame.transform.rotate(image, -math.degrees(angle) - 90)
        surface.blit(image, image.get_rect(center=center))

    def build(self):
        count = 0
        for group, keys, renderer in (
                ("upgrades", UPGRADES, render_upgrade),
                ("components", (f"{ship}:{kind}" for ship in SHIPS if ship != "falcon" for kind in PART_TYPES), render_component),
                ("utility", ("credits", "cargo"), render_utility),
                ("support", ("orb", "missile"), render_support)):
            for key in keys:
                target = self.path(group, key)
                target.parent.mkdir(parents=True, exist_ok=True)
                pygame.image.save(renderer(key), str(target))
                count += 1
        return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Rebuild all transparent PNG UI assets.")
    args = parser.parse_args()
    if args.build:
        print(f"Saved {IconLibrary().build()} UI images to {ROOT}")
    else:
        parser.print_help()
