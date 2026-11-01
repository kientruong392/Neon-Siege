"""Code-native neon scenery, sharing the fleet/upgrade illustration language.

Only the harbor's deck/background remains mechanical. All scenery sprites are
rendered in code and cached; no external environment bitmap assets are needed.
"""
from collections import OrderedDict
import pygame
from ui_assets import Painter, regular
from effects import draw_neon_halo

V = pygame.Vector2
WHITE = (228, 248, 255)
COLORS = {"mine": (255, 96, 126), "barrel": (255, 180, 83),
          "relay": (89, 236, 240), "asteroid": (101, 178, 250),
          "rust_rock": (255, 146, 96), "wreck": (163, 136, 255),
          "station": (193, 213, 235), "satellite": (100, 187, 255),
          "engine": (255, 173, 95), "battery": (129, 235, 159),
          "cargo": (195, 143, 255), "antenna": (114, 196, 255),
          "crane": (255, 207, 106)}


def render_environment(key):
    p = Painter(COLORS[key])
    if key == "mine":
        p.poly(regular((64, 64), 29, 8), width=3)
        for angle in range(0, 360, 60):
            a = V(64, 64) + V(29, 0).rotate(angle)
            b = V(64, 64) + V(48, 0).rotate(angle)
            side = V(0, 6).rotate(angle)
            p.poly([a - side, b, a + side], WHITE, width=1)
        p.circle((64, 64), 14, glow=True)
        p.circle((64, 64), 5, WHITE, 0)
    elif key == "barrel":
        p.poly(regular((64, 64), 43, 8), width=3)
        p.poly(regular((64, 64), 30, 8), WHITE, width=1)
        p.circle((64, 64), 16, glow=True)
        for x in (27, 101):
            p.plate(x - 6, 44, 12, 40)
        p.line([(54, 57), (64, 48), (75, 57), (64, 79), (54, 57)], WHITE, 2, True)
    elif key == "relay":
        p.poly(regular((64, 64), 26, 6), width=3)
        for angle in (45, 135, 225, 315):
            f, s = V(1, 0).rotate(angle), V(0, 1).rotate(angle)
            p.line([V(64, 64) + f * 24, V(64, 64) + f * 43], width=3)
            p.poly([V(64, 64) + f * x + s * y for x, y in ((31, -9), (48, -9), (48, 9), (31, 9))])
        p.circle((64, 64), 15, WHITE, 2, glow=True)
        p.circle((64, 64), 6, width=0, glow=True)
    elif key in ("asteroid", "rust_rock"):
        vertices = [(64, 13), (92, 23), (111, 50), (103, 88), (77, 112), (38, 103), (15, 77), (24, 37)]
        if key == "rust_rock":
            vertices = [(18, 30), (64, 15), (108, 38), (96, 69), (111, 91), (74, 112), (24, 92), (31, 62)]
        p.poly(vertices, width=3)
        p.line([(29, 42), (61, 35), (83, 52), (68, 75), (43, 89)], WHITE, 1)
        p.line([(61, 35), (58, 18)], width=2, glow=True)
        p.line([(68, 75), (95, 91)], width=2, glow=True)
        p.poly([(35, 51), (47, 45), (54, 60), (41, 71)], width=1)
    elif key == "wreck":
        p.poly([(18, 24), (84, 15), (111, 49), (97, 61), (111, 94), (72, 111),
                (53, 88), (22, 100), (30, 64)], width=3)
        p.line([(35, 29), (83, 39), (92, 83), (66, 95)], WHITE, 1)
        p.line([(27, 55), (61, 61), (54, 89)], width=2, glow=True)
        for x in (36, 52, 68):
            p.line([(x, 13), (x + 8, 33)], width=3)
    elif key == "station":
        # Filled roof and arms form the physical hull; no hollow center.
        p.poly(regular((64, 64), 42, 12), width=2)
        p.circle((64, 64), 34, (92, 177, 255), 2, glow=True)
        p.poly(regular((64, 64), 25, 8), width=2)
        p.poly(regular((64, 64), 15, 8), WHITE, width=1)
        p.poly([(67, 44), (52, 66), (63, 66), (59, 84), (78, 59), (66, 59)],
               color=(105, 192, 255), fill=(28, 93, 169), width=2)
        p.line([(67, 47), (56, 64), (66, 64), (61, 79)], (210, 239, 255), 2, True)
        for sign in (-1, 1):
            x = 64 + sign * 44
            p.plate(x - 6, 55, 12, 18)
            p.plate(4 if sign < 0 else 104, 31 if sign < 0 else 49, 20, 47)
            for y in (42, 55, 68):
                p.line([(5 if sign < 0 else 105, y), (22 if sign < 0 else 122, y)], WHITE, 1)
        p.plate(59, 12, 10, 24)
        p.line([(64, 3), (64, 12)], WHITE, 2, True)
        p.plate(54, 97, 20, 28)
        p.line([(57, 122), (57, 103), (71, 103), (71, 122)], WHITE, 2, True)
        for angle in (-145, -95, -45, 10, 160):
            f = V(1, 0).rotate(angle)
            q = V(64, 64) + f * 37
            p.circle(q, 3, WHITE, 0, glow=True)
        p.line([(86, 35), (100, 19), (116, 24)], width=2)
        p.circle((115, 24), 4, WHITE, 1)
    elif key == "satellite":
        for x in (14, 82):
            p.plate(x, 39, 32, 49)
            for y in (52, 64, 76):
                p.line([(x + 3, y), (x + 29, y)], WHITE, 1)
        p.line([(45, 64), (83, 64)], width=4)
        p.plate(53, 47, 22, 34)
        p.circle((64, 64), 6, WHITE, 1, glow=True)
        p.line([(64, 46), (64, 23), (73, 17)], width=2)
    elif key == "engine":
        p.plate(35, 26, 58, 65)
        for x in (44, 64, 84):
            p.line([(x, 38), (x, 79)], WHITE, 2)
        p.poly([(37, 91), (91, 91), (103, 108), (25, 108)])
        p.line([(49, 104), (79, 104)], width=3, glow=True)
    elif key == "battery":
        p.plate(25, 32, 78, 69)
        for x in (40, 64, 88):
            p.plate(x - 7, 41, 14, 50)
            p.line([(x, 51), (x, 77)], WHITE, 3, True)
        p.line([(52, 32), (52, 22), (76, 22), (76, 32)], width=3)
    elif key == "cargo":
        for x, y in ((21, 43), (63, 43), (42, 79)):
            p.poly([(x, y), (x + 17, y - 9), (x + 36, y), (x + 36, y + 23),
                    (x + 18, y + 33), (x, y + 23)])
            p.line([(x, y), (x + 18, y + 9), (x + 36, y)], WHITE, 1)
            p.line([(x + 18, y + 9), (x + 18, y + 33)], width=2)
    elif key == "antenna":
        p.plate(33, 91, 62, 18)
        p.line([(64, 92), (64, 55)], width=5)
        p.poly([(29, 32), (37, 58), (64, 73), (91, 58), (99, 32)], width=2)
        p.line([(36, 37), (64, 50), (91, 37)], WHITE, 1)
        p.line([(64, 50), (72, 20)], WHITE, 2, True)
        p.circle((73, 17), 4, width=1, glow=True)
    elif key == "crane":
        p.plate(28, 86, 50, 22)
        p.line([(52, 86), (52, 48), (81, 22), (106, 42)], width=8)
        p.line([(52, 86), (52, 48), (81, 22), (106, 42)], WHITE, 2)
        p.circle((52, 49), 8, width=2, glow=True)
        p.line([(105, 42), (105, 65), (96, 73), (88, 65)], width=3)
    return p.result(768 if key == "station" else 192)


class EnvironmentArt:
    def __init__(self):
        self.sources = {}
        self.cache = OrderedDict()
        self.limit = 192

    def source(self, key):
        if key not in self.sources:
            self.sources[key] = render_environment(key)
        return self.sources[key]

    def get(self, key, size, angle=0, dim=False):
        size = (int(size), int(size)) if isinstance(size, (float, int)) else tuple(map(int, size))
        cache_key = (key, size, int(angle // 10) * 10, bool(dim))
        if cache_key not in self.cache:
            image = self.source(key)
            if cache_key[2]:
                image = pygame.transform.rotate(image, cache_key[2])
            image = pygame.transform.smoothscale(image, size)
            if dim:
                image.set_alpha(65)
            self.cache[cache_key] = image
            while len(self.cache) > self.limit:
                self.cache.popitem(last=False)
        else:
            self.cache.move_to_end(cache_key)
        return self.cache[cache_key]

    def draw(self, surface, key, point, size, angle=0, dim=False):
        image = self.get(key, size, angle, dim)
        if not dim:
            radius = min(image.get_width(),image.get_height()) * .65
            draw_neon_halo(surface,point,(90,165,255) if key == "station" else COLORS[key],radius,75)
        surface.blit(image, image.get_rect(center=point))


ART = EnvironmentArt()


def draw_satellite(surface, point, angle=0, scale=1):
    ART.draw(surface, "satellite", point, max(12, round(106 * scale)), angle)
