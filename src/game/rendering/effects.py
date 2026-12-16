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


def draw_frozen(surface, center, radius, frozen_time, frost_chill_time=0.0):
    """Crystalline ice encasement for the unified Frozen status (solid freeze -> thaw chill)."""
    if frozen_time <= 0.0 and frost_chill_time <= 0.0:
        return
    center = V(center)
    solid = frozen_time > 0.0
    r = max(10, round(radius + (9 if solid else 5)))
    side = r * 2 + 24
    layer = pygame.Surface((side, side), pygame.SRCALPHA)
    c = V(side / 2, side / 2)
    # Jagged hexagonal ice prism encasing the actor
    prism = [c + V(r * (1.06 if i % 2 == 0 else 0.90), 0).rotate(i * 60 + 15) for i in range(6)]
    alpha_fill = 95 if solid else 45
    pygame.draw.polygon(layer, (115, 224, 255, alpha_fill), prism)
    pygame.draw.polygon(layer, (195, 246, 255, 225 if solid else 155), prism, 2)
    # Sharp protruding ice crystal spikes around the shell
    for i in range(6):
        d = V(1, 0).rotate(i * 60 + 15)
        s = d.rotate(90)
        base = c + d * (r * 0.72)
        tip = c + d * (r + (10 if solid else 5))
        shard = [base + s * 4, tip, base - s * 4]
        pygame.draw.polygon(layer, (148, 236, 255, 185 if solid else 120), shard)
        pygame.draw.polygon(layer, (235, 252, 255, 230), shard, 1)
    # Internal glacial fracture lines
    pygame.draw.line(layer, (220, 250, 255, 170), prism[0], prism[3], 1)
    pygame.draw.line(layer, (220, 250, 255, 170), prism[1], prism[4], 1)
    if not solid:
        # Cracking thaw highlight lines
        pygame.draw.line(layer, (255, 255, 255, 195), c + V(-r * 0.5, -r * 0.3), c + V(r * 0.4, r * 0.4), 1)
    surface.blit(layer, center - c)


def draw_burn(surface, center, radius, burn_time, burn_stacks, elapsed):
    """Layered flame visual for Burn: distinct effects for dying embers and Tiers 1, 2, 3."""
    from game.systems.status_effects import effective_burn_tier
    tier, ember_scale = effective_burn_tier(burn_time, burn_stacks)
    if tier <= 0:
        return
    center = V(center)
    dying = ember_scale < 0.99
    r = max(10, round(radius + (3 if dying else 5 + tier * 3)))
    side = r * 2 + 44
    layer = pygame.Surface((side, side), pygame.SRCALPHA)
    c = V(side / 2, side / 2)

    # Outer heat aura scaled by tier
    if not dying:
        aura_col = {1: (255, 130, 42, 42), 2: (255, 92, 30, 62), 3: (255, 58, 36, 86)}[tier]
        pygame.draw.circle(layer, aura_col, (round(c.x), round(c.y)), r + 3)
        if tier == 3:
            pygame.draw.circle(layer, (255, 196, 84, 195), (round(c.x), round(c.y)), r + 4, 2)
        elif tier == 2:
            pygame.draw.circle(layer, (255, 128, 46, 155), (round(c.x), round(c.y)), r + 2, 1)

    # Animated flame tongues around the actor
    tongue_count = 2 if dying else (3 if tier == 1 else 5 if tier == 2 else 7)
    outer_col = (235, 115, 42, 165) if dying else {
        1: (255, 138, 46, 210),
        2: (255, 92, 32, 230),
        3: (255, 54, 34, 245),
    }[tier]
    inner_col = (255, 190, 92, 170) if dying else {
        1: (255, 212, 102, 215),
        2: (255, 232, 128, 235),
        3: (255, 252, 210, 250),
    }[tier]

    for i in range(tongue_count):
        base_ang = i * (360.0 / tongue_count) + elapsed * (38 + tier * 24)
        rad = math.radians(base_ang)
        flicker = math.sin(elapsed * (14 + tier * 4) + i * 2.1)
        bx = c.x + math.cos(rad) * (radius * 0.72)
        by = c.y + math.sin(rad) * (radius * 0.58)
        height = (8 if dying else (13 + tier * 6)) + flicker * (3 + tier)
        width = 3.5 if dying else (4.5 + tier * 1.3)
        sway = math.cos(elapsed * 11 + i * 1.7) * (2 + tier)
        tip = (bx + sway, by - height)
        left = (bx - width, by + 2)
        right = (bx + width, by + 2)
        pygame.draw.polygon(layer, outer_col, [left, tip, right])
        itip = (bx + sway * 0.6, by - height * 0.58)
        ileft = (bx - width * 0.52, by + 1)
        iright = (bx + width * 0.52, by + 1)
        pygame.draw.polygon(layer, inner_col, [ileft, itip, iright])

    # Rising sparks for Tiers 2 & 3
    if not dying and tier >= 2:
        sparks = 3 if tier == 2 else 6
        for i in range(sparks):
            phase = (elapsed * (1.8 + tier * 0.5) + i * 0.37) % 1.0
            sx = c.x + math.sin(i * 2.7 + elapsed * 5) * (radius * 0.85)
            sy = c.y + radius * 0.3 - phase * (radius + 14 + tier * 4)
            s_col = (255, 246, 175, max(40, round(255 * (1.0 - phase)))) if tier == 3 else (255, 192, 92, max(40, round(230 * (1.0 - phase))))
            pygame.draw.circle(layer, s_col, (round(sx), round(sy)), 2 if tier == 3 else 1)

    surface.blit(layer, center - c)
