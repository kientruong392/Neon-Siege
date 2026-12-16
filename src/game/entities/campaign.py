"""Campaign content, arenas and combat actors for NEON SIEGE."""

from dataclasses import dataclass
import math
from game.core.definitions import load_enemies, load_campaign
import random

import pygame
import pygame.gfxdraw
from game.rendering.effects import draw_exhaust, draw_stun, draw_frozen, draw_burn, draw_neon_halo

Vec = pygame.Vector2
WIDTH, HEIGHT = 960, 640
WHITE = (231, 248, 255)
RED = (255, 92, 105)
GOLD = (255, 220, 92)

_enemy_definitions = load_enemies()
ENEMY_TYPES = _enemy_definitions["enemies"]
CHAPTER_ENEMIES = _enemy_definitions["chapter_enemies"]
MINIBOSS_TYPES = _enemy_definitions["miniboss_types"]
_campaign_definitions = load_campaign()
CHAPTERS = _campaign_definitions["chapters"]
SKILL_NAMES = _campaign_definitions["skill_names"]
SKILL_TIPS = _campaign_definitions["skill_tips"]
del _enemy_definitions, _campaign_definitions


@dataclass(frozen=True)
class LevelSpec:
    index: int
    chapter: int
    number: int
    map_name: str
    pool: tuple
    weights: tuple
    spawn_interval: float
    layout: int
    boss: bool
    kind: str = "combat"
    boss_rank: int = 0
    formation: str = "patrol"
    objective: str = ""
    waves: int = 3
    quota: int = 10
    live_cap: int = 20
    miniboss_chance: float = .1
    elite_chance: float = .1
    environment: str = "ambient"
    duration: float = 0

    @property
    def bonus(self):
        return self.kind == "bonus"


def make_levels():
    definitions = load_campaign()["levels"]
    return tuple(LevelSpec(index=index, chapter=row["chapter"], number=row["number"],
                           map_name=f"{CHAPTERS[row['chapter']]['map']}: {row['title'].upper()}",
                           pool=row["pool"], weights=row["weights"], spawn_interval=row["spawn_interval"],
                           layout=row["number"] - 1, boss=row["kind"] == "boss",
                           **{key: row[key] for key in ("kind", "boss_rank", "formation", "objective",
                              "waves", "quota", "live_cap", "miniboss_chance", "elite_chance",
                              "environment", "duration")})
                 for index, row in enumerate(definitions))


LEVELS = make_levels()


def polygon(center, sides, radius, angle=0):
    return [(center[0] + math.cos(angle + i * math.tau / sides) * radius,
             center[1] + math.sin(angle + i * math.tau / sides) * radius) for i in range(sides)]


def circle_rect(position, radius, rect):
    # Numeric broad-phase checks avoid allocating two vectors for every bullet.
    x, y = position
    dx = rect.left - x if x < rect.left else x - rect.right if x > rect.right else 0
    dy = rect.top - y if y < rect.top else y - rect.bottom if y > rect.bottom else 0
    return dx * dx + dy * dy < radius * radius


class Arena:
    def __init__(self, spec):
        self.spec = spec
        self.theme = CHAPTERS[spec.chapter]
        self.obstacles = []
        self.fields = []
        rng = random.Random(9031 + spec.index * 137)
        if not spec.boss:
            # Mirrored structures leave a safe central spawn and generous outer lanes.
            for index in range(2 + spec.layout % 3):
                x = 190 + (index % 2) * 520 + rng.randint(-42, 42)
                y = 185 + (index // 2) * 220 + rng.randint(-35, 35)
                width = 54 + (spec.layout * 13 + index * 7) % 60
                height = 46 + (spec.layout * 7 + index * 13) % 56
                self.obstacles.append(pygame.Rect(x - width // 2, y, width, height))
            if spec.chapter:
                for index in range(2 + spec.layout % 2):
                    self.fields.append((Vec(285 + index * 190 + rng.randint(-24, 24),
                                            280 + (-1 if index % 2 else 1) * (75 + spec.layout * 3)),
                                        46 + spec.layout % 4 * 4, index * 1.8))

    def move(self, position, delta, radius):
        result = Vec(position)
        for axis in (0, 1):
            result[axis] += delta[axis]
            for rect in self.obstacles:
                if circle_rect(result, radius, rect):
                    if delta[axis] > 0:
                        result[axis] = (rect.left if axis == 0 else rect.top) - radius
                    elif delta[axis] < 0:
                        result[axis] = (rect.right if axis == 0 else rect.bottom) + radius
        return result

    def blocked(self, position, radius=0):
        return any(circle_rect(position, max(1, radius), rect) for rect in self.obstacles)

    def field_state(self, elapsed, phase):
        tick = (elapsed + phase) % 6
        return "active" if tick >= 4.8 else "warning" if tick >= 3.5 else "idle"

    def movement_scale(self, position):
        if self.spec.chapter == 2 and any((position - center).length_squared() < radius ** 2
                                          for center, radius, _ in self.fields):
            return 0.62
        return 1.0

    def force(self, position):
        pull = Vec()
        if self.spec.chapter == 4:
            for center, radius, _ in self.fields:
                direction = center - position
                distance = direction.length()
                if 1 < distance < radius * 2.5:
                    pull += direction / distance * 62 * (1 - distance / (radius * 2.5))
        return pull

    def dangerous(self, position, radius, elapsed):
        if self.spec.chapter == 2:
            return False
        for center, size, phase in self.fields:
            active = self.spec.chapter == 4 or self.field_state(elapsed, phase) == "active"
            hit_size = size * 0.38 if self.spec.chapter == 4 else size
            if active and (position - center).length_squared() < (hit_size + radius) ** 2:
                return True
        return False

    def draw(self, surface, elapsed):
        color = self.theme["color"]
        for rect in self.obstacles:
            pygame.draw.rect(surface, (5, 10, 21), rect.move(5, 6), border_radius=7)
            if self.spec.chapter == 1:
                corners = [(rect.left + 8, rect.top), (rect.right - 9, rect.top + 3),
                           (rect.right, rect.top + 15), (rect.right - 3, rect.bottom - 8),
                           (rect.right - 16, rect.bottom), (rect.left + 7, rect.bottom - 3),
                           (rect.left, rect.bottom - 17), (rect.left + 2, rect.top + 10)]
                pygame.draw.polygon(surface, (48, 33, 31), corners)
                pygame.draw.polygon(surface, color, corners, 2)
            else:
                pygame.draw.rect(surface, tuple(c // 6 + 12 for c in color), rect, border_radius=7)
                pygame.draw.rect(surface, color, rect, 2, border_radius=7)
            inner = rect.inflate(-14, -14)
            if self.spec.chapter == 3:
                for x in range(inner.left, inner.right, 9):
                    pygame.draw.line(surface, color, (x, inner.top), (x, inner.bottom), 1)
            elif self.spec.chapter == 4:
                pygame.draw.circle(surface, color, rect.center, min(rect.size) // 4, 2)
                pygame.draw.line(surface, color, (rect.centerx, inner.top), (rect.centerx, inner.bottom), 1)
            elif self.spec.chapter == 2:
                pygame.draw.polygon(surface, color, [inner.midtop, inner.midright, inner.midbottom, inner.midleft], 2)
            else:
                pygame.draw.line(surface, color, inner.topleft, inner.bottomright, 1)
                pygame.draw.line(surface, color, inner.topright, inner.bottomleft, 1)
            if self.spec.chapter == 1:
                pygame.draw.polygon(surface, color, polygon(rect.center, 6, min(rect.size) * 0.3), 1)
        for center, radius, phase in self.fields:
            state = self.field_state(elapsed, phase)
            shade = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
            if self.spec.chapter == 2:
                tint = (70, 210, 130)
                alpha = 33
            elif self.spec.chapter == 4:
                tint = (170, 110, 255)
                alpha = 48
            else:
                tint = RED if state == "active" else GOLD if state == "warning" else color
                alpha = 88 if state == "active" else 32
            pygame.draw.circle(shade, (*tint, alpha), (radius + 2, radius + 2), radius)
            surface.blit(shade, (center.x - radius - 2, center.y - radius - 2))
            pygame.draw.circle(surface, tint, center, radius, 2 if state != "idle" else 1)
            if self.spec.chapter == 4:
                pygame.draw.circle(surface, RED, center, int(radius * 0.38), 2)
                pygame.draw.arc(surface, WHITE, (center.x - radius, center.y - radius, radius * 2, radius * 2),
                                elapsed + phase, elapsed + phase + 1.8, 2)
            elif state in ("warning", "active") and self.spec.chapter != 2:
                pygame.draw.line(surface, tint, center - Vec(7, 0), center + Vec(7, 0), 2)
                pygame.draw.line(surface, tint, center - Vec(0, 7), center + Vec(0, 7), 2)


class HostileBullet:
    def __init__(self, position, direction, speed=205, radius=5, color=RED):
        self.pos = Vec(position)
        direction = Vec(direction)
        self.vel = direction.normalize() * speed if direction.length_squared() else Vec(speed, 0)
        self.radius = radius
        self.color = color
        self.life = 7.0
        self.damage = 16
        self.hold_time = 0.0
        self.turn_rate = 0.0
        self.status = ""

    def update(self, dt, arena):
        frozen = min(dt, self.hold_time)
        self.hold_time -= frozen
        dt -= frozen
        if dt <= 0:
            return
        if self.turn_rate:
            self.vel.rotate_ip(self.turn_rate * dt)
        self.vel += arena.force(self.pos) * dt * .45
        self.pos += self.vel * dt
        self.life -= dt
        if arena.blocked(self.pos, self.radius):
            self.life = 0

    def draw(self, surface, camera=Vec()):
        pos = self.pos - camera
        if self.hold_time > 0:
            pygame.draw.circle(surface, (147, 222, 255), pos, self.radius + 7, 1)
            if self.vel.length_squared():
                pygame.draw.line(surface, (85, 136, 179), pos, pos + self.vel.normalize() * 22, 1)
        pygame.draw.circle(surface, self.color, pos, self.radius + 2, 1)
        pygame.draw.circle(surface, self.color, pos, self.radius)
        pygame.draw.circle(surface, WHITE, pos, max(1, self.radius // 2))


class DangerZone:
    def __init__(self, position, radius=60, warning=1.0, duration=0.45, end=None, color=RED, kind="blast"):
        self.pos = Vec(position)
        self.end = Vec(end) if end is not None else None
        self.radius = radius
        self.warning = warning
        self.duration = duration
        self.age = 0.0
        self.color = color
        self.kind = kind

    @property
    def active(self):
        return self.warning <= self.age < self.warning + self.duration

    @property
    def alive(self):
        return self.age < self.warning + self.duration

    @property
    def damage(self):
        if self.kind == "blackhole":
            return 55
        if self.kind == "heat":
            return 24
        if self.kind == "radiation":
            return 28
        if self.kind == "shockwave":
            return 34
        if self.end is not None:
            return 28 if self.radius < 20 else 45 + self.radius
        return 32 + min(20, self.radius / 10)

    def hits(self, position, radius):
        if self.kind in ("portal", "stasis", "repulsor", "emp"):
            return False
        if not self.active:
            return False
        if self.kind == "blackhole":
            return (position - self.pos).length_squared() < (radius + 25) ** 2
        if self.kind == "shockwave":
            delta = position - self.pos
            reach = self.radius * (self.age - self.warning) / max(.01, self.duration)
            angle = delta.as_polar()[1] % 360
            # A persistent 70-degree escape wedge, shown in the ring.
            return abs(delta.length() - reach) < radius + 13 and not 55 < angle < 125
        nearest = self.pos
        if self.end is not None:
            segment = self.end - self.pos
            fraction = max(0, min(1, (position - self.pos).dot(segment) / max(1, segment.length_squared())))
            nearest = self.pos + segment * fraction
        return (position - nearest).length_squared() < (radius + self.radius) ** 2

    def draw(self, surface, camera=Vec()):
        pos = self.pos - camera
        end = self.end - camera if self.end is not None else None
        if self.kind in ("portal", "stasis", "blackhole", "repulsor"):
            self.draw_spatial(surface, pos, end)
            return
        if self.kind == "shockwave":
            radius = max(2, round(self.radius * max(0, self.age-self.warning) / max(.01, self.duration)))
            if not self.active:
                radius = round(self.radius)
            pygame.draw.arc(surface, self.color, (pos.x-radius, pos.y-radius, radius*2, radius*2),
                            math.radians(-55), math.radians(235), 5 if self.active else 1)
            return
        if self.end is not None:
            if self.active:
                pygame.draw.line(surface, self.color, pos, end, int(self.radius * 2))
                pygame.draw.line(surface, WHITE, pos, end, max(2, int(self.radius * 0.5)))
            else:
                pygame.draw.line(surface, self.color, pos, end, 2)
                offset = (end - pos).normalize().rotate(90) * self.radius
                for sign in (-1, 1):
                    pygame.draw.line(surface, self.color, pos + offset * sign, end + offset * sign, 1)
        else:
            if self.active:
                layer = pygame.Surface((self.radius * 2 + 4, self.radius * 2 + 4), pygame.SRCALPHA)
                pygame.draw.circle(layer, (*self.color, 115), (self.radius + 2, self.radius + 2), self.radius)
                surface.blit(layer, pos - Vec(self.radius + 2))
            pygame.draw.circle(surface, self.color, pos, int(self.radius), 3 if self.active else 1)
            progress = min(1, self.age / max(0.001, self.warning))
            pygame.draw.circle(surface, WHITE if self.active else self.color, pos,
                               max(2, int(self.radius * progress)), 2)

    def draw_spatial(self, surface, pos, end):
        if self.kind in ("blackhole", "repulsor"):
            radius = round(self.radius)
            pygame.draw.circle(surface, (100, 97, 185), pos, radius, 1)
            if self.active:
                for index in range(3):
                    r = round(34 + (self.age * 36 + index * 37) % max(1, radius - 35))
                    pygame.draw.arc(surface, self.color, (pos.x-r, pos.y-r, r*2, r*2),
                                    self.age * 2 + index * 2, self.age * 2 + index * 2 + 3.5, 2)
                pygame.draw.circle(surface, (3, 1, 12), pos, 26)
                pygame.draw.circle(surface, (230, 175, 255), pos, 29, 3)
            else:
                pygame.draw.circle(surface, self.color, pos, max(2, round(radius * min(1, self.age / max(.1,self.warning)))), 2)
        elif self.kind == "portal":
            for center, sign in ((pos, 1), (end, -1)):
                if center is None:
                    continue
                pygame.draw.ellipse(surface, (23, 19, 58), (center.x-24, center.y-52, 48, 104))
                pygame.draw.ellipse(surface, self.color, (center.x-24, center.y-52, 48, 104), 3)
                pygame.draw.ellipse(surface, WHITE, (center.x-17, center.y-43, 34, 86), 1)
                for i in range(5):
                    p = center + Vec(34, 0).rotate(self.age * sign * 110 + i * 72)
                    pygame.draw.circle(surface, self.color, p, 3)
            if end is not None and not self.active:
                delta = end - pos
                for i in range(0, 20, 2):
                    pygame.draw.line(surface, (94, 75, 139), pos+delta*i/20, pos+delta*(i+1)/20, 1)
        else:
            radius = round(self.radius)
            pygame.draw.circle(surface, (111, 204, 255), pos, radius, 2)
            for i in range(12):
                f = Vec(1, 0).rotate(i * 30)
                pygame.draw.line(surface, (182, 230, 255), pos+f*(radius-9), pos+f*radius, 2)
            hand = Vec(radius*.65, 0).rotate(-90 if self.active else self.age * 210)
            pygame.draw.line(surface, (214, 243, 255), pos, pos+hand, 3)


class Enemy:
    def __init__(self, elapsed=0, kind=None, chapter=0, position=None, fragment=False):
        # The optional elapsed argument retains compatibility with older callers.
        if kind is None:
            kind = random.choice(("drone", "runner", "tank") if elapsed > 25 else ("drone",))
        data = ENEMY_TYPES[kind]
        self.kind = kind
        self.color = data["color"]
        self.radius = 10 if fragment else data["radius"]
        self.hp = 20 if fragment else data["hp"] * 20
        self.max_hp = self.hp
        self.speed = (155 if fragment else data["speed"]) * (1 + chapter * 0.055)
        self.xp = 6 if fragment else data["xp"]
        self.value = 8 if fragment else data["value"]
        self.fragment = fragment
        self.chapter = chapter
        self.pos = Vec(position) if position is not None else self.spawn_position()
        self.rotation = random.uniform(0, math.tau)
        self.age = 0.0
        self.cooldown = random.uniform(1.0, 2.0)
        self.charge_time = 0.0
        self.locked_direction = Vec(1, 0)
        self.warning = False
        self.protected = False
        self.armed = False
        self.hit_flash = 0.0
        self.facing = Vec(0, 1)
        self.tempest_hits = 0
        self.stun_time = 0.0
        self.slow_time = 0.0
        self.frozen_time = 0.0
        self.frost_chill_time = 0.0
        self.burn_time = 0.0
        self.burn_stacks = 0
        self.burn_tick = 0.0
        self.burn_power = 0.0
        self.elite = False
        self.armor_hp = float(data.get("armor", 0))
        self.max_armor = self.armor_hp
        self.state_time = 0.0
        self.pull_time = 0.0
        self._pull_target = None
        self.teleport_target = self.pos.copy()

    @staticmethod
    def spawn_position():
        side = random.randrange(4)
        if side == 0:
            return Vec(random.randrange(WIDTH), 88)
        if side == 1:
            return Vec(WIDTH + 28, random.randrange(110, HEIGHT - 40))
        if side == 2:
            return Vec(random.randrange(WIDTH), HEIGHT + 28)
        return Vec(-28, random.randrange(110, HEIGHT - 40))

    def update(self, dt, target, game=None):
        from game.systems.hostile_ai import update_enemy
        update_enemy(self, dt, target, game)

    def draw(self, surface, camera=Vec()):
        pos = self.pos - camera
        if ENEMY_TYPES[self.kind]["attack"] == "stealth" and self.armed:
            pygame.draw.lines(surface, tuple(c//3 for c in self.color), False,
                              [pos-self.facing*self.radius, pos+self.facing*self.radius,
                               pos+self.facing.rotate(90)*self.radius], 1)
            pygame.draw.circle(surface, self.color, pos-self.facing*self.radius, 2)
            return
        if self.elite:
            draw_neon_halo(surface,pos,(186,101,255),self.radius*3,175)
            for r in (self.radius+10,self.radius+16):
                pygame.draw.arc(surface,(190,116,255),(pos.x-r,pos.y-r,r*2,r*2),self.age*1.5,self.age*1.5+4.9,2)
            from game.entities.content import label
            label(surface,"ELITE",pos+Vec(0,-self.radius-26),(218,165,255),12)
        draw_neon_halo(surface, pos, self.color, self.radius * 2.3, 115)
        pulse = 1 + .15 * math.sin(self.age * 4 + self.rotation)
        pygame.draw.circle(surface, tuple(c // 7 for c in self.color), pos, round(self.radius + 7 * pulse), 2)
        draw_exhaust(surface, pos, self.facing, self.color, rear=self.radius * .85,
                     lateral=self.radius * .35, length=11 * pulse, width=2)
        if self.protected:
            pygame.draw.circle(surface, (75, 139, 235), pos, self.radius + 5, 1)
        points = polygon(pos, ENEMY_TYPES[self.kind]["sides"], self.radius, math.atan2(self.facing.y, self.facing.x))
        pygame.draw.polygon(surface, (235, 45, 65) if self.hit_flash > 0 else tuple(c // 5 for c in self.color), points)
        pygame.draw.polygon(surface, WHITE if self.hit_flash > 0 else self.color, points, 2)
        pygame.gfxdraw.aapolygon(surface, [(round(x), round(y)) for x,y in points], WHITE if self.hit_flash > 0 else self.color)
        pygame.draw.circle(surface, WHITE, pos + self.facing * (self.radius * .65), 2)
        if self.kind in ("gunner", "warden"):
            pygame.draw.circle(surface, self.color, pos, self.radius // 2, 2)
        if self.kind == "splitter":
            for offset in (-7, 7):
                pygame.draw.circle(surface, WHITE, pos + Vec(offset, 0), 3)
        else:
            pygame.draw.circle(surface, WHITE, pos, 3)
        if self.kind == "bomber" and self.armed:
            pygame.draw.circle(surface, self.color, pos, int(83 * max(0.1, 1 - self.cooldown / 1.25)), 2)
        if self.kind == "charger" and self.warning:
            pygame.draw.line(surface, RED, pos, pos + self.locked_direction * 260, 2)
        if self.warning and self.kind in ("gunner", "warden"):
            pygame.draw.circle(surface, GOLD, pos, self.radius + 7, 2)
            if self.kind == "gunner":
                pygame.draw.line(surface, RED, pos, pos + self.locked_direction * 190, 1)
        if self.hp < self.max_hp:
            rect = pygame.Rect(pos.x - self.radius, pos.y - self.radius - 9, self.radius * 2, 4)
            pygame.draw.rect(surface, (44, 48, 68), rect)
            rect.width = max(0, round(rect.width * self.hp / self.max_hp))
            pygame.draw.rect(surface, self.color, rect)
        if self.slow_time > 0:
            pygame.draw.circle(surface,(120,221,255),pos,self.radius+5,2)
            for angle in range(0,360,60):
                pygame.draw.line(surface,(194,245,255),pos+Vec(self.radius+2,0).rotate(angle),pos+Vec(self.radius+10,0).rotate(angle),2)
        if ENEMY_TYPES[self.kind].get("miniboss"):
            pygame.draw.circle(surface,self.color,pos,self.radius+12,2)
            title=pygame.font.SysFont("consolas",12,bold=True).render(ENEMY_TYPES[self.kind]["name"],True,self.color)
            surface.blit(title,title.get_rect(center=pos+Vec(0,-self.radius-22)))
        from game.rendering.hostile_art import draw_hostile_details
        draw_hostile_details(surface, self, pos, ENEMY_TYPES[self.kind]["attack"])
        if self.stun_time > 0:
            draw_stun(surface, pos, self.radius, self.age)
        if getattr(self, "pull_time", 0.0) > 0.0:
            # Lightweight contracting gravity pull rings + tether (no SRCALPHA allocation).
            for ring_i in range(2):
                prog = 1.0 - ((self.age * 1.45 + ring_i * 0.5) % 1.0)
                rr = max(self.radius + 6, round(self.radius + 110 * prog))
                pygame.draw.circle(surface, (192, 118, 255), (round(pos.x), round(pos.y)), rr, 1)
            pt = getattr(self, "_pull_target", None)
            if pt is not None:
                tp = pt - camera
                if (tp - pos).length_squared() < 430 ** 2:
                    pygame.draw.line(surface, (152, 82, 230), pos, tp, 3)
                    pygame.draw.line(surface, (232, 184, 255), pos, tp, 1)
        if getattr(self, "frozen_time", 0.0) > 0 or getattr(self, "frost_chill_time", 0.0) > 0:
            draw_frozen(surface, pos, self.radius, getattr(self, "frozen_time", 0.0), getattr(self, "frost_chill_time", 0.0))
        if getattr(self, "burn_time", 0.0) > 0:
            draw_burn(surface, pos, self.radius, self.burn_time, getattr(self, "burn_stacks", 0), self.age)

class Boss:
    def __init__(self, chapter, rank=2):
        self.chapter = chapter
        self.rank = rank
        self.data = CHAPTERS[chapter]
        self.definition = self.data["bosses"][rank - 1]
        self.name = self.definition["name"]
        self.color = self.data["color"]
        self.radius = self.definition["radius"]
        self.max_hp = self.definition["hp"]
        self.hp = float(self.max_hp)
        self.pos = Vec(0, -220)
        self.age = 0.0
        self.skill_index = -1
        self.skill = ""
        self.skill_time = 0.0
        self.skill_duration = 1.5
        self.shot_timer = 0.0
        self.shots = 0
        self.cycles = 0
        self.locked_target = Vec(WIDTH / 2, 400)
        self.dash_direction = Vec()
        self.enraged = False
        self.hit_flash = 0.0
        self.phase2 = False
        self.phase_timer = 1.0
        self.tempest_hits = 0
        self.stun_time = 0.0
        self.slow_time = 0.0
        self.frozen_time = 0.0
        self.frost_chill_time = 0.0
        self.burn_time = 0.0
        self.burn_stacks = 0
        self.burn_tick = 0.0
        self.burn_power = 0.0

    @property
    def pattern(self):
        return self.definition["skills"] if self.rank == 2 and self.phase2 else self.definition["skills"][:3]

    def begin_skill(self, game):
        from game.systems.boss_ai import begin_skill
        begin_skill(self, game)

    def update(self, dt, game):
        from game.systems.boss_ai import update_boss
        update_boss(self, dt, game)

    def draw(self, surface, camera=Vec()):
        pos = self.pos - camera
        draw_neon_halo(surface, pos, self.color, self.radius * 2.1, 155)
        if self.rank == 1:
            from game.rendering.hostile_art import draw_midpoint_boss
            draw_midpoint_boss(surface, self, pos)
            if self.stun_time > 0:
                draw_stun(surface, pos, self.radius, self.age)
            if self.slow_time > 0:
                pygame.draw.circle(surface, (119,219,255), pos, self.radius+9, 2)
            if getattr(self, "frozen_time", 0.0) > 0 or getattr(self, "frost_chill_time", 0.0) > 0:
                draw_frozen(surface, pos, self.radius, getattr(self, "frozen_time", 0.0), getattr(self, "frost_chill_time", 0.0))
            if getattr(self, "burn_time", 0.0) > 0:
                draw_burn(surface, pos, self.radius, self.burn_time, getattr(self, "burn_stacks", 0), self.age)
            return
        rotation = self.age * (0.9 if self.phase2 else 0.35)
        for radius in (self.radius + 27, self.radius + 37):
            pygame.draw.arc(surface, self.color, (pos.x - radius, pos.y - radius, radius * 2, radius * 2),
                            self.age * 1.2, self.age * 1.2 + (4.8 if self.phase2 else 2.2), 2)
        for index in range(6):
            spark = pos + Vec(self.radius + 31, 0).rotate(self.age * 50 + index * 60)
            pygame.draw.circle(surface, WHITE, spark, 2 if self.phase2 else 1)
        sides = (6, 5, 7, 8, 10)[self.chapter]
        dark = (225, 35, 60) if self.hit_flash > 0 else tuple(c // 5 for c in self.color)
        if self.chapter == 0:
            for sign in (-1, 1):
                turret = pos + Vec(sign * (self.radius + 16), 4)
                pygame.draw.line(surface, self.color, pos, turret, 7)
                pygame.draw.circle(surface, dark, turret, 18)
                pygame.draw.circle(surface, self.color, turret, 18, 3)
                pygame.draw.line(surface, WHITE, turret, turret + Vec(0, 26), 4)
        elif self.chapter == 1:
            for sign in (-1, 1):
                jaw = [pos + Vec(sign * x, y) for x, y in ((24, -32), (76, -8), (69, 47), (37, 73), (45, 11))]
                pygame.draw.polygon(surface, dark, jaw)
                pygame.draw.polygon(surface, self.color, jaw, 3)
                for index in range(3):
                    tooth = pos + Vec(sign * (46 + index * 4), 12 + index * 12)
                    pygame.draw.line(surface, WHITE, tooth, tooth + Vec(-sign * 9, 7), 3)
        elif self.chapter == 2:
            for index in range(5):
                direction = Vec(1, 0).rotate(index * 72 + math.degrees(rotation))
                pod = pos + direction * (self.radius + 14)
                pygame.draw.line(surface, self.color, pos, pod, 3)
                pygame.draw.circle(surface, dark, pod, 16)
                pygame.draw.circle(surface, self.color, pod, 16, 2)
                pygame.draw.circle(surface, WHITE, pod, 5)
        elif self.chapter == 3:
            for angle in (0, 90, 180, 270):
                direction = Vec(1, 0).rotate(angle)
                panel = pos + direction * (self.radius + 17)
                pygame.draw.line(surface, self.color, pos, panel, 8)
                rectangle = pygame.Rect(panel.x - 15, panel.y - 21, 30, 42)
                pygame.draw.rect(surface, dark, rectangle, border_radius=4)
                pygame.draw.rect(surface, self.color, rectangle, 2, border_radius=4)
                for row in (-10, 0, 10):
                    pygame.draw.line(surface, self.color, panel + Vec(-9, row), panel + Vec(9, row), 2)
        else:
            pygame.draw.circle(surface, self.color, pos, self.radius + 17, 1)
            for index in range(8):
                direction = Vec(1, 0).rotate(index * 45 + math.degrees(rotation))
                shard = pos + direction * (self.radius + 20)
                points = [shard + direction * 15, shard + direction.rotate(90) * 7,
                          shard - direction * 9, shard - direction.rotate(90) * 7]
                pygame.draw.polygon(surface, dark, points)
                pygame.draw.polygon(surface, self.color, points, 2)
        outer = polygon(pos, sides, self.radius, rotation)
        pygame.draw.polygon(surface, dark, outer)
        pygame.draw.polygon(surface, RED if self.enraged else self.color, outer, 4)
        pygame.gfxdraw.aapolygon(surface, [(round(x),round(y)) for x,y in outer], RED if self.enraged else self.color)
        pygame.draw.polygon(surface, self.color, polygon(pos, sides, self.radius * 0.67, -rotation), 2)
        pygame.draw.circle(surface, self.color, pos, 18, 3)
        pygame.gfxdraw.aacircle(surface, round(pos.x), round(pos.y), 18, self.color)
        pygame.draw.circle(surface, (5, 4, 15) if self.chapter == 4 else WHITE, pos, 11 if self.chapter == 4 else 9)
        if self.skill and self.skill_time < 0.9:
            pygame.draw.circle(surface, GOLD, pos, self.radius + 14, 2)
        from game.rendering.hostile_art import draw_boss_signature
        draw_boss_signature(surface, self, pos)
        if self.stun_time > 0:
            draw_stun(surface, pos, self.radius, self.age)
        if getattr(self, "pull_time", 0.0) > 0.0:
            # Lightweight contracting gravity pull rings + tether (no SRCALPHA allocation).
            for ring_i in range(2):
                prog = 1.0 - ((self.age * 1.45 + ring_i * 0.5) % 1.0)
                rr = max(self.radius + 6, round(self.radius + 110 * prog))
                pygame.draw.circle(surface, (192, 118, 255), (round(pos.x), round(pos.y)), rr, 1)
            pt = getattr(self, "_pull_target", None)
            if pt is not None:
                tp = pt - camera
                if (tp - pos).length_squared() < 430 ** 2:
                    pygame.draw.line(surface, (152, 82, 230), pos, tp, 3)
                    pygame.draw.line(surface, (232, 184, 255), pos, tp, 1)
        if self.slow_time>0:
            pygame.draw.circle(surface,(119,219,255),pos,self.radius+9,2)
            for index in range(8):
                p=pos+Vec(self.radius+12,0).rotate(index*45+self.age*12)
                pygame.draw.line(surface,(198,244,255),p-Vec(3,0),p+Vec(3,0),2)
        if getattr(self, "frozen_time", 0.0) > 0 or getattr(self, "frost_chill_time", 0.0) > 0:
            draw_frozen(surface, pos, self.radius, getattr(self, "frozen_time", 0.0), getattr(self, "frost_chill_time", 0.0))
        if getattr(self, "burn_time", 0.0) > 0:
            draw_burn(surface, pos, self.radius, self.burn_time, getattr(self, "burn_stacks", 0), self.age)
