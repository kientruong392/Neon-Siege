"""Shared rear-facing thruster geometry for ships, enemies and nitro."""
import math
import random
from functools import lru_cache
import pygame
V = pygame.Vector2


@lru_cache(maxsize=192)
def _neon_light(color, radius, strength):
    image = pygame.Surface((radius * 2 + 2, radius * 2 + 2))
    center = (radius + 1, radius + 1)
    for step in range(16, 0, -1):
        factor = (1 - step / 17) ** 1.8 * strength / 255
        ink = tuple(round(c * factor) for c in color)
        pygame.draw.circle(image, ink, center, max(1, round(radius * step / 16)))
    return image


def draw_neon_halo(surface, center, color, radius, strength=100):
    radius = max(4, round(radius / 2) * 2)
    image = _neon_light(tuple(color), radius, max(0, min(255, round(strength))))
    surface.blit(image, image.get_rect(center=center), special_flags=pygame.BLEND_RGB_ADD)


class NovaExplosion:
    """Layered cannon fireball; local randomness never changes encounter RNG."""
    def __init__(self, position, radius):
        self.pos = V(position)
        self.radius = radius
        self.maximum = 1.05 + radius / 700
        self.life = self.maximum
        rng = random.Random(round(self.pos.x * 17 + self.pos.y * 31 + radius))
        self.rays = [(rng.random() * math.tau, rng.uniform(.55, 1.25), rng.uniform(.5, 1.0))
                     for _ in range(36)]

    def update(self, dt):
        self.life -= dt

    def draw(self, surface, camera):
        age = 1 - max(0, self.life) / self.maximum
        point = self.pos - camera
        reach = self.radius * 1.35
        if not surface.get_rect().inflate(reach * 2, reach * 2).collidepoint(point):
            return
        side = math.ceil(reach * 2 + 12)
        layer = pygame.Surface((side, side), pygame.SRCALPHA)
        c = V(side / 2, side / 2)
        fade = (1 - age) ** 1.3
        fire = self.radius * (.16 + .66 * min(1, age * 5)) * (1 - age * .62)
        # Additive bloom behind the flame gives it radiance, not an opaque disk.
        bloom = pygame.Surface((side, side), pygame.SRCALPHA)
        for step in range(12, 0, -1):
            strength = round((1 - step / 13) ** 1.7 * 150 * fade)
            pygame.draw.circle(bloom, (255, 109, 26, strength), c,
                               max(1, round(fire * (step / 8 + .1))))
        surface.blit(bloom.premul_alpha(), point - c, special_flags=pygame.BLEND_RGB_ADD)
        if age < .16:
            flash = round(235 * (1 - age / .16))
            pygame.draw.line(layer, (255, 242, 195, flash), c - V(reach * .8, 0), c + V(reach * .8, 0), 4)
            pygame.draw.circle(layer, (255, 253, 236, flash), c, max(1, round(fire * 1.15)))
        # Fast flash, slower fireball, two independently expanding pressure rings.
        ring = max(1, round(self.radius * (1 - (1 - age) ** 4)))
        for scale, color, width in ((1.27, (255, 185, 70), 4), (1., (255, 243, 190), 6)):
            pygame.draw.circle(layer, (*color, round(210 * fade)), c,
                               max(1, round(ring * scale)), max(1, round(width * fade)))
        for index, (angle, length, speed) in enumerate(self.rays):
            direction = V(math.cos(angle), math.sin(angle))
            if index < 16:
                p = c + direction * fire * .52 * length
                r = max(1, round(fire * (.38 + .18 * speed)))
                pygame.draw.circle(layer, (255, 90 + index % 4 * 22, 22, round(215 * fade)), p, r)
                pygame.draw.circle(layer, (255, 211, 100, round(235 * fade)), p, max(1, round(r * .73)))
                pygame.draw.circle(layer, (255, 242, 177, round(245 * fade)), p, max(1, round(r * .38)))
            tip = c + direction * self.radius * length * min(1.12, age * 2.8)
            tail = tip - direction * (15 + 60 * (1 - age) * speed)
            pygame.draw.line(layer, (255, 218, 126, round(250 * fade)), tail, tip, 2)
            pygame.draw.circle(layer, (255, 249, 213, round(250 * fade)), tip, 2)
        core = max(1, round(fire * .48 * max(0, 1 - age * 1.3)))
        pygame.draw.circle(layer, (255, 248, 215, round(240 * fade)), c, core)
        surface.blit(layer.premul_alpha(), point - c, special_flags=pygame.BLEND_RGB_ADD)


def exhaust_segments(center, forward, rear=18, lateral=7, length=24):
    forward = V(forward)
    forward = forward.normalize() if forward.length_squared() else V(1, 0)
    side = forward.rotate(90)
    center = V(center)
    return [(center - forward * rear + side * (sign * lateral),
             center - forward * (rear + length) + side * (sign * lateral)) for sign in (-1, 1)]


def draw_exhaust(surface, center, forward, color, rear=18, lateral=7, length=24, width=3):
    for start, end in exhaust_segments(center, forward, rear, lateral, length):
        pygame.draw.line(surface, tuple(max(4, c // 4) for c in color), start, end, max(1, round(width + 2)))
        pygame.draw.line(surface, color, start, end, max(1, round(width)))
        pygame.draw.line(surface, (208, 250, 255), start, start.lerp(end, .63), max(1, round(width / 2)))


def draw_stun(surface, center, radius, elapsed):
    """Deterministic electric arcs; never consume the combat RNG stream."""
    center = V(center)
    phase = int(elapsed * 18)
    for index in range(5):
        angle = index * 72 + phase * 17
        points = []
        for step in range(6):
            direction = V(1, 0).rotate(angle + step * 7)
            jitter = ((phase * 7 + index * 11 + step * 17) % 13) - 6
            points.append(center + direction * (radius + 8 + jitter))
        pygame.draw.lines(surface, (186, 116, 20), False, points, 4)
        pygame.draw.lines(surface, (255, 216, 57), False, points, 2)
    for index in range(2):
        start = center + V(radius * .65, 0).rotate(phase * 23 + index * 180)
        end = center - (start - center)
        middle = center + V(5, 0).rotate(phase * 41 + index * 90)
        pygame.draw.lines(surface, (255, 247, 158), False, [start, middle, end], 1)
