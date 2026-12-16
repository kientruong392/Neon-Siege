"""Procedural deep space, drifting debris and weightless environmental effects.

Sky/effects and cached neon debris are code-native.
Seeded local RNGs never consume the combat RNG stream.
"""
import math
import random
from functools import lru_cache
import pygame
from game.rendering.environment_art import ART

Vec = pygame.Vector2
SPACE_THEMES = (
    dict(bg=(3, 6, 16), gas=(34, 74, 126), dust=(91, 149, 190), rock=(54, 71, 91),
         edge=(109, 155, 185), planet=(62, 112, 159)),
    dict(bg=(8, 5, 13), gas=(106, 51, 43), dust=(177, 136, 96), rock=(89, 69, 63),
         edge=(168, 130, 103), planet=(143, 95, 62)),
    dict(bg=(3, 12, 8), gas=(32, 112, 61), dust=(106, 222, 145), rock=(35, 72, 49),
         edge=(125, 238, 158), planet=(53, 137, 81)),
    dict(bg=(10, 3, 11), gas=(120, 34, 46), dust=(198, 112, 85), rock=(72, 44, 51),
         edge=(194, 102, 76), planet=(163, 64, 47)),
    dict(bg=(5, 3, 17), gas=(77, 40, 127), dust=(141, 114, 204), rock=(47, 36, 79),
         edge=(156, 127, 211), planet=(94, 65, 158)),
)
_PLANETS = {}


def stable_seed(*parts):
    value = 2166136261
    for byte in ":".join(str(part) for part in parts).encode("utf-8"):
        value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return value


@lru_cache(maxsize=2048)
def _float_parameters(seed):
    phase = (seed % 6283) / 1000
    second = ((seed // 19) % 6283) / 1000
    speed = .17 + (seed % 13) * .004
    return phase, second, speed, math.sin(phase), math.sin(second), math.cos(second)


def float_offset(seed, elapsed, amplitude=20):
    """Same smooth wandering; seed-only trigonometry is computed just once."""
    phase, second, speed, sin_phase, sin_second, cos_second = _float_parameters(seed)
    return Vec(amplitude * (.7 * (math.sin(elapsed * speed + phase) - sin_phase)
                            + .3 * (math.sin(elapsed * (speed * .57 + .21) + second) - sin_second)),
               amplitude * .76 * (.62 * (math.cos(elapsed * speed * .81 + second) - cos_second)
                                  + .38 * (math.sin(elapsed * speed * 1.19 + phase) - sin_phase)))


def stream_offset(elapsed):
    """A continuous, unbounded route: the stream has no fixed home to return to.

    Sharing its bulk translation lets streaming find source chunks by inverse
    translation, even after objects have travelled thousands of world units.
    """
    return Vec(4.5 * elapsed + 42 * (math.sin(elapsed * .075 + .4) - math.sin(.4))
               + 18 * (math.cos(elapsed * .13 + 1.1) - math.cos(1.1)),
               -1.2 * elapsed + 50 * (math.sin(elapsed * .06 + .8) - math.sin(.8))
               + 36 * (math.cos(elapsed * .105 + .2) - math.cos(.2)))


def free_velocity(position, salt=0):
    seed = stable_seed(round(position[0] * 10), round(position[1] * 10), salt)
    return Vec(14 + seed % 11, 0).rotate(seed % 360)


def steer_free_velocity(velocity, phase, dt):
    """Gradual course changes, not per-frame random jitter; also speeds up old loot."""
    speed = velocity.length()
    if speed < 14:
        target_speed = speed + (14 - speed) * (1 - math.exp(-dt * 4))
        if speed > .0001:
            velocity.scale_to_length(target_speed)
        else:
            velocity.update(target_speed, 0)
    turn = 7 + 13 * math.sin(phase * .11) + 8 * math.cos(phase * .24 + 1.7)
    velocity.rotate_ip(turn * dt)


def make_space_tile(key, chapter, seed):
    """Overscan a continuous nebula field so adjacent 512px tiles have no seams."""
    style = SPACE_THEMES[chapter]
    phase = (seed % 10007) / 913
    low = pygame.Surface((35, 35))
    for y in range(35):
        gy = key[1] * 512 + (y - 1) * 16
        for x in range(35):
            gx = key[0] * 512 + (x - 1) * 16
            cloud = (math.sin(gx * .0031 + math.sin(gy * .0027 + phase) * 1.7 + phase)
                     + .56 * math.sin(gy * .0043 - gx * .0016 + phase * .7)
                     + .24 * math.sin(gx * .012 + gy * .008 + phase))
            density = max(0, min(1, (cloud + .48) / 2.5)) ** 2
            filament = .67 + .33 * math.sin(gx * .006 - gy * .009 + cloud * 2) ** 2
            low.set_at((x, y), tuple(min(255, int(base + gas * density * filament * .64))
                                     for base, gas in zip(style["bg"], style["gas"])))
    tile = pygame.transform.smoothscale(low, (560, 560)).subsurface((24, 24, 512, 512)).copy()
    rng = random.Random(stable_seed(seed, chapter, *key, "stars"))
    for _ in range(105):
        x, y = rng.randrange(5, 507), rng.randrange(5, 507)
        value = rng.randrange(45, 135)
        color = (value, min(255, value + 9), min(255, value + 24))
        tile.set_at((x, y), color)
        if rng.random() < .065:
            pygame.draw.circle(tile, tuple(c // 3 for c in color), (x, y), 3)
            pygame.draw.line(tile, tuple(c // 2 for c in color), (x - 2, y), (x + 2, y))
            pygame.draw.line(tile, tuple(c // 2 for c in color), (x, y - 2), (x, y + 2))
            tile.set_at((x, y), (188, 211, 235))
    return tile


def planet_sprite(chapter):
    if chapter in _PLANETS:
        return _PLANETS[chapter]
    style = SPACE_THEMES[chapter]
    image = pygame.Surface((256, 256), pygame.SRCALPHA)
    center = Vec(128, 128)
    if chapter == 4:
        for ring in range(9):
            pygame.draw.ellipse(image,(125+ring*9,80+ring*6,190+ring*5,85),
                                (12+ring*2,88+ring,232-ring*4,80-ring*2),2)
        pygame.draw.circle(image,(2,1,8),center,61)
        pygame.draw.circle(image,(203,148,255),center,64,3)
        _PLANETS[chapter]=image
        return image
    if chapter == 3:
        for radius in range(107,74,-3):
            pygame.draw.circle(image,(255,90+radius//2,54,max(5,110-radius)),center,radius,3)
        pygame.draw.circle(image,(255,139,63),center,74)
        pygame.draw.circle(image,(255,200,108),center,66)
        for index in range(6):
            angle=index*60
            pygame.draw.arc(image,(255,137,82),(22,20,212,212),math.radians(angle),math.radians(angle+38),5)
        _PLANETS[chapter]=image
        return image
    for radius in range(104, 89, -2):
        pygame.draw.circle(image, (*style["dust"], int((105 - radius) * .8)), center, radius)
    if chapter in (1, 4):
        for dy in range(4):
            pygame.draw.ellipse(image, (*style["dust"], 35 + dy * 7), (7, 95 + dy * 2, 242, 64 - dy * 4), 2)
    globe = pygame.Surface((180, 180), pygame.SRCALPHA)
    for y in range(180):
        ny = (y - 89.5) / 89
        for x in range(180):
            nx = (x - 89.5) / 89
            if nx * nx + ny * ny > 1:
                continue
            z = math.sqrt(max(0, 1 - nx * nx - ny * ny))
            light = max(.035, min(1, -.72 * nx - .35 * ny + .57 * z))
            cloud = .8 + .2 * math.sin(nx * 13 + math.sin(ny * 9) * 2 + chapter)
            color = tuple(int(c * light * cloud * .75 + 2) for c in style["planet"])
            globe.set_at((x, y), (*color, 255))
    image.blit(globe, (38, 38))
    if chapter in (1, 4):
        pygame.draw.arc(image, (*style["dust"], 90), (7, 95, 242, 64), math.pi, math.tau, 3)
    _PLANETS[chapter] = image
    return image


@lru_cache(maxsize=128)
def _near_star_tile(seed, cx, cy):
    """Static local star geometry, not 100+ RNG calls on every single frame."""
    rng = random.Random(stable_seed(seed, cx, cy, "near"))
    stars = []
    for _ in range(10):
        x, y = cx * 512 + rng.randrange(512), cy * 512 + rng.randrange(512)
        brightness = rng.randrange(90, 175)
        radius = 2 if rng.random() < .15 else 1
        stars.append(((x, y), (brightness, brightness + 8, min(255, brightness + 30)), radius))
    return tuple(stars)


@lru_cache(maxsize=48)
def _midground_tile(seed, chapter, cx, cy):
    """Cached 768px midground atmospheric parallax tile per chapter (zero combat RNG)."""
    size = 768
    tile = pygame.Surface((size, size), pygame.SRCALPHA)
    rng = random.Random(stable_seed(seed, chapter, cx, cy, "midground"))
    style = SPACE_THEMES[chapter]
    gas = style["gas"]
    dust = style["dust"]
    if chapter == 0:
        # Orbital Ruins: massive broken orbital ring arcs & distant derelict cruiser silhouettes
        if rng.random() < 0.72:
            rx, ry = rng.randint(120, size - 120), rng.randint(120, size - 120)
            rad = rng.randint(135, 240)
            a0 = rng.uniform(0, math.tau)
            span = rng.uniform(0.8, 1.8)
            rect = pygame.Rect(rx - rad, ry - rad, rad * 2, rad * 2)
            pygame.draw.arc(tile, (*gas, 42), rect, a0, a0 + span, 9)
            pygame.draw.arc(tile, (*dust, 34), rect.inflate(-14, -14), a0 + 0.08, a0 + span - 0.08, 2)
            for k in range(5):
                ang = a0 + span * (k / 4.0)
                p1 = Vec(rx + math.cos(ang) * (rad - 12), ry - math.sin(ang) * (rad - 12))
                p2 = Vec(rx + math.cos(ang) * (rad + 6), ry - math.sin(ang) * (rad + 6))
                pygame.draw.line(tile, (*dust, 38), p1, p2, 2)
        for _ in range(rng.randint(1, 2)):
            px, py = rng.randint(110, size - 110), rng.randint(110, size - 110)
            ang = rng.uniform(0, 360)
            length = rng.randint(85, 165)
            w = rng.randint(20, 36)
            d = Vec(1, 0).rotate(ang)
            s = d.rotate(90)
            hull = [Vec(px, py) + d * length * .5, Vec(px, py) + d * length * .15 + s * w * .5,
                    Vec(px, py) - d * length * .5 + s * w * .38, Vec(px, py) - d * length * .5 - s * w * .38,
                    Vec(px, py) + d * length * .15 - s * w * .5]
            pygame.draw.polygon(tile, (14, 28, 46, 54), hull)
            pygame.draw.polygon(tile, (*dust, 36), hull, 1)
    elif chapter == 1:
        # Asteroid Frontier: sweeping amber dust ribbons & distant shadowed mining silhouettes
        for _ in range(rng.randint(2, 4)):
            p0 = Vec(rng.randint(40, size - 40), rng.randint(40, size - 40))
            d = Vec(1, 0.35).normalize().rotate(rng.uniform(-14, 14))
            length = rng.randint(150, 300)
            pygame.draw.line(tile, (*dust, 22), p0 - d * length * .5, p0 + d * length * .5, rng.randint(10, 22))
            pygame.draw.line(tile, (*dust, 34), p0 - d * length * .42, p0 + d * length * .42, 2)
        for _ in range(rng.randint(1, 3)):
            c = Vec(rng.randint(120, size - 120), rng.randint(120, size - 120))
            rx, ry = rng.randint(46, 98), rng.randint(36, 78)
            pts = polygon(c, rx, ry, stable_seed(seed, cx, cy, _), sides=8)
            pygame.draw.polygon(tile, (38, 24, 18, 52), pts)
            pygame.draw.polygon(tile, (*dust, 32), pts, 1)
    elif chapter == 2:
        # Nebula Storm: lush layered emerald volumetric clouds & faint bioluminescent glow
        for _ in range(rng.randint(3, 5)):
            c = Vec(rng.randint(130, size - 130), rng.randint(130, size - 130))
            rad = rng.randint(85, 165)
            pygame.draw.circle(tile, (*gas, 22), c, rad)
            pygame.draw.circle(tile, (*dust, 18), c + Vec(rng.randint(-28, 28), rng.randint(-22, 22)), round(rad * .62))
            pygame.draw.circle(tile, (165, 255, 195, 14), c, round(rad * .32))
    elif chapter == 3:
        # Supernova: sweeping solar corona prominence arcs & glowing ember curtains
        for _ in range(rng.randint(2, 4)):
            cx0, cy0 = rng.randint(120, size - 120), rng.randint(120, size - 120)
            rad = rng.randint(95, 210)
            a0 = rng.uniform(0, math.tau)
            rect = pygame.Rect(cx0 - rad, cy0 - rad, rad * 2, rad * 2)
            pygame.draw.arc(tile, (*gas, 36), rect, a0, a0 + rng.uniform(0.9, 2.0), rng.randint(6, 12))
            pygame.draw.arc(tile, (255, 188, 92, 28), rect.inflate(-10, -10), a0 + 0.12, a0 + 1.1, 2)
        for _ in range(18):
            ex, ey = rng.randint(20, size - 20), rng.randint(20, size - 20)
            pygame.draw.circle(tile, (255, 165, 88, 42), (ex, ey), rng.randint(1, 3))
    else:
        # Event Horizon: concentric gravitational lensing arcs & ghostly void monolith shards
        for _ in range(rng.randint(1, 2)):
            c = Vec(rng.randint(160, size - 160), rng.randint(160, size - 160))
            for k in range(3):
                r = rng.randint(68, 170) + k * 22
                a0 = rng.uniform(0, math.tau)
                pygame.draw.arc(tile, (*dust, 30 - k * 6), (c.x - r, c.y - r, r * 2, r * 2), a0, a0 + 1.7, 2)
        for _ in range(rng.randint(2, 4)):
            p = Vec(rng.randint(90, size - 90), rng.randint(90, size - 90))
            h = rng.randint(48, 110)
            w = rng.randint(12, 24)
            ang = rng.uniform(0, 360)
            d = Vec(0, 1).rotate(ang)
            s = d.rotate(90)
            shard = [p - d * h * .55, p + s * w * .5, p + d * h * .55, p - s * w * .5]
            pygame.draw.polygon(tile, (24, 14, 48, 62), shard)
            pygame.draw.polygon(tile, (*dust, 38), shard, 1)
    return tile


def draw_midground_parallax(surface, camera, elapsed, chapter, seed):
    """Mid-depth atmospheric parallax layer (0.24x camera speed) for cinematic depth."""
    drift_table = ((1.8, 0.5), (4.2, 1.4), (2.4, -1.6), (3.4, 1.1), (-1.5, 2.2))
    dx, dy = drift_table[max(0, min(4, int(chapter)))]
    offset = camera * .24 + Vec(elapsed * dx, elapsed * dy)
    ox, oy = round(offset.x), round(offset.y)
    size = 768
    first_x, first_y = math.floor(ox / size), math.floor(oy / size)
    last_x = math.floor((ox + surface.get_width()) / size)
    last_y = math.floor((oy + surface.get_height()) / size)
    for cx in range(first_x, last_x + 1):
        for cy in range(first_y, last_y + 1):
            surface.blit(_midground_tile(seed, chapter, cx, cy), (cx * size - ox, cy * size - oy))


def draw_near_stars(surface, camera, elapsed, seed):
    # A faster star/dust layer makes camera movement read as flight, not a floor.
    offset = camera * .38 + Vec(elapsed * .6, -elapsed * .25)
    first = (math.floor(offset.x / 512), math.floor(offset.y / 512))
    last = (math.floor((offset.x + surface.get_width()) / 512),
            math.floor((offset.y + surface.get_height()) / 512))
    for cx in range(first[0], last[0] + 1):
        for cy in range(first[1], last[1] + 1):
            for position, color, radius in _near_star_tile(seed, cx, cy):
                pygame.draw.circle(surface, color, Vec(position) - offset, radius)


def polygon(center, radius_x, radius_y, seed, sides=9):
    rng = random.Random(seed)
    return [Vec(center) + Vec(math.cos(i * math.tau / sides) * radius_x,
                              math.sin(i * math.tau / sides) * radius_y) * rng.uniform(.75, 1)
            for i in range(sides)]


def terrain_tint(chapter, level_number=1):
    """Distinct chapter-themed collidable terrain tint with subtle per-level shift."""
    # (start_rgb, end_rgb) across levels 1..20 of each chapter
    palettes = (
        ((105, 205, 255), (145, 238, 255)),  # Ch1 Orbital Ruins: steel-cyan / ice-blue
        ((255, 182, 104), (242, 134, 78)),   # Ch2 Asteroid Frontier: amber / copper ore
        ((115, 255, 155), (85, 238, 175)),   # Ch3 Nebula Storm: emerald / neon green
        ((255, 132, 88),  (255, 86, 108)),   # Ch4 Supernova: solar orange-red / magma crimson
        ((190, 128, 255), (225, 108, 255)),  # Ch5 Event Horizon: void violet / ultraviolet
    )
    a, b = palettes[max(0, min(4, int(chapter)))]
    t = max(0.0, min(1.0, (int(level_number) - 1) / 19.0))
    return tuple(round(ca + (cb - ca) * t) for ca, cb in zip(a, b))


@lru_cache(maxsize=256)
def _themed_debris(key, size, angle, tint):
    base = ART.get(key, size, angle)
    image = pygame.transform.grayscale(base)
    image.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
    # Subtle brightness boost on edges so themed solid rocks stand out sharply.
    boost = tuple(min(255, c // 6) for c in tint)
    glow_layer = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    glow_layer.blit(image, (0, 0))
    glow_layer.fill((*boost, 0), special_flags=pygame.BLEND_RGBA_ADD)
    image.blit(glow_layer, (0, 0), special_flags=pygame.BLEND_RGB_MAX)
    return image


@lru_cache(maxsize=128)
def _nebula_fragment(key, size, angle):
    return _themed_debris(key, size, angle, (115, 255, 155))


def make_debris_sprite(size, chapter, seed, level_number=1):
    keys = (("wreck", "asteroid"), ("rust_rock", "asteroid"), ("asteroid", "wreck"),
            ("rust_rock", "wreck"), ("wreck", "asteroid"))[chapter]
    key = keys[seed % len(keys)]
    tint = terrain_tint(chapter, level_number)
    return _themed_debris(key, (size[0] + 12, size[1] + 12), seed % 360 // 10 * 10, tint)


def draw_space_field(surface, point, radius, chapter, state, elapsed, phase):
    color = SPACE_THEMES[chapter]["dust"]
    if chapter in (1, 3):
        color = (255, 92, 105) if state == "active" else (255, 220, 92) if state == "warning" else color
    elif chapter == 2:
        color = (75, 224, 165)
    elif chapter == 4:
        color = (164, 123, 241)
    layer = pygame.Surface((radius * 2 + 20, radius * 2 + 20), pygame.SRCALPHA)
    middle = Vec(radius + 10)
    for i in range(7):
        angle = phase + i * math.tau / 7 + elapsed * .12
        offset = Vec(math.cos(angle), math.sin(angle)) * radius * .37
        pygame.draw.circle(layer, (*color, 12 if state != "active" else 20), middle + offset, int(radius * .62))
    pygame.draw.circle(layer, (*color, 18 if state != "active" else 45), middle, radius)
    surface.blit(layer, point - middle)
    # Real fragments and dust replace the old wireframe hazard rings.
    for index in range(4):
        direction = Vec(1, 0).rotate(index * 87 + phase * 29 + elapsed * .8)
        position = point + direction * (radius * (.32 + index * .13))
        key = "rust_rock" if chapter in (1, 3) else "wreck" if chapter == 4 else "asteroid"
        if chapter == 2:
            size = 12 + index * 3
            image = _nebula_fragment(key, (size, size), int((phase * 60 + index * 40) // 10) * 10)
            surface.blit(image, image.get_rect(center=position))
        else:
            ART.draw(surface, key, position, 12 + index * 3, angle=phase * 60 + index * 40)
    if state in ("warning", "active") and chapter in (1, 3):
        for index in range(9):
            direction = Vec(1, 0).rotate(index * 40 + elapsed * 24)
            spark = point + direction * (radius * (.3 + .45 * (1 + math.sin(phase + index)) / 2))
            pygame.draw.circle(surface, (212, 143, 77) if state == "warning" else (241, 108, 54), spark, 2)
    if chapter == 4:
        # A dark gravity pocket, with a shaded accretion disk rather than neon geometry.
        radius_inner = max(8, int(radius * .38))
        for ring in range(radius_inner + 8, radius_inner, -1):
            pygame.draw.circle(surface, (32 + (ring - radius_inner) * 5, 26, 43), point, ring)
        pygame.draw.circle(surface, (3, 3, 7), point, radius_inner)
