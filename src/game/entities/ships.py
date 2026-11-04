"""Data-backed fleet, PNG hulls and live procedural ship effects."""
import math
from game.core.definitions import load_ships
import pygame
from collections import OrderedDict
from game.rendering.effects import draw_exhaust, draw_neon_halo
from game.rendering.ship_art import ShipArt, BODY_IMAGE_SIZE, BODY_SOURCE_SCALE

Vec = pygame.Vector2
WHITE = (231, 248, 255)


def hull(name, title, tier, branch, color, damage, delay, hp, speed, **extra):
    """Legacy tooling helper; shipped hulls are defined in data/definitions/ships.json."""
    data = dict(name=name, title=title, tier=tier, branch=branch, color=color,
                damage=damage, fire_delay=delay, max_health=hp, move_speed=speed,
                radius=16 + tier * 3, bullet_speed=800, bullet_radius=5,
                shots=1, spread=0, pierce=0, mode="projectile", range=760,
                description=title, parallel=False, blast_radius=0, missiles=False,
                melee_range=0, regen=0)
    data.update(extra)
    return data


_definitions = load_ships()
SHIPS = _definitions["ships"]
EVOLUTION_LEVELS = _definitions["evolution_levels"]
del _definitions

SILHOUETTES = {
    "starter": [(25, 0), (-14, 14), (-7, 0), (-14, -14)],
    "single": [(32, 0), (6, 8), (-16, 17), (-10, 5), (-20, 0), (-10, -5), (-16, -17), (6, -8)],
    "twin": [(25, 0), (12, 12), (18, 22), (-16, 24), (-23, 9), (-19, 0),
             (-23, -9), (-16, -24), (18, -22), (12, -12)],
    "spread": [(29, 0), (5, 12), (14, 29), (-10, 23), (-19, 6), (-13, 0),
               (-19, -6), (-10, -23), (14, -29), (5, -12)],
    "melee": [(25, 0), (15, 16), (-2, 22), (-20, 14), (-15, 0), (-20, -14), (-2, -22), (15, -16)],
}



SHIP_SHAPES = {
    "raptor": [(36,0),(0,8),(-25,24),(-16,4),(-25,0),(-16,-4),(-25,-24),(0,-8)],
    "bulwark": [(22,8),(33,21),(-26,27),(-20,9),(-30,0),(-20,-9),(-26,-27),(33,-21),(22,-8)],
    "specter": [(36,0),(9,9),(27,29),(-20,20),(-9,0),(-20,-20),(27,-29),(9,-9)],
    "vanguard": [(32,0),(2,8),(25,35),(-17,25),(-29,0),(-17,-25),(25,-35),(2,-8)],
    "tempest": [(42,0),(13,7),(-10,16),(-31,35),(-24,8),(-37,0),(-24,-8),(-31,-35),(-10,-16),(13,-7)],
    "prism": [(35,0),(23,13),(6,24),(-20,29),(-33,12),(-25,0),(-33,-12),(-20,-29),(6,-24),(23,-13)],
    "titan": [(29,12),(39,26),(16,34),(-31,36),(-25,13),(-40,8),(-40,-8),(-25,-13),(-31,-36),(16,-34),(39,-26),(29,-12)],
    "lance": [(43,10),(1,15),(-10,30),(-34,22),(-22,7),(-36,0),(-22,-7),(-34,-22),(-10,-30),(1,-15),(43,-10),(21,0)],
    "hydra": [(42,0),(15,7),(32,20),(8,19),(18,38),(-16,25),(-32,13),(-23,0),(-32,-13),(-16,-25),(18,-38),(8,-19),(32,-20),(15,-7)],
    "nova": [(36,0),(19,10),(25,31),(2,26),(-13,39),(-23,20),(-39,12),(-28,0),(-39,-12),(-23,-20),(-13,-39),(2,-26),(25,-31),(19,-10)],
    "reaper": [(51,0),(16,7),(39,27),(8,19),(-24,35),(-13,13),(-40,8),(-29,0),(-40,-8),(-13,-13),(-24,-35),(8,-19),(39,-27),(16,-7)],
    "aegis": [(43,0),(24,13),(11,31),(-14,36),(-36,22),(-27,0),(-36,-22),(-14,-36),(11,-31),(24,-13)],
}


def _draw_ship_body(surface, center, ship_id, angle, scale=1):
    data = SHIPS[ship_id]
    center = Vec(center)
    forward = Vec(math.cos(angle), math.sin(angle))
    side = forward.rotate(90)
    tier = data["tier"]
    color = data["color"]
    size = scale * (1.08 if tier == 2 else 1)

    def point(x, y):
        return center + (forward * x * 1.08 + side * y * (.68 if tier == 2 else .78)) * size

    dark = tuple(max(9, component // 5) for component in color)
    points = [point(x, y) for x, y in SHIP_SHAPES.get(ship_id,SILHOUETTES[data["branch"]])]
    pygame.draw.polygon(surface, dark, points)
    pygame.draw.polygon(surface, color, points, max(1, round(2 * scale)))
    if tier:
        pygame.draw.polygon(surface, color, [point(17, 0), point(-3, 8), point(-12, 0), point(-3, -8)], 1)
    if data["branch"] == "twin":
        for sign in (-1, 1):
            pygame.draw.line(surface, WHITE, point(-9, 14 * sign), point(22, 14 * sign), max(2, round(3 * scale)))
    elif data["branch"] == "spread":
        for sign in (-1, 1):
            pygame.draw.line(surface, WHITE, point(-4, 13 * sign), point(15, 22 * sign), max(1, round(2 * scale)))
    elif data["branch"] == "melee" and ship_id != "reaper":
        for sign in (-1, 1):
            blade = [point(15, 14 * sign), point(29, 32 * sign), point(-10, 23 * sign)]
            pygame.draw.polygon(surface, WHITE, blade, max(1, round(2 * scale)))
    else:
        pygame.draw.line(surface, WHITE, point(4, 0), point(27, 0), max(1, round(2 * scale)))
    if tier == 2:
        if ship_id == "prism":
            pygame.draw.circle(surface, WHITE, point(18, 0), max(3, round(6 * scale)), 2)
            pygame.draw.line(surface, color, point(-16, -12), point(-16, 12), 2)
        elif ship_id == "titan":
            for sign in (-1, 1):
                pygame.draw.polygon(surface, color, [point(-12, sign * 25), point(5, sign * 31), point(13, sign * 25)], 2)
        elif ship_id == "lance":
            for sign in (-1, 1):
                pygame.draw.line(surface, color, point(5, sign * 5), point(38, sign * 5), max(2, round(3 * scale)))
        elif ship_id == "aegis":
            radius = int(30 * size)
            pygame.draw.circle(surface, color, center, radius, 1)
        else:
            for sign in (-1, 1):
                pygame.draw.circle(surface, color, point(-7, sign * 15), max(2, round(4 * scale)), 1)
    if tier == 2:
        # Distinct secondary assemblies make each late hull readable at a glance.
        for sign in (-1,1):
            for index in range(3):
                pygame.draw.line(surface, tuple(min(255,c+35) for c in color),
                                 point(-17+index*6, sign*(16+index*2)),
                                 point(-13+index*6, sign*(16+index*2)), max(1,round(scale)))
        if ship_id=="prism":
            for r in (10,15):
                pygame.draw.circle(surface,color,point(18,0),max(2,round(r*size)),max(1,round(scale)))
        elif ship_id=="tempest":
            for sign in (-1,1):
                pygame.draw.line(surface,WHITE,point(2,sign*6),point(40,sign*6),max(1,round(2*scale)))
        elif ship_id=="titan":
            for sign in (-1,1):
                for x in (-15,-4,7):
                    pygame.draw.circle(surface,WHITE,point(x,sign*27),max(1,round(3*scale)),max(1,round(scale)))
        elif ship_id=="lance":
            for x in (-5,6,17,28):
                pygame.draw.line(surface,color,point(x,-11),point(x,11),max(1,round(scale)))
        elif ship_id=="hydra":
            for index in range(5):
                tip=point(25-abs(index-2)*5,(index-2)*12)
                pygame.draw.lines(surface,WHITE,False,[tip+side*5*size,tip+forward*9*size,tip-side*5*size],max(1,round(scale)))
        elif ship_id=="reaper":
            for sign in (-1,1):
                blade=[point(-21,sign*30),point(8,sign*15),point(40,sign*27),point(12,sign*10)]
                pygame.draw.polygon(surface,(48,9,26),blade)
                pygame.draw.lines(surface,WHITE,False,blade[:3],max(1,round(2*scale)))
                pygame.draw.line(surface,color,point(-23,sign*8),point(38,sign*3),max(1,round(scale)))
        elif ship_id=="aegis":
            pygame.draw.polygon(surface,WHITE,[point(8,0),point(-8,10),point(-19,0),point(-8,-10)],max(1,round(2*scale)))


def render_ship_body(ship_id):
    """Static right-facing RGBA hull only; no glow, exhaust or animated rings."""
    image = pygame.Surface((BODY_IMAGE_SIZE, BODY_IMAGE_SIZE), pygame.SRCALPHA)
    _draw_ship_body(image, Vec(BODY_IMAGE_SIZE / 2), ship_id, 0, BODY_SOURCE_SCALE)
    return image


_SHIP_ART = ShipArt(render_ship_body)


def _draw_ship(surface, center, ship_id, angle, scale=1, time=0, glow=True):
    data = SHIPS[ship_id]
    center = Vec(center)
    forward = Vec(math.cos(angle), math.sin(angle))
    side = forward.rotate(90)
    tier = data["tier"]
    color = data["color"]
    size = scale * (1.08 if tier == 2 else 1)

    def point(x, y):
        return center + (forward * x * 1.08 + side * y * (.68 if tier == 2 else .78)) * size

    shimmer = .5 + .5 * math.sin(time * 4.4 + len(ship_id))
    if glow:
        radius = max(8, int(42 * scale))
        light = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(light, (*color, 22), (radius, radius), radius)
        pygame.draw.circle(light, (*color, 28), (radius, radius), int(radius * .65))
        surface.blit(light, center - Vec(radius))
    _SHIP_ART.draw(surface, center, ship_id, angle, scale)
    if ship_id == "aegis":
        radius = int(30 * size)
        for index in range(3):
            direction = Vec(1, 0).rotate(time * 180 + index * 120)
            pygame.draw.line(surface, WHITE, center + direction * radius,
                             center + direction.rotate(18) * (radius + 7 * scale), max(1, round(2 * scale)))
    elif ship_id == "nova":
        for index in range(6):
            p = center + Vec(27 * size, 0).rotate(index * 60 + time * 16)
            pygame.draw.circle(surface, color, p, max(2, round(5 * scale)), max(1, round(scale)))
    for sign in (-1, 1):
        beacon = point(-11, sign * (7 + tier * 3))
        pygame.draw.circle(surface, color, beacon, max(1, round(2 * scale)))
        if shimmer > .45:
            pygame.draw.circle(surface, WHITE, beacon, max(1, round(scale)))
    draw_exhaust(surface, center, forward, color, rear=18 * size, lateral=(5 + tier * 3) * size,
                 length=(10 + shimmer * 11) * scale, width=max(1, 2 * scale))
    if tier == 2 and ship_id != "reaper":
        radius = int(41 * scale)
        pygame.draw.arc(surface, tuple(component // 2 for component in color),
                        (center.x - radius, center.y - radius, radius * 2, radius * 2),
                        time * .7, time * .7 + 1.2, max(1, round(scale)))
    pygame.draw.circle(surface, WHITE, center, max(2, round(5 * scale)))
    pygame.draw.circle(surface, color, center, max(1, round(3 * scale)))

_SHIP_FRAMES = OrderedDict()


def draw_ship(surface, center, ship_id, angle, scale=1, time=0, glow=True):
    """2x local supersampling preserves crisp moving silhouettes at native resolution."""
    scale = max(.05, float(scale))
    key = (ship_id, round(angle, 2), round(scale, 2), int(time * 60))
    if glow:
        draw_neon_halo(surface, center, SHIPS[ship_id]["color"], 57 * scale, 135)
    if key not in _SHIP_FRAMES:
        side = max(12, math.ceil(128 * scale + 8))
        work = pygame.Surface((side * 2, side * 2), pygame.SRCALPHA)
        _draw_ship(work, Vec(side, side), ship_id, angle, scale * 2, time, False)
        _SHIP_FRAMES[key] = pygame.transform.smoothscale(work, (side, side))
        while len(_SHIP_FRAMES) > 128:
            _SHIP_FRAMES.popitem(last=False)
    _SHIP_FRAMES.move_to_end(key)
    image = _SHIP_FRAMES[key]
    surface.blit(image, image.get_rect(center=center))
