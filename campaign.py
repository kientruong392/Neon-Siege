"""Campaign content, arenas and combat actors for NEON SIEGE."""

from dataclasses import dataclass
import math
import random

import pygame
import pygame.gfxdraw
from effects import draw_exhaust, draw_stun, draw_neon_halo

Vec = pygame.Vector2
WIDTH, HEIGHT = 960, 640
WHITE = (231, 248, 255)
RED = (255, 92, 105)
GOLD = (255, 220, 92)

ENEMY_TYPES = {
    "drone": dict(name="SEEKER DRONE", color=(255, 82, 155), radius=16, hp=2, speed=96,
                  xp=12, value=15, sides=5,
                  intel=("Tracks your position and closes in directly.",
                         "Keep moving and use cover to break up the swarm.")),
    "runner": dict(name="RAZOR RUNNER", color=(255, 176, 85), radius=12, hp=1, speed=173,
                   xp=17, value=20, sides=4,
                   intel=("A fast, fragile interceptor that flanks in a zigzag.",
                          "Clear runners first before the slower enemies surround you.")),
    "tank": dict(name="IRONCLAD", color=(169, 105, 255), radius=23, hp=6, speed=63,
                 xp=30, value=35, sides=6,
                 intel=("Heavy armor absorbs several hits. Slow but relentless.",
                        "Piercing cannons work well against dense armored groups.")),
    "gunner": dict(name="PULSE GUNNER", color=(255, 220, 92), radius=18, hp=3, speed=74,
                   xp=24, value=30, sides=3,
                   intel=("Keeps its distance and fires aimed plasma bolts.",
                          "Move sideways when its red targeting line appears.",
                          "Solid map structures block hostile projectiles.")),
    "charger": dict(name="VOID LANCER", color=(255, 110, 80), radius=19, hp=4, speed=87,
                    xp=30, value=40, sides=4,
                    intel=("Locks onto your position, then launches a straight dash.",
                           "A bright targeting line reveals the dash direction.",
                           "Dodge sideways after it locks on; walls stop the charge.")),
    "splitter": dict(name="BROOD SPLITTER", color=(96, 242, 160), radius=22, hp=5, speed=78,
                     xp=32, value=45, sides=7,
                     intel=("Breaks into two small seekers when destroyed.",
                            "Leave room to retreat before delivering the final hit.",
                            "New fragments are fragile, but immediately chase you.")),
    "bomber": dict(name="EMBER BOMBER", color=(255, 140, 51), radius=19, hp=4, speed=100,
                   xp=30, value=40, sides=6,
                   intel=("Arms an explosion when it reaches your ship.",
                          "The expanding orange warning marks its blast radius.",
                          "Destroy it during the countdown to disarm the blast.")),
    "warden": dict(name="RIFT WARDEN", color=(100, 164, 255), radius=24, hp=8, speed=61,
                   xp=42, value=60, sides=8,
                   intel=("Projects armor onto nearby enemies and fires radial bolts.",
                          "A blue link identifies enemies protected by its aura.",
                          "Focus the warden first to remove the damage reduction.")),
}


# Small rosters with distinct attack patterns, rather than larger swarms.
CHAPTER_ENEMIES = (
    ("burst_scout", "orbit_fighter"), ("rail_sniper", "mine_layer"),
    ("leech", "frost_weaver"), ("flame_sweeper", "pulse_medic"),
    ("rift_sniper", "boomerang"),
)
for _chapter, _entries in enumerate((
        (("burst_scout","BURST SCOUT","burst",3,118), ("orbit_fighter","ORBIT FIGHTER","orbit",4,105)),
        (("rail_sniper","RAIL SNIPER","sniper",5,68), ("mine_layer","MINE LAYER","mine",5,82)),
        (("leech","NEBULA LEECH","leech",6,98), ("frost_weaver","FROST WEAVER","frost",5,76)),
        (("flame_sweeper","FLAME SWEEPER","flame",6,84), ("pulse_medic","PULSE MEDIC","medic",7,70)),
        (("rift_sniper","RIFT HUNTER","rift",8,80), ("boomerang","VOID RETURNER","boomerang",7,110)))):
    for _kind,_name,_attack,_hp,_speed in _entries:
        ENEMY_TYPES[_kind] = dict(name=_name,attack=_attack,color=((105,225,255),(255,180,91),(110,249,183),(255,125,95),(187,135,255))[_chapter],
            radius=18+_chapter,hp=_hp,speed=_speed,xp=24+_hp*4,value=30+_hp*5,sides=4+_chapter%4,
            intel={"burst":("Fires a quick three-shot spread while approaching.",),
                   "orbit":("Circles the target and shoots tangentially.",),
                   "sniper":("Telegraphs a narrow, very fast rail shot. Strafe after the lock.",),
                   "mine":("Drops delayed blast zones around its flight path.",),
                   "leech":("Closes in with paired shots; dangerous at short range.",),
                   "frost":("Deploys icy blast fields and a spread of slow projectiles.",),
                   "flame":("Sweeps a broad fan of hot plasma bolts.",),
                   "medic":("Repairs nearby hostile hulls while firing a pulse ring.",),
                   "rift":("Fires paired bursts through a small rift.",),
                   "boomerang":("Orbits rapidly and alternates angled side volleys.",)}[_attack])
MINIBOSS_TYPES = {}
_MINI_NAMES = (
    ("ARC CUTTER","PULSE BASTION","ORBIT MARSHAL"),
    ("SHARD WRAITH","METEOR KNIGHT","BELT COLOSSUS"),
    ("SPORE QUEEN","CRYSTAL EYE","VERDANT REAVER"),
    ("CINDER TALON","PLASMA FORGE","SOLAR HOUND"),
    ("RIFT HERALD","CHRONO WATCHER","VOID REGENT"))
for _chapter in range(5):
    _keys=[]
    for _variant in range(3):
        _key=f"mini_{_chapter}_{_variant}"
        _keys.append(_key)
        ENEMY_TYPES[_key]=dict(name=_MINI_NAMES[_chapter][_variant],attack=("mini_fan","mini_ring","mini_beam")[_variant],
            miniboss=True,color=((100,236,245),(255,190,98),(106,248,182),(255,123,92),(192,145,255))[_chapter],
            radius=32+_variant*3,hp=45+_chapter*12+_variant*10,speed=58+_variant*10,
            xp=450+_chapter*180+_variant*75,value=350+_chapter*100,sides=6+_variant,
            intel=(("Elite interceptor fires alternating wide volleys.",
                    "Elite guardian circles you while releasing rotating pulse rings.",
                    "Elite hunter telegraphs beams and follows with fast aimed bursts.")[_variant],
                   "Rare encounter: one of three chapter elites, with reduced escort density."))
    MINIBOSS_TYPES[_chapter]=tuple(_keys)


CHAPTERS = (
    dict(name="ORBITAL FRONTIER", map="ORBITAL WRECKAGE", color=(63, 238, 230),
         bg=(8, 16, 30), grid=(22, 43, 60), new_enemy="gunner", boss="AURORA SENTINEL",
         rule="Drifting wreckage blocks ships and projectiles. Fly between the fragments.",
         skills=("fan", "rings", "beam")),
    dict(name="SHATTERED BELT", map="ASTEROID FIELD", color=(255, 176, 85),
         bg=(22, 15, 23), grid=(48, 35, 43), new_enemy="charger", boss="THE IRON MAW",
         rule="Asteroid clusters create narrow routes. Avoid the marked impact zones.",
         skills=("charge", "mines", "rings")),
    dict(name="VERDANT NEBULA", map="ION GARDEN", color=(96, 242, 160),
         bg=(7, 24, 25), grid=(21, 48, 48), new_enemy="splitter", boss="BROOD ORACLE",
         rule="Green ion clouds slow your ship. Crystal formations provide cover.",
         skills=("spiral", "cross", "summon")),
    dict(name="CRIMSON FOUNDRY", map="STELLAR EMBERS", color=(255, 110, 80),
         bg=(26, 11, 18), grid=(56, 30, 38), new_enemy="bomber", boss="HELIOS ENGINE",
         rule="Volcanic debris and plasma clouds drift through space. Cross during the dark phase.",
         skills=("artillery", "beam", "wall")),
    dict(name="SINGULARITY CORE", map="RIFT CITADEL", color=(174, 135, 255),
         bg=(15, 9, 29), grid=(39, 28, 61), new_enemy="warden", boss="NULL SOVEREIGN",
         rule="Rift wells pull your ship inward. Keep distance from their red cores.",
         skills=("rift_portals", "black_hole", "time_stop")),
)

SKILL_NAMES = {"fan": "TRIDENT SALVO", "rings": "ORBITAL BARRAGE", "beam": "LOCK-ON LANCE",
               "charge": "RAMMING RUN", "mines": "MINEFIELD", "spiral": "SPIRAL STORM",
               "cross": "CROSS ANNIHILATION", "summon": "REINFORCEMENTS",
               "artillery": "SOLAR ARTILLERY", "wall": "PLASMA CURTAIN"}
SKILL_NAMES.update(rift_portals="DIMENSION GATES", black_hole="GRAVITY SINGULARITY",
                   time_stop="CHRONO LOCK", rift_collapse="COLLAPSING REALITY")
SKILL_TIPS = {"fan": "Strafe between the aimed bursts.", "rings": "Move through gaps in the rings.",
              "beam": "The beam locks before firing. Dodge sideways.",
              "charge": "Leave the marked dash lane before impact.",
              "mines": "Stay outside the blinking circles.", "spiral": "Follow the rotating gaps.",
              "cross": "Move out of both marked axes.", "summon": "Clear the reinforcements first.",
              "artillery": "Keep moving away from the target markers.",
              "wall": "Find the wide opening in the bullet curtain."}
SKILL_TIPS.update(rift_portals="Gates fire inward. Leave the line between them.",
                  black_hole="Leave the gravity circle; only the dark core deals damage.",
                  time_stop="Frozen rounds aim at your old position. Move before time resumes.",
                  rift_collapse="Two singularities and gates overlap. Boost into the open lane.")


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


def make_levels():
    levels = []
    unlocked = ["drone", "runner", "tank", "gunner"]
    for chapter in range(5):
        if chapter:
            unlocked.append(CHAPTERS[chapter]["new_enemy"])
        unlocked.extend(CHAPTER_ENEMIES[chapter])
        for number in range(1, 11):
            if chapter == 0:
                pool = tuple(kind for kind, unlock in (("drone", 1), ("runner", 2),
                                                       ("tank", 4), ("gunner", 6)) if number >= unlock)
            else:
                if number == 10:
                    pool = tuple(unlocked)
                else:
                    # Alternate patrol and siege formations, rotating old units
                    # while the chapter's new specialist remains in the roster.
                    count = 3 + (number % 2 == 0)
                    selected = {unlocked[(number - 1 + offset) % len(unlocked)] for offset in range(count)}
                    selected.add(CHAPTERS[chapter]["new_enemy"])
                    pool = tuple(kind for kind in unlocked if kind in selected)
            if number >= 2:
                pool = tuple(dict.fromkeys(pool + CHAPTER_ENEMIES[chapter][:1 if number < 5 else 2]))
            # Rotate the emphasis, retaining older enemies in every later chapter.
            focus = pool[(number - 1) % len(pool)]
            weights = tuple(4 + number % 3 if kind == focus else 3 if kind == CHAPTERS[chapter]["new_enemy"] else 1
                            for kind in pool)
            levels.append(LevelSpec(len(levels), chapter, number,
                                    f"{CHAPTERS[chapter]['map']} / SECTOR {number:02d}",
                                    pool, weights, max(0.20, .48 - chapter * .045 - number * .012),
                                    number - 1, number == 10))
    return tuple(levels)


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

    def update(self, dt, arena):
        frozen = min(dt, self.hold_time)
        self.hold_time -= frozen
        dt -= frozen
        if dt <= 0:
            return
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

    def hits(self, position, radius):
        if self.kind in ("portal", "stasis"):
            return False
        if not self.active:
            return False
        if self.kind == "blackhole":
            return (position - self.pos).length_squared() < (radius + 25) ** 2
        nearest = self.pos
        if self.end is not None:
            segment = self.end - self.pos
            fraction = max(0, min(1, (position - self.pos).dot(segment) / max(1, segment.length_squared())))
            nearest = self.pos + segment * fraction
        return (position - nearest).length_squared() < (radius + self.radius) ** 2

    def draw(self, surface, camera=Vec()):
        pos = self.pos - camera
        end = self.end - camera if self.end is not None else None
        if self.kind != "blast":
            self.draw_spatial(surface, pos, end)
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
        if self.kind == "blackhole":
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
        self.hp = 20 if fragment else (data["hp"] + chapter // 2) * 20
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
        self.elite = False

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
        first_shot=len(game.hostile_bullets) if game is not None else 0
        self.hit_flash = max(0, self.hit_flash - dt)
        self.age += dt
        slowed=self.slow_time>0
        self.slow_time=max(0,self.slow_time-dt)
        if self.stun_time > 0:
            self.stun_time = max(0.0, self.stun_time - dt)
            return
        self.rotation += dt * (2.5 if self.kind == "runner" else 1.1)
        self.cooldown -= dt
        offset = Vec(target) - self.pos
        distance = offset.length()
        direction = offset / distance if distance > 0 else Vec(1, 0)
        movement = direction * self.speed
        self.warning = False
        if self.kind == "runner":
            movement += direction.rotate(90) * math.sin(self.age * 7) * self.speed * 0.4
        elif self.kind in ("gunner", "warden"):
            movement *= 1 if distance > 310 else -0.7 if distance < 210 else 0
            self.warning = self.cooldown < 0.6
            self.locked_direction = direction
            if self.cooldown <= 0 and game is not None:
                if self.kind == "gunner":
                    game.emit_hostile(self.pos, direction, 215 + self.chapter * 8, color=self.color)
                else:
                    for index in range(10):
                        game.emit_hostile(self.pos, Vec(1, 0).rotate(index * 36), 155, color=self.color)
                self.cooldown = 2.4 if self.kind == "gunner" else 3.5
        elif self.kind == "charger":
            if self.charge_time > 0:
                self.charge_time -= dt
                movement = self.locked_direction * 490
            elif self.cooldown < 0.75:
                movement *= 0.08
                self.warning = True
                if self.cooldown > 0.4:
                    self.locked_direction = direction
                if self.cooldown <= 0:
                    self.charge_time = 0.52
                    self.cooldown = 3.2
        elif self.kind == "bomber":
            if distance < 125 or self.armed:
                if not self.armed:
                    self.armed = True
                    self.cooldown = 1.25
                self.warning = True
                movement *= 0.15
                if self.cooldown <= 0 and game is not None:
                    game.danger_zones.append(DangerZone(self.pos, 83, warning=0, duration=0.4, color=self.color))
                    self.hp = 0
                    game.burst(self.pos, self.color, 18)
                    game.audio.play("explosion")
        elif "attack" in ENEMY_TYPES[self.kind] and game is not None:
            attack = ENEMY_TYPES[self.kind]["attack"]
            orbit = attack in ("orbit","boomerang","mini_ring")
            movement = direction*self.speed*(1 if distance>330 else -.4 if distance<190 else 0)
            if orbit:
                movement += direction.rotate(90)*self.speed*.8
            self.warning = self.cooldown < .65
            self.locked_direction = direction
            if self.cooldown <= 0:
                if attack in ("sniper","mini_beam"):
                    game.danger_zones.append(DangerZone(self.pos, 12 if attack=="sniper" else 19, warning=.65,
                        duration=.25, end=self.pos+direction*850, color=self.color))
                elif attack in ("mine","frost"):
                    game.danger_zones.append(DangerZone(Vec(target)+Vec(40,0).rotate(self.age*30), 65,
                                                       warning=.9, duration=.55, color=self.color))
                if attack=="medic":
                    for ally in game.enemies:
                        if (ally.pos-self.pos).length_squared()<170**2:
                            ally.hp=min(ally.max_hp,ally.hp+8)
                count = (12 if attack in ("medic","mini_ring") else 7 if attack in ("flame","mini_fan")
                         else 5 if attack=="frost" else 2 if attack in ("leech","rift","boomerang")
                         else 1 if attack=="sniper" else 3)
                for index in range(count):
                    shot = Vec(1,0).rotate(index*360/count+self.age*25) if count==12 else direction.rotate((index-(count-1)/2)*11)
                    origin = self.pos
                    if attack=="orbit":
                        shot = direction.rotate(35+(index-1)*16)
                    elif attack=="boomerang":
                        shot = direction.rotate((1 if int(self.age/3)%2 else -1)*(25+index*19))
                    elif attack=="rift":
                        origin = self.pos+direction.rotate(90)*(index*36-18)
                        shot = direction
                    game.emit_hostile(origin,shot,460 if attack=="sniper" else 290 if attack in ("rift","leech") else 210, color=self.color)
                if ENEMY_TYPES[self.kind].get("miniboss"):
                    if self.chapter in (1,2,3):
                        game.danger_zones.append(DangerZone(Vec(target),55+self.chapter*9,warning=1.1,duration=.45,color=self.color))
                    if self.chapter==4:
                        for shot in game.hostile_bullets[-count:]:
                            shot.hold_time=.8
                self.cooldown = 2.2 if ENEMY_TYPES[self.kind].get("miniboss") else 3.0
        if game is not None and self.elite:
            for shot in game.hostile_bullets[first_shot:]:
                shot.damage *= 1.5
        if slowed:
            movement *= .55
        previous = self.pos.copy()
        delta = movement * dt
        self.pos = game.arena.move(self.pos, delta, self.radius) if game else self.pos + delta
        # Small tangential steps keep chasers from accumulating against one corner.
        if game and delta.length_squared() > 0 and getattr(game.arena, "solid_at", game.arena.blocked)(self.pos + direction * 4, self.radius):
            self.pos = game.arena.move(self.pos, direction.rotate(90) * self.speed * dt, self.radius)
        actual = self.pos - previous
        heading = actual if actual.length_squared() > .000001 else movement
        self.facing = heading.normalize() if heading.length_squared() > .000001 else direction

    def draw(self, surface, camera=Vec()):
        pos = self.pos - camera
        if self.elite:
            draw_neon_halo(surface,pos,(186,101,255),self.radius*3,175)
            for r in (self.radius+10,self.radius+16):
                pygame.draw.arc(surface,(190,116,255),(pos.x-r,pos.y-r,r*2,r*2),self.age*1.5,self.age*1.5+4.9,2)
            from content import label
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
        if self.stun_time > 0:
            draw_stun(surface, pos, self.radius, self.age)

class Boss:
    def __init__(self, chapter):
        self.chapter = chapter
        self.data = CHAPTERS[chapter]
        self.name = self.data["boss"]
        self.color = self.data["color"]
        self.radius = 46 + chapter * 3
        self.max_hp = round((190 + chapter * 105) * 90 * .85)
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

    @property
    def pattern(self):
        if not self.phase2:
            return self.data["skills"]
        return (("spiral", "cross", "fan", "rings"), ("charge", "wall", "mines", "rings"),
                ("cross", "summon", "spiral", "beam"), ("wall", "artillery", "spiral", "charge"),
                ("rift_portals", "time_stop", "rift_collapse", "black_hole"))[self.chapter]

    def begin_skill(self, game):
        self.skill_index = (self.skill_index + 1) % len(self.pattern)
        if self.skill_index == 0:
            self.cycles += 1
        self.skill = self.pattern[self.skill_index]
        self.skill_time = 0.0
        self.skill_duration = 3.0 if self.skill == "spiral" else 2.45
        if self.chapter == 4:
            self.skill_duration = {"rift_portals": 4.8, "black_hole": 5.4, "time_stop": 4.6, "rift_collapse": 5.8}[self.skill]
        self.shot_timer = 0.0
        self.shots = 0
        self.locked_target = game.player.copy()
        self.enraged = self.hp <= self.max_hp * 0.5
        if self.enraged:
            self.skill_duration *= 0.8
        game.audio.play("shield")
        if self.chapter == 4:
            self.begin_spatial_skill(game)
        if self.skill == "beam":
            direction = self.locked_target - self.pos
            direction = direction.normalize() if direction.length_squared() else Vec(0, 1)
            game.danger_zones.append(DangerZone(self.pos, 20, .55, .9,
                                                end=self.pos + direction * 1200, color=self.color))
        elif self.skill == "cross":
            x, y = self.locked_target
            game.danger_zones.extend((DangerZone((x - 950, y), 19, .55, .85, end=(x + 950, y), color=self.color),
                                       DangerZone((x, y - 950), 17, .8, .8, end=(x, y + 950), color=self.color)))
        elif self.skill == "charge":
            direction = self.locked_target - self.pos
            self.dash_direction = direction.normalize() if direction.length_squared() else Vec(0, 1)
            game.danger_zones.append(DangerZone(self.pos, self.radius * 0.6, .75, 0.1,
                                                end=self.pos + self.dash_direction * 480, color=self.color))
        elif self.skill == "summon":
            game.summon_reinforcements(2)
        elif self.skill == "mines":
            for offset in (Vec(), Vec(-125, 0), Vec(125, 0), Vec(0, -115), Vec(0, 115),
                           Vec(-100, -100), Vec(100, -100), Vec(-100, 100), Vec(100, 100)):
                target = self.locked_target + offset
                game.danger_zones.append(DangerZone(target, 60, .65, .65, color=self.color))

    def begin_spatial_skill(self, game):
        if self.skill in ("rift_portals", "rift_collapse"):
            axis = Vec(340, 0).rotate(self.cycles * 47 + (35 if self.phase2 else 0))
            game.danger_zones.append(DangerZone(self.locked_target-axis, 50, 1.05, 3.3,
                                               end=self.locked_target+axis, color=self.color, kind="portal"))
        if self.skill in ("black_hole", "rift_collapse"):
            count = 2 if self.skill == "rift_collapse" else 1
            for i in range(count):
                offset = Vec(180, 0).rotate(self.cycles * 73 + i * 180)
                game.danger_zones.append(DangerZone(self.locked_target+offset, 185, 1.25, 3.5,
                                                   color=(187, 128, 255), kind="blackhole"))
        if self.skill == "time_stop":
            game.danger_zones.append(DangerZone(self.locked_target, 290, 1.1, 2.0,
                                               color=(120, 205, 255), kind="stasis"))

    def update_spatial_skill(self, dt, game):
        t = self.skill_time
        orbit = Vec(320, 0).rotate(self.age * (48 if self.phase2 else 24))
        destination = game.player + orbit
        self.pos += (destination-self.pos) * min(1, dt * 1.8)
        if t < 1.1 or self.shot_timer > 0:
            return
        if self.skill in ("rift_portals", "rift_collapse"):
            gates = [z for z in game.danger_zones if z.kind == "portal" and z.active]
            if not gates:
                return
            gate = gates[-1]
            source = gate.pos if self.shots % 2 == 0 else gate.end
            aim = self.locked_target - source
            for angle in (-18, -9, 0, 9, 18):
                game.emit_hostile(source, aim.rotate(angle), 315 if self.phase2 else 265, color=self.color)
            # Blink to a visible gate; the gate has already been telegraphed.
            if self.phase2 and self.shots % 3 == 0:
                self.pos = source.copy()
            self.shot_timer = .30 if self.phase2 else .42
        elif self.skill == "black_hole":
            wells = [z for z in game.danger_zones if z.kind == "blackhole" and z.active]
            for well in wells:
                for index in range(8):
                    direction = Vec(1, 0).rotate(index * 45 + self.shots * 16)
                    game.emit_hostile(well.pos + direction * 35, direction, 190, color=(202, 145, 255))
            self.shot_timer = .42
        elif self.skill == "time_stop":
            if self.shots:
                return
            for ring, count in ((245, 14), (345, 18 if self.phase2 else 14)):
                for index in range(count):
                    direction = Vec(1, 0).rotate(index * 360 / count + self.cycles * 13)
                    origin = self.locked_target + direction * ring
                    before = len(game.hostile_bullets)
                    game.emit_hostile(origin, -direction, 370 if self.phase2 else 310,
                                      color=(131, 217, 255))
                    if len(game.hostile_bullets) > before:
                        game.hostile_bullets[-1].hold_time = 1.75
            self.shot_timer = 3.0
        self.shots += 1

    def update(self, dt, game):
        real_dt=dt
        slowed=self.slow_time>0
        self.slow_time = max(0,self.slow_time-dt)
        if slowed:
            dt *= .55
        self.hit_flash = max(0, self.hit_flash - dt)
        self.age += dt
        if self.stun_time > 0:
            self.stun_time = max(0.0, self.stun_time - real_dt)
            return
        self.enraged = self.hp <= self.max_hp * 0.5
        if self.enraged and not self.phase2:
            self.phase2 = True
            self.skill_index = -1
            self.skill_time = self.skill_duration
            self.phase_timer = .6
            game.phase_notice = 3.0
            game.burst(self.pos, self.color, 65, 1.8)
            game.audio.play("evolve")
        self.skill_time += dt
        self.shot_timer -= dt
        if self.skill_time >= self.skill_duration:
            self.begin_skill(game)
        t = self.skill_time
        if self.chapter == 4:
            self.update_spatial_skill(dt, game)
            return
        if self.skill == "charge" and .75 <= t < 1.55:
            self.pos += self.dash_direction * (850 if self.phase2 else 720) * dt
        else:
            destination = game.player + Vec(math.sin(self.age * 0.5) * 240, -220 + math.sin(self.age * 0.8) * 42)
            if self.phase2:
                if self.chapter == 0:
                    destination = game.player + Vec(285, 0).rotate(self.age * 62)
                elif self.chapter == 1:
                    destination = game.player + Vec(math.sin(self.age * 1.9) * 315, math.sin(self.age * 3.8) * 185)
                elif self.chapter == 2:
                    destination = game.player + Vec(math.sin(self.age * 2.2) * 260, -150 + math.cos(self.age * 1.5) * 160)
                elif self.chapter == 3:
                    destination = game.player + Vec(math.sin(self.age * 2.6) * 330, -160 + math.sin(self.age * 4.2) * 100)
                else:
                    destination = game.player + Vec(math.cos(self.age * 1.8) * 310, math.sin(self.age * 1.8) * 220)
            self.pos += (destination - self.pos) * min(1, dt * (3.5 if self.phase2 else 1.9))
        if self.phase2:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                aim = game.player - self.pos
                if aim.length_squared():
                    for angle in (-15, 0, 15):
                        game.emit_hostile(self.pos, aim.rotate(angle), 325 + self.chapter * 15, color=self.color)
                self.phase_timer = .85
        if t < .42 or self.shot_timer > 0:
            return
        direction = game.player - self.pos
        direction = direction.normalize() if direction.length_squared() else Vec(0, 1)
        speed = (260 + self.chapter * 18) * (1.3 if self.phase2 else 1)
        if self.skill == "fan" and self.shots < 7:
            for angle in (-44, -33, -22, -11, 0, 11, 22, 33, 44):
                game.emit_hostile(self.pos, direction.rotate(angle), speed, color=self.color)
            self.shot_timer = .20
        elif self.skill == "rings" and self.shots < 5:
            count = 32 + self.chapter * 6
            for index in range(count):
                game.emit_hostile(self.pos, Vec(1, 0).rotate(index * 360 / count + self.shots * 11),
                                  speed * 0.82, color=self.color)
            self.shot_timer = .32
        elif self.skill == "spiral":
            for angle in (0, 60, 120, 180, 240, 300):
                game.emit_hostile(self.pos, Vec(1, 0).rotate(t * 120 + angle), speed, color=self.color)
            self.shot_timer = .055 if self.phase2 else .09
        elif self.skill == "artillery" and self.shots < 4:
            game.danger_zones.append(DangerZone(game.player, 68, .65, .65, color=self.color))
            self.shot_timer = .3
        elif self.skill == "wall" and self.shots < 4:
            gap = (self.shots * 2 + self.chapter) % 8
            for index in range(12):
                x = game.player.x - 440 + index * 79
                if abs(index - gap - 2) > 1:
                    game.emit_hostile((x, game.player.y - 430), (0, 1), 225, radius=7, color=self.color)
            self.shot_timer = .44
        else:
            return
        if self.enraged:
            self.shot_timer *= 0.85
        self.shots += 1

    def draw(self, surface, camera=Vec()):
        pos = self.pos - camera
        draw_neon_halo(surface, pos, self.color, self.radius * 2.1, 155)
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
        if self.stun_time > 0:
            draw_stun(surface, pos, self.radius, self.age)
        if self.slow_time>0:
            pygame.draw.circle(surface,(119,219,255),pos,self.radius+9,2)
            for index in range(8):
                p=pos+Vec(self.radius+12,0).rotate(index*45+self.age*12)
                pygame.draw.line(surface,(198,244,255),p-Vec(3,0),p+Vec(3,0),2)
