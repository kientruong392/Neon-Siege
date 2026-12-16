"""Bounded chapter hazards with safe openings; never replaces persistent props."""
import math
import random
import pygame
from game.systems.hostile_ai import zone, beam
from game.entities.content import label

V = pygame.Vector2


class ChapterEnvironment:
    def __init__(self, spec, age=0):
        self.spec = spec
        self.clock = 14.0 if spec.number == 16 else 22.0
        self.cycle = int(age // 28)
        self.portal_lock = 0.0
        self.safe = None
        self.safe_life = 0.0
        self.clouds = []
        self.storm_timer = 0.0
        self.storm_duration = 1.0
        self.storm_kind = ""
        self.storm_axis = V(1, 0)
        self.storm_burn_tick = 0.0
        self.meteors = []
        self.meteor_spawn_clock = 0.0
        self.meteor_remaining = 0
        self.super_bh = None

    @property
    def storm_active(self):
        return self.storm_timer > 0 and (self.storm_duration - self.storm_timer) >= 1.1

    @property
    def radar_jammed(self):
        return self.spec.chapter == 2 and self.storm_timer > 0

    @property
    def hud_glitched(self):
        return self.spec.chapter == 2 and self.storm_timer > 0

    def update(self, dt, game):
        if self.spec.bonus or game.stage_cleared:
            self.storm_timer = 0.0
            self.storm_burn_tick = 0.0
            self.meteors.clear()
            self.meteor_remaining = 0
            self.super_bh = None
            return
        game.radiation_time = max(0, game.radiation_time - dt)
        game.jam_time = max(0, game.jam_time - dt)
        self.portal_lock = max(0, self.portal_lock - dt)
        self.safe_life = max(0, self.safe_life - dt)
        self.storm_timer = max(0, self.storm_timer - dt)
        self.clock -= dt
        if self.clock <= 0:
            self.cycle += 1
            self.emit_event(game)
            intensity = {"ambient": 1.35, "active": 1.05, "gauntlet": .78, "surge": .9, "crosswind": .95}[self.spec.environment]
            self.clock = max(24.0, (36.0 - self.spec.number * .32) * intensity)
        if self.storm_active and game.mode == "playing":
            self.apply_storm_effects(dt, game)
        else:
            self.storm_burn_tick = 0.0
        self.update_meteors(dt, game)
        self.update_super_blackhole(dt, game)
        self.apply_fields(dt, game)

    def apply_storm_effects(self, dt, game):
        kind = self.storm_kind
        if kind == "orbital":
            game.energy = max(0.0, game.energy - 4.0 * dt)
        elif kind == "solar_flare":
            sheltered = self.safe is not None and self.safe_life > 0 and (game.player - self.safe).length_squared() <= 92 ** 2
            if not sheltered:
                self.storm_burn_tick += dt
                if self.storm_burn_tick >= 0.85:
                    self.storm_burn_tick -= 0.85
                    from game.systems.status_effects import apply_player_burn
                    apply_player_burn(game, 2.0)
                    if game.hurt_player(12):
                        game.combat_text(game.player - V(0, 26), "SOLAR BURN", (255, 130, 68))
            else:
                self.storm_burn_tick = 0.0

    def _spawn_meteor(self, game):
        rng = random.Random(self.cycle * 997 + self.meteor_remaining * 131 + round(game.elapsed * 10))
        view_w, view_h = game.world_view_size()
        axis = self.storm_axis.normalize() if self.storm_axis.length_squared() else V(-1, 0)
        side = axis.rotate(90)
        span = max(view_w, view_h) * 0.56
        lat = rng.uniform(-span * 0.72, span * 0.72)
        origin = game.player - axis * (span + 120) + side * lat
        speed = rng.uniform(470, 620)
        radius = rng.randint(21, 33)
        self.meteors.append({
            "pos": origin,
            "origin": origin.copy(),
            "dir": axis.copy(),
            "speed": speed,
            "radius": radius,
            "warn": 0.65,
            "life": 3.4,
            "angle": rng.uniform(0, 360),
            "spin": rng.choice((-1, 1)) * rng.uniform(85, 160),
            "trail": [],
        })

    def update_meteors(self, dt, game):
        if self.meteor_remaining > 0 and self.storm_kind == "meteor" and self.storm_timer > 0.6:
            self.meteor_spawn_clock -= dt
            if self.meteor_spawn_clock <= 0:
                self._spawn_meteor(game)
                self.meteor_remaining -= 1
                self.meteor_spawn_clock = 0.48
        alive = []
        for m in self.meteors:
            if m["warn"] > 0:
                m["warn"] = max(0.0, m["warn"] - dt)
                alive.append(m)
                continue
            m["life"] -= dt
            m["angle"] += m["spin"] * dt
            m["trail"].append(m["pos"].copy())
            if len(m["trail"]) > 9:
                m["trail"].pop(0)
            m["pos"] += m["dir"] * (m["speed"] * dt)
            if game.mode == "playing" and (m["pos"] - game.player).length_squared() < (m["radius"] + game.player_radius - 3) ** 2:
                from game.systems.status_effects import apply_player_burn
                apply_player_burn(game, 2.0)
                if game.hurt_player(28):
                    game.combat_text(game.player - V(0, 26), "METEOR IMPACT", (255, 175, 86))
                game.burst(m["pos"], (255, 165, 76), 24, 1.1)
                game.combat_rings.append([m["pos"].copy(), m["radius"] * 2.5, 0.34, (255, 160, 72)])
                game.audio.play("explosion")
                continue
            if m["life"] > 0:
                alive.append(m)
        self.meteors = alive

    def update_super_blackhole(self, dt, game):
        bh = self.super_bh
        if bh is None:
            return
        bh["age"] += dt
        if bh["age"] >= bh["warn"] + bh["duration"]:
            game.burst(bh["pos"], (185, 115, 255), 32, 1.4)
            self.super_bh = None
            return
        if bh["age"] < bh["warn"] or game.mode != "playing":
            return
        # Black hole pulls ONLY the player (never enemies).
        pos = bh["pos"]
        p_off = game.player - pos
        p_dist = p_off.length()
        if p_dist < bh["core"] + game.player_radius:
            if game.hurt_player(32):
                game.combat_text(game.player - V(0, 28), "EVENT HORIZON", (210, 130, 255))
            if p_dist > 0.1:
                game.player = game.arena.move(game.player, (p_off / p_dist) * 48, game.player_radius)

    def super_blackhole_force(self, position):
        bh = self.super_bh
        if bh is None or bh["age"] < bh["warn"]:
            return V()
        offset = bh["pos"] - position
        dist = offset.length()
        reach = bh["radius"]
        if 1 < dist < reach:
            # Spiral vortex: pulls inward AND swirls tangentially like a real accretion vortex.
            rad = offset / dist
            swirl = V(-rad.y, rad.x)
            strength = 295 * (0.48 + 0.52 * (1 - dist / reach))
            return (rad * 0.64 + swirl * 0.77) * strength
        return V()

    def in_super_blackhole(self, position):
        bh = self.super_bh
        if bh is None or bh["age"] < bh["warn"]:
            return False
        return (bh["pos"] - position).length_squared() < bh["radius"] ** 2

    def emit_event(self, game):
        chapter = self.spec.chapter
        color = game.arena.theme["color"]
        center = game.player.copy()
        axis = V(1, 0).rotate(self.cycle * 71)
        self.storm_axis = axis
        if chapter == 0:
            self.storm_kind = "orbital"
            self.storm_duration = self.storm_timer = 5.2
            if self.cycle % 2:
                for sign in (-1, 1):
                    point = center + axis.rotate(90) * sign * 180
                    zone(game, point, 72, 1.3, 1.0, color=color)
                game.notice("ORBITAL SURGE: FIRE RATE REDUCED, ENERGY DRAINING")
            else:
                origin = center - axis * 360
                beam(game, origin, axis, color, 720, 13, 1.4)
                game.notice("ORBITAL GRID LOCK: WEAPONS DISRUPTED")
        elif chapter == 1:
            self.storm_kind = "meteor"
            self.storm_duration = self.storm_timer = 5.8
            # Choose one consistent sweeping direction from a screen side.
            side_angles = (172, 192, -12, 14, 155, -25)
            self.storm_axis = V(1, 0).rotate(side_angles[self.cycle % len(side_angles)])
            self.meteor_remaining = 9
            self.meteor_spawn_clock = 0.25
            # Emit incoming corridor telegraph along the meteor flank.
            side_v = self.storm_axis.rotate(90)
            for lane in (-1, 1):
                origin = center - self.storm_axis * 480 + side_v * (lane * 150)
                zone(game, origin, 16, 1.15, 0.25, origin + self.storm_axis * 960, color, "emp")
            game.notice("METEOR SHOWER: INCOMING ASTEROIDS FROM FLANK")
        elif chapter == 2:
            self.storm_kind = "plasma_storm"
            self.storm_duration = self.storm_timer = 6.8
            if self.cycle % 2:
                points = [center + V(240, 0).rotate(self.cycle * 30 + i * 120) for i in range(3)]
                for a, b in zip(points, points[1:]):
                    beam(game, a, b - a, color, (b - a).length(), 17, 1.4)
                game.notice("PLASMA STORM: HEAVY STATIC & HUD INTERFERENCE")
            else:
                for sign in (-1, 1):
                    zone(game, center + axis * sign * 170, 85, 1.35, .65, color=color)
                self.clouds = [(center + axis.rotate(90) * sign * 130, 165) for sign in (-1, 1)]
                game.notice("PLASMA STORM: SEVERE VISIBILITY & SENSOR DISTORTION")
        elif chapter == 3:
            self.storm_kind = "solar_flare"
            self.storm_duration = self.storm_timer = 5.8
            self.storm_burn_tick = 0.0
            self.safe = center + axis * 95
            self.safe_life = 5.8
            if self.cycle % 2:
                for i in range(4):
                    zone(game, self.safe + V(240, 0).rotate(i * 90), 130, 1.5, 2.4, color=color, kind="heat")
                zone(game, center - axis * 180, 80, 1.5, 2.2, color=color, kind="radiation")
                game.notice("SOLAR HEAT WAVE: TAKE COVER IN BLUE SHELTER")
            else:
                beam(game, center - axis * 430 + axis.rotate(90) * 160, axis, color, 860, 27, 1.6, kind="heat")
                zone(game, center - axis * 250, 410, 1.4, 2.1, color=color, kind="shockwave")
                game.notice("SOLAR FLARE: THERMAL BURN OUTSIDE BLUE SHELTER")
        else:
            self.storm_kind = "void_warp"
            self.storm_duration = self.storm_timer = 7.0
            self.super_bh = {
                "pos": center.copy(),
                "age": 0.0,
                "warn": 1.5,
                "duration": 5.5,
                "radius": 540,
                "core": 46,
            }
            if self.cycle % 2 == 0:
                a = game.arena.clear_position(center - axis * 280, 45)
                b = game.arena.clear_position(center + axis * 320, 45)
                zone(game, a, 42, 1.3, 5.2, b, color, "portal")
            game.notice("SUPER BLACK HOLE FORMING: BOOST TO ESCAPE THE SINGULARITY")

    @staticmethod
    def in_blackhole(position, fields):
        for field in fields:
            if field.active and field.kind == "blackhole":
                if (field.pos - position).length_squared() < field.radius ** 2:
                    return True
        return False

    def in_any_blackhole(self, position, fields):
        return self.in_super_blackhole(position) or self.in_blackhole(position, fields)

    @staticmethod
    def field_force(position, fields):
        force = V()
        for field in fields:
            if not field.active or field.kind not in ("blackhole", "repulsor"):
                continue
            offset = field.pos - position
            distance = offset.length()
            if 1 < distance < field.radius:
                if field.kind == "blackhole":
                    strength = 255 * (0.48 + 0.52 * (1 - distance / field.radius))
                    force += offset / distance * strength
                else:
                    force += offset / distance * (-180) * (1 - distance / field.radius)
        if force.length_squared() > 290 ** 2:
            force.scale_to_length(290)
        return force

    def total_force(self, position, fields):
        force = self.field_force(position, fields) + self.super_blackhole_force(position)
        if force.length_squared() > 310 ** 2:
            force.scale_to_length(310)
        return force

    def apply_fields(self, dt, game):
        fields = game.danger_zones
        # Black holes pull only the player (not enemies); repulsors still push enemies if active.
        repulsors = [f for f in fields if f.active and f.kind == "repulsor"]
        if repulsors:
            for actor in game.enemies + ([game.boss] if game.boss and game.boss.hp > 0 else []):
                actor.pos = game.arena.move(actor.pos, self.field_force(actor.pos, repulsors) * dt, actor.radius)
        for field in fields:
            if not field.active:
                continue
            delta = game.player - field.pos
            if field.kind == "portal" and field.end is not None and self.portal_lock <= 0:
                for source, destination in ((field.pos, field.end), (field.end, field.pos)):
                    if (game.player - source).length_squared() < 34 ** 2:
                        game.player = game.arena.clear_position(destination + V(70, 0), game.player_radius)
                        game.invincible = max(game.invincible, .8)
                        self.portal_lock = 1.5
                        game.burst(game.player, field.color, 20, .7)
                        break
            elif field.kind == "emp" and delta.length_squared() < field.radius ** 2 and field.end is None:
                if game.jam_time <= 0:
                    game.combat_text(game.player, "EMP INTERFERENCE", field.color)
                game.jam_time = max(game.jam_time, .3)
            elif field.kind == "radiation" and field.hits(game.player, game.player_radius):
                self.radiate(game)
            elif field.kind == "shockwave" and field.hits(game.player, game.player_radius) and delta.length_squared():
                game.player = game.arena.move(game.player, delta.normalize() * 100 * dt, game.player_radius)

    @staticmethod
    def radiate(game):
        if game.radiation_time <= 0:
            game.combat_text(game.player, "RADIATION (4s)", (255, 164, 92))
        game.radiation_time = max(game.radiation_time, 4.0)

    def draw(self, surface, camera, age):
        if self.spec.chapter == 2 and self.clouds:
            for point, radius in self.clouds:
                center = point - camera + V(math.sin(age * .3) * 25, math.cos(age * .4) * 18)
                if not surface.get_rect().inflate(radius * 2, radius * 2).collidepoint(center):
                    continue
                cloud = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
                for ring in range(6, 0, -1):
                    pygame.draw.circle(cloud, (35, 96, 55, 24), (radius, radius), round(radius * ring / 6))
                surface.blit(cloud, center - V(radius))
        if self.safe is not None and self.safe_life > 0:
            point = self.safe - camera
            pygame.draw.circle(surface, (95, 219, 255), point, 88, 2)
            for angle in range(0, 360, 90):
                p = point + V(92, 0).rotate(angle + age * 25)
                pygame.draw.circle(surface, (192, 248, 255), p, 3)
            label(surface, "SAFE SHELTER", point + V(0, -104), (140, 226, 255), 11)
        # Draw Chapter 2 sweeping meteors & trajectory telegraphs.
        view = surface.get_rect().inflate(240, 240)
        for m in self.meteors:
            if m["warn"] > 0:
                a = m["origin"] - camera
                b = m["origin"] + m["dir"] * 1800 - camera
                pygame.draw.line(surface, (255, 120, 56), a, b, 2)
                pygame.draw.line(surface, (255, 218, 130), a, b, 1)
                continue
            p = m["pos"] - camera
            if not view.collidepoint(p):
                continue
            r = m["radius"]
            if m["trail"]:
                pts = [pt - camera for pt in m["trail"]] + [p]
                for idx in range(len(pts) - 1):
                    frac = (idx + 1) / len(pts)
                    pygame.draw.line(surface, (255, round(95 + 115 * frac), 45), pts[idx], pts[idx + 1], max(2, round(r * 1.15 * frac)))
            # Fiery jagged rock polygon
            verts = [p + V(r * (0.82 + 0.24 * ((i * 5) % 3) / 2), 0).rotate(m["angle"] + i * 45) for i in range(8)]
            pygame.draw.polygon(surface, (118, 48, 24), verts)
            pygame.draw.polygon(surface, (255, 168, 78), verts, 3)
            pygame.draw.circle(surface, (255, 228, 150), (round(p.x), round(p.y)), max(4, r // 3))
        # Draw Chapter 5 Super Black Hole.
        bh = self.super_bh
        if bh is not None:
            p = bh["pos"] - camera
            reach = bh["radius"]
            if bh["age"] < bh["warn"]:
                frac = bh["age"] / max(0.01, bh["warn"])
                r_warn = max(24, round(reach * (1.0 - 0.72 * frac)))
                pygame.draw.circle(surface, (195, 110, 255), (round(p.x), round(p.y)), r_warn, 3)
                pygame.draw.circle(surface, (255, 155, 255), (round(p.x), round(p.y)), bh["core"], 2)
                label(surface, "SUPER BLACK HOLE FORMING", p + V(0, -bh["core"] - 22), (235, 165, 255), 14)
            else:
                active_t = bh["age"] - bh["warn"]
                fade = min(1.0, active_t / 0.35) * min(1.0, (bh["duration"] - active_t) / 0.55)
                # Outer gravitational pull boundary + swirling inward lensing rings
                for ring_i in range(5):
                    prog = 1.0 - ((active_t * 0.75 + ring_i * 0.2) % 1.0)
                    rr = max(bh["core"] + 12, round(reach * prog))
                    col = (round(140 * fade), round(72 * fade), round(225 * fade))
                    pygame.draw.circle(surface, col, (round(p.x), round(p.y)), rr, 2 if ring_i % 2 == 0 else 1)
                pygame.draw.circle(surface, (150, 82, 235), (round(p.x), round(p.y)), reach, 2)
                # Glowing accretion disk
                for disk_r, col in ((132, (98, 42, 165)), (106, (148, 72, 225)), (80, (205, 128, 255)), (58, (245, 200, 255))):
                    pygame.draw.circle(surface, col, (round(p.x), round(p.y)), round(disk_r * (0.88 + 0.12 * fade)), 4)
                # Swirling logarithmic vortex spiral arms matching tangential pull
                for arm in range(8):
                    base_ang = arm * 45 + active_t * 145
                    arm_pts = []
                    for step in range(11):
                        dist = bh["core"] + 6 + step * 34
                        ang = base_ang - step * 18
                        arm_pts.append(p + V(dist, 0).rotate(ang))
                    pygame.draw.lines(surface, (195, 125, 255) if arm % 2 == 0 else (142, 86, 224), False, arm_pts, 2 if arm % 2 == 0 else 1)
                # Pitch-black Event Horizon Core
                pygame.draw.circle(surface, (4, 2, 10), (round(p.x), round(p.y)), bh["core"])
                pygame.draw.circle(surface, (235, 175, 255), (round(p.x), round(p.y)), bh["core"], 3)
                label(surface, "SINGULARITY: ESCAPE!", p + V(0, -bh["core"] - 22), (245, 165, 255), 13)

    def draw_screen_overlay(self, surface, age):
        """Full-screen chapter environmental phenomenon overlay."""
        if self.storm_timer <= 0 or not self.storm_kind:
            return
        w, h = surface.get_size()
        fade_in = min(1.0, (self.storm_duration - self.storm_timer) / 0.55)
        fade_out = min(1.0, self.storm_timer / 0.7)
        intensity = max(0.0, min(1.0, fade_in * fade_out))
        if intensity <= 0.01:
            return
        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        kind = self.storm_kind
        if kind == "plasma_storm":
            # Chapter 3: Heavy blinding emerald plasma fog + intense TV static & glitch tearing.
            layer.fill((8, 38, 20, round(188 * intensity)))
            cx, cy = w // 2, h // 2
            for idx in range(11):
                sx = (cx + math.cos(age * (1.1 + idx * 0.21) + idx * 1.4) * w * 0.42)
                sy = (cy + math.sin(age * (0.9 + idx * 0.17) + idx * 2.3) * h * 0.40)
                rad = round(min(w, h) * (0.26 + (idx % 3) * 0.13))
                pygame.draw.circle(layer, (30, 148, 80, round(68 * intensity)), (round(sx), round(sy)), rad)
            # Dense border fog
            pygame.draw.rect(layer, (5, 28, 14, round(225 * intensity)), (0, 0, w, h), max(42, min(w, h) // 7))
            # High-frequency screen interference scanlines + horizontal glitch bars
            rng = random.Random(int(age * 30))
            for y in range(0, h, 5):
                if rng.random() < 0.42:
                    a = round(rng.randint(35, 125) * intensity)
                    pygame.draw.line(layer, (115, 255, 168, a), (0, y), (w, y), 1)
            for _ in range(28):
                gx = rng.randint(0, max(1, w - 80))
                gy = rng.randint(0, max(1, h - 12))
                gw = rng.randint(40, max(60, w // 3))
                gh = rng.randint(2, 8)
                col = (145, 255, 185, round(rng.randint(85, 185) * intensity)) if rng.random() < 0.7 else (225, 255, 235, round(160 * intensity))
                pygame.draw.rect(layer, col, (gx, gy, gw, gh))
            # Frequent bright plasma arcs across viewport
            if int(age * 14) % 2 == 0:
                bx = rng.randint(60, max(61, w - 60))
                pts = [(bx, 0)]
                for step in range(1, 8):
                    px = bx + round(math.sin(age * 23 + step * 2.9) * 72)
                    py = round(h * step / 7)
                    pts.append((px, py))
                pygame.draw.lines(layer, (140, 255, 188, round(225 * intensity)), False, pts, 4)
                pygame.draw.lines(layer, (235, 255, 245, round(245 * intensity)), False, pts, 1)
        elif kind == "orbital":
            # Ch 1: Orbital grid surge — dim power flicker + sweeping cyan targeting scanlines.
            flicker = 0.75 + 0.25 * math.sin(age * 24)
            layer.fill((4, 16, 30, round(72 * intensity * flicker)))
            scan_y = int((age * 260) % h)
            pygame.draw.line(layer, (82, 224, 255, round(130 * intensity)), (0, scan_y), (w, scan_y), 3)
            pygame.draw.line(layer, (82, 224, 255, round(55 * intensity)), (0, (scan_y + h // 2) % h), (w, (scan_y + h // 2) % h), 1)
            pygame.draw.rect(layer, (60, 195, 255, round(110 * intensity)), (0, 0, w, h), 10)
        elif kind == "meteor":
            # Ch 2: Amber dust haze + fiery side glow indicating incoming meteor direction.
            layer.fill((46, 20, 6, round(68 * intensity)))
            axis = self.storm_axis if self.storm_axis.length_squared() else V(-1, 0)
            side = axis.rotate(90)
            center = V(w / 2, h / 2)
            for i in range(22):
                prog = ((i * 0.137 + age * (1.25 + (i % 5) * 0.22)) % 1.0 - 0.5) * max(w, h) * 1.4
                lat = (((i * 73) % 100) / 100.0 - 0.5) * max(w, h) * 1.1
                p = center + axis * prog + side * lat
                q = p - axis * (42 + (i % 4) * 20)
                pygame.draw.line(layer, (255, 185, 98, round(125 * intensity)), p, q, 2)
            pygame.draw.rect(layer, (235, 130, 48, round(92 * intensity)), (0, 0, w, h), 12)
        elif kind == "solar_flare":
            # Ch 4: Supernova thermal flare — blazing amber-red glare & heat wave shimmer.
            pulse = 0.8 + 0.2 * math.sin(age * 10)
            layer.fill((120, 36, 10, round(92 * intensity * pulse)))
            for band in range(6):
                by = int((band * h / 6 + age * 140) % h)
                pygame.draw.rect(layer, (255, 145, 62, round(38 * intensity)), (0, by, w, 16))
            pygame.draw.rect(layer, (255, 92, 48, round(140 * intensity * pulse)), (0, 0, w, h), 18)
        elif kind == "void_warp":
            # Ch 5: Deep cosmic gravity distortion vignette around the super black hole.
            layer.fill((20, 6, 40, round(98 * intensity)))
            cx, cy = w // 2, h // 2
            max_r = round(math.hypot(cx, cy))
            for idx in range(5):
                frac = 1.0 - ((age * 0.72 + idx * 0.20) % 1.0)
                rad = max(24, round(max_r * frac))
                pygame.draw.circle(layer, (182, 106, 255, round(105 * intensity * frac)), (cx, cy), rad, 2)
            pygame.draw.rect(layer, (142, 68, 232, round(140 * intensity)), (0, 0, w, h), 18)
        surface.blit(layer, (0, 0))
