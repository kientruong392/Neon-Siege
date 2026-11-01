"""The three-tier fleet and its procedural ship artwork."""
import math
import pygame
from collections import OrderedDict
from effects import draw_exhaust, draw_neon_halo

Vec = pygame.Vector2
WHITE = (231, 248, 255)


def hull(name, title, tier, branch, color, damage, delay, hp, speed, **extra):
    data = dict(name=name, title=title, tier=tier, branch=branch, color=color,
                damage=damage, fire_delay=delay, max_health=hp, move_speed=speed,
                radius=16 + tier * 3, bullet_speed=800, bullet_radius=5,
                shots=1, spread=0, pierce=0, mode="projectile", range=760,
                description=title, parallel=False, blast_radius=0, missiles=False,
                melee_range=0, regen=0)
    data.update(extra)
    return data


SHIPS = {
    "falcon": hull("FALCON MK-I", "Standard single cannon", 0, "starter", (63, 238, 230), 20, .18, 100, 310),
    "raptor": hull("RAPTOR", "Fast single cannon", 1, "single", (255, 176, 85), 20, .105, 100, 345),
    "bulwark": hull("DUAL WING", "Two parallel cannons", 1, "twin", (169, 105, 255), 20, .19, 130, 305,
                    shots=2, parallel=True),
    "specter": hull("TRIDENT", "Three-way spread", 1, "spread", (96, 242, 160), 18, .25, 110, 325,
                    shots=3, spread=16),
    "vanguard": hull("VANGUARD", "Automatic close-range strikes", 1, "melee", (255, 92, 105), 46, .42, 175, 365,
                     mode="melee", shots=0, melee_range=86),
    "tempest": hull("TEMPEST X", "Extreme single-gun fire rate", 2, "single", (255, 220, 92), 18, .045, 115, 365),
    "prism": hull("PRISM RAY", "Continuous low-damage laser", 2, "single", (100, 210, 255), 2.6, 1 / 30, 120, 330,
                  mode="laser", range=760),
    "titan": hull("TITAN OMEGA", "Heavy twin guns + homing missiles", 2, "twin", (181, 130, 255), 34, .23, 180, 285,
                  shots=2, parallel=True, bullet_radius=9, pierce=1, missiles=True,
                  missile_damage=75, missile_delay=1.25),
    "lance": hull("LANCE NOVA", "Hold and release a charged railgun", 2, "twin", (255, 154, 90), 32, .55, 155, 305,
                  mode="charge", charge_max=2.5, charge_bonus=235, bullet_radius=10, pierce=3),
    "hydra": hull("HYDRA ARRAY", "Five piercing plasma streams", 2, "spread", (82, 255, 185), 23, .24, 135, 325,
                  shots=5, spread=12, pierce=1),
    "nova": hull("NOVA BLOOM", "Explosive three-way barrage", 2, "spread", (255, 112, 190), 38, .4, 150, 305,
                 shots=3, spread=19, bullet_radius=7, blast_radius=78),
    "reaper": hull("REAPER", "Rapid rotating blades", 2, "melee", (255, 93, 112), 35, .17, 190, 390,
                   mode="melee", shots=0, melee_range=112, regen=1),
    "aegis": hull("AEGIS PRIME", "Shielded shockwave guardian", 2, "melee", (95, 160, 255), 86, .62, 240, 320,
                  mode="melee", shots=0, melee_range=135, max_shield=3, shield_recharge=8, regen=2),
}

# Survival rebalance: distinct slower hulls and deliberate primary fire cadence.
BALANCE = {
    "falcon": (130, .34, 20, 60), "raptor": (160, .30, 20, 65),
    "bulwark": (95, .42, 20, 110), "specter": (140, .48, 18, 75),
    "vanguard": (175, .66, 58, 130), "tempest": (170, .085, 10, 85),
    "prism": (120, 1 / 18, 18.0, 100), "titan": (80, .48, 34, 185),
    "lance": (105, .85, 65, 145), "hydra": (145, .5, 23, 115),
    "nova": (90, .7, 38, 150), "reaper": (180, .4, 58, 155),
    "aegis": (205, .8, 138, 230),
}
for _name, (_speed, _delay, _damage, _armor) in BALANCE.items():
    SHIPS[_name].update(move_speed=_speed, fire_delay=_delay, damage=_damage, armor=_armor)
SHIPS["reaper"].update(mode="fan", title="Hold fire to widen the aimed blade fan", melee_range=145, fan_max=260, fan_charge=2.5)
SHIPS["aegis"].update(mode="dash", title="Charge and release a piercing dash", charge_max=2.0, melee_range=65)
SHIPS["lance"].update(bullet_radius=18, charge_bonus=1135, blast_radius=310, pierce=0,
                       title="Charged cannon: first-impact detonation / charge grows blast")
SHIPS["raptor"].update(burst_count=2, burst_interval=.085, title="Rapid double-tap cannon")
SHIPS["hydra"].update(burst_count=2, burst_interval=.10, title="Two volleys of five piercing plasma streams")
SHIPS["prism"].update(beam_width=38, beam_duration=20.0, beam_cooldown=5.0,
                       title="High-power fading beam / 20s heat limit / 5s reset")
SHIPS["nova"].update(ricochets=3, title="Explosive spread with three terrain ricochets")
SHIPS["tempest"].update(stun_threshold=50, stun_duration=1.5, shock_radius=115,
                         shock_damage=.10, shock_targets=4,
                         title="Fire 50 rounds: next shot chains 10% damage + stun to 4 foes")
SHIPS["aegis"].update(thrust_range=118, thrust_delay=.42, title="Fast charged dash / straight thrust during cooldown")
for _ship in SHIPS.values():
    _ship["description"] = _ship["title"]

EVOLUTION_LEVELS = {
    10: {"falcon": ("raptor", "bulwark", "specter", "vanguard")},
    20: {"raptor": ("tempest", "prism"), "bulwark": ("titan", "lance"),
        "specter": ("hydra", "nova"), "vanguard": ("reaper", "aegis")},
}

SILHOUETTES = {
    "starter": [(25, 0), (-14, 14), (-7, 0), (-14, -14)],
    "single": [(32, 0), (6, 8), (-16, 17), (-10, 5), (-20, 0), (-10, -5), (-16, -17), (6, -8)],
    "twin": [(25, 0), (12, 12), (18, 22), (-16, 24), (-23, 9), (-19, 0),
             (-23, -9), (-16, -24), (18, -22), (12, -12)],
    "spread": [(29, 0), (5, 12), (14, 29), (-10, 23), (-19, 6), (-13, 0),
               (-19, -6), (-10, -23), (14, -29), (5, -12)],
    "melee": [(25, 0), (15, 16), (-2, 22), (-20, 14), (-15, 0), (-20, -14), (-2, -22), (15, -16)],
}


def _draw_ship(surface, center, ship_id, angle, scale=1, time=0, glow=True):
    data = SHIPS[ship_id]
    center = Vec(center)
    forward = Vec(math.cos(angle), math.sin(angle))
    side = forward.rotate(90)
    tier = data["tier"]
    color = data["color"]
    size = scale * (1.08 if tier == 2 else 1)

    def point(x, y):
        return center + (forward * x + side * y) * size

    dark = tuple(max(9, component // 5) for component in color)
    shimmer = .5 + .5 * math.sin(time * 4.4 + len(ship_id))
    if glow:
        radius = max(8, int(42 * scale))
        light = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(light, (*color, 22), (radius, radius), radius)
        pygame.draw.circle(light, (*color, 28), (radius, radius), int(radius * .65))
        surface.blit(light, center - Vec(radius))
    points = [point(x, y) for x, y in SILHOUETTES[data["branch"]]]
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
    elif data["branch"] == "melee":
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
        elif ship_id in ("reaper", "aegis"):
            radius = int((30 if ship_id == "aegis" else 34) * size)
            pygame.draw.circle(surface, color, center, radius, 1)
            for index in range(3):
                direction = Vec(1, 0).rotate(time * 180 + index * 120)
                pygame.draw.line(surface, WHITE, center + direction * radius,
                                 center + direction.rotate(18) * (radius + 7 * scale), max(1, round(2 * scale)))
        else:
            for sign in (-1, 1):
                pygame.draw.circle(surface, color, point(-7, sign * 15), max(2, round(4 * scale)), 1)
    for sign in (-1, 1):
        beacon = point(-11, sign * (7 + tier * 3))
        pygame.draw.circle(surface, color, beacon, max(1, round(2 * scale)))
        if shimmer > .45:
            pygame.draw.circle(surface, WHITE, beacon, max(1, round(scale)))
    draw_exhaust(surface, center, forward, color, rear=18 * size, lateral=(5 + tier * 3) * size,
                 length=(10 + shimmer * 11) * scale, width=max(1, 2 * scale))
    if tier == 2:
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
