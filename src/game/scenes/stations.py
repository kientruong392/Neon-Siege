"""A physical, asymmetric service harbor with a sheltered charging hangar."""
import math
import random
import pygame
from game.rendering.environment_art import ART, draw_satellite
from game.rendering.effects import draw_exhaust
from game.entities.content import StationJunk
from game.rendering.terrain_art import float_offset, stream_offset
from collections import OrderedDict

V = pygame.Vector2


class RestWorld:
    SCALE = 2
    VENDORS = (V(-880, -250), V(780, -490), V(750, 590), V(-780, 540))
    GATE = V(0, 1060)
    ENTRANCE = V(0, 285)
    ENTRY = V(0, 400)
    DOCK = V(0, 0)
    STATION_SIZE = 720
    MACHINES = ((-530, -390, 80, "relay"), (-345, -380, 105, "wreck"),
                (215, -420, 70, "relay"), (505, -410, 88, "barrel"),
                (-565, 115, 92, "relay"), (-475, 320, 115, "wreck"),
                (-355, 155, 67, "barrel"), (515, 80, 95, "relay"),
                (440, 455, 100, "wreck"), (210, 455, 65, "relay"),
                (-110, -435, 80, "barrel"), (-560, -40, 58, "barrel"),
                (565, -75, 75, "wreck"), (-540, 470, 67, "relay"))

    def __init__(self, spec, seed):
        self.spec, self.seed = spec, seed
        self.time = 0.0
        self.origin = V()
        self.bounds = pygame.Rect(-1300, -1020, 2600, 2160)
        self.prop_changes, self.chunks, self.prop_chunks = {}, {}, {}
        rng = random.Random(seed + spec.index * 31)
        self.stars = [(rng.uniform(0, 3000), rng.uniform(0, 2000), rng.choice((1, 1, 1, 2)),
                       rng.randint(45, 130)) for _ in range(170)]
        self.station_rect = pygame.Rect(-360, -360, 720, 720)
        self.station_mask = pygame.mask.from_surface(ART.get("station", self.STATION_SIZE), threshold=96)
        # The marked approach is clear up to the hangar door; the roof stays solid.
        self.station_mask.erase(pygame.Mask((126, 150), fill=True), (297, 595))
        self.circle_masks = {}
        self.deck = self.make_deck(rng)
        self.deck_tiles = OrderedDict()
        self.machines = [(V(x, y) * self.SCALE, size, kind) for x, y, size, kind in self.MACHINES]
        # More machinery, not larger machinery. Keep the approach and shops clear.
        kinds = ("engine", "battery", "cargo", "antenna", "crane")
        for index in range(28):
            angle = index * 137.508
            radius = 450 + (index % 4) * 145
            point = V(radius, 0).rotate(angle) + V(-45, 30)
            if (not self.bounds.inflate(-180, -180).collidepoint(point)
                    or abs(point.x) < 150 and point.y > 205
                    or any((point - pos).length() < 165 for pos in (*self.VENDORS, self.GATE))
                    or any((point - pos).length() < 105 for pos, _, _ in self.machines)):
                continue
            self.machines.append((point, 62 + index % 5 * 10, kinds[index % len(kinds)]))
        self.satellite_homes = [(V(x, y) * self.SCALE, angle, .9) for x, y, angle in
                                ((-610, -300, 25), (570, -475, 70), (-600, 490, 115),
                                 (570, 355, 15), (135, -455, 170), (100, 500, 35))]
        self.satellite_homes += [(point + V(65, -70), index * 21, .65)
                                 for index, (point, _, _) in enumerate(self.machines) if index % 3 == 0]
        self.satellites = []
        self.equipment = [(point, size * .33) for point, size, _ in self.machines]
        self.equipment += [(p, 52) for p in self.VENDORS]
        self.equipment += [(self.GATE + V(sign * 79, 0), 25) for sign in (-1, 1)]
        self.junk = []
        # These are the original glowing machinery props, now destructible.
        for point,size,kind in self.machines:
            junk=StationJunk(len(self.junk),point)
            junk.art,junk.size,junk.radius=kind,size,max(16,size*.28)
            self.junk.append(junk)
        self.machines=[]
        self.equipment=[(p,52 if i<3 else 109) for i,p in enumerate(self.VENDORS)]
        self.equipment += [(self.GATE+V(sign*79,0),25) for sign in (-1,1)]
        for attempt in range(2400):
            point = V(rng.uniform(self.bounds.left+80,self.bounds.right-80),rng.uniform(self.bounds.top+80,self.bounds.bottom-80))
            if (self.blocked(point,18) or (point-self.ENTRY).length_squared()<110**2
                    or (point-self.GATE).length_squared()<150**2
                    or abs(point.x)<110 and point.y>285
                    or any((point-junk.pos).length_squared()<(42+junk.radius)**2 for junk in self.junk)):
                continue
            self.junk.append(StationJunk(len(self.junk),point))
            if len(self.junk)>=150:
                break
        self.update(0)

    def make_deck(self, rng):
        deck = pygame.Surface((1300, 1080), pygame.SRCALPHA)
        origin = V(650, 510)
        footprint = [V(point) + origin for point in ((-430, -480), (320, -480), (320, -340),
                     (610, -340), (610, 340), (485, 340), (485, 525), (100, 525),
                     (100, 445), (-180, 445), (-180, 530), (-615, 530), (-615, -130), (-430, -130))]
        pygame.draw.polygon(deck, (9, 20, 32, 245), footprint)
        pygame.draw.polygon(deck, (50, 68, 85), footprint, 4)
        for x in range(25, deck.get_width(), 80):
            pygame.draw.line(deck, (16, 30, 43), (x, 36), (x, deck.get_height() - 36), 1)
        for y in range(31, deck.get_height(), 95):
            pygame.draw.line(deck, (14, 27, 40), (38, y), (deck.get_width() - 38, y), 1)
        panels = ((-615, -475, 290, 235), (-280, -470, 205, 145), (235, -475, 365, 240),
                  (-610, 35, 265, 330), (350, -40, 260, 430), (-515, 390, 350, 130),
                  (175, 410, 380, 125), (-250, -275, 515, 550))
        for index, (x, y, w, h) in enumerate(panels):
            rect = pygame.Rect(round(x + origin.x), round(y + origin.y), w, h)
            pygame.draw.rect(deck, (18 + index % 3 * 3, 29, 43, 245), rect, border_radius=12)
            pygame.draw.rect(deck, (48, 63, 78, 255), rect, 3, border_radius=12)
            for lx in range(rect.x + 13, rect.right - 10, 54):
                pygame.draw.line(deck, (35, 47, 61), (lx, rect.y + 8), (lx, rect.bottom - 8), 1)
            for row in range(4):
                p = V(rect.x + rng.randint(16, max(17, w - 25)), rect.y + rng.randint(16, max(17, h - 25)))
                pygame.draw.rect(deck, (10, 18, 29), (p.x, p.y, 18, 8), border_radius=2)
                pygame.draw.line(deck, (71, 91, 104), p, p + V(15, 0), 1)
        for points in (((-600, -200), (-530, -200), (-530, 15), (-370, 15)),
                       ((185, -440), (185, -330), (535, -330), (535, -230)),
                       ((350, 380), (250, 380), (250, 505), (90, 505)),
                       ((-590, 400), (-370, 400), (-370, 240))):
            path = [V(p) + origin for p in points]
            pygame.draw.lines(deck, (8, 17, 26), False, path, 14)
            pygame.draw.lines(deck, (74, 89, 97), False, path, 6)
            pygame.draw.lines(deck, (109, 123, 128), False, path, 1)
        for x, y in ((-570, -270), (-340, -420), (360, -420), (545, -135), (490, 185),
                     (-520, 235), (-220, 485), (285, 475), (-385, 5), (120, -450)):
            point = V(x, y) + origin
            vent = pygame.Rect(round(point.x), round(point.y), 52, 22)
            pygame.draw.rect(deck, (5, 12, 21), vent, border_radius=3)
            pygame.draw.rect(deck, (56, 76, 90), vent, 1, border_radius=3)
            for offset in range(5, 48, 7):
                pygame.draw.line(deck, (43, 58, 70), (vent.x + offset, vent.y + 4), (vent.x + offset, vent.bottom - 4), 2)
        # Inset repair bays, conduits and service racks belong to the background,
        # not the solid neon props; no new invisible colliders.
        for index in range(36):
            x, y = rng.randrange(45, 1215), rng.randrange(40, 990)
            world = V(x - 650, y - 510)
            if abs(world.x) < 100 and world.y > 90:
                continue
            w, h = rng.choice(((42, 23), (65, 38), (28, 52)))
            bay = pygame.Rect(x, y, w, h)
            pygame.draw.rect(deck, (11, 23, 34), bay)
            pygame.draw.rect(deck, (55, 70, 81), bay, 2)
            for line in range(7, h - 3, 7):
                pygame.draw.line(deck, (37, 52, 63), (x + 4, y + line), (x + w - 5, y + line), 2)
            pygame.draw.rect(deck, (104, 100, 66), (x + 4, y + 3, 10, 3))
        for sign in (-1, 1):
            for row in range(7):
                point = V(sign * 66, 345 + row * 19) + origin
                pygame.draw.line(deck, (96, 99, 70), point, point + V(sign * 10, -9), 3)
        return deck

    def ensure(self, *_):
        return

    def update(self, elapsed, *_args, **_kwargs):
        self.time = elapsed
        drift = stream_offset(elapsed) * .65
        self.satellites = []
        for index, (home, angle, scale) in enumerate(self.satellite_homes):
            point = home + drift + float_offset(self.seed + index * 917, elapsed, 100)
            # Keep the bounded harbor navigable, even after hours of station time.
            point.x = self.bounds.left + 80 + (point.x - self.bounds.left - 80) % (self.bounds.width - 160)
            point.y = self.bounds.top + 80 + (point.y - self.bounds.top - 80) % (self.bounds.height - 160)
            self.satellites.append((point, angle + elapsed * (2.5 if index % 2 else -3.2), scale))

    def circle_mask(self, radius):
        radius = max(1, math.ceil(radius))
        if radius not in self.circle_masks:
            image = pygame.Surface((radius * 2 + 1, radius * 2 + 1), pygame.SRCALPHA)
            pygame.draw.circle(image, (255, 255, 255), (radius, radius), radius)
            self.circle_masks[radius] = pygame.mask.from_surface(image)
        return radius, self.circle_masks[radius]

    def blocked(self, position, radius=1):
        pos = V(position)
        if any(junk.hp>0 and (pos-junk.pos).length_squared()<(radius+junk.radius)**2 for junk in getattr(self,"junk",())):
            return True
        if (pos.x < self.bounds.left + radius or pos.x > self.bounds.right - radius
                or pos.y < self.bounds.top + radius or pos.y > self.bounds.bottom - radius):
            return True
        if any((pos - center).length_squared() < (radius + size) ** 2 for center, size in self.equipment):
            return True
        if any((pos - center).length_squared() < (radius + 24 * scale) ** 2
               for center, _, scale in self.satellites):
            return True
        if self.station_rect.inflate(radius * 2, radius * 2).collidepoint(pos):
            r, mask = self.circle_mask(radius)
            offset = (round(pos.x - r - self.station_rect.x), round(pos.y - r - self.station_rect.y))
            return self.station_mask.overlap(mask, offset) is not None
        return False

    solid_at = blocked

    def clear_position(self, position, radius):
        position = V(position)
        if not self.blocked(position, radius):
            return position
        for distance in range(24, 1441, 24):
            for angle in range(0, 360, 30):
                candidate = position + V(distance, 0).rotate(angle)
                if not self.blocked(candidate, radius):
                    return candidate
        return self.ENTRY.copy()

    def move(self, position, delta, radius):
        result = V(position)
        # Drifting satellites push a stationary hull rather than trapping it inside.
        for center, _, scale in self.satellites:
            away = result - center
            overlap = radius + 24 * scale - away.length()
            if overlap > 0:
                direction = away.normalize() if away.length_squared() else V(1, 0)
                candidate = result + direction * (overlap + .1)
                result = candidate if not self.blocked(candidate, radius) else self.clear_position(candidate, radius)
        steps = max(1, math.ceil(V(delta).length() / max(4, radius * .45)))
        step = V(delta) / steps
        for _ in range(steps):
            candidate = result + V(step.x, 0)
            if not self.blocked(candidate, radius):
                result.x = candidate.x
            candidate = result + V(0, step.y)
            if not self.blocked(candidate, radius):
                result.y = candidate.y
        return result

    def force(self, *_):
        return V()

    def movement_scale(self, *_):
        return 1.0

    def crates_near(self, *_):
        return []

    def dangerous(self, *_):
        return False

    def draw_radar(self, surface, player, game=None):
        """Small harbor chart so the larger station remains easy to navigate."""
        frame = pygame.Rect(surface.get_width() - 192, surface.get_height() - 211, 172, 143)
        layer = pygame.Surface(frame.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (4, 12, 24, 135), layer.get_rect())
        pygame.draw.rect(layer, (50, 78, 96, 180), layer.get_rect(), 1)
        scale = min(162 / self.bounds.width, 133 / self.bounds.height)
        def point(position):
            return V(frame.size) / 2 + (position - V(self.bounds.center)) * scale
        center = point(self.DOCK)
        pygame.draw.circle(layer, (57, 69, 83), center, round(self.STATION_SIZE * scale * .42), 2)
        for pos in self.VENDORS:
            p = point(pos)
            pygame.draw.rect(layer, (255, 197, 107), (p.x - 2, p.y - 2, 5, 5))
        pygame.draw.circle(layer, (106, 242, 178), point(self.ENTRANCE), 3)
        pygame.draw.circle(layer, (100, 210, 255), point(self.GATE), 3)
        for pos, _, _ in self.satellites:
            pygame.draw.circle(layer, (88, 117, 145), point(pos), 1)
        if game is not None and getattr(game, "police_active", False):
            police_pt = point(game.police_pos)
            police_pt = V(max(4, min(frame.width - 4, police_pt.x)),
                          max(4, min(frame.height - 4, police_pt.y)))
            siren = (255, 65, 86) if int(game.police_age * 8) % 2 == 0 else (80, 163, 255)
            pygame.draw.circle(layer, siren, (round(police_pt.x), round(police_pt.y)), 4)
        pygame.draw.circle(layer, (255, 255, 240), point(player), 3)
        surface.blit(layer, frame)

    def draw_merchant(self, surface, point, index):
        p = V(point)
        if index==3:
            from game.rendering.merchant_art import draw_freighter
            draw_freighter(surface,p,self.time)
            return
        colors = ((255, 196, 100), (181, 137, 255), (97, 215, 237))
        color = colors[index]
        dark = tuple(c // 5 for c in color)
        mid = tuple(min(160, c // 3 + 13) for c in color)
        hull = [p + V(x, y) for x, y in ((0, -66), (28, -35), (42, 18), (26, 55),
                                        (-26, 55), (-42, 18), (-28, -35))]
        draw_exhaust(surface, p, V(0, -1), color, rear=56, lateral=22, length=16, width=3)
        for sign in (-1, 1):
            wing = [p + V(sign * (x + (13 if index == 1 and sign < 0 else 0)), y)
                    for x, y in ((29, -32), (77, -8), (92, 43), (34, 29))]
            pygame.draw.polygon(surface, mid, wing)
            inner = [p + (point - p) * .86 for point in wing]
            pygame.draw.polygon(surface, dark, inner)
            pygame.draw.polygon(surface, color, wing, 2)
            for row in range(3):
                cargo = pygame.Rect(p.x + sign * 58 - 11, p.y - 15 + row * 17, 23, 13)
                pygame.draw.rect(surface, (39, 58, 75), cargo, border_radius=3)
                pygame.draw.rect(surface, color, cargo, 1, border_radius=3)
                pygame.draw.line(surface, (195, 220, 235), cargo.topleft, cargo.topright, 1)
        pygame.draw.polygon(surface, mid, hull)
        pygame.draw.polygon(surface, dark, [p + (point - p) * .80 for point in hull])
        pygame.draw.polygon(surface, color, hull, 3)
        for sign in (-1, 1):
            plate = [p + V(sign * x, y) for x, y in ((15, -8), (30, 4), (21, 37), (10, 29))]
            pygame.draw.polygon(surface, (62, 84, 101), plate)
            pygame.draw.lines(surface, color, False, plate, 1)
        pygame.draw.polygon(surface, (39, 133, 173), [p + V(0, -46), p + V(15, -18), p + V(-15, -18)])
        if index == 1:
            arm = [p + V(-37, -24), p + V(-81, -57), p + V(-108, -45)]
            pygame.draw.lines(surface, (86, 105, 121), False, arm, 6)
            pygame.draw.lines(surface, color, False, arm, 2)
            pygame.draw.circle(surface, (234, 244, 255), arm[-1], 4)
        elif index == 2:
            for sign in (-1, 1):
                pod = p + V(sign * 49, 9)
                pygame.draw.circle(surface, (23, 61, 82), pod, 12)
                pygame.draw.circle(surface, color, pod, 12, 2)
                pygame.draw.circle(surface, (223, 252, 255), pod, 4)
        pygame.draw.polygon(surface, (173, 225, 239), [p + V(0, -44), p + V(14, -18), p + V(-14, -18)], 2)
        for sign in (-1, 1):
            pygame.draw.line(surface, color, p + V(sign * 18, -4), p + V(sign * 24, 39), 2)
        badge = p + V(0, 17)
        pygame.draw.circle(surface, color, badge, 12, 2)
        if index == 0:
            pygame.draw.line(surface, color, badge - V(6, 5), badge + V(6, 5), 3)
            pygame.draw.line(surface, color, badge + V(6, -5), badge + V(-6, 5), 3)
        elif index == 1:
            pygame.draw.rect(surface, color, (badge.x - 6, badge.y - 6, 12, 12), 2)
        else:
            pygame.draw.circle(surface, (225, 249, 255), badge, 5)
        for sign in (-1, 1):
            lamp = p + V(sign * 35, 28)
            pygame.draw.circle(surface, (233, 249, 255), lamp, 3)

    def draw(self, surface, elapsed, camera, stage_time=None, **_):
        elapsed = self.time
        width, height = surface.get_size()
        surface.fill((4, 9, 19))
        for sx, sy, radius, brightness in self.stars:
            p = ((sx - camera.x * .12) % width, (sy - camera.y * .12) % height)
            pygame.draw.circle(surface, (brightness, brightness + 17, min(255, brightness + 32)), p, radius)
        # Render only visible 256px mechanical deck tiles; props keep native sizes.
        first = V(camera) - V(self.bounds.topleft)
        for ty in range(max(0, math.floor(first.y / 256)), min(9, math.floor((first.y + height) / 256) + 1)):
            for tx in range(max(0, math.floor(first.x / 256)), min(11, math.floor((first.x + width) / 256) + 1)):
                key = (tx, ty)
                if key not in self.deck_tiles:
                    tile = pygame.Surface((128, 128), pygame.SRCALPHA)
                    tile.blit(self.deck, (-tx * 128, -ty * 128))
                    self.deck_tiles[key] = pygame.transform.scale(tile, (256, 256))
                    while len(self.deck_tiles) > 32:
                        self.deck_tiles.popitem(last=False)
                self.deck_tiles.move_to_end(key)
                surface.blit(self.deck_tiles[key], V(self.bounds.topleft) + V(tx * 256, ty * 256) - camera)
        visible = surface.get_rect().inflate(250, 250)
        for index, (point, size, kind) in enumerate(self.machines):
            p = point - camera
            if visible.collidepoint(p):
                ART.draw(surface, kind, p, size, angle=index * 47)
        for point, angle, scale in self.satellites:
            if visible.collidepoint(point - camera):
                draw_satellite(surface, point - camera, angle, scale)
        ART.draw(surface, "station", -camera, self.STATION_SIZE)
        approach = self.ENTRANCE - camera
        for row in range(4):
            p = approach + V(0, 22 + row * 18)
            pygame.draw.lines(surface, (79, 170, 157), False, [p + V(-12, 5), p, p + V(12, 5)], 2)
        for index, point in enumerate(self.VENDORS):
            self.draw_merchant(surface, point - camera, index)
        gate = self.GATE - camera
        for sign in (-1, 1):
            ART.draw(surface, "relay", gate + V(sign * 79, 0), 62, angle=sign * 90)
        pygame.draw.ellipse(surface, (22, 67, 83), (gate.x - 68, gate.y - 34, 136, 68), 7)
        pygame.draw.ellipse(surface, (89, 227, 244), (gate.x - 65, gate.y - 31, 130, 62), 2)
        pygame.draw.ellipse(surface, (208, 248, 255), (gate.x - 61, gate.y - 27, 122, 54), 1)
        for junk in self.junk:
            if junk.hp > 0 and visible.collidepoint(junk.pos-camera):
                junk.draw(surface,camera)
