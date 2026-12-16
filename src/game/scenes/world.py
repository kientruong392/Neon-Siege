"""Deterministic, bounded-memory streaming terrain in unbounded world coordinates."""
import math
import random
from collections import OrderedDict
import pygame
from game.entities.campaign import CHAPTERS, circle_rect
from game.entities.loot import SupplyCrate, RESPAWN_SECONDS
from game.rendering.terrain_art import (float_offset, stream_offset, stable_seed, make_space_tile, planet_sprite,
                         draw_near_stars, draw_midground_parallax, make_debris_sprite, draw_space_field, terrain_tint)

Vec = pygame.Vector2
CHUNK_SIZE = 512
CACHE_RADIUS = 2
DRIFT_MARGIN = 128


class FloatState:
    def __init__(self, target, seed, amplitude):
        self.target = target
        self.anchor = target.copy()
        self.seed = seed
        self.amplitude = amplitude
        self.sprite = None
        self.pos = Vec(target.center) if isinstance(target, pygame.Rect) else Vec(target)

    def apply(self, elapsed, flow):
        offset = flow + float_offset(self.seed, elapsed, self.amplitude)
        if isinstance(self.target, pygame.Rect):
            self.pos.update(Vec(self.anchor.center) + offset)
            self.target.center = round(self.pos.x), round(self.pos.y)
        else:
            self.pos.update(self.anchor + offset)
            self.target.update(self.pos)


class StreamingWorld:
    def __init__(self, spec, seed=1, origin=(0, 0), prop_changes=None, elapsed=0, motion_age=None):
        self.spec = spec
        self.theme = CHAPTERS[spec.chapter]
        self.seed = seed
        self.origin = Vec(origin)
        self.chunks = {}
        self.prop_chunks = {}
        self.landmarks = {}
        self.sky_cache = OrderedDict()
        self.sky_cache_limit = 12
        self.motion_chunks = {}
        self.bonus_crates = []
        self.terrain_health = {}
        self.prop_changes = {record["key"]: dict(record) for record in (prop_changes or [])}
        self.time = elapsed
        # Absolute time is for supply respawn; level age drives deterministic drift.
        self.motion_age = elapsed if motion_age is None else motion_age
        self.flow = stream_offset(self.motion_age)
        self.next_cleanup = elapsed
        self.center = None
        self.cache_radius = (CACHE_RADIUS, CACHE_RADIUS)
        self.ensure(self.origin)

    @staticmethod
    def key(position):
        return math.floor(position[0] / CHUNK_SIZE), math.floor(position[1] / CHUNK_SIZE)

    def generate(self, key):
        cx, cy = key
        mixed = (self.seed ^ ((cx * 73856093) & 0xFFFFFFFFFFFFFFFF)
                 ^ ((cy * 19349663) & 0xFFFFFFFFFFFFFFFF) ^ (self.spec.index * 83492791))
        rng = random.Random(mixed)
        obstacles, fields = [], []
        if self.spec.bonus:
            return obstacles, fields
        # A boss gets a clear local arena, while exploration remains unbounded.
        safe_radius = 620 if self.spec.boss else 220
        # Sparse solid terrain (~72% fewer obstacles) with strong size contrast: tiny -> colossal.
        spawn_count = 0
        if rng.random() < 0.48:
            spawn_count = 1
            if rng.random() < 0.14:
                spawn_count = 2
        for slot_idx in range(spawn_count):
            roll = rng.random()
            if slot_idx == 1 or roll < 0.32:
                # Tiny / small debris shard
                base_w, base_h = rng.randint(26, 52), rng.randint(24, 50)
            elif roll < 0.62:
                # Medium asteroid / wreck
                base_w, base_h = rng.randint(68, 114), rng.randint(62, 108)
            elif roll < 0.85:
                # Large chunky formation
                base_w, base_h = rng.randint(135, 198), rng.randint(120, 184)
            else:
                # Colossal monolith (up to ~300px, massive visual landmark)
                base_w, base_h = rng.randint(220, 300), rng.randint(185, 275)
            if rng.random() < 0.5:
                base_w, base_h = base_h, base_w
            pad = max(base_w, base_h) // 2 + 12
            lo = min(220, max(56, pad))
            hi = max(lo + 1, CHUNK_SIZE - lo)
            center = Vec(cx * CHUNK_SIZE + rng.randint(lo, hi), cy * CHUNK_SIZE + rng.randint(lo, hi))
            if (center - self.origin).length_squared() < (safe_radius + pad) ** 2:
                continue
            candidate = pygame.Rect(round(center.x - base_w / 2), round(center.y - base_h / 2), base_w, base_h)
            if any(candidate.inflate(48, 48).colliderect(existing) for existing in obstacles):
                continue
            obstacles.append(candidate)
        if self.spec.chapter and not self.spec.boss:
            if self.spec.chapter == 4:
                # Chapter 5 black holes: rarer (~72% lower density) and slightly larger landmarks.
                if rng.random() < 0.28:
                    center = Vec(cx * CHUNK_SIZE + rng.randint(100, 412), cy * CHUNK_SIZE + rng.randint(100, 412))
                    if (center - self.origin).length_squared() > 280 ** 2:
                        fields.append((center, rng.randint(50, 72), rng.uniform(0, 6)))
            else:
                for _ in range(rng.randint(0, 2)):
                    center = Vec(cx * CHUNK_SIZE + rng.randint(90, 422), cy * CHUNK_SIZE + rng.randint(90, 422))
                    if (center - self.origin).length_squared() > 190 ** 2:
                        fields.append((center, rng.randint(42, 65), rng.uniform(0, 6)))
        return obstacles, fields

    def generate_props(self, key):
        if self.spec.bonus:
            return []
        cx, cy = key
        seed = (self.seed ^ (cx * 73856093) ^ (cy * 19349663) ^ (self.spec.index * 83492791)) & 0xFFFFFFFFFFFFFFFF
        rng = random.Random(seed ^ 0xA51C0DE)
        crates = []
        obstacles = self.chunks[key][0]

        def add(slot, position, kind):
            crate = SupplyCrate(f"{cx}:{cy}:{slot}", position, kind)
            if any(circle_rect(crate.pos, crate.radius + 8, rect) for rect in obstacles):
                return False
            if any((crate.pos - existing.pos).length_squared() < 64 ** 2 for existing in crates):
                return False
            changed = self.prop_changes.get(crate.key)
            if changed and changed["expires"] > self.time:
                crate.hp = changed["hp"]
                crate.push_offset.update(changed.get("offset", (0, 0)))
                crate.push_velocity.update(changed.get("velocity", (0, 0)))
                crate.push_age = changed.get("push_age", 0)
            crates.append(crate)
            return True

        if self.spec.index == 0:
            for slot, offset in enumerate((Vec(135, 60),), 100):
                position = self.origin + offset
                if self.key(position) == key:
                    add(slot, position, "supply" if slot == 100 else "power")
        for slot in range(int(rng.random() < .24)):
            for _ in range(12):
                position = Vec(cx * CHUNK_SIZE + rng.randint(45, 467), cy * CHUNK_SIZE + rng.randint(45, 467))
                distance = (position - self.origin).length_squared()
                if distance < (650 if self.spec.boss else 95) ** 2:
                    continue
                kind = rng.choices(("supply", "power", "armored"), (5, 3, 2), k=1)[0]
                if add(slot, position, kind):
                    break
        return crates

    def update(self, elapsed, player=None, motion_age=None):
        self.time = elapsed
        self.motion_age = elapsed if motion_age is None else motion_age
        self.flow = stream_offset(self.motion_age)
        self.sync_motion()
        if elapsed < self.next_cleanup:
            return
        self.next_cleanup = elapsed + 1
        if player is not None:
            for crates in self.prop_chunks.values():
                for crate in crates:
                    state = self.prop_changes.get(crate.key)
                    if state and state["hp"] <= 0 and state["expires"] <= elapsed and (crate.pos - player).length_squared() < 75 ** 2:
                        state["expires"] = elapsed + 5
        expired = {key for key, state in self.prop_changes.items() if state["expires"] <= elapsed}
        for key in expired:
            del self.prop_changes[key]
        if expired:
            for crates in self.prop_chunks.values():
                for crate in crates:
                    if crate.key in expired:
                        crate.hp = float(crate.max_hp)
                        crate.push_offset.update(0, 0)
                        crate.push_velocity.update(0, 0)
                        crate.push_age = self.motion_age
                        crate.set_time(self.motion_age, self.flow)

    def record_damage(self, crate):
        if getattr(crate, "bonus", False):
            return
        self.prop_changes[crate.key] = dict(key=crate.key, hp=max(0, crate.hp), expires=self.time + RESPAWN_SECONDS,
                                           offset=list(crate.push_offset), velocity=list(crate.push_velocity), push_age=crate.push_age)
        while len(self.prop_changes) > 1024:
            oldest = min(self.prop_changes, key=lambda key: self.prop_changes[key]["expires"])
            del self.prop_changes[oldest]

    def crates_near(self, position, distance=1000):
        x, y = position[0] - self.flow.x, position[1] - self.flow.y
        reach = distance + DRIFT_MARGIN + 160
        left, top = math.floor((x - reach) / CHUNK_SIZE), math.floor((y - reach) / CHUNK_SIZE)
        right, bottom = math.floor((x + reach) / CHUNK_SIZE), math.floor((y + reach) / CHUNK_SIZE)
        return [crate for x in range(left, right + 1) for y in range(top, bottom + 1)
                for crate in self.prop_chunks.get((x, y), ()) if crate.hp > 0
                and (crate.pos - position).length_squared() < (distance + crate.radius) ** 2] + [
                    crate for crate in self.bonus_crates if crate.hp > 0
                    and (crate.pos-position).length_squared() < (distance+crate.radius)**2]

    def damage_terrain(self, position, damage, radius=1):
        if self.spec.chapter != 1:
            return False
        for key, (obstacles, _) in self.chunks.items():
            for rect in obstacles:
                if circle_rect(position, max(1,radius), rect):
                    ident = id(rect)
                    base_hp = max(140.0, (rect.width * rect.height) / 42.0)
                    self.terrain_health[ident] = self.terrain_health.get(ident, base_hp) - damage
                    if self.terrain_health[ident] <= 0:
                        obstacles.remove(rect)
                        self.motion_chunks[key] = [m for m in self.motion_chunks[key] if m.target is not rect]
                        del self.terrain_health[ident]
                        return True
                    return False
        return False

    def ensure(self, position, view_size=None):
        center = self.key(Vec(position) - self.flow)
        radius = self.cache_radius if view_size is None else tuple(
            max(CACHE_RADIUS, math.ceil((size / 2 + DRIFT_MARGIN + 100) / CHUNK_SIZE)) for size in view_size)
        if center == self.center and radius == self.cache_radius:
            return
        self.center = center
        self.cache_radius = radius
        wanted = {(center[0] + dx, center[1] + dy)
                  for dx in range(-radius[0], radius[0] + 1)
                  for dy in range(-radius[1], radius[1] + 1)}
        for key in tuple(self.chunks):
            if key not in wanted:
                for rect in self.chunks[key][0]:
                    self.terrain_health.pop(id(rect), None)
                del self.chunks[key]
                self.prop_chunks.pop(key, None)
                self.motion_chunks.pop(key, None)
                self.landmarks.pop(key, None)
        from game.systems.sector_features import generate_chunk_landmark
        for key in wanted:
            if key not in self.chunks:
                self.chunks[key] = self.generate(key)
                cand = generate_chunk_landmark(self.spec, self.seed, self.origin, *key, CHUNK_SIZE)
                if cand is not None and any(
                        other is not None and (cand["anchor"] - other["anchor"]).length_squared() < 1550 ** 2
                        for other in self.landmarks.values()):
                    cand = None
                self.landmarks[key] = cand
                obstacles, fields = self.chunks[key]
                self.motion_chunks[key] = [FloatState(rect, stable_seed(self.seed, self.spec.index, *key, index), 40)
                                           for index, rect in enumerate(obstacles)]
                self.motion_chunks[key] += [FloatState(center, stable_seed(self.seed, *key, "field", index), 24)
                                            for index, (center, _, _) in enumerate(fields)]
        for key in wanted:
            if key not in self.prop_chunks:
                self.prop_chunks[key] = self.generate_props(key)
        self.sync_motion()

    def sync_motion(self):
        for motions in self.motion_chunks.values():
            for motion in motions:
                motion.apply(self.motion_age, self.flow)
        for crates in self.prop_chunks.values():
            for crate in crates:
                crate.set_time(self.motion_age, self.flow)

    @property
    def obstacles(self):
        return [rect for obstacles, _ in self.chunks.values() for rect in obstacles]

    @property
    def fields(self):
        return [field for _, fields in self.chunks.values() for field in fields]

    def nearby(self, position, distance=100):
        x, y = position[0] - self.flow.x, position[1] - self.flow.y
        reach = distance + DRIFT_MARGIN
        left, top = math.floor((x - reach) / CHUNK_SIZE), math.floor((y - reach) / CHUNK_SIZE)
        right, bottom = math.floor((x + reach) / CHUNK_SIZE), math.floor((y + reach) / CHUNK_SIZE)
        for cx in range(left, right + 1):
            for cy in range(top, bottom + 1):
                chunk = self.chunks.get((cx, cy))
                if chunk is not None:
                    yield chunk

    def move(self, position, delta, radius):
        result = Vec(position)
        end = result + delta
        reach = radius + max(abs(delta[0]), abs(delta[1]))
        path = pygame.Rect(math.floor(min(result.x, end.x) - radius - 1),
                           math.floor(min(result.y, end.y) - radius - 1),
                           math.ceil(abs(delta[0]) + radius * 2 + 3),
                           math.ceil(abs(delta[1]) + radius * 2 + 3))
        # Most objects are flying through empty space. Gather/prune candidates once,
        # rather than repeating chunk and supply queries for both axes and overlap.
        solids = [rect for obstacles, _ in self.nearby(result, reach + 220)
                  for rect in obstacles if rect.colliderect(path)]
        # Supply pods are movable, never a wall. Ships push them out of the way.
        for crate in self.crates_near(end, radius + 45):
            if circle_rect(end, radius, crate.rect):
                away = crate.pos - end
                distance = away.length()
                direction = away / distance if distance > .01 else Vec(1, 0)
                crate.nudge(direction, max(1, crate.radius + radius - distance + 2))
                self.record_damage(crate)
        if not solids:
            return end
        for axis in (0, 1):
            result[axis] += delta[axis]
            for rect in solids:
                if circle_rect(result, radius, rect):
                    if delta[axis] > 0:
                        result[axis] = (rect.left if axis == 0 else rect.top) - radius
                    elif delta[axis] < 0:
                        result[axis] = (rect.right if axis == 0 else rect.bottom) + radius
        # Slowly drifting debris can reach a stationary ship. Separate overlaps
        # even when delta == 0, rather than leaving the ship embedded in a rock.
        for _ in range(3):
            changed = False
            for rect in solids:
                nearest = Vec(max(rect.left, min(rect.right, result.x)),
                              max(rect.top, min(rect.bottom, result.y)))
                away = result - nearest
                distance = away.length()
                if distance >= radius:
                    continue
                if distance > .0001:
                    result += away * ((radius - distance + .01) / distance)
                else:
                    choices = ((abs(result.x - rect.left), Vec(rect.left - radius - .01, result.y)),
                               (abs(result.x - rect.right), Vec(rect.right + radius + .01, result.y)),
                               (abs(result.y - rect.top), Vec(result.x, rect.top - radius - .01)),
                               (abs(result.y - rect.bottom), Vec(result.x, rect.bottom + radius + .01)))
                    result = min(choices, key=lambda pair: pair[0])[1]
                changed = True
            if not changed:
                break
        return result

    def blocked(self, position, radius=1):
        return any(circle_rect(position, max(1, radius), rect)
                   for obstacles, _ in self.nearby(position, radius + 210) for rect in obstacles)

    def clear_position(self, position, radius=1):
        point = Vec(position)
        if not self.blocked(point, radius):
            return point
        # Teleports/spawn formations must resolve outside the moving metal.
        for distance in range(40, 441, 40):
            for angle in range(0, 360, 30):
                candidate = point + Vec(distance, 0).rotate(angle)
                if not self.blocked(candidate, radius):
                    return candidate
        return self.move(point, Vec(), radius)

    def solid_at(self, position, radius=1):
        return self.blocked(position, radius)

    @staticmethod
    def field_state(elapsed, phase):
        tick = (elapsed + phase) % 6
        return "active" if tick >= 4.8 else "warning" if tick >= 3.5 else "idle"

    def movement_scale(self, position):
        if self.spec.chapter == 2:
            for _, fields in self.nearby(position):
                if any((position - center).length_squared() < radius ** 2 for center, radius, _ in fields):
                    return .62
        elif self.spec.chapter == 4:
            for _, fields in self.nearby(position, 240):
                if any((position - center).length_squared() < (radius * 2.8) ** 2 for center, radius, _ in fields):
                    return .90
        return 1.0

    def force(self, position):
        force = Vec()
        if self.spec.chapter == 4:
            for _, fields in self.nearby(position, 290):
                for center, radius, _ in fields:
                    offset = center - position
                    distance = offset.length()
                    reach = radius * 3.15
                    if 1 < distance < reach:
                        force += offset / distance * 250 * (0.46 + 0.54 * (1 - distance / reach))
            if force.length_squared() > 285 ** 2:
                force.scale_to_length(285)
        return force

    def dangerous(self, position, radius, elapsed):
        if self.spec.chapter in (0, 2):
            return False
        for _, fields in self.nearby(position, radius + 100):
            for center, size, phase in fields:
                active = self.spec.chapter == 4 or self.field_state(elapsed, phase) == "active"
                size = size * .38 if self.spec.chapter == 4 else size
                if active and (position - center).length_squared() < (size + radius) ** 2:
                    return True
        return False

    def sky_tile(self, key):
        if key in self.sky_cache:
            self.sky_cache.move_to_end(key)
            return self.sky_cache[key]
        tile = make_space_tile(key, self.spec.chapter, self.seed)
        self.sky_cache[key] = tile
        while len(self.sky_cache) > self.sky_cache_limit:
            self.sky_cache.popitem(last=False)
        return tile

    def draw_background(self, surface, elapsed, camera):
        self.sky_cache_limit = max(12, (math.ceil(surface.get_width() / CHUNK_SIZE) + 1)
                                  * (math.ceil(surface.get_height() / CHUNK_SIZE) + 1))
        while len(self.sky_cache) > self.sky_cache_limit:
            self.sky_cache.popitem(last=False)
        offset = camera * .12 + Vec(elapsed * .3, elapsed * .08)
        offset = Vec(round(offset.x), round(offset.y))
        first = self.key(offset)
        last = self.key(offset + Vec(surface.get_size()) - Vec(1))
        for cx in range(first[0], last[0] + 1):
            for cy in range(first[1], last[1] + 1):
                surface.blit(self.sky_tile((cx, cy)), Vec(cx * CHUNK_SIZE, cy * CHUNK_SIZE) - offset)
        draw_midground_parallax(surface, camera, elapsed, self.spec.chapter, self.seed)
        draw_near_stars(surface, camera, elapsed, self.seed)

    def prepare_view(self, surface, elapsed, camera, stage_time=None, progress=None):
        """Warm the actual viewport in small, reportable main-thread jobs."""
        self.sky_cache_limit = max(12, (math.ceil(surface.get_width() / CHUNK_SIZE) + 1)
                                  * (math.ceil(surface.get_height() / CHUNK_SIZE) + 1))
        offset = camera * .12 + Vec(elapsed * .3, elapsed * .08)
        offset = Vec(round(offset.x), round(offset.y))
        first = self.key(offset)
        last = self.key(offset + Vec(surface.get_size()) - Vec(1))
        tiles = [(cx, cy) for cx in range(first[0], last[0] + 1)
                 for cy in range(first[1], last[1] + 1)]
        view = pygame.Rect(round(camera.x - 220), round(camera.y - 220),
                           surface.get_width() + 440, surface.get_height() + 440)
        debris = [motion for motions in self.motion_chunks.values() for motion in motions
                  if isinstance(motion.target, pygame.Rect) and view.colliderect(motion.target)
                  and motion.sprite is None]
        total = len(tiles) + len(debris) + 1
        completed = 0
        for index, key in enumerate(tiles):
            self.sky_tile(key)
            completed += 1
            if progress:
                progress(completed / total, f"Starfield tiles: {index + 1} of {len(tiles)}")
        for index, motion in enumerate(debris):
            motion.sprite = make_debris_sprite(motion.anchor.size, self.spec.chapter, motion.seed, self.spec.number)
            completed += 1
            if progress:
                progress(completed / total, f"Drifting scenery: {index + 1} of {len(debris)}")
        self.draw(surface, elapsed, camera, stage_time)
        if progress:
            progress(1.0, "Viewport ready")

    def draw(self, surface, elapsed, camera, stage_time=None):
        # Draw never advances motion: menus/pause freeze physics and all drift.
        self.draw_background(surface, elapsed, camera)
        view = pygame.Rect(round(camera.x - 220), round(camera.y - 220),
                           surface.get_width() + 440, surface.get_height() + 440)
        hazard_time = elapsed if stage_time is None else stage_time
        from game.systems.sector_features import draw_landmarks
        draw_landmarks(surface, self, camera, elapsed, hazard_time)
        for key, (obstacles, fields) in self.chunks.items():
            tile = pygame.Rect(round(key[0] * CHUNK_SIZE + self.flow.x - DRIFT_MARGIN),
                               round(key[1] * CHUNK_SIZE + self.flow.y - DRIFT_MARGIN),
                               CHUNK_SIZE + DRIFT_MARGIN * 2, CHUNK_SIZE + DRIFT_MARGIN * 2)
            if not view.colliderect(tile):
                continue
            for center, radius, phase in fields:
                if not view.colliderect(pygame.Rect(round(center.x - radius), round(center.y - radius),
                                                   radius * 2, radius * 2)):
                    continue
                draw_space_field(surface, center - camera, radius, self.spec.chapter,
                                 self.field_state(hazard_time, phase), elapsed, phase)
            for motion in self.motion_chunks.get(key, ()):
                if not isinstance(motion.target, pygame.Rect) or not view.colliderect(motion.target):
                    continue
                if motion.sprite is None:
                    motion.sprite = make_debris_sprite(motion.anchor.size, self.spec.chapter, motion.seed, self.spec.number)
                spin = (.65 + motion.seed % 7 * .1) * (1 if motion.seed % 2 else -1)
                angle = (motion.seed % 25 - 12) + self.motion_age * spin + math.sin(self.motion_age * .15 + motion.seed % 17) * 9
                image = pygame.transform.rotate(motion.sprite, angle)
                point = motion.pos - camera
                surface.blit(image, image.get_rect(center=point))

    def draw_radar(self, surface, player, game=None, ui_scale=1.0):
        """Player-centered tactical minimap matching the Rest Station radar style."""
        w_box = max(116, round(172 * ui_scale))
        h_box = max(96, round(143 * ui_scale))
        margin_r = round(20 * ui_scale)
        margin_b = round(68 * ui_scale)
        frame = pygame.Rect(surface.get_width() - w_box - margin_r, surface.get_height() - h_box - margin_b, w_box, h_box)
        layer = pygame.Surface(frame.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (4, 12, 24, 135), layer.get_rect())
        pygame.draw.rect(layer, (50, 78, 96, 180), layer.get_rect(), 1)
        center = Vec(frame.width / 2, frame.height / 2)
        scale = 0.06 * ui_scale  # scales radar display size proportionally while keeping world range consistent
        radar_range = 1500
        inner = pygame.Rect(3, 3, frame.width - 6, frame.height - 6)

        def point(position):
            return center + (Vec(position) - player) * scale

        def clamped(position):
            p = point(position)
            return Vec(max(inner.left + 2, min(inner.right - 2, p.x)),
                       max(inner.top + 2, min(inner.bottom - 2, p.y)))

        # Subtle radar grid rings & crosshair matching the harbor aesthetic.
        pygame.draw.line(layer, (24, 46, 66, 95), (center.x, 4), (center.x, frame.height - 5), 1)
        pygame.draw.line(layer, (24, 46, 66, 95), (4, center.y), (frame.width - 5, center.y), 1)
        pygame.draw.circle(layer, (28, 54, 76, 95), (round(center.x), round(center.y)), max(16, round(42 * ui_scale)), 1)

        # Nearby drifting terrain obstacles & hazard fields.
        obs_col = terrain_tint(self.spec.chapter, self.spec.number)
        obs_radar = (max(40, obs_col[0] // 2), max(40, obs_col[1] // 2), max(40, obs_col[2] // 2), 195)
        for obstacles, fields in self.chunks.values():
            for rect in obstacles:
                p = point(rect.center)
                if not inner.collidepoint(p):
                    continue
                w = max(2, round(rect.width * scale))
                h = max(2, round(rect.height * scale))
                pygame.draw.rect(layer, obs_radar, (round(p.x - w / 2), round(p.y - h / 2), w, h))
            for field_pos, radius, _ in fields:
                p = point(field_pos)
                if inner.collidepoint(p):
                    pygame.draw.circle(layer, (*self.theme["color"], 110), (round(p.x), round(p.y)),
                                       max(2, round(radius * scale)), 1)

        # Supply crates and Golden Salvage targets.
        for crate in self.crates_near(player, radar_range):
            p = point(crate.pos)
            if not inner.collidepoint(p):
                continue
            if getattr(crate, "bonus", False):
                if getattr(crate, "mimic", False):
                    r = 3 if getattr(crate, "size", "") == "large" else 2
                    pygame.draw.circle(layer, (255, 76, 88), (round(p.x), round(p.y)), r)
                else:
                    r = 5 if getattr(crate, "size", "") == "colossal" else (3 if getattr(crate, "size", "") == "large" else 2)
                    pygame.draw.circle(layer, (255, 214, 83), (round(p.x), round(p.y)), r)
            else:
                pygame.draw.rect(layer, (140, 220, 195), (round(p.x - 1), round(p.y - 1), 3, 3))

        if game is not None:
            # Space relays, boost/warp gates, turrets, canisters & traps.
            if getattr(game, "space_devices", None):
                for device in game.space_devices.nearby(player, radar_range):
                    p = point(device.pos)
                    if not inner.collidepoint(p):
                        continue
                    if device.kind == "relay" and not device.used:
                        pygame.draw.circle(layer, (96, 242, 160), (round(p.x), round(p.y)), 3)
                    elif device.kind == "boost_gate":
                        pygame.draw.circle(layer, (78, 245, 255), (round(p.x), round(p.y)), 3, 1)
                    elif device.kind == "turret":
                        tcol = (255, 76, 84) if device.turret_state == "destroyed" else device.color if device.turret_state == "active" else (215, 190, 108)
                        pygame.draw.rect(layer, tcol, (round(p.x - 2), round(p.y - 2), 4, 4))
                    elif device.kind in ("cryo_barrel", "emp_barrel"):
                        pygame.draw.circle(layer, device.color, (round(p.x), round(p.y)), 2)
                    elif device.kind != "relay":
                        pygame.draw.circle(layer, (185, 130, 90, 150), (round(p.x), round(p.y)), 1)
            # Rare Colossal Landmarks on radar
            for lm in getattr(self, "landmarks", {}).values():
                if lm is None:
                    continue
                lp = point(lm["pos"])
                if inner.collidepoint(lp):
                    lr = max(5, round(lm["radius"] * scale))
                    pygame.draw.circle(layer, (*lm["color"], 155), (round(lp.x), round(lp.y)), lr, 1)
                    vault = lm.get("vault")
                    if vault is not None and vault.hp > 0:
                        pygame.draw.circle(layer, (255, 218, 92), (round(lp.x), round(lp.y)), 3)
                    else:
                        pygame.draw.circle(layer, lm["color"], (round(lp.x), round(lp.y)), 2)
            # Sector Mission markers (Anchors, Multi-Beacons, Multi-Bounties)
            mission = getattr(game, "sector_mission", None)
            if mission is not None and not mission.completed:
                for anchor in mission.live_anchors():
                    ap = clamped(anchor.pos)
                    pygame.draw.polygon(layer, (224, 96, 255), [(ap.x, ap.y - 4), (ap.x + 4, ap.y), (ap.x, ap.y + 4), (ap.x - 4, ap.y)])
                for b in getattr(mission, "beacons", ()):
                    bp = clamped(b.pos)
                    bcol = (98, 244, 164) if b.captured else ((255, 220, 92) if b.progress > 0 else (91, 231, 243))
                    pygame.draw.circle(layer, bcol, (round(bp.x), round(bp.y)), max(5, round(b.radius * scale)), 1)
                for vip in mission.live_bounties():
                    vp = clamped(vip.pos)
                    pygame.draw.circle(layer, (255, 220, 92), (round(vp.x), round(vp.y)), 4)
                    pygame.draw.circle(layer, (255, 86, 102), (round(vp.x), round(vp.y)), 5, 1)
            # Rift cache.
            rift = getattr(game, "rift_cache", None)
            if rift is not None and rift.hp > 0:
                p = clamped(rift.pos)
                pygame.draw.circle(layer, (207, 166, 255), (round(p.x), round(p.y)), 3)
            # Hostiles: regular red, elite violet-red, mini-boss orange-red.
            for enemy in getattr(game, "enemies", ()):
                if enemy.hp <= 0:
                    continue
                p = point(enemy.pos)
                if not inner.collidepoint(p):
                    continue
                if getattr(enemy, "miniboss", False):
                    pygame.draw.circle(layer, (255, 155, 65), (round(p.x), round(p.y)), 3)
                elif getattr(enemy, "elite", False):
                    pygame.draw.circle(layer, (220, 110, 255), (round(p.x), round(p.y)), 3)
                else:
                    pygame.draw.circle(layer, (255, 86, 98), (round(p.x), round(p.y)), 2)
            # Boss blip (always clamped to radar rim when alive so direction stays clear).
            boss = getattr(game, "boss", None)
            if boss is not None and boss.hp > 0:
                p = clamped(boss.pos)
                pygame.draw.circle(layer, (255, 68, 86), (round(p.x), round(p.y)), 4)
                pygame.draw.circle(layer, (255, 220, 225), (round(p.x), round(p.y)), 4, 1)

        # Player marker at center.
        pygame.draw.circle(layer, (255, 255, 240), (round(center.x), round(center.y)), 3)
        # Plasma Storm radar jamming static interference (Chapter 3).
        env = getattr(game, "environment", None) if game is not None else None
        if env is not None and getattr(env, "radar_jammed", False):
            jam = pygame.Surface(frame.size, pygame.SRCALPHA)
            jam.fill((12, 42, 26, 175))
            seed = int(getattr(game, "elapsed", 0) * 28)
            rng = random.Random(seed)
            for y in range(2, frame.height - 2, 4):
                alpha = rng.randint(45, 165)
                pygame.draw.line(jam, (88, 255, 158, alpha), (2, y), (frame.width - 3, y), 1)
            for _ in range(14):
                gx = rng.randint(6, frame.width - 8)
                gy = rng.randint(6, frame.height - 8)
                pygame.draw.rect(jam, (140, 255, 185, rng.randint(90, 210)), (gx, gy, rng.randint(3, 14), 2))
            from game.entities.content import label
            label(jam, "RADAR JAMMED", (frame.width // 2, frame.height // 2), (165, 255, 195), 13)
            layer.blit(jam, (0, 0))
            pygame.draw.rect(layer, (110, 255, 170, 220), layer.get_rect(), 1)
        surface.blit(layer, frame)
