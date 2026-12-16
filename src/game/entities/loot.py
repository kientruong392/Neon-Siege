"""Destructible supply props and readable, temporary combat pickups."""
import math
from game.core.definitions import load_loot
import random
import pygame
from game.rendering.effects import draw_neon_halo
from game.rendering.terrain_art import (float_offset, stream_offset, stable_seed, free_velocity,
                         steer_free_velocity)

Vec = pygame.Vector2
WHITE = (231, 248, 255)
_definitions = load_loot()
RESPAWN_SECONDS = _definitions["respawn_seconds"]
CRATE_TYPES = _definitions["crate_types"]
PICKUPS = _definitions["pickups"]
del _definitions
BUFF_DURATIONS = {kind: data["duration"] for kind, data in PICKUPS.items() if data["duration"]}
TIER_ROMAN = {1: "I", 2: "II", 3: "III"}
TIER_COLORS = {1: (215, 232, 245), 2: (118, 224, 255), 3: (255, 222, 102)}

# Tier I / II / III scaling for every supply pickup (value, duration).
PICKUP_TIERS = {
    "heal":         {1: (30, 0.0),    2: (65, 0.0),    3: (120, 0.0)},
    "energy":       {1: (30, 0.0),    2: (55, 0.0),    3: (90, 0.0)},
    "damage":       {1: (1.35, 8.0),  2: (1.65, 11.0), 3: (2.05, 14.0)},
    "speed":        {1: (1.25, 7.0),  2: (1.40, 10.0), 3: (1.60, 13.0)},
    "rapid":        {1: (1.25, 7.0),  2: (1.45, 10.0), 3: (1.70, 13.0)},
    "invulnerable": {1: (1.8, 1.8),   2: (3.2, 3.2),   3: (5.0, 5.0)},
    "crit_chance":  {1: (5.0, 8.0),   2: (10.0, 11.0), 3: (18.0, 14.0)},
    "crit_damage":  {1: (15.0, 8.0),  2: (30.0, 11.0), 3: (50.0, 14.0)},
}


def roll_pickup_tier(crate_kind="supply"):
    weights = CRATE_TYPES.get(crate_kind, {}).get("tier_weights", (85, 13, 2))
    return random.choices((1, 2, 3), weights=weights, k=1)[0]


def pickup_tier_stats(kind, tier=1):
    t = max(1, min(3, int(tier or 1)))
    return PICKUP_TIERS.get(kind, {1: (1.0, 0.0)})[t]


def pickup_display_text(kind, tier=1):
    t = max(1, min(3, int(tier or 1)))
    roman = TIER_ROMAN[t]
    val, dur = pickup_tier_stats(kind, t)
    if kind == "heal":
        return f"REPAIR {roman} +{int(val)} HP"
    if kind == "energy":
        return f"ENERGY {roman} +{int(val)}"
    if kind == "damage":
        return f"DMG {roman} x{val:.2f}"
    if kind == "speed":
        return f"SPEED {roman} x{val:.2f}"
    if kind == "rapid":
        return f"RATE {roman} x{val:.2f}"
    if kind == "invulnerable":
        return f"SHIELD {roman} {dur:g}s"
    if kind == "crit_chance":
        return f"CRIT {roman} +{int(val)}%"
    if kind == "crit_damage":
        return f"CRIT DMG {roman} +{int(val)}%"
    return PICKUPS.get(kind, {}).get("name", kind.upper())


_fonts = {}


def font(size):
    if size not in _fonts:
        _fonts[size] = pygame.font.SysFont("consolas", size, bold=True)
    return _fonts[size]


class SupplyCrate:
    def __init__(self, key, position, kind="supply"):
        self.key = key
        self.pos = Vec(position)
        self.anchor = self.pos.copy()
        self.motion_seed = stable_seed(key, round(self.pos.x), round(self.pos.y))
        self.angle = self.motion_seed % 360
        self.push_offset = Vec()
        self.push_velocity = Vec()
        self.push_age = 0.0
        self.age = 0.0
        self.kind = kind
        self.radius = 28 if kind == "armored" else 24
        self.max_hp = CRATE_TYPES[kind]["hp"]
        self.hp = float(self.max_hp)
        self.color = CRATE_TYPES[kind]["color"]
        self.sprite = self.make_sprite()

    def set_time(self, elapsed, flow=None):
        flow = stream_offset(elapsed) if flow is None else flow
        self.age = elapsed
        dt = max(0, elapsed - self.push_age)
        pushed = self.push_offset + self.push_velocity * ((1 - math.exp(-dt * 2)) / 2)
        self.pos.update(self.anchor + flow + float_offset(self.motion_seed, elapsed, 32) + pushed)
        self.angle = self.motion_seed % 360 + elapsed * (3.5 if self.motion_seed % 2 else -3.5)

    def nudge(self, direction, distance):
        dt = max(0, self.age - self.push_age)
        self.push_offset += self.push_velocity * ((1 - math.exp(-dt * 2)) / 2)
        self.push_offset += direction * min(18, max(1, distance))
        if self.push_offset.length_squared() > 100 ** 2:
            self.push_offset.scale_to_length(100)
        self.push_velocity = direction * 100
        self.push_age = self.age
        self.pos += direction * min(18, max(1, distance))

    def make_sprite(self):
        if getattr(self,"rift",False):
            image=pygame.Surface((132,132),pygame.SRCALPHA)
            center=Vec(66,66)
            frame=[center+Vec(x,y) for x,y in ((-48,-36),(-34,-50),(34,-50),(48,-36),(48,36),(34,50),(-34,50),(-48,36))]
            pygame.draw.polygon(image,(14,22,46),frame)
            pygame.draw.polygon(image,(210,152,255),frame,3)
            inner=[center+Vec(x,y) for x,y in ((-38,-28),(-26,-40),(26,-40),(38,-28),(38,28),(26,40),(-26,40),(-38,28))]
            pygame.draw.polygon(image,(255,216,102),inner,2)
            pygame.draw.rect(image,(54,48,96),(28,30,76,72),2,border_radius=8)
            for sign in (-1,1):
                x=66+sign*28
                pygame.draw.line(image,(185,215,255),(x,18),(x,114),6)
                pygame.draw.line(image,(246,238,255),(x,26),(x,106),2)
                for y in (40,54,66,78,92):
                    pygame.draw.line(image,(255,204,96),(x-8,y),(x+8,y),2)
            pygame.draw.polygon(image,(255,222,110),[center+Vec(0,-20),center+Vec(17,0),center+Vec(0,20),center+Vec(-17,0)],3)
            pygame.draw.circle(image,(245,235,255),center,7)
            return image
        size = self.radius * 2 + 20
        image = pygame.Surface((size, size), pygame.SRCALPHA)
        center = Vec(size / 2)
        radius = self.radius * .92
        points = [center + Vec(math.cos(i * math.tau / 8 + math.pi / 8),
                               math.sin(i * math.tau / 8 + math.pi / 8)) * radius for i in range(8)]
        pygame.draw.polygon(image, (22, 36, 56), points)
        pygame.draw.polygon(image, self.color, points, 3)
        gold = (255, 218, 98)
        inner_pts = [center + Vec(math.cos(i * math.tau / 8 + math.pi / 8),
                                  math.sin(i * math.tau / 8 + math.pi / 8)) * (radius * 0.72) for i in range(8)]
        pygame.draw.polygon(image, gold, inner_pts, 1)
        pygame.draw.circle(image, (8, 19, 34), center, max(10, round(self.radius * 0.54)))
        pygame.draw.circle(image, self.color, center, max(10, round(self.radius * 0.54)), 2)
        for angle in range(0, 360, 45):
            direction = Vec(1, 0).rotate(angle)
            if angle % 90 == 0:
                pygame.draw.line(image, gold, center + direction * (radius - 7), center + direction * radius, 3)
            else:
                rivet = center + direction * (radius * 0.82)
                pygame.draw.circle(image, WHITE, (round(rivet.x), round(rivet.y)), 2)
        tier_count = 3 if self.kind == "armored" else 2 if self.kind == "power" else 1
        # Draw 1 / 2 / 3 clear tier chevrons inside the crate (no misleading dmg bolt or armor cross).
        spacing = 6
        start_y = center.y - (tier_count - 1) * spacing / 2
        for idx in range(tier_count):
            cy = start_y + idx * spacing
            pts = [Vec(center.x - 8, cy + 3), Vec(center.x, cy - 4), Vec(center.x + 8, cy + 3)]
            pygame.draw.lines(image, gold if tier_count == 3 else WHITE, False, pts, 2)
        return image

    @property
    def rect(self):
        return pygame.Rect(round(self.pos.x - self.radius), round(self.pos.y - self.radius), self.radius * 2, self.radius * 2)

    def draw(self, surface, camera=Vec()):
        if self.hp <= 0:
            return
        pos = self.pos - camera
        rect = self.rect.move(-round(camera.x), -round(camera.y))
        is_rift = bool(getattr(self, "rift", False))
        if is_rift:
            pulse = 1.0 + 0.08 * math.sin(self.age * 4.5 + self.motion_seed)
            draw_neon_halo(surface, pos, (255, 214, 98), round(self.radius * 2.5 * pulse), 95)
            draw_neon_halo(surface, pos, self.color, round(self.radius * 2.0), 110)
            beacon_r = round((self.radius + 7) * pulse)
            pygame.draw.circle(surface, self.color, (round(pos.x), round(pos.y)), beacon_r, 1)
        else:
            draw_neon_halo(surface, pos, self.color, round(self.radius * 1.9), 100)
        image = pygame.transform.rotate(self.sprite, self.angle)
        surface.blit(image, image.get_rect(center=pos))
        if not is_rift:
            tag = CRATE_TYPES.get(self.kind, {}).get("label", "COMMON SUPPLY")
            label = font(11).render(tag, True, (255, 224, 118) if self.kind == "armored" else self.color)
            surface.blit(label, label.get_rect(center=(pos.x, rect.top - 11)))
        if self.hp < self.max_hp:
            bar = pygame.Rect(rect.x, rect.bottom + 5, rect.width, 4)
            pygame.draw.rect(surface, (45, 48, 62), bar)
            bar.width = max(0, round(bar.width * self.hp / self.max_hp))
            pygame.draw.rect(surface, self.color, bar)


def draw_magnet_pull(surface, pos, target_pos, trail, color, phase):
    """Render sleek glowing suction trail and tractor tether when an item is pulled in."""
    if trail:
        pts = list(trail) + [pos]
        for idx in range(len(pts) - 1):
            frac = (idx + 1) / len(pts)
            w = max(1, round(3 * frac))
            col = tuple(min(255, round(c * (0.45 + 0.55 * frac))) for c in color)
            pygame.draw.line(surface, col, pts[idx], pts[idx + 1], w)
    if target_pos is not None:
        delta = target_pos - pos
        dist = delta.length()
        if 8 < dist < 420:
            # Subtle dashed tractor beam filament pulling item toward the ship.
            direction = delta / dist
            step = 18.0
            offset = (phase * 65.0) % step
            cur = offset
            while cur < dist - 12:
                a = pos + direction * cur
                b = pos + direction * min(dist - 8, cur + 8)
                pygame.draw.line(surface, (115, 225, 255), a, b, 1)
                cur += step


class Pickup:
    def __init__(self, position, kind, tier=1):
        self.pos = Vec(position)
        self.kind = kind
        self.tier = max(1, min(3, int(tier or 1)))
        self.life = 22.0
        self.phase = (stable_seed(*position, kind) % 6283) / 1000
        self.vel = free_velocity(position, kind)
        self.pulling = False
        self.pull_speed = 0.0
        self.pull_target = None
        self.trail = []

    def update(self, dt, player, radius=95):
        self.life -= dt
        self.phase += dt * 4
        steer_free_velocity(self.vel, self.phase, dt)
        self.pos += self.vel * dt
        offset = player - self.pos
        dist = offset.length()
        pull_range = max(95, radius)
        if 1 < dist < pull_range:
            self.pulling = True
            self.pull_target = Vec(player)
            self.trail.append(self.pos.copy())
            if len(self.trail) > 6:
                self.trail.pop(0)
            self.pull_speed = min(680.0, max(160.0, self.pull_speed + 920.0 * dt))
            step = min(dist, self.pull_speed * dt)
            self.pos += (offset / dist) * step
        else:
            self.pulling = False
            self.pull_speed = 0.0
            self.pull_target = None
            if self.trail:
                self.trail.pop(0)

    def draw(self, surface, camera=Vec()):
        if self.life <= 0 or self.life < 4 and int(self.life * 6) % 2 == 0:
            return
        color = PICKUPS[self.kind]["color"]
        pos = self.pos - camera
        if getattr(self, "pulling", False) or getattr(self, "trail", None):
            draw_magnet_pull(surface, pos, (self.pull_target - camera) if self.pull_target is not None else None,
                             [p - camera for p in self.trail], color, self.phase)
        draw_neon_halo(surface, pos, color, 42 if getattr(self, "pulling", False) else 39, 145 if getattr(self, "pulling", False) else 130)
        if self.kind == "parts":
            # Unified gold square/diamond credit icon (no round CR circle).
            pts = [pos + Vec(14, 0).rotate(self.phase * 12 + index * 90) for index in range(4)]
            pygame.draw.polygon(surface, (28, 22, 10), pts)
            pygame.draw.polygon(surface, (255, 222, 102), pts, 2)
            lbl = font(12).render("5", True, (255, 222, 102))
            surface.blit(lbl, lbl.get_rect(center=pos))
            return
        tier = max(1, min(3, int(getattr(self, "tier", 1) or 1)))
        tier_col = TIER_COLORS[tier]
        if tier == 3:
            draw_neon_halo(surface, pos, (255, 214, 92), 48, 130)
        light = pygame.Surface((62, 62), pygame.SRCALPHA)
        pygame.draw.circle(light, (*color, 20 + tier * 6), (31, 31), 29)
        pygame.draw.circle(light, (*color, 30 + tier * 8), (31, 31), 21)
        surface.blit(light, pos - Vec(31))
        pygame.draw.circle(surface, (10, 24, 37), pos, 14)
        pygame.draw.circle(surface, tier_col if tier == 3 else color, pos, 14, 2)
        if tier >= 2:
            pygame.draw.circle(surface, tier_col, pos, 17, 1)
        pygame.draw.arc(surface, tier_col if tier >= 2 else color, (pos.x - 20, pos.y - 20, 40, 40), self.phase * .35, self.phase * .35 + 2.4, 2 if tier == 3 else 1)
        if tier == 3:
            pygame.draw.arc(surface, color, (pos.x - 20, pos.y - 20, 40, 40), self.phase * .35 + math.pi, self.phase * .35 + math.pi + 2.2, 2)
        if self.kind == "heal":
            pygame.draw.line(surface, WHITE, pos - Vec(6, 0), pos + Vec(6, 0), 3)
            pygame.draw.line(surface, WHITE, pos - Vec(0, 6), pos + Vec(0, 6), 3)
        else:
            short = PICKUPS[self.kind]["short"]
            label = font(9 if len(short) >= 4 else 11).render(short, True, WHITE)
            surface.blit(label, label.get_rect(center=pos))
        badge = font(10).render(TIER_ROMAN[tier], True, tier_col)
        surface.blit(badge, badge.get_rect(center=(pos.x, pos.y - 23)))


class ExperienceGem:
    """XP only becomes player experience when this physical drop is collected."""
    def __init__(self, position, value, rarity=None):
        self.pos = Vec(position)
        if rarity is None:
            roll = random.random()
            rarity = "purple" if roll < .02 else "gold" if roll < .22 else "normal"
            value *= {"normal": 1, "gold": 2, "purple": 10}[rarity]
        self.rarity = rarity
        self.value = max(1, int(value))
        self.life = 60.0
        self.phase = (stable_seed(*position, value) % 6283) / 1000
        self.pulling = False
        self.pull_speed = 0.0
        self.pull_target = None
        self.trail = []

    def update(self, dt, player, radius):
        self.life -= dt
        self.phase += dt * 2
        self.pos += Vec(math.cos(self.phase * .3), math.sin(self.phase * .3)) * (dt * 4)
        offset = player - self.pos
        distance = offset.length()
        if 0 < distance < radius:
            self.pulling = True
            self.pull_target = Vec(player)
            self.trail.append(self.pos.copy())
            if len(self.trail) > 5:
                self.trail.pop(0)
            self.pull_speed = min(760.0, max(210.0, self.pull_speed + 1150.0 * dt))
            step = min(distance, self.pull_speed * dt)
            self.pos += (offset / distance) * step
        else:
            self.pulling = False
            self.pull_speed = 0.0
            self.pull_target = None
            if self.trail:
                self.trail.pop(0)

    def draw(self, surface, camera=Vec()):
        point = self.pos - camera
        color = {"normal": (90,214,255), "gold": (255,220,80), "purple": (189,115,255)}[self.rarity]
        size = {"normal": 5, "gold": 7, "purple": 9}[self.rarity]
        if getattr(self, "pulling", False) or getattr(self, "trail", None):
            draw_magnet_pull(surface, point, (self.pull_target - camera) if self.pull_target is not None else None,
                             [p - camera for p in self.trail], color, self.phase * 2)
        draw_neon_halo(surface, point, color, 22 if getattr(self, "pulling", False) else 18, 130 if getattr(self, "pulling", False) else 105)
        pygame.draw.polygon(surface, (16, 48, 76), [point + Vec(0, -size-3), point + Vec(size+3, 0),
                                                 point + Vec(0, size+3), point - Vec(size+3, 0)])
        pygame.draw.polygon(surface, color, [point + Vec(0, -size), point + Vec(size, 0),
                                            point + Vec(0, size), point - Vec(size, 0)])
