"""Destructible supply props and readable, temporary combat pickups."""
import math
import random
import pygame
from effects import draw_neon_halo
from terrain_art import (float_offset, stream_offset, stable_seed, free_velocity,
                         steer_free_velocity)

Vec = pygame.Vector2
WHITE = (231, 248, 255)
RESPAWN_SECONDS = 90.0
CRATE_TYPES = {
    "supply": dict(hp=50, color=(166, 183, 205), drops=1),
    "power": dict(hp=90, color=(85, 178, 255), drops=2),
    "armored": dict(hp=150, color=(192, 132, 255), drops=3),
}
PICKUPS = {
    "heal": dict(name="REPAIR +30 HP", short="HP", color=(96, 242, 160), duration=0, weight=32),
    "damage": dict(name="OVERDRIVE x1.65", short="DMG", color=(255, 155, 77), duration=10, weight=23),
    "invulnerable": dict(name="PHASE SHIELD 2s", short="2s", color=(255, 220, 92), duration=2, weight=12),
    "speed": dict(name="THRUST x1.35", short="SPD", color=(65, 230, 244), duration=8, weight=20),
    "rapid": dict(name="RAPID FIRE x1.4", short="RAP", color=(216, 135, 255), duration=8, weight=18),
    "energy": dict(name="ENERGY CELL +35", short="NRG", color=(88, 220, 255), duration=0, weight=10),
    "parts": dict(name="CREDIT +1", short="CR", color=(226, 196, 124), duration=0, weight=0),
}
BUFF_DURATIONS = {kind: data["duration"] for kind, data in PICKUPS.items() if data["duration"]}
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
        self.radius = 22 if kind == "armored" else 19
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
            image=pygame.Surface((116,116),pygame.SRCALPHA)
            center=Vec(58,58)
            frame=[center+Vec(x,y) for x,y in ((-43,-34),(-29,-46),(29,-46),(43,-34),(43,34),(29,46),(-29,46),(-43,34))]
            pygame.draw.polygon(image,(13,24,44),frame)
            pygame.draw.polygon(image,(190,137,255),frame,3)
            pygame.draw.rect(image,(63,56,103),(23,25,70,66),2,border_radius=7)
            for sign in (-1,1):
                x=58+sign*25
                pygame.draw.line(image,(171,205,255),(x,18),(x,98),5)
                pygame.draw.line(image,(239,230,255),(x,25),(x,91),2)
                for y in (36,48,60,72,84):
                    pygame.draw.line(image,(121,94,175),(x-7,y),(x+7,y),2)
            pygame.draw.polygon(image,(205,154,255),[center+Vec(0,-16),center+Vec(14,0),center+Vec(0,16),center+Vec(-14,0)],3)
            pygame.draw.circle(image,(240,228,255),center,5)
            return image
        size = self.radius * 2 + 12
        image = pygame.Surface((size, size), pygame.SRCALPHA)
        center = Vec(size / 2)
        radius = self.radius * .87
        points = [center + Vec(math.cos(i * math.tau / 8 + math.pi / 8),
                               math.sin(i * math.tau / 8 + math.pi / 8)) * radius for i in range(8)]
        pygame.draw.polygon(image, (29, 45, 63), points)
        pygame.draw.polygon(image, self.color, points, 2)
        pygame.draw.circle(image, (8, 19, 33), center, max(8, self.radius - 7))
        for angle in range(0, 360, 90):
            direction = Vec(1, 0).rotate(angle)
            pygame.draw.line(image, self.color, center + direction * (radius - 5), center + direction * radius, 3)
        if self.kind == "power":
            bolt = [center + Vec(-2, -9), center + Vec(-7, 2), center + Vec(0, 1),
                    center + Vec(-2, 10), center + Vec(7, -2), center + Vec(1, -2)]
            pygame.draw.polygon(image, self.color, bolt)
        else:
            pygame.draw.rect(image, self.color, (center.x - 6, center.y - 6, 12, 12), 2, border_radius=2)
            if self.kind == "armored":
                pygame.draw.line(image, WHITE, center - Vec(8, 0), center + Vec(8, 0), 2)
        return image

    @property
    def rect(self):
        return pygame.Rect(round(self.pos.x - self.radius), round(self.pos.y - self.radius), self.radius * 2, self.radius * 2)

    def draw(self, surface, camera=Vec()):
        if self.hp <= 0:
            return
        pos = self.pos - camera
        rect = self.rect.move(-round(camera.x), -round(camera.y))
        draw_neon_halo(surface, pos, self.color, 48, 85)
        image = pygame.transform.rotate(self.sprite, self.angle)
        surface.blit(image, image.get_rect(center=pos))
        label = font(10).render("SUPPLY", True, self.color)
        surface.blit(label, label.get_rect(center=(pos.x, rect.top - 9)))
        if self.hp < self.max_hp:
            bar = pygame.Rect(rect.x, rect.bottom + 5, rect.width, 4)
            pygame.draw.rect(surface, (45, 48, 62), bar)
            bar.width = max(0, round(bar.width * self.hp / self.max_hp))
            pygame.draw.rect(surface, self.color, bar)


class Pickup:
    def __init__(self, position, kind):
        self.pos = Vec(position)
        self.kind = kind
        self.life = 22.0
        self.phase = (stable_seed(*position, kind) % 6283) / 1000
        self.vel = free_velocity(position, kind)

    def update(self, dt, player):
        self.life -= dt
        self.phase += dt * 4
        steer_free_velocity(self.vel, self.phase, dt)
        self.pos += self.vel * dt
        offset = player - self.pos
        if 1 < offset.length_squared() < 95 ** 2:
            self.pos += offset * min(1, dt * 4.5)

    def draw(self, surface, camera=Vec()):
        if self.life <= 0 or self.life < 4 and int(self.life * 6) % 2 == 0:
            return
        color = PICKUPS[self.kind]["color"]
        pos = self.pos - camera
        draw_neon_halo(surface, pos, color, 39, 130)
        light = pygame.Surface((62, 62), pygame.SRCALPHA)
        pygame.draw.circle(light, (*color, 22), (31, 31), 29)
        pygame.draw.circle(light, (*color, 35), (31, 31), 21)
        surface.blit(light, pos - Vec(31))
        pygame.draw.circle(surface, (10, 24, 37), pos, 14)
        pygame.draw.circle(surface, color, pos, 14, 2)
        pygame.draw.arc(surface, color, (pos.x - 19, pos.y - 19, 38, 38), self.phase * .3, self.phase * .3 + 2.4, 1)
        if self.kind == "heal":
            pygame.draw.line(surface, WHITE, pos - Vec(7, 0), pos + Vec(7, 0), 3)
            pygame.draw.line(surface, WHITE, pos - Vec(0, 7), pos + Vec(0, 7), 3)
        else:
            label = font(11).render(PICKUPS[self.kind]["short"], True, WHITE)
            surface.blit(label, label.get_rect(center=pos))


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

    def update(self, dt, player, radius):
        self.life -= dt
        self.phase += dt * 2
        self.pos += Vec(math.cos(self.phase * .3), math.sin(self.phase * .3)) * (dt * 4)
        offset = player - self.pos
        distance = offset.length()
        if 0 < distance < radius:
            self.pos += offset * min(1, dt * (5 + 180 / max(30, distance)))

    def draw(self, surface, camera=Vec()):
        point = self.pos - camera
        color = {"normal": (90,214,255), "gold": (255,220,80), "purple": (189,115,255)}[self.rarity]
        size = {"normal": 5, "gold": 7, "purple": 9}[self.rarity]
        draw_neon_halo(surface, point, color, 18, 105)
        pygame.draw.polygon(surface, (16, 48, 76), [point + Vec(0, -size-3), point + Vec(size+3, 0),
                                                 point + Vec(0, size+3), point - Vec(size+3, 0)])
        pygame.draw.polygon(surface, color, [point + Vec(0, -size), point + Vec(size, 0),
                                            point + Vec(0, size), point - Vec(size, 0)])
