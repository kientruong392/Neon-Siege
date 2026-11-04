"""Deterministic, bounded-memory streaming terrain in unbounded world coordinates."""
import math
import random
from collections import OrderedDict
import pygame
from game.entities.campaign import CHAPTERS, circle_rect
from game.entities.loot import SupplyCrate, RESPAWN_SECONDS
from game.rendering.terrain_art import (float_offset, stream_offset, stable_seed, make_space_tile, planet_sprite,
                         draw_near_stars, make_debris_sprite, draw_space_field)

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
        self.sky_cache = OrderedDict()
        self.sky_cache_limit = 12
        self.motion_chunks = {}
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
        # A boss gets a clear local arena, while exploration remains unbounded.
        safe_radius = 620 if self.spec.boss else 200
        for _ in range(rng.randint(1, 3)):
            center = Vec(cx * CHUNK_SIZE + rng.randint(70, 442), cy * CHUNK_SIZE + rng.randint(70, 442))
            if (center - self.origin).length_squared() < safe_radius ** 2:
                continue
            width, height = rng.randint(40, 100), rng.randint(38, 95)
            obstacles.append(pygame.Rect(round(center.x - width / 2), round(center.y - height / 2), width, height))
        if self.spec.chapter and not self.spec.boss:
            for _ in range(rng.randint(0, 2)):
                center = Vec(cx * CHUNK_SIZE + rng.randint(90, 422), cy * CHUNK_SIZE + rng.randint(90, 422))
                if (center - self.origin).length_squared() > 190 ** 2:
                    fields.append((center, rng.randint(42, 65), rng.uniform(0, 6)))
        return obstacles, fields

    def generate_props(self, key):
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
                and (crate.pos - position).length_squared() < (distance + crate.radius) ** 2]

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
                del self.chunks[key]
                self.prop_chunks.pop(key, None)
                self.motion_chunks.pop(key, None)
        for key in wanted:
            if key not in self.chunks:
                self.chunks[key] = self.generate(key)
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
        solids = [rect for obstacles, _ in self.nearby(result, reach + 110)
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
                   for obstacles, _ in self.nearby(position, radius + 100) for rect in obstacles)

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
        return 1.0

    def force(self, position):
        force = Vec()
        if self.spec.chapter == 4:
            for _, fields in self.nearby(position, 190):
                for center, radius, _ in fields:
                    offset = center - position
                    distance = offset.length()
                    if 1 < distance < radius * 2.5:
                        force += offset / distance * 70 * (1 - distance / (radius * 2.5))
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
        distant = (Vec(surface.get_width() * .84, surface.get_height() * .23)
                   - (camera - self.origin) * .025)
        planet = planet_sprite(self.spec.chapter)
        surface.blit(planet, planet.get_rect(center=distant))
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
        view = pygame.Rect(round(camera.x - 100), round(camera.y - 100),
                           surface.get_width() + 200, surface.get_height() + 200)
        debris = [motion for motions in self.motion_chunks.values() for motion in motions
                  if isinstance(motion.target, pygame.Rect) and view.colliderect(motion.target)
                  and motion.sprite is None]
        total = len(tiles) + len(debris) + 2
        completed = 0
        for index, key in enumerate(tiles):
            self.sky_tile(key)
            completed += 1
            if progress:
                progress(completed / total, f"Starfield tiles / {index + 1} of {len(tiles)}")
        planet_sprite(self.spec.chapter)
        completed += 1
        if progress:
            progress(completed / total, "Planetary backdrop ready")
        for index, motion in enumerate(debris):
            motion.sprite = make_debris_sprite(motion.anchor.size, self.spec.chapter, motion.seed)
            completed += 1
            if progress:
                progress(completed / total, f"Drifting scenery / {index + 1} of {len(debris)}")
        self.draw(surface, elapsed, camera, stage_time)
        if progress:
            progress(1.0, "Viewport ready")

    def draw(self, surface, elapsed, camera, stage_time=None):
        # Draw never advances motion: menus/pause freeze physics and all drift.
        self.draw_background(surface, elapsed, camera)
        view = pygame.Rect(round(camera.x - 100), round(camera.y - 100),
                           surface.get_width() + 200, surface.get_height() + 200)
        hazard_time = elapsed if stage_time is None else stage_time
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
                    motion.sprite = make_debris_sprite(motion.anchor.size, self.spec.chapter, motion.seed)
                spin = (.65 + motion.seed % 7 * .1) * (1 if motion.seed % 2 else -1)
                angle = (motion.seed % 25 - 12) + self.motion_age * spin + math.sin(self.motion_age * .15 + motion.seed % 17) * 9
                image = pygame.transform.rotate(motion.sprite, angle)
                point = motion.pos - camera
                surface.blit(image, image.get_rect(center=point))
