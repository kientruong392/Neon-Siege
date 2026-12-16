"""Consumables, persistent hull tuning and small shared neon item artwork."""
import math
from game.core.definitions import load_items
from functools import lru_cache
import pygame
from game.rendering.effects import draw_neon_halo

V = pygame.Vector2
_definitions = load_items()
ITEMS = _definitions["items"]
TUNING = _definitions["tuning"]
TUNING_LIMIT = _definitions["tuning_limit"]
del _definitions


def tuning_limit(ship):
    """Per-part Workshop cap; the starter has no fabrication upgrades."""
    return 0 if ship["tier"] == 0 else 10 if ship["tier"] == 1 else TUNING_LIMIT


def tuning_ranks(ship, ranks):
    limit = tuning_limit(ship)
    return {kind: min(limit, rank) for kind, rank in (ranks or {}).items()}


def level_scale(level, max_level=25):
    """Linearly scale ship stats from 1.0x at level 1 to 2.0x at max level."""
    clamped = max(1, min(max_level, int(level)))
    return 1.0 + (clamped - 1) / max(1, max_level - 1)


def apply_level_scale(stat, value, level):
    scale = level_scale(level)
    if stat in ("max_health", "armor"):
        return round(value * scale)
    if stat in ("damage", "move_speed", "energy_regen"):
        return value * scale
    if stat == "fire_delay":
        return value / scale
    return value


def tuned_value(ship, stat, ranks):
    ranks = ranks or {}
    factors = {"max_health": ("chassis", .06), "armor": ("chassis", .05),
               "damage": ("weapon", .05), "move_speed": ("core", .0075)}
    if stat == "fire_delay":
        return ship[stat]
    if stat == "crit_chance":
        return min(1.0, ship.get("crit_chance", 0.03) + 0.005 * ranks.get("core", 0))
    if stat == "crit_damage":
        return ship.get("crit_damage", 1.30) + 0.03 * ranks.get("weapon", 0)
    kind, factor = factors.get(stat, ("core", 0))
    result = ship[stat] * (1 + factor * ranks.get(kind, 0))
    return round(result) if stat in ("max_health", "armor") else result


@lru_cache(maxsize=16)
def font(size=13):
    return pygame.font.SysFont("consolas", size, bold=True)


def label(surface, value, position, color=(227, 245, 255), size=13, center=True):
    image = font(size).render(str(value), True, color)
    surface.blit(image, image.get_rect(center=position) if center else image.get_rect(topleft=position))


def wrapped(surface, value, position, width, color=(178, 204, 223), size=12, lines=5):
    words, line, row = value.split(), "", 0
    for word in words + [None]:
        candidate = (line + " " + (word or "")).strip()
        if word is None or font(size).size(candidate)[0] > width and line:
            if row >= lines:
                break
            label(surface, line, (position[0], position[1] + row * (size + 4)), color, size, False)
            row += 1
            line = word or ""
        else:
            line = candidate


def draw_item(surface, key, center, size=44, time=0):
    data = ITEMS[key]
    center = V(center)
    color = data["color"]
    draw_neon_halo(surface, center, color, size * .65, 105)
    s = size / 44
    if "SERUM" in data["name"]:
        rect = pygame.Rect(0, 0, round(18*s), round(31*s))
        rect.center = center
        pygame.draw.rect(surface, (14, 30, 45), rect, border_radius=round(4*s))
        pygame.draw.rect(surface, color, rect, max(1, round(2*s)), border_radius=round(4*s))
        pygame.draw.rect(surface, color, (rect.x+4*s, rect.y+11*s, rect.width-8*s, 14*s))
        pygame.draw.rect(surface, (230, 246, 255), (rect.x+3*s, rect.y-4*s, rect.width-6*s, 6*s))
        for index in range(data["tier"]):
            pygame.draw.circle(surface, (245, 255, 255), center + V((index-(data["tier"]-1)/2)*5*s, 2*s), max(1, round(s)))
    else:
        dark=(14,27,45)
        if key=="mine":
            for index in range(8):
                direction=V(1,0).rotate(index*45)
                pygame.draw.line(surface,color,center+direction*12*s,center+direction*21*s,max(1,round(3*s)))
            pygame.draw.circle(surface,dark,center,round(13*s))
            pygame.draw.circle(surface,color,center,round(13*s),2)
            pygame.draw.circle(surface,(255,241,206),center,round(5*s))
        elif key=="frost_trap":
            for index in range(6):
                direction=V(1,0).rotate(index*60)
                tip=center+direction*19*s
                pygame.draw.line(surface,color,center,tip,2)
                for sign in (-1,1):
                    pygame.draw.line(surface,color,tip-direction.rotate(sign*35)*8*s,tip,2)
        elif key=="tesla_trap":
            pygame.draw.polygon(surface,dark,[center+V(-14,15)*s,center+V(0,-20)*s,center+V(14,15)*s])
            pygame.draw.lines(surface,color,False,[center+V(-16,15)*s,center+V(0,-20)*s,center+V(16,15)*s],3)
            pygame.draw.lines(surface,(255,248,187),False,[center+V(5,-14)*s,center+V(-5,0)*s,center+V(4,0)*s,center+V(-4,12)*s],3)
        elif key=="grenade":
            pygame.draw.rect(surface,dark,(center.x-10*s,center.y-12*s,20*s,29*s),border_radius=max(1,round(5*s)))
            pygame.draw.rect(surface,color,(center.x-10*s,center.y-12*s,20*s,29*s),2,border_radius=max(1,round(5*s)))
            pygame.draw.line(surface,(255,248,221),center+V(-3,-12)*s,center+V(11,-20)*s,3)
            for y in (-5,3,11):
                pygame.draw.line(surface,color,center+V(-6,y)*s,center+V(6,y)*s,2)
        else:
            pygame.draw.circle(surface,dark,center,round(17*s))
            for radius in (8,17):
                pygame.draw.circle(surface,color,center,round(radius*s),2)
            for angle in (0,90,180,270):
                direction=V(1,0).rotate(angle)
                pygame.draw.line(surface,(231,251,255),center+direction*10*s,center+direction*22*s,2)



class WorldLoot:
    def __init__(self, position, kind, amount=1, key="", vel=None):
        self.pos, self.kind, self.amount, self.key = V(position), kind, amount, key
        self.life, self.age = (10.0 if kind=="flower" else 90.0), 0.0
        self.radius = 15
        self.vel = V(vel) if vel is not None else V()
        self.pulling = False
        self.pull_speed = 0.0
        self.pull_target = None
        self.trail = []

    def update(self, dt, player, radius=75):
        self.age += dt
        self.life -= dt
        if self.vel.length_squared() > 1.0:
            self.pos += self.vel * dt
            self.vel *= math.exp(-dt * 4.2)
        else:
            self.pos += V(math.sin(self.age*1.4), math.cos(self.age*.9))*dt*8
        offset = player-self.pos
        dist = offset.length()
        pull_range = max(75, radius)
        if 0 < dist < pull_range:
            self.pulling = True
            self.pull_target = V(player)
            self.trail.append(self.pos.copy())
            if len(self.trail) > 6:
                self.trail.pop(0)
            self.pull_speed = min(680.0, max(165.0, self.pull_speed + 950.0 * dt))
            self.pos += (offset / dist) * min(dist, self.pull_speed * dt)
        else:
            self.pulling = False
            self.pull_speed = 0.0
            self.pull_target = None
            if self.trail:
                self.trail.pop(0)

    def draw(self, surface, camera):
        p = self.pos-camera
        color = ITEMS[self.key]["color"] if self.kind == "item" else {"credits": (255, 222, 102), "part": (182, 137, 255), "flower": (255, 137, 209)}[self.kind]
        if getattr(self, "pulling", False) or getattr(self, "trail", None):
            from game.entities.loot import draw_magnet_pull
            draw_magnet_pull(surface, p, (self.pull_target - camera) if self.pull_target is not None else None,
                             [pt - camera for pt in self.trail], color, self.age * 4)
        if self.kind == "item":
            draw_item(surface, self.key, p, 35, self.age)
            return
        draw_neon_halo(surface, p, color, 34 if getattr(self, "pulling", False) else 31, 145 if getattr(self, "pulling", False) else 130)
        if self.kind == "flower":
            for index in range(6):
                pygame.draw.circle(surface, color, p+V(8,0).rotate(index*60+self.age*30), 5)
            pygame.draw.circle(surface, (255, 248, 211), p, 4)
        else:
            points = [p+V(14,0).rotate(self.age*30+index*90) for index in range(4)]
            pygame.draw.polygon(surface, color, points, 2)
            label(surface, str(self.amount) if self.kind == "credits" else "P", p, color, 12)


class StationJunk:
    FURNITURE_COLORS = {
        "console": (88, 224, 245),
        "rack": (118, 178, 255),
        "crate_stack": (255, 194, 96),
        "bench": (146, 206, 232),
        "planter": (92, 242, 152),
        "conduit": (175, 138, 255),
        "sofa": (255, 146, 175),
        "beacon": (255, 224, 102),
    }

    def __init__(self, index, position, art="console", angle=0):
        self.key = f"junk:{index}"
        self.pos = V(position)
        self.art = art
        self.angle = angle
        self.radius = 20 if art in ("bench", "crate_stack", "sofa") else 16 if art in ("console", "rack", "planter") else 13
        self.size = 44
        self.hp = self.max_hp = 24.0
        self.color = self.FURNITURE_COLORS.get(art, (102, 192, 223))
        self.hit_flash = 0.0

    def draw(self, surface, camera):
        p = self.pos - camera
        col = self.color
        cx, cy = round(p.x), round(p.y)
        draw_neon_halo(surface, p, col, self.radius * 1.45, 58)
        art = self.art
        if art == "console":
            # Sleek angled workstation terminal with dual holographic monitors
            body = pygame.Rect(cx - 20, cy - 12, 40, 24)
            pygame.draw.rect(surface, (16, 30, 46), body, border_radius=4)
            pygame.draw.rect(surface, col, body, 2, border_radius=4)
            pygame.draw.rect(surface, (36, 98, 128), (cx - 15, cy - 8, 13, 9), border_radius=2)
            pygame.draw.rect(surface, (36, 98, 128), (cx + 2, cy - 8, 13, 9), border_radius=2)
            pygame.draw.line(surface, (215, 248, 255), (cx - 13, cy - 4), (cx - 4, cy - 4), 1)
            pygame.draw.line(surface, (215, 248, 255), (cx + 4, cy - 4), (cx + 13, cy - 4), 1)
            pygame.draw.rect(surface, (52, 78, 102), (cx - 12, cy + 4, 24, 4), border_radius=1)
        elif art == "rack":
            # Server / telemetry tower with horizontal drive bays and status LEDs
            body = pygame.Rect(cx - 14, cy - 19, 28, 38)
            pygame.draw.rect(surface, (14, 24, 40), body, border_radius=4)
            pygame.draw.rect(surface, col, body, 2, border_radius=4)
            for row in range(4):
                ry = cy - 13 + row * 8
                pygame.draw.rect(surface, (28, 48, 72), (cx - 10, ry, 20, 5), border_radius=1)
                led = (96, 242, 160) if row % 2 == 0 else col
                pygame.draw.circle(surface, led, (cx + 7, ry + 2), 2)
        elif art == "crate_stack":
            # Neatly stacked industrial supply pallet
            pallet = pygame.Rect(cx - 22, cy - 16, 44, 32)
            pygame.draw.rect(surface, (28, 34, 44), pallet, border_radius=3)
            pygame.draw.rect(surface, (90, 98, 112), pallet, 1, border_radius=3)
            for bx, by, bw, bh in ((-18, -12, 17, 24), (2, -12, 16, 11), (2, 1, 16, 11)):
                box = pygame.Rect(cx + bx, cy + by, bw, bh)
                pygame.draw.rect(surface, (36, 42, 52), box, border_radius=2)
                pygame.draw.rect(surface, col, box, 2, border_radius=2)
        elif art == "bench":
            # Engineering diagnostic table with holo schematic
            table = pygame.Rect(cx - 24, cy - 13, 48, 26)
            pygame.draw.rect(surface, (18, 32, 48), table, border_radius=4)
            pygame.draw.rect(surface, col, table, 2, border_radius=4)
            pygame.draw.rect(surface, (24, 62, 86), (cx - 16, cy - 8, 32, 16), border_radius=2)
            pygame.draw.line(surface, (215, 248, 255), (cx - 12, cy), (cx + 12, cy), 1)
            pygame.draw.circle(surface, (215, 248, 255), (cx, cy), 5, 1)
        elif art == "planter":
            # Hydroponic station bio-planter with neon foliage
            pot = pygame.Rect(cx - 16, cy - 14, 32, 28)
            pygame.draw.rect(surface, (20, 36, 48), pot, border_radius=8)
            pygame.draw.rect(surface, (76, 112, 128), pot, 2, border_radius=8)
            for ox, oy, r in ((-5, -3, 7), (5, -2, 6), (0, 4, 7)):
                pygame.draw.circle(surface, (24, 96, 62), (cx + ox, cy + oy), r)
                pygame.draw.circle(surface, col, (cx + ox, cy + oy), r, 1)
            pygame.draw.circle(surface, (205, 255, 224), (cx, cy - 1), 3)
        elif art == "conduit":
            # Illuminated power conduit pillar
            pygame.draw.circle(surface, (18, 26, 46), (cx, cy), 15)
            pygame.draw.circle(surface, col, (cx, cy), 15, 2)
            pygame.draw.circle(surface, (62, 46, 108), (cx, cy), 9)
            pygame.draw.circle(surface, (230, 220, 255), (cx, cy), 4)
        elif art == "sofa":
            # Crew lounge curved seating pod & low table
            pod = pygame.Rect(cx - 22, cy - 11, 44, 22)
            pygame.draw.rect(surface, (36, 22, 42), pod, border_radius=8)
            pygame.draw.rect(surface, col, pod, 2, border_radius=8)
            pygame.draw.line(surface, (255, 210, 225), (cx - 15, cy - 5), (cx + 15, cy - 5), 2)
            pygame.draw.rect(surface, (22, 34, 52), (cx - 12, cy + 1, 24, 6), border_radius=2)
        else:
            # Exterior runway beacon bollard
            pygame.draw.circle(surface, (28, 32, 42), (cx, cy), 12)
            pygame.draw.circle(surface, col, (cx, cy), 12, 2)
            pygame.draw.circle(surface, (255, 250, 210), (cx, cy), 5)
