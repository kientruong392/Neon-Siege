"""Mechanical multi-module Rest Station with doubled central hub, long corridors, dynamic vendors, and exterior deck."""
import math
import random
from collections import OrderedDict
import pygame
from game.rendering.environment_art import ART, draw_satellite
from game.rendering.effects import draw_exhaust, draw_neon_halo
from game.entities.content import StationJunk, label
from game.rendering.terrain_art import stream_offset

V = pygame.Vector2


class RestWorld:
    # Legacy fallback constant kept for external references; live instances use self.vendors.
    VENDORS = (
        V(-2060, -255),
        V(2060, -255),
        V(2060, 255),
        V(-560, 440),
    )
    GATE = V(0, 1920)
    ENTRANCE = V(0, 285)
    ENTRY = V(0, 410)
    DOCK = V(0, 0)
    STATION_SIZE = 720

    # Modular starbase rooms — Central Reactor Hub doubled in area (1760 x 1560)!
    ROOMS = (
        pygame.Rect(-880, -780, 1760, 1560),   # 0: Central Reactor Hub (2x expanded!)
        pygame.Rect(-2680, -640, 1140, 1280),  # 1: West Engineering Bay
        pygame.Rect(1540, -640, 1140, 1280),   # 2: East Salvage Exchange
        pygame.Rect(-2740, -1920, 1200, 560),  # 3: NW Research Lab
        pygame.Rect(-560, -1960, 1120, 560),   # 4: N Command Bridge
        pygame.Rect(1540, -1920, 1200, 560),   # 5: NE Cyber Medbay
        pygame.Rect(-2660, 1180, 1080, 500),   # 6: SW Crew Quarters
        pygame.Rect(1580, 1180, 1080, 500),    # 7: SE Cargo Vault
    )

    # Long mechanical transit corridors & skybridges linking every module.
    CORRIDORS = (
        pygame.Rect(-1560, -120, 700, 240),    # West Main Transit Tube
        pygame.Rect(860, -120, 700, 240),      # East Main Transit Tube
        pygame.Rect(-130, -1420, 260, 660),    # North Spine Transit Tube
        pygame.Rect(-2240, -1380, 240, 760),   # NW Lab Access Tunnel
        pygame.Rect(2000, -1380, 240, 760),    # NE Medbay Access Tunnel
        pygame.Rect(-1560, -1750, 1020, 220),  # Upper West Skybridge
        pygame.Rect(540, -1750, 1020, 220),    # Upper East Skybridge
        pygame.Rect(-2240, 620, 240, 580),     # SW Crew Access Tunnel
        pygame.Rect(2000, 620, 240, 580),      # SE Cargo Access Tunnel
        pygame.Rect(-175, 760, 350, 340),      # South Hangar Airlock Tunnel
    )

    # Open-space Exterior Flight Deck beyond the south airlock.
    EXTERIOR_ZONE = pygame.Rect(-1020, 1080, 2040, 1020)

    ZONES = (
        (V(0, -685), "CENTRAL REACTOR HUB", "SERVICE HANGAR & MAIN CONCOURSE", (95, 231, 245)),
        (V(-2110, -565), "WEST ENGINEERING BAY", "WEST LANDING DECK", (255, 198, 102)),
        (V(2110, -565), "EAST SALVAGE EXCHANGE", "EAST LANDING DECK", (185, 145, 255)),
        (V(-2140, -1660), "RESEARCH LAB", "RESERVED: FUTURE TECH R&D", (110, 215, 255)),
        (V(0, -1700), "COMMAND BRIDGE", "RESERVED: MISSION & BOUNTY BOARD", (255, 215, 108)),
        (V(2140, -1660), "CYBER MEDBAY", "RESERVED: PILOT AUGMENTATION BAY", (105, 242, 175)),
        (V(-2120, 1420), "CREW QUARTERS", "RESERVED: FUTURE UPDATE", (255, 155, 185)),
        (V(2120, 1420), "CARGO VAULT", "RESERVED: STORAGE MODULE", (255, 198, 115)),
        (V(0, 1240), "EXTERIOR FLIGHT DECK", "OPEN-SPACE LAUNCH APRON", (105, 235, 255)),
    )

    TURBINES = (
        (V(-740, -640), 38, (72, 196, 228)), (V(740, -640), 38, (72, 196, 228)),
        (V(-740, 640), 38, (72, 196, 228)), (V(740, 640), 38, (72, 196, 228)),
        (V(-1210, 0), 30, (255, 185, 86)), (V(1210, 0), 30, (175, 128, 255)),
        (V(0, -1090), 32, (95, 225, 245)),
        (V(-2140, -1480), 30, (95, 215, 255)), (V(0, -1520), 32, (255, 210, 96)),
        (V(2140, -1480), 30, (95, 242, 175)),
    )

    PART_VENDOR_TITLES = ("ENGINEER", "SALVAGE BROKER", "CORE DEALER", "PARTS TRADER")

    def __init__(self, spec, seed):
        self.spec, self.seed = spec, seed
        self.time = 0.0
        self.origin = V()
        self.bounds = pygame.Rect(-3060, -2120, 6120, 4340)
        self.prop_changes, self.chunks, self.prop_chunks = {}, {}, {}
        rng = random.Random(seed + spec.index * 31)
        self.stars = [(rng.uniform(0, 6200), rng.uniform(0, 4400), rng.choice((1, 1, 1, 2)),
                       rng.randint(52, 152)) for _ in range(360)]
        self.station_rect = pygame.Rect(-360, -360, 720, 720)
        self.station_mask = pygame.mask.from_surface(ART.get("station", self.STATION_SIZE), threshold=96)
        self.station_mask.erase(pygame.Mask((126, 150), fill=True), (297, 595))
        self.circle_masks = {}

        # Build solid hull collision mask at 1/2 world scale.
        self.wall_scale = 2
        self.wall_mask = self._build_wall_mask()
        self.deck = self.make_deck()
        self.deck_tiles = OrderedDict()

        # Maintenance satellites orbit outside the exterior launch deck.
        self.satellite_homes = [
            (V(-840, 1440), 25, .82), (V(840, 1440), 115, .82),
            (V(-820, 1840), 65, .72), (V(820, 1840), 155, .72),
        ]
        self.satellites = []
        self.equipment = [(self.GATE + V(sign * 88, 0), 26) for sign in (-1, 1)]
        self.machines = []
        self.junk = []

        # --- Dynamic Vendor Spawning ---
        # 1. Expedition Merchant Freighter (Items/Serums) always docks in the expanded Central Hub.
        self.vendors = []
        merchant_pos = self._pick_vendor_spot(
            rng, pygame.Rect(-720, -600, 1440, 1200), ship_radius=120, min_sep=280, avoid_center=515
        )
        if merchant_pos is None:
            merchant_pos = V(-560, 440)
        self.vendors.append({
            "pos": merchant_pos,
            "kind": "merchant",
            "vendor_id": 4,
            "style": 3,
            "name": "EXPEDITION MERCHANT",
            "radius": 109,
            "interact_r": 175,
        })
        self.equipment.append((merchant_pos, 109))

        # 2. 0 to 4 Ship-Parts Vendors parked at random non-overlapping spots across the 3 main bays!
        docking_bays = (
            pygame.Rect(-2520, -500, 820, 1000),   # West Landing Deck
            pygame.Rect(-730, -610, 1460, 1220),   # Central Reactor Hub
            pygame.Rect(1700, -500, 820, 1000),    # East Landing Deck
        )
        part_vendor_count = rng.randint(0, 4)
        for idx in range(part_vendor_count):
            pos = None
            for _ in range(180):
                bay = rng.choice(docking_bays)
                pos = self._pick_vendor_spot(rng, bay, ship_radius=76, min_sep=270, avoid_center=495)
                if pos is not None:
                    break
            if pos is None:
                continue
            self.vendors.append({
                "pos": pos,
                "kind": "parts",
                "vendor_id": idx,
                "style": idx % 3,
                "name": self.PART_VENDOR_TITLES[idx % len(self.PART_VENDOR_TITLES)],
                "radius": 52,
                "interact_r": 128,
            })
            self.equipment.append((pos, 52))

        # Sparse, neatly arranged architectural furniture (never overlapping any dynamic vendor!).
        furniture_plan = [
            # Central Hub perimeter corners
            ((-810, -710), "conduit"), ((810, -710), "conduit"),
            ((-810, 710), "planter"), ((810, 710), "planter"),
            ((-810, -240), "rack"), ((810, -240), "rack"),
            ((-810, 240), "console"), ((810, 240), "console"),
            # Long Transit Corridors
            ((-1360, -82), "conduit"), ((-1060, 82), "conduit"),
            ((1060, -82), "conduit"), ((1360, 82), "conduit"),
            ((-90, -1180), "rack"), ((90, -960), "rack"),
            ((-1080, -1710), "conduit"), ((1080, -1710), "conduit"),
            # West & East Bays perimeter walls
            ((-2605, -565), "bench"), ((-2495, -565), "console"),
            ((-1620, -565), "crate_stack"), ((-2605, 565), "bench"),
            ((-1620, 565), "crate_stack"),
            ((1620, -565), "bench"), ((1730, -565), "console"),
            ((2605, -565), "crate_stack"), ((1620, 565), "rack"),
            ((2605, 565), "bench"),
            # NW Research Lab
            ((-2660, -1845), "console"), ((-2520, -1845), "bench"),
            ((-1760, -1845), "rack"), ((-1630, -1845), "rack"),
            ((-2660, -1480), "bench"), ((-1630, -1480), "console"),
            # N Command Bridge
            ((-450, -1885), "console"), ((-220, -1885), "console"),
            ((220, -1885), "console"), ((450, -1885), "console"),
            ((-460, -1520), "rack"), ((460, -1520), "rack"),
            # NE Cyber Medbay
            ((1630, -1845), "bench"), ((1770, -1845), "console"),
            ((2520, -1845), "rack"), ((2660, -1845), "planter"),
            ((1630, -1480), "planter"), ((2660, -1480), "bench"),
            # SW Crew Quarters
            ((-2580, 1255), "sofa"), ((-2450, 1255), "sofa"),
            ((-1670, 1255), "planter"), ((-2580, 1600), "planter"),
            ((-1670, 1600), "sofa"),
            # SE Cargo Vault
            ((1670, 1255), "crate_stack"), ((1800, 1255), "crate_stack"),
            ((2580, 1255), "rack"), ((1670, 1600), "crate_stack"),
            ((2580, 1600), "bench"),
            # Exterior Launch Runway Beacons
            ((-350, 1260), "beacon"), ((350, 1260), "beacon"),
            ((-350, 1500), "beacon"), ((350, 1500), "beacon"),
            ((-350, 1740), "beacon"), ((350, 1740), "beacon"),
        ]

        for idx, (pos, art) in enumerate(furniture_plan):
            item = StationJunk(idx, pos, art=art)
            if not self.blocked(item.pos, item.radius + 14):
                self.junk.append(item)
        self.update(0)

    def _pick_vendor_spot(self, rng, bay, ship_radius, min_sep, avoid_center):
        for _ in range(90):
            x = rng.uniform(bay.left, bay.right)
            y = rng.uniform(bay.top, bay.bottom)
            p = V(x, y)
            # Keep clear of central Service Hangar, player spawn, and corridor mouths.
            if p.length_squared() < avoid_center ** 2:
                continue
            if (p - self.ENTRY).length_squared() < 230 ** 2:
                continue
            # Keep cardinal corridor exits inside Central Hub unobstructed.
            if abs(p.x) < 220 and (p.y < -520 or p.y > 520):
                continue
            if abs(p.y) < 185 and (abs(p.x) > 580 and abs(p.x) < 1760):
                continue
            if self.blocked(p, ship_radius):
                continue
            if any((p - v["pos"]).length_squared() < (min_sep + v["radius"] * 0.5) ** 2 for v in self.vendors):
                continue
            return p
        return None

    def _to_half(self, rect):
        return pygame.Rect(
            round((rect.x - self.bounds.left) / self.wall_scale),
            round((rect.y - self.bounds.top) / self.wall_scale),
            round(rect.width / self.wall_scale),
            round(rect.height / self.wall_scale),
        )

    def _pt_half(self, x, y):
        return (round((x - self.bounds.left) / self.wall_scale),
                round((y - self.bounds.top) / self.wall_scale))

    def _build_wall_mask(self):
        w = self.bounds.width // self.wall_scale
        h = self.bounds.height // self.wall_scale
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        surf.fill((255, 255, 255, 255))
        for rect in (*self.ROOMS, *self.CORRIDORS, self.EXTERIOR_ZONE):
            pygame.draw.rect(surf, (0, 0, 0, 0), self._to_half(rect))
        return pygame.mask.from_surface(surf, threshold=128)

    def make_deck(self):
        """Render richly detailed industrial starbase deck, external trusses, pipes, airlocks & launch apron."""
        w = self.bounds.width // self.wall_scale
        h = self.bounds.height // self.wall_scale
        deck = pygame.Surface((w, h), pygame.SRCALPHA)

        # 1. External steel girder trusses bridging the vacuum gaps between modules
        truss_spans = (
            ((-1540, -520), (-880, -520)), ((-1540, 520), (-880, 520)),
            ((880, -520), (1540, -520)), ((880, 520), (1540, 520)),
            ((-1540, -1420), (-560, -1420)), ((560, -1420), (1540, -1420)),
            ((-1580, 1420), (-520, 1420)), ((520, 1420), (1580, 1420)),
            ((-520, -1400), (-520, -780)), ((520, -1400), (520, -780)),
        )
        for (x1, y1), (x2, y2) in truss_spans:
            p1, p2 = V(self._pt_half(x1, y1)), V(self._pt_half(x2, y2))
            delta = p2 - p1
            length = delta.length()
            if length < 4:
                continue
            d = delta / length
            s = d.rotate(90) * 10
            pygame.draw.line(deck, (28, 46, 66, 200), p1 + s, p2 + s, 2)
            pygame.draw.line(deck, (28, 46, 66, 200), p1 - s, p2 - s, 2)
            steps = max(2, int(length // 22))
            for i in range(steps):
                a = p1 + d * (i * length / steps)
                b = p1 + d * ((i + 1) * length / steps)
                pygame.draw.line(deck, (38, 62, 86, 175), a + s * (1 if i % 2 == 0 else -1), b + s * (-1 if i % 2 == 0 else 1), 1)
                pygame.draw.line(deck, (32, 52, 74, 175), a + s, a - s, 1)

        # External solar radiator wings
        solar_wings = (
            pygame.Rect(-2920, -1800, 140, 340), pygame.Rect(2780, -1800, 140, 340),
            pygame.Rect(-2880, -340, 160, 280), pygame.Rect(2720, -340, 160, 280),
            pygame.Rect(-880, 1140, 240, 110), pygame.Rect(640, 1140, 240, 110),
        )
        for sw in solar_wings:
            sr = self._to_half(sw)
            pygame.draw.rect(deck, (14, 32, 56, 230), sr, border_radius=3)
            pygame.draw.rect(deck, (66, 138, 178, 220), sr, 2, border_radius=3)
            for gx in range(sr.left + 10, sr.right - 6, 14):
                pygame.draw.line(deck, (34, 78, 112), (gx, sr.top + 3), (gx, sr.bottom - 3), 1)
            for gy in range(sr.top + 10, sr.bottom - 6, 14):
                pygame.draw.line(deck, (34, 78, 112), (sr.left + 3, gy), (sr.right - 3, gy), 1)

        # 2. Heavy armored outer hull shells around every module & corridor
        for rect in (*self.ROOMS, *self.CORRIDORS):
            hull = self._to_half(rect.inflate(44, 44))
            pygame.draw.rect(deck, (24, 39, 58, 255), hull, border_radius=12)
            pygame.draw.rect(deck, (72, 116, 146, 255), hull, 3, border_radius=12)
            inner_arm = self._to_half(rect.inflate(18, 18))
            pygame.draw.rect(deck, (16, 28, 44, 255), inner_arm, border_radius=8)
            pygame.draw.rect(deck, (50, 82, 108, 255), inner_arm, 1, border_radius=8)

        # 3. Interior room floors
        room_styles = (
            ((12, 24, 39), (56, 116, 142)),
            ((16, 24, 36), (112, 92, 56)),
            ((16, 22, 40), (92, 74, 130)),
            ((10, 24, 42), (56, 112, 148)),
            ((18, 25, 38), (124, 106, 60)),
            ((10, 28, 36), (54, 128, 98)),
            ((20, 21, 36), (118, 76, 98)),
            ((18, 24, 34), (118, 92, 58)),
        )
        for rect, (fill, trim) in zip(self.ROOMS, room_styles):
            rr = self._to_half(rect)
            pygame.draw.rect(deck, (*fill, 250), rr, border_radius=6)
            pygame.draw.rect(deck, trim, rr, 2, border_radius=6)
            for lx in range(rr.left + 32, rr.right - 16, 64):
                pygame.draw.line(deck, (22, 38, 56), (lx, rr.top + 6), (lx, rr.bottom - 6), 1)
            for ly in range(rr.top + 32, rr.bottom - 16, 64):
                pygame.draw.line(deck, (22, 38, 56), (rr.left + 6, ly), (rr.right - 6, ly), 1)
            for bx in range(rr.left + 28, rr.right - 50, 120):
                for by in (rr.top + 14, rr.bottom - 30):
                    grate = pygame.Rect(bx, by, 44, 16)
                    pygame.draw.rect(deck, (7, 15, 25), grate, border_radius=2)
                    pygame.draw.rect(deck, (44, 68, 88), grate, 1, border_radius=2)
                    for sx in range(grate.left + 5, grate.right - 4, 6):
                        pygame.draw.line(deck, (30, 50, 68), (sx, grate.top + 3), (sx, grate.bottom - 3), 1)

        # Grand circular landing markings in the doubled Central Reactor Hub
        hub_c = self._pt_half(0, 0)
        pygame.draw.circle(deck, (26, 54, 76), hub_c, 255, 2)
        pygame.draw.circle(deck, (20, 42, 62), hub_c, 330, 1)

        # 4. Long Mechanical Transit Corridors
        for corr in self.CORRIDORS:
            cr = self._to_half(corr)
            pygame.draw.rect(deck, (11, 22, 36, 252), cr)
            horiz = corr.width > corr.height
            if horiz:
                for off, col in ((-cr.height // 2 + 8, (88, 128, 152)), (cr.height // 2 - 8, (88, 128, 152)),
                                 (-cr.height // 2 + 16, (182, 134, 62)), (cr.height // 2 - 16, (66, 168, 198))):
                    y = cr.centery + off
                    pygame.draw.line(deck, col, (cr.left + 4, y), (cr.right - 4, y), 2)
                pygame.draw.rect(deck, (8, 16, 28), (cr.left, cr.centery - 18, cr.width, 36))
                pygame.draw.line(deck, (54, 124, 150), (cr.left, cr.centery), (cr.right, cr.centery), 2)
                for rx in range(cr.left + 20, cr.right - 12, 44):
                    pygame.draw.line(deck, (42, 68, 90), (rx, cr.top + 3), (rx, cr.bottom - 3), 2)
                    pygame.draw.circle(deck, (105, 198, 225), (rx, cr.top + 8), 2)
                    pygame.draw.circle(deck, (105, 198, 225), (rx, cr.bottom - 8), 2)
                for ex in (cr.left + 8, cr.right - 14):
                    for sy in range(cr.top + 10, cr.bottom - 14, 14):
                        pygame.draw.line(deck, (186, 152, 58), (ex, sy), (ex + 6, sy + 8), 2)
            else:
                for off, col in ((-cr.width // 2 + 8, (88, 128, 152)), (cr.width // 2 - 8, (88, 128, 152)),
                                 (-cr.width // 2 + 16, (182, 134, 62)), (cr.width // 2 - 16, (66, 168, 198))):
                    x = cr.centerx + off
                    pygame.draw.line(deck, col, (x, cr.top + 4), (x, cr.bottom - 4), 2)
                pygame.draw.rect(deck, (8, 16, 28), (cr.centerx - 18, cr.top, 36, cr.height))
                pygame.draw.line(deck, (54, 124, 150), (cr.centerx, cr.top), (cr.centerx, cr.bottom), 2)
                for ry in range(cr.top + 20, cr.bottom - 12, 44):
                    pygame.draw.line(deck, (42, 68, 90), (cr.left + 3, ry), (cr.right - 3, ry), 2)
                    pygame.draw.circle(deck, (105, 198, 225), (cr.left + 8, ry), 2)
                    pygame.draw.circle(deck, (105, 198, 225), (cr.right - 8, ry), 2)
                for ey in (cr.top + 8, cr.bottom - 14):
                    for sx in range(cr.left + 10, cr.right - 14, 14):
                        pygame.draw.line(deck, (186, 152, 58), (sx, ey), (sx + 8, ey + 6), 2)

        # 5. Exterior Flight Deck / Open-Space Launch Apron (y >= 1080)
        apron_pts = [
            self._pt_half(-500, 1080), self._pt_half(500, 1080),
            self._pt_half(580, 1260), self._pt_half(500, 2010),
            self._pt_half(-500, 2010), self._pt_half(-580, 1260),
        ]
        pygame.draw.polygon(deck, (11, 22, 37, 240), apron_pts)
        pygame.draw.polygon(deck, (72, 132, 160), apron_pts, 3)

        runway = self._to_half(pygame.Rect(-225, 1110, 450, 860))
        pygame.draw.rect(deck, (7, 16, 28, 244), runway, border_radius=8)
        pygame.draw.rect(deck, (58, 128, 158), runway, 2, border_radius=8)
        for ry in range(1170, 1850, 78):
            pygame.draw.lines(deck, (74, 206, 228), False,
                              [self._pt_half(-56, ry), self._pt_half(0, ry + 28), self._pt_half(56, ry)], 2)
        for sign in (-1, 1):
            pad = self._pt_half(sign * 370, 1380)
            pygame.draw.circle(deck, (16, 34, 54), pad, 36)
            pygame.draw.circle(deck, (80, 144, 174), pad, 36, 2)
            pygame.draw.circle(deck, (218, 178, 84), pad, 17, 1)
            x_rail = self._pt_half(sign * 278, 0)[0]
            y_top = self._pt_half(0, 1130)[1]
            y_bot = self._pt_half(0, 1930)[1]
            pygame.draw.line(deck, (92, 114, 132), (x_rail, y_top), (x_rail, y_bot), 3)
            for ty in range(y_top, y_bot, 18):
                pygame.draw.line(deck, (56, 74, 92), (x_rail - 5, ty), (x_rail + 5, ty), 1)

        for sx in range(-160, 165, 24):
            pygame.draw.line(deck, (205, 165, 58), self._pt_half(sx, 1068), self._pt_half(sx + 10, 1092), 2)

        outline = self.wall_mask.outline(every=6)
        if len(outline) >= 3:
            pygame.draw.lines(deck, (92, 164, 198), True, outline, 2)
        return deck

    def ensure(self, *_):
        return

    def update(self, elapsed, *_args, **_kwargs):
        self.time = elapsed
        drift = stream_offset(elapsed) * .3
        self.satellites = []
        for index, (home, angle, scale) in enumerate(self.satellite_homes):
            point = home + V(math.sin(elapsed * .28 + index) * 38, math.cos(elapsed * .22 + index) * 32) + drift * 0.05
            point.x = max(-960, min(960, point.x))
            point.y = max(1160, min(2040, point.y))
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
        if any(junk.hp > 0 and (pos - junk.pos).length_squared() < (radius + junk.radius) ** 2 for junk in getattr(self, "junk", ())):
            return True
        if (pos.x < self.bounds.left + radius or pos.x > self.bounds.right - radius
                or pos.y < self.bounds.top + radius or pos.y > self.bounds.bottom - radius):
            return True
        hr, hmask = self.circle_mask(max(1, math.ceil(radius / self.wall_scale)))
        hx = round((pos.x - self.bounds.left) / self.wall_scale) - hr
        hy = round((pos.y - self.bounds.top) / self.wall_scale) - hr
        if self.wall_mask.overlap(hmask, (hx, hy)) is not None:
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

    def draw_radar(self, surface, player, game=None, ui_scale=1.0):
        w_box = max(124, round(182 * ui_scale))
        h_box = max(102, round(152 * ui_scale))
        margin_r = round(20 * ui_scale)
        margin_b = round(68 * ui_scale)
        frame = pygame.Rect(surface.get_width() - w_box - margin_r, surface.get_height() - h_box - margin_b, w_box, h_box)
        layer = pygame.Surface(frame.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (4, 12, 24, 165), layer.get_rect())
        pygame.draw.rect(layer, (56, 98, 122, 200), layer.get_rect(), 1)
        scale = min((w_box - 12) / self.bounds.width, (h_box - 12) / self.bounds.height)

        def to_r(rect):
            p1 = V(frame.size) / 2 + (V(rect.topleft) - V(self.bounds.center)) * scale
            return pygame.Rect(round(p1.x), round(p1.y), max(2, round(rect.width * scale)), max(2, round(rect.height * scale)))

        def point(position):
            return V(frame.size) / 2 + (V(position) - V(self.bounds.center)) * scale

        pygame.draw.rect(layer, (18, 42, 62, 165), to_r(pygame.Rect(-560, 1080, 1120, 940)))
        for corr in self.CORRIDORS:
            pygame.draw.rect(layer, (34, 70, 94, 210), to_r(corr))
        for room in self.ROOMS:
            rr = to_r(room)
            pygame.draw.rect(layer, (24, 52, 74, 225), rr)
            pygame.draw.rect(layer, (76, 134, 164, 230), rr, 1)

        center = point(self.DOCK)
        pygame.draw.circle(layer, (82, 122, 146), (round(center.x), round(center.y)), max(4, round(self.STATION_SIZE * scale * .42)), 2)
        for v in self.vendors:
            p = point(v["pos"])
            col = (96, 242, 168) if v["kind"] == "merchant" else (255, 197, 107)
            pygame.draw.rect(layer, col, (round(p.x - 2), round(p.y - 2), 5, 5))
        ep = point(self.ENTRANCE)
        pygame.draw.circle(layer, (106, 242, 178), (round(ep.x), round(ep.y)), 3)
        gp = point(self.GATE)
        pygame.draw.circle(layer, (100, 232, 255), (round(gp.x), round(gp.y)), 4)
        if game is not None and getattr(game, "police_active", False):
            police_pt = point(game.police_pos)
            police_pt = V(max(4, min(frame.width - 4, police_pt.x)),
                          max(4, min(frame.height - 4, police_pt.y)))
            siren = (255, 65, 86) if int(game.police_age * 8) % 2 == 0 else (80, 163, 255)
            pygame.draw.circle(layer, siren, (round(police_pt.x), round(police_pt.y)), 4)
        pp = point(player)
        pygame.draw.circle(layer, (255, 255, 240), (round(pp.x), round(pp.y)), 3)
        surface.blit(layer, frame)

    def draw_merchant(self, surface, point, index):
        p = V(point)
        if index == 3:
            from game.rendering.merchant_art import draw_freighter
            draw_freighter(surface, p, self.time)
            return
        colors = ((255, 196, 100), (181, 137, 255), (97, 215, 237))
        color = colors[index % 3]
        dark = tuple(c // 5 for c in color)
        mid = tuple(min(160, c // 3 + 13) for c in color)
        hull = [p + V(x, y) for x, y in ((0, -66), (28, -35), (42, 18), (26, 55),
                                        (-26, 55), (-42, 18), (-28, -35))]
        draw_exhaust(surface, p, V(0, -1), color, rear=56, lateral=22, length=16, width=3)
        for sign in (-1, 1):
            wing = [p + V(sign * (x + (13 if index == 1 and sign < 0 else 0)), y)
                    for x, y in ((29, -32), (77, -8), (92, 43), (34, 29))]
            pygame.draw.polygon(surface, mid, wing)
            inner = [p + (pt_v - p) * .86 for pt_v in wing]
            pygame.draw.polygon(surface, dark, inner)
            pygame.draw.polygon(surface, color, wing, 2)
            for row in range(3):
                cargo = pygame.Rect(p.x + sign * 58 - 11, p.y - 15 + row * 17, 23, 13)
                pygame.draw.rect(surface, (39, 58, 75), cargo, border_radius=3)
                pygame.draw.rect(surface, color, cargo, 1, border_radius=3)
                pygame.draw.line(surface, (195, 220, 235), cargo.topleft, cargo.topright, 1)
        pygame.draw.polygon(surface, mid, hull)
        pygame.draw.polygon(surface, dark, [p + (pt_v - p) * .80 for pt_v in hull])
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
        surface.fill((3, 7, 16))
        for sx, sy, radius, brightness in self.stars:
            p = ((sx - camera.x * .12) % width, (sy - camera.y * .12) % height)
            pygame.draw.circle(surface, (brightness, brightness + 17, min(255, brightness + 32)), p, radius)

        max_tx = math.ceil(self.bounds.width / 256)
        max_ty = math.ceil(self.bounds.height / 256)
        first = V(camera) - V(self.bounds.topleft)
        for ty in range(max(0, math.floor(first.y / 256)), min(max_ty, math.floor((first.y + height) / 256) + 1)):
            for tx in range(max(0, math.floor(first.x / 256)), min(max_tx, math.floor((first.x + width) / 256) + 1)):
                key = (tx, ty)
                if key not in self.deck_tiles:
                    tile = pygame.Surface((128, 128), pygame.SRCALPHA)
                    tile.blit(self.deck, (-tx * 128, -ty * 128))
                    self.deck_tiles[key] = pygame.transform.scale(tile, (256, 256))
                    while len(self.deck_tiles) > 64:
                        self.deck_tiles.popitem(last=False)
                self.deck_tiles.move_to_end(key)
                surface.blit(self.deck_tiles[key], V(self.bounds.topleft) + V(tx * 256, ty * 256) - camera)

        visible = surface.get_rect().inflate(320, 320)

        for pos, rad, col in self.TURBINES:
            p = pos - camera
            if not visible.collidepoint(p):
                continue
            cx, cy = round(p.x), round(p.y)
            pygame.draw.circle(surface, (6, 13, 22), (cx, cy), rad)
            pygame.draw.circle(surface, (48, 76, 98), (cx, cy), rad, 2)
            for blade in range(6):
                ang = elapsed * 1.8 + blade * math.tau / 6
                b_end = p + V(math.cos(ang), math.sin(ang)) * (rad - 4)
                pygame.draw.line(surface, (36, 62, 82), (cx, cy), (round(b_end.x), round(b_end.y)), 4)
            pygame.draw.circle(surface, col, (cx, cy), 6)
            pygame.draw.circle(surface, (220, 248, 255), (cx, cy), 2)

        pulse_t = (elapsed * 0.45) % 1.0
        for a, b, col in (
            (V(-1540, 0), V(-880, 0), (255, 198, 92)),
            (V(880, 0), V(1540, 0), (182, 138, 255)),
            (V(0, -780), V(0, -1400), (92, 232, 248)),
        ):
            pp = a.lerp(b, pulse_t) - camera
            if visible.collidepoint(pp):
                draw_neon_halo(surface, pp, col, 22, 115)
                pygame.draw.circle(surface, (240, 252, 255), (round(pp.x), round(pp.y)), 3)

        for pos, title, subtitle, color in self.ZONES:
            p = pos - camera
            if visible.collidepoint(p):
                label(surface, title, p, color, 16)
                label(surface, subtitle, p + V(0, 19), (132, 162, 190), 11)

        for point, angle, scale in self.satellites:
            if visible.collidepoint(point - camera):
                draw_satellite(surface, point - camera, angle, scale)

        ART.draw(surface, "station", -camera, self.STATION_SIZE)
        approach = self.ENTRANCE - camera
        for row in range(4):
            p = approach + V(0, 22 + row * 18)
            pygame.draw.lines(surface, (79, 170, 157), False, [p + V(-12, 5), p, p + V(12, 5)], 2)

        for vendor in self.vendors:
            if visible.collidepoint(vendor["pos"] - camera):
                self.draw_merchant(surface, vendor["pos"] - camera, vendor["style"])

        gate = self.GATE - camera
        if visible.collidepoint(gate):
            draw_neon_halo(surface, gate, (85, 225, 255), 115, 135)
            for sign in (-1, 1):
                ART.draw(surface, "relay", gate + V(sign * 88, 0), 68, angle=sign * 90)
            pulse = 1.0 + 0.05 * math.sin(elapsed * 4.5)
            pygame.draw.ellipse(surface, (16, 56, 78), (gate.x - 78 * pulse, gate.y - 38 * pulse, 156 * pulse, 76 * pulse))
            pygame.draw.ellipse(surface, (89, 227, 244), (gate.x - 76 * pulse, gate.y - 36 * pulse, 152 * pulse, 72 * pulse), 3)
            pygame.draw.ellipse(surface, (208, 248, 255), (gate.x - 64 * pulse, gate.y - 28 * pulse, 128 * pulse, 56 * pulse), 2)
            for idx in range(6):
                ang = elapsed * 2.2 + idx * math.tau / 6
                orbit_p = gate + V(math.cos(ang) * 60, math.sin(ang) * 24)
                pygame.draw.circle(surface, (185, 248, 255), (round(orbit_p.x), round(orbit_p.y)), 3)

        for junk in self.junk:
            if junk.hp > 0 and visible.collidepoint(junk.pos - camera):
                junk.draw(surface, camera)
