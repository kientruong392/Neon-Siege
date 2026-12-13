"""A main-thread flight briefing; its progress only follows completed work."""
from functools import lru_cache
import math
import random
import time

import pygame

from game.entities.ships import SHIPS, draw_ship
from game.rendering.effects import draw_neon_halo

V = pygame.Vector2
WHITE = (233, 248, 255)
MUTED = (133, 165, 191)
CYAN = (91, 235, 236)
TIPS = (
    "Collect EXP up close. Destroying enemies alone does not grant experience.",
    "Space boosts in your movement direction and prevents damage during the dash.",
    "Hold Shift for nitro. Save some energy for an emergency Space boost.",
    "Armor never repairs itself in combat. Recharge it inside a station hangar.",
    "Rest stations appear every five sectors. Enter the service hangar with E.",
    "Retreat secures your credits and ship parts. A failed run loses its cargo.",
    "Press B for cargo, U for chosen upgrades, and C for Character Status.",
    "You have three lives per chapter. A new chapter restores your lives.",
    "Gold EXP gives double experience; rare purple EXP gives ten times as much.",
    "A cleared sector is not a checkpoint. Stations save your progress.",
    "Unlock a hull with its matching frame, weapon array and power core.",
    "Destroy supply crates for recovery buffs. Normal enemies do not drop medkits.",
    "Golden salvage appears at sector 7 and 17. You have 60 seconds to collect credits.",
    "Midpoint bosses have three skills. Chapter finals gain two more below half hull.",
    "Mini bosses are rare signals, not fixed sector encounters. Their chance rises deeper in.",
)


@lru_cache(maxsize=40)
def _font(size, bold=True):
    return pygame.font.SysFont("consolas", size, bold=bold)


class LoadingScreen:
    minimum_duration = .55
    completion_hold = .12

    def __init__(self):
        self.active = False
        self.sequence = -1
        self.title = "NEON SIEGE"
        self.subtitle = "FLIGHT SYSTEMS"
        self.progress = 0.0
        self.status = "Preparing flight systems"
        self.color = CYAN
        self.ship_id = "falcon"
        self.started = time.perf_counter()
        self.last_frame = -1.0
        self.size = None
        self.backdrop = self.scene = self.soft = self.shade = None
        rng = random.Random(9047)
        self.stars = [(rng.random(), rng.random(), rng.uniform(.2, 1), rng.random() * math.tau)
                      for _ in range(135)]

    def begin(self, title, subtitle="", ship_id="falcon", color=CYAN):
        self.sequence += 1
        self.title, self.subtitle = title, subtitle
        self.ship_id = ship_id if ship_id in SHIPS else "falcon"
        self.color = tuple(color)
        self.progress = 0.0
        self.status = "Plotting flight route"
        self.started = time.perf_counter()
        self.last_frame = -1.0
        self.active = True

    def advance(self, progress=None, status=None):
        if progress is not None:
            self.progress = max(self.progress, min(1.0, max(0.0, progress)))
        if status:
            self.status = status

    def release(self):
        # Do not retain full-screen loading buffers throughout a gameplay run.
        self.active = False
        self.size = None
        self.backdrop = self.scene = self.soft = self.shade = None

    def _prepare_surfaces(self, size):
        if self.size == size:
            return
        self.size = size
        factor = min(1.0, 960 / size[0], 540 / size[1])
        width, height = max(1, round(size[0] * factor)), max(1, round(size[1] * factor))
        low = pygame.Surface((160, 90))
        for y in range(90):
            for x in range(160):
                cloud = (math.sin(x * .037 + math.sin(y * .044) * 1.6)
                         + math.cos(y * .052 - x * .024)) * .25 + .5
                ribbon = max(0, 1 - abs(y / 90 - .24 - x / 160 * .28) * 2)
                low.set_at((x, y), (round(5 + cloud * 14 + ribbon * 7),
                                   round(10 + cloud * 21 + ribbon * 8),
                                   round(23 + cloud * 34 + ribbon * 23)))
        self.backdrop = pygame.transform.smoothscale(low, (width, height))
        self.scene = pygame.Surface((width, height))
        self.soft = pygame.Surface((max(1, width // 4), max(1, height // 4)))
        self.shade = pygame.Surface(self.soft.get_size())
        self.shade.fill((2, 6, 18))
        self.shade.set_alpha(125)

    def _space(self, surface, elapsed):
        self._prepare_surfaces(surface.get_size())
        self.scene.blit(self.backdrop, (0, 0))
        width, height = self.scene.get_size()
        scale = min(width / 960, height / 640)
        # A lit crescent and two parallax layers give the route depth.
        center = V(width * .83, height * .28)
        radius = round(min(width, height) * .25)
        draw_neon_halo(self.scene, center, (67, 123, 181), radius + 24, 90)
        pygame.draw.circle(self.scene, (28, 54, 81), center, radius)
        pygame.draw.circle(self.scene, (10, 20, 38), center + V(-radius * .29, -radius * .15), radius)
        for x, y, depth, phase in self.stars:
            point = V((x * width - elapsed * (14 + depth * 38)) % width,
                      (y * height + math.sin(elapsed * .35 + phase) * 5) % height)
            brightness = round(100 + depth * 120)
            color = (brightness - 17, brightness, min(255, brightness + 30))
            pygame.draw.circle(self.scene, color, point, 2 if depth > .8 else 1)
            if depth > .88:
                pygame.draw.line(self.scene, color, point, point + V(9 + depth * 11, -2), 1)
        for index, ship in enumerate(("raptor", self.ship_id, "specter", "aegis")):
            travel = (elapsed * (.022 + index * .004) + index * .277 + .12) % 1
            x = width * (1.16 - travel * 1.32)
            y = height * (.20 + index * .18) + math.sin(elapsed * .8 + index * 1.7) * height * .075
            heading = math.pi - math.atan2(math.cos(elapsed * .8 + index * 1.7) * height * .06,
                                           width * (.022 + index * .004))
            draw_ship(self.scene, (x, y), ship, heading,
                      scale * (1.75 if index == 1 else 1.08), elapsed)
        # Blur and tint only the scenery. Text and the real progress stay sharp.
        pygame.transform.smoothscale(self.scene, self.soft.get_size(), self.soft)
        self.soft.blit(self.shade, (0, 0))
        pygame.transform.smoothscale(self.soft, surface.get_size(), surface)

    def draw(self, surface, now=None):
        now = time.perf_counter() if now is None else now
        elapsed = max(0, now - self.started)
        self._space(surface, elapsed)
        width, height = surface.get_size()
        scale = min(2.0, width / 960, height / 640)
        cx, cy = width / 2, height / 2

        def label(value, size, color, point, centered=True):
            image = _font(max(10, round(size * scale))).render(str(value), True, color)
            rect = image.get_rect(center=point) if centered else image.get_rect(topleft=point)
            surface.blit(image, rect)
            return rect

        left, right = cx - 340 * scale, cx + 340 * scale
        top = cy - 225 * scale
        for sign, x in ((1, left), (-1, right)):
            pygame.draw.lines(surface, (47, 99, 123), False,
                              [(x + sign * 35 * scale, top), (x, top), (x, top + 17 * scale)], 1)
        label("N E O N   S I E G E", 14, self.color, (cx, top + 8 * scale))
        label("H Y P E R S P A C E   T R A N S I T", 11, MUTED, (cx, cy - 157 * scale))
        title, sep, sector = self.title.partition(": ")
        if not sep:
            title, _, sector = self.title.partition(" / ")
        heading_size = 58
        while heading_size > 24 and _font(round(heading_size * scale)).size(title)[0] > right - left:
            heading_size -= 2
        # A dark offset, not a solid panel, separates the destination from space.
        label(title, heading_size, (3, 11, 24), (cx + 2 * scale, cy - 58 * scale + 3 * scale))
        label(title, heading_size, WHITE, (cx, cy - 58 * scale))
        label(": ".join(part for part in (self.subtitle, sector) if part), 13,
              self.color, (cx, cy - 5 * scale))
        bar = pygame.Rect(round(left), round(cy + 75 * scale), round(right - left), max(8, round(12 * scale)))
        pygame.draw.rect(surface, (9, 24, 40), bar, border_radius=bar.height // 2)
        fill = bar.copy()
        fill.width = round(bar.width * self.progress)
        if fill.width:
            pygame.draw.rect(surface, self.color, fill, border_radius=bar.height // 2)
            inner = fill.inflate(0, -max(2, round(5 * scale)))
            pygame.draw.rect(surface, (192, 255, 255), inner, border_radius=3)
            glint = fill.left + (elapsed * 150 * scale) % max(1, fill.width)
            pygame.draw.line(surface, WHITE, (glint, bar.top + 2), (glint, bar.bottom - 3), max(1, round(2 * scale)))
            draw_neon_halo(surface, (fill.right, bar.centery), self.color, 15 * scale, 100)
        pygame.draw.rect(surface, (72, 118, 140), bar, 1, border_radius=bar.height // 2)
        label(self.status.upper(), 12, MUTED, (left, bar.bottom + 14 * scale), False)
        percent = _font(round(15 * scale)).render(f"{self.progress:.0%}", True, WHITE)
        surface.blit(percent, percent.get_rect(topright=(right, bar.bottom + 12 * scale)))
        tip_index = (max(0, self.sequence) + int(elapsed / 6)) % len(TIPS)
        tip_y = cy + 181 * scale
        pygame.draw.line(surface, (35, 67, 88), (cx - 105 * scale, tip_y - 20 * scale),
                         (cx + 105 * scale, tip_y - 20 * scale), 1)
        label("TIPS & TRICKS", 12, self.color, (cx, tip_y))
        words, lines, line = TIPS[tip_index].split(), [], ""
        font = _font(round(13 * scale), False)
        for word in words:
            candidate = (line + " " + word).strip()
            if line and font.size(candidate)[0] > right - left:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
        for index, line in enumerate(lines):
            image = font.render(line, True, (169, 190, 207))
            surface.blit(image, image.get_rect(center=(cx, tip_y + (25 + index * 19) * scale)))
