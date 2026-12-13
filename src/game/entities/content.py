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
               "damage": ("weapon", .05), "move_speed": ("core", .03)}
    if stat == "fire_delay":
        return ship[stat] / (1 + .03 * ranks.get("weapon", 0))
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
    def __init__(self, position, kind, amount=1, key=""):
        self.pos, self.kind, self.amount, self.key = V(position), kind, amount, key
        self.life, self.age = (10.0 if kind=="flower" else 90.0), 0.0
        self.radius = 15

    def update(self, dt, player):
        self.age += dt
        self.life -= dt
        self.pos += V(math.sin(self.age*1.4), math.cos(self.age*.9))*dt*8
        offset = player-self.pos
        if 0 < offset.length_squared() < 75**2:
            self.pos += offset * min(1, dt*4)

    def draw(self, surface, camera):
        p = self.pos-camera
        if self.kind == "item":
            draw_item(surface, self.key, p, 35, self.age)
            return
        color = {"credits": (255, 222, 102), "part": (182, 137, 255), "flower": (255, 137, 209)}[self.kind]
        draw_neon_halo(surface, p, color, 31, 130)
        if self.kind == "flower":
            for index in range(6):
                pygame.draw.circle(surface, color, p+V(8,0).rotate(index*60+self.age*30), 5)
            pygame.draw.circle(surface, (255, 248, 211), p, 4)
        else:
            points = [p+V(14,0).rotate(self.age*30+index*90) for index in range(4)]
            pygame.draw.polygon(surface, color, points, 2)
            label(surface, str(self.amount) if self.kind == "credits" else "P", p, color, 12)


class StationJunk:
    def __init__(self, index, position):
        self.key = f"junk:{index}"
        self.pos = V(position)
        self.radius = 18
        self.art = ("engine", "battery", "cargo", "antenna", "crane", "relay")[index % 6]
        self.size = 58
        self.hp = self.max_hp = 28.0
        self.color = (102, 192, 223)
        self.hit_flash = 0.0

    def draw(self, surface, camera):
        from game.rendering.environment_art import ART
        ART.draw(surface,self.art,self.pos-camera,self.size,angle=int(self.key[5:])*47)
