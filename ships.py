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
for _key,_hp in {"raptor":480,"bulwark":560,"specter":500,"vanguard":620,
                 "tempest":950,"prism":1000,"titan":1200,"lance":1050,"hydra":1000,
                 "nova":1100,"reaper":1150,"aegis":1350}.items():
    SHIPS[_key]["max_health"]=_hp
SHIPS["tempest"]["move_speed"]=205
SHIPS["titan"].update(shots=1,parallel=False,bullet_radius=5,bullet_speed=1350,pierce=2,
                     side_bullet_radius=11,side_bullet_speed=1100,
                     fire_delay=.96,missile_delay=2.5,rocket_speed=270,
                     mode="pulse_laser",title="Pulse beam + twin round laser bolts + four slow homing rockets")
SHIPS["vanguard"].update(melee_range=172,title="Hold fire: wide close-range shockwave")
SHIPS["reaper"].update(fire_delay=.85, mode="fan", title="Release: each blood mark heals 30% current damage + 20% missing HP / stored blood grants up to +50% damage",
                      melee_range=145, fan_max=260, fan_charge=2.5,
                      blood_levels=10,blood_step=3,blood_hits_per_level=3,blood_damage_ratio=.30,blood_missing_hp_ratio=.20)
SHIPS["aegis"].update(mode="dash", title="Charge and release a piercing dash", charge_max=2.0, charge_rate=2.0, melee_range=65)
SHIPS["lance"].update(bullet_radius=18, charge_bonus=1135, blast_radius=310, pierce=0,charge_max=4.5,
                       title="4.5s charge / heavy movement penalty / first-impact detonation")
SHIPS["raptor"].update(burst_count=2, burst_interval=.085, title="Rapid double-tap cannon")
SHIPS["hydra"].update(name="FROST ARRAY", color=(112,222,255), burst_count=2, burst_interval=.10, title="Twin volleys of five ice lances; hits slow enemies")
SHIPS["prism"].update(beam_width=38, beam_duration=20.0, beam_cooldown=2.0,
                       title="Fading beam / heat cools at 2x use rate / overheat delays recovery 2s")
SHIPS["nova"].update(ricochets=3, title="Chain blasts hit up to 3 foes / 10% chance of a healing flower")
SHIPS["tempest"].update(stun_threshold=50, stun_duration=3.0, shock_radius=115,
                         shock_damage=.10, shock_targets=4,
                         title="50 hits charge a 3s stun / double damage against any stunned foe")
SHIPS["aegis"].update(thrust_range=118, thrust_delay=.42,dash_recovery=5.0,
                     title="1s full charge / 5s recovery / thrust hits refund 0.5s / dash hits recover 20% missing energy")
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

    dark = tuple(max(9, component // 5) for component in color)
    shimmer = .5 + .5 * math.sin(time * 4.4 + len(ship_id))
    if glow:
        radius = max(8, int(42 * scale))
        light = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(light, (*color, 22), (radius, radius), radius)
        pygame.draw.circle(light, (*color, 28), (radius, radius), int(radius * .65))
        surface.blit(light, center - Vec(radius))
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
            for index in range(3):
                direction = Vec(1, 0).rotate(time * 180 + index * 120)
                pygame.draw.line(surface, WHITE, center + direction * radius,
                                 center + direction.rotate(18) * (radius + 7 * scale), max(1, round(2 * scale)))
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
        elif ship_id=="nova":
            for index in range(6):
                p=center+Vec(27*size,0).rotate(index*60+time*16)
                pygame.draw.circle(surface,color,p,max(2,round(5*scale)),max(1,round(scale)))
        elif ship_id=="reaper":
            for sign in (-1,1):
                blade=[point(-21,sign*30),point(8,sign*15),point(40,sign*27),point(12,sign*10)]
                pygame.draw.polygon(surface,(48,9,26),blade)
                pygame.draw.lines(surface,WHITE,False,blade[:3],max(1,round(2*scale)))
                pygame.draw.line(surface,color,point(-23,sign*8),point(38,sign*3),max(1,round(scale)))
        elif ship_id=="aegis":
            pygame.draw.polygon(surface,WHITE,[point(8,0),point(-8,10),point(-19,0),point(-8,-10)],max(1,round(2*scale)))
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
