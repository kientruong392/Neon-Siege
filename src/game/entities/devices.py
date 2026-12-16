"""Streamed drifting mines, tactical canisters, 4-variant turrets, boost/warp gates, and relays."""
import math
import random
import pygame
from game.entities.content import label
from game.rendering.terrain_art import float_offset, stable_seed
from game.rendering.environment_art import ART

V = pygame.Vector2
COLORS = {
    "mine": (255, 95, 110),
    "barrel": (255, 194, 99),
    "cryo_barrel": (128, 236, 255),
    "emp_barrel": (110, 178, 255),
    "relay": (101, 227, 255),
    "boost_gate": (78, 245, 255),
    "turret": (255, 212, 108),
    "tesla": (101, 196, 255),
    "meteor": (255, 185, 104),
    "spore": (112, 248, 164),
    "ion": (105, 245, 145),
    "plasma": (255, 117, 88),
    "flame": (255, 175, 82),
    "gravity": (182, 127, 255),
    "stasis": (155, 177, 255),
}
THEMES = (("mine", "tesla"), ("mine", "meteor"), ("spore", "ion"), ("plasma", "flame"), ("gravity", "stasis"))
UTILITY_KINDS = ("boost_gate", "turret")
CANISTER_KINDS = ("barrel", "cryo_barrel", "emp_barrel")

# 4 Support Turret variants with fixed chapter-scaled support stats (never OP).
TURRET_KINDS = ("pulse", "rapid", "seeker", "nova")
TURRET_SPECS = {
    "pulse": {
        "name": "PULSE TURRET",
        "color": (92, 232, 255),
        "interval": 0.48,
        "range": 520.0,
        "base_dmg": 18.0,
        "ch_dmg": 9.0,
        "speed": 940.0,
        "pierce": 1,
    },
    "rapid": {
        "name": "RAPID TURRET",
        "color": (118, 255, 196),
        "interval": 0.12,
        "range": 480.0,
        "base_dmg": 4.0,
        "ch_dmg": 2.0,
        "speed": 1040.0,
        "pierce": 0,
    },
    "seeker": {
        "name": "SEEKER TURRET",
        "color": (214, 146, 255),
        "interval": 1.35,
        "range": 620.0,
        "base_dmg": 28.0,
        "ch_dmg": 14.0,
        "speed": 310.0,
        "pierce": 0,
    },
    "nova": {
        "name": "NOVA TURRET",
        "color": (255, 168, 86),
        "interval": 1.65,
        "range": 195.0,
        "base_dmg": 20.0,
        "ch_dmg": 10.0,
        "speed": 0.0,
        "pierce": 0,
    },
}
TURRET_ACTIVATE_TIME = 3.0
TURRET_REPAIR_TIME = 5.0
TURRET_ACTIVE_DURATION = 34.0


def turret_damage(turret_kind, chapter):
    spec = TURRET_SPECS.get(turret_kind, TURRET_SPECS["pulse"])
    return spec["base_dmg"] + spec["ch_dmg"] * max(0, int(chapter))


class SpaceDevice:
    def __init__(self, key, anchor, kind, link_pos=None, turret_kind=None, chapter=0, stationary=False):
        self.key, self.anchor, self.kind = key, V(anchor), kind
        self.pos = V(anchor)
        self.radius = 15 if kind == "mine" else 28 if kind == "boost_gate" else 22
        self.hp = 22.0 if kind == "mine" else 35.0 if kind in CANISTER_KINDS else 80.0
        self.used = False
        self.seed = stable_seed(key)
        self.age = 0.0
        self.last_trigger = -1
        self.hittable = kind not in UTILITY_KINDS
        self.cooldown = 0.0
        self.hack_timer = 0.0
        self.fire_timer = 0.0
        self.stationary = stationary
        self.link_anchor = V(link_pos) if link_pos is not None else None
        self.link_pos = V(link_pos) if link_pos is not None else None
        # 4-variant turret state
        self.turret_kind = turret_kind if turret_kind in TURRET_SPECS else TURRET_KINDS[self.seed % len(TURRET_KINDS)]
        self.turret_state = "idle"  # "idle" | "active" | "destroyed"
        self.turret_max_hp = float(160 + max(0, int(chapter)) * 75)
        self.turret_hp = self.turret_max_hp
        self.hold_progress = 0.0
        self.aim_angle = float(self.seed % 360)
        self.nova_flash = 0.0
        self.color = TURRET_SPECS[self.turret_kind]["color"] if kind == "turret" else COLORS[kind]

    def draw(self, surface, camera, player_pos=None):
        from game.rendering.effects import draw_neon_halo
        point = self.pos - camera
        t = self.age
        if self.kind in ("mine", "barrel", "relay"):
            ART.draw(surface, self.kind, point, {"mine": 48, "barrel": 42, "relay": 65}[self.kind], self.seed % 360, dim=self.used)
            if self.kind == "relay" and not self.used and player_pos is not None and (self.pos - player_pos).length_squared() < 110 ** 2:
                label(surface, "[E] CHARGE ENERGY", point - V(0, 38), self.color, 10)
            return
        if self.kind == "cryo_barrel":
            draw_neon_halo(surface, point, self.color, 44, 115)
            pts = [point + V(19, 0).rotate(i * 60 + 30) for i in range(6)]
            pygame.draw.polygon(surface, (16, 44, 62), pts)
            pygame.draw.polygon(surface, self.color, pts, 2)
            for a in (0, 60, 120):
                d = V(10, 0).rotate(a + t * 18)
                pygame.draw.line(surface, (220, 250, 255), point - d, point + d, 2)
            label(surface, "CRYO", point - V(0, 26), self.color, 9)
            return
        if self.kind == "emp_barrel":
            draw_neon_halo(surface, point, self.color, 44, 115)
            pygame.draw.circle(surface, (16, 30, 62), (round(point.x), round(point.y)), 18)
            pygame.draw.circle(surface, self.color, (round(point.x), round(point.y)), 18, 2)
            bolt = [point + V(-2, -11), point + V(-8, 1), point + V(0, 1),
                    point + V(-2, 11), point + V(8, -1), point + V(1, -1)]
            pygame.draw.polygon(surface, (205, 232, 255), bolt)
            label(surface, "EMP", point - V(0, 26), self.color, 9)
            return
        if self.kind == "boost_gate":
            ready = self.cooldown <= 0.0
            col = self.color if ready else (64, 96, 116)
            draw_neon_halo(surface, point, col, 56 if ready else 30, 110 if ready else 45)
            ang = (self.seed % 360)
            d = V(1, 0).rotate(ang)
            s = d.rotate(90)
            for sign in (-1, 1):
                p = point + s * (sign * 26)
                pygame.draw.circle(surface, (14, 34, 52), (round(p.x), round(p.y)), 8)
                pygame.draw.circle(surface, col, (round(p.x), round(p.y)), 8, 2)
            for k in (-1, 0, 1):
                c = point + d * (k * 9 + ((t * 36) % 9 if ready else 0) - 4)
                chev = [c - d * 5 + s * 11, c + d * 6, c - d * 5 - s * 11]
                pygame.draw.lines(surface, col, False, chev, 2)
            label(surface, "BOOST GATE" if ready else "RECHARGING", point - V(0, 34), col, 9)
            return
        if self.kind == "turret":
            spec = TURRET_SPECS[self.turret_kind]
            state = self.turret_state
            base_col = spec["color"]
            col = base_col if state == "active" else (195, 76, 84) if state == "destroyed" else tuple(round(c * 0.72) for c in base_col)
            if state == "active":
                draw_neon_halo(surface, point, col, 50, 125)
                if self.turret_kind == "nova":
                    pulse_r = round(spec["range"] * (0.18 + 0.82 * (1.0 - max(0.0, self.nova_flash) / 0.35))) if self.nova_flash > 0 else round(spec["range"])
                    pygame.draw.circle(surface, tuple(c // 3 for c in col), (round(point.x), round(point.y)), round(spec["range"]), 1)
                    if self.nova_flash > 0:
                        pygame.draw.circle(surface, col, (round(point.x), round(point.y)), pulse_r, 3)
            elif state == "idle":
                draw_neon_halo(surface, point, col, 32, 65)
            else:
                draw_neon_halo(surface, point, (255, 72, 64), 30, 60)

            # Distinct chassis per turret variant
            oct_pts = [point + V(21, 0).rotate(i * 45 + 22.5) for i in range(8)]
            fill = (32, 16, 20) if state == "destroyed" else (14, 28, 44)
            pygame.draw.polygon(surface, fill, oct_pts)
            pygame.draw.polygon(surface, col, oct_pts, 2)
            aim = V(1, 0).rotate(self.aim_angle)
            perp = aim.rotate(90)
            if state == "destroyed":
                # Broken X + smoke sparks
                pygame.draw.line(surface, (255, 86, 86), point + V(-9, -9), point + V(9, 9), 3)
                pygame.draw.line(surface, (255, 86, 86), point + V(9, -9), point + V(-9, 9), 3)
            elif self.turret_kind == "rapid":
                # Twin rapid rotary barrels
                for sign in (-1, 1):
                    b0 = point + perp * (sign * 6)
                    pygame.draw.line(surface, col, b0, b0 + aim * 23, 3)
                pygame.draw.circle(surface, (235, 250, 255), (round(point.x), round(point.y)), 5)
            elif self.turret_kind == "seeker":
                # Missile launcher pod
                for sign in (-1, 1):
                    pod = point + perp * (sign * 9)
                    pygame.draw.circle(surface, col, (round(pod.x), round(pod.y)), 5, 2)
                pygame.draw.polygon(surface, col, [point + aim * 18, point - aim * 8 + perp * 8, point - aim * 8 - perp * 8], 2)
            elif self.turret_kind == "nova":
                # Radial energy coil ring
                pygame.draw.circle(surface, col, (round(point.x), round(point.y)), 12, 2)
                for i in range(4):
                    spoke = V(16, 0).rotate(i * 90 + t * (90 if state == "active" else 15))
                    pygame.draw.line(surface, (255, 232, 165), point, point + spoke, 2)
                pygame.draw.circle(surface, (255, 244, 210), (round(point.x), round(point.y)), 5)
            else:
                # Pulse cannon
                pygame.draw.line(surface, col, point, point + aim * 24, 4)
                pygame.draw.circle(surface, (235, 250, 255), (round(point.x), round(point.y)), 5)

            # Hold-E activation (3s) / repair (5s) progress arc around turret
            if self.hold_progress > 0.01 and state in ("idle", "destroyed"):
                req = TURRET_REPAIR_TIME if state == "destroyed" else TURRET_ACTIVATE_TIME
                frac = max(0.0, min(1.0, self.hold_progress / req))
                arc_col = (108, 245, 164) if state == "destroyed" else (255, 224, 108)
                arc_r = 32
                pygame.draw.circle(surface, (30, 48, 66), (round(point.x), round(point.y)), arc_r, 3)
                pygame.draw.arc(surface, arc_col, (point.x - arc_r, point.y - arc_r, arc_r * 2, arc_r * 2),
                                -math.pi / 2, -math.pi / 2 + max(0.05, frac * math.tau), 4)

            # Active turret HP bar + remaining duration
            if state == "active":
                bar = pygame.Rect(round(point.x - 22), round(point.y + 25), 44, 4)
                pygame.draw.rect(surface, (36, 42, 58), bar)
                fill = bar.copy()
                fill.width = max(0, round(44 * max(0.0, self.turret_hp) / max(1.0, self.turret_max_hp)))
                pygame.draw.rect(surface, (108, 245, 164) if self.turret_hp > self.turret_max_hp * 0.4 else (255, 96, 96), fill)
                label(surface, f"{spec['name'].split()[0]} {self.hack_timer:.0f}s", point - V(0, 32), col, 9)
            elif state == "destroyed":
                if player_pos is not None and (self.pos - player_pos).length_squared() < 125 ** 2:
                    label(surface, f"HOLD [E] REPAIR {self.hold_progress:.1f}/5s", point - V(0, 36), (255, 138, 128), 10)
                else:
                    label(surface, "DESTROYED TURRET", point - V(0, 30), (255, 108, 108), 9)
            else:
                if player_pos is not None and (self.pos - player_pos).length_squared() < 125 ** 2:
                    label(surface, f"HOLD [E] ACTIVATE {self.hold_progress:.1f}/3s", point - V(0, 36), (255, 224, 108), 10)
                else:
                    label(surface, spec["name"], point - V(0, 30), col, 9)
            return

        # Chapter-themed spatial hazards
        draw_neon_halo(surface, point, self.color, 48, 110)
        dark = (13, 30, 22) if self.kind in ("spore", "ion") else (13, 25, 43)
        kind = self.kind
        if kind in ("tesla", "ion"):
            for sign in (-1, 1):
                p = point + V(sign * 21, 0)
                pygame.draw.rect(surface, dark, (p.x - 7, p.y - 18, 14, 36), border_radius=4)
                pygame.draw.rect(surface, self.color, (p.x - 7, p.y - 18, 14, 36), 2, border_radius=4)
            arc = [point + V(-19, 0), point + V(-7, math.sin(t * 13) * 12), point + V(6, -math.sin(t * 17) * 10), point + V(19, 0)]
            pygame.draw.lines(surface, self.color, False, arc, 3)
        elif kind == "meteor":
            vertices = [point + V(r, 0).rotate(i * 60 + 17) for i, r in enumerate((25, 18, 30, 22, 29, 19))]
            pygame.draw.polygon(surface, dark, vertices)
            pygame.draw.polygon(surface, self.color, vertices, 2)
            pygame.draw.lines(surface, (255, 234, 184), False, [point + V(-12, -8), point + V(0, 4), point + V(10, -13)], 2)
        elif kind == "spore":
            for i in range(5):
                p = point + V(17, 0).rotate(i * 72 + t * 12)
                pygame.draw.circle(surface, self.color, p, 8, 2)
            pygame.draw.circle(surface, dark, point, 12)
            pygame.draw.circle(surface, self.color, point, 12, 2)
        elif kind in ("plasma", "flame"):
            triangle = [point + V(29, 0).rotate(i * 120 - 90) for i in range(3)]
            pygame.draw.polygon(surface, dark, triangle)
            pygame.draw.polygon(surface, self.color, triangle, 3)
            for sign in (-1, 1):
                pygame.draw.lines(surface, (255, 221, 118), False, [point + V(sign * 11, 10), point + V(sign * 6, -4), point + V(0, -17)], 2)
        elif kind == "gravity":
            pygame.draw.circle(surface, (2, 3, 12), point, 19)
            for r in (20, 28):
                pygame.draw.arc(surface, self.color, (point.x - r, point.y - r, r * 2, r * 2), t, t + 4.6, 3)
            pygame.draw.ellipse(surface, (229, 186, 255), (point.x - 34, point.y - 9, 68, 18), 2)
        else:
            for sign in (-1, 1):
                pygame.draw.lines(surface, self.color, False, [point + V(-20, sign * 24), point + V(20, sign * 24), point + V(-14, -sign * 17)], 2)
            pygame.draw.circle(surface, (218, 236, 255), point, 5)
        if (self.age + self.seed % 50) % 5.5 > 4:
            pygame.draw.circle(surface, (255, 226, 149), point, 42, 2)
        pygame.draw.circle(surface, (3, 5, 16) if self.kind == "gravity" else self.color, point, 14 if self.kind == "gravity" else 4)


class SpaceDevices:
    def __init__(self, records=()):
        self.chunks = {}
        self.mission_turrets = []
        self.history = {item["key"]: dict(item) for item in records}

    def snapshot(self):
        return list(self.history.values())[-512:]

    def remember(self, device):
        if device.key.startswith("beacon:"):
            return
        self.history[device.key] = dict(key=device.key, hp=max(0.0, min(80.0, float(device.hp))), used=bool(device.used))
        while len(self.history) > 512:
            del self.history[next(iter(self.history))]

    def add_mission_turret(self, key, position, turret_kind="rapid", chapter=0):
        t = SpaceDevice(key, position, "turret", turret_kind=turret_kind, chapter=chapter, stationary=True)
        self.mission_turrets.append(t)
        return t

    def all_devices(self):
        for items in self.chunks.values():
            for device in items:
                yield device
        for turret in self.mission_turrets:
            yield turret

    def active_turrets(self, position=None, distance=360.0):
        out = []
        d2 = distance ** 2
        for d in self.all_devices():
            if d.kind == "turret" and d.turret_state == "active" and d.turret_hp > 0:
                if position is None or (d.pos - position).length_squared() <= d2:
                    out.append(d)
        return out

    def damage_turret(self, game, turret, damage):
        if turret.kind != "turret" or turret.turret_state != "active" or turret.turret_hp <= 0:
            return
        turret.turret_hp = max(0.0, turret.turret_hp - damage)
        game.burst(turret.pos, (255, 145, 92), 4, 0.4)
        if turret.turret_hp <= 0.0:
            turret.turret_state = "destroyed"
            turret.hack_timer = 0.0
            turret.hold_progress = 0.0
            turret.used = True
            self.remember(turret)
            game.burst(turret.pos, (255, 86, 86), 24, 1.0)
            game.combat_rings.append([turret.pos.copy(), 92, 0.36, (255, 86, 86)])
            game.combat_text(turret.pos - V(0, 26), "TURRET DESTROYED!", (255, 92, 92), 1.3)
            game.audio.play("explosion")

    def ensure(self, game):
        arena = game.arena
        chapter = game.stage.chapter
        for key in list(self.chunks):
            if key not in arena.chunks:
                del self.chunks[key]
        for key in arena.chunks:
            if key in self.chunks:
                continue
            rng = random.Random(stable_seed(arena.seed, game.stage_index, *key, "devices"))
            devices = []
            number = game.stage.number
            hazards = int(rng.random() < .12 + .038 * (number - 1)) + int(number >= 6 and rng.random() < (number - 5) * .04)
            for slot in range(hazards + 1):
                anchor = V(key[0] * 512 + rng.randint(56, 456), key[1] * 512 + rng.randint(56, 456))
                if (anchor - arena.origin).length_squared() < (470 if game.stage.boss else 160) ** 2:
                    continue
                if slot < hazards:
                    if chapter == 4:
                        kind = "gravity" if rng.random() < 0.22 else "stasis"
                    else:
                        kind = rng.choice(THEMES[chapter])
                else:
                    roll = rng.random()
                    if roll < 0.08:
                        kind = "relay"
                    elif roll < 0.24:
                        kind = "cryo_barrel"
                    elif roll < 0.40:
                        kind = "emp_barrel"
                    else:
                        kind = "barrel"
                devices.append(SpaceDevice(f"{key[0]}:{key[1]}:{slot}", anchor, kind, chapter=chapter))
            # Tactical utility structures (Boost Gates & 4-Variant Turrets)
            util_roll = rng.random()
            u_anchor = V(key[0] * 512 + rng.randint(90, 422), key[1] * 512 + rng.randint(90, 422))
            if (u_anchor - arena.origin).length_squared() >= (420 if game.stage.boss else 180) ** 2:
                if util_roll < 0.14:
                    devices.append(SpaceDevice(f"{key[0]}:{key[1]}:bg", u_anchor, "boost_gate", chapter=chapter))
                elif util_roll < 0.27:
                    tkind = rng.choice(TURRET_KINDS)
                    devices.append(SpaceDevice(f"{key[0]}:{key[1]}:tur", u_anchor, "turret", turret_kind=tkind, chapter=chapter))
            if arena.key(arena.origin) == key and not game.stage.boss:
                for slot, (offset, kind) in enumerate(((V(-170, 180), "mine"), (V(245, 75), "barrel"), (V(-240, -85), "relay")), 100):
                    if kind == "mine" and (number < 3 or rng.random() > .1 * number):
                        continue
                    if kind == "relay" and rng.random() >= .20:
                        continue
                    devices.append(SpaceDevice(f"{key[0]}:{key[1]}:{slot}", arena.origin + offset, kind, chapter=chapter))
            for device in devices:
                state = self.history.get(device.key)
                if state:
                    device.hp, device.used = state["hp"], state["used"]
            self.chunks[key] = devices
        for device in self.all_devices():
            device.age = game.stage_timer
            if device.stationary:
                device.pos.update(device.anchor)
            else:
                drift = arena.flow + float_offset(device.seed, game.stage_timer, 14 if device.kind in UTILITY_KINDS else 25)
                device.pos.update(device.anchor + drift)
                if device.link_anchor is not None:
                    device.link_pos.update(device.link_anchor + drift)

    def nearby(self, position, distance=1000, only_hittable=False):
        d2 = distance ** 2
        return [device for device in self.all_devices()
                if device.hp > 0 and (not only_hittable or device.hittable)
                and (device.pos - position).length_squared() < d2]

    def detonate(self, game, device):
        if device.used:
            return
        device.used = True
        device.hp = 0
        self.remember(device)
        if device.kind == "barrel":
            game.add_world_loot(device.pos, "credits", random.randint(8, 20))
            game.burst(device.pos, device.color, 8, .35)
            game.audio.play("ui")
            return
        if device.kind == "cryo_barrel":
            from game.systems.heavy_weapons import apply_frozen
            radius = 195
            game.burst(device.pos, device.color, 34, 1.25)
            game.combat_rings.append([device.pos.copy(), radius, .45, device.color])
            game.combat_rings.append([device.pos.copy(), radius * .6, .32, (220, 250, 255)])
            game.combat_text(device.pos - V(0, 20), "CRYO NOVA!", device.color, 1.2)
            game.shake_timer = max(game.shake_timer, .22)
            game.audio.play("shield")
            for target in list(game.targets()):
                if (target.pos - device.pos).length_squared() <= (radius + target.radius) ** 2:
                    game.damage_target(target, 55.0 + game.stage.chapter * 18.0, allow_procs=False)
                    if target.hp > 0:
                        apply_frozen(game, target, 4.0)
            return
        if device.kind == "emp_barrel":
            radius = 215
            game.burst(device.pos, device.color, 34, 1.25)
            game.combat_rings.append([device.pos.copy(), radius, .45, device.color])
            game.combat_rings.append([device.pos.copy(), radius * .55, .32, (200, 232, 255)])
            game.combat_text(device.pos - V(0, 20), "EMP BLAST!", device.color, 1.2)
            game.shake_timer = max(game.shake_timer, .24)
            game.audio.play("shield")
            for target in list(game.targets()):
                if (target.pos - device.pos).length_squared() <= (radius + target.radius) ** 2:
                    game.damage_target(target, 45.0 + game.stage.chapter * 14.0, allow_procs=False)
                    if target.hp > 0:
                        game.apply_status(target, "stun", 3.0)
            for hostile in game.hostile_bullets:
                if (hostile.pos - device.pos).length_squared() <= radius ** 2:
                    hostile.life = 0
                    game.burst(hostile.pos, device.color, 3, 0.35)
            return
        radius = 155 if device.kind == "mine" else 135
        game.burst(device.pos, device.color, 32, 1.3)
        game.combat_rings.append([device.pos.copy(), radius, .4, device.color])
        from game.rendering.effects import NovaExplosion
        game.nova_blasts.append(NovaExplosion(device.pos, radius))
        game.shake_timer = max(game.shake_timer, .32)
        game.audio.play("mine_blast")
        if (game.player - device.pos).length_squared() < (radius + game.player_radius) ** 2:
            game.hurt_player(24 if device.kind == "mine" else 32)
        for target in list(game.targets()):
            if (target.pos - device.pos).length_squared() < (radius + target.radius) ** 2:
                game.damage_target(target, 65 if device.kind == "mine" else 110)

    def hit(self, game, device):
        if not device.hittable:
            return
        if device.hp <= 0:
            if device.kind == "relay":
                device.used = True
                self.remember(device)
                game.burst(device.pos, device.color, 15)
            elif device.kind in ("mine",) + CANISTER_KINDS:
                self.detonate(game, device)
            else:
                device.used = True
                self.remember(device)
                game.burst(device.pos, device.color, 12, .5)
        else:
            self.remember(device)

    def _fire_turret(self, game, turret):
        from game.entities.ships import SHIPS
        spec = TURRET_SPECS[turret.turret_kind]
        dmg = turret_damage(turret.turret_kind, game.stage.chapter)
        reach = spec["range"]
        if turret.turret_kind == "nova":
            foes = [e for e in game.targets() if e.hp > 0 and (e.pos - turret.pos).length_squared() <= (reach + e.radius) ** 2]
            if not foes:
                return False
            turret.nova_flash = 0.35
            game.combat_rings.append([turret.pos.copy(), reach, 0.38, spec["color"]])
            game.burst(turret.pos, spec["color"], 14, 0.7)
            for foe in foes:
                game.damage_target(foe, dmg, allow_procs=False)
                if foe.hp > 0 and hasattr(foe, "slow_time"):
                    foe.slow_time = max(foe.slow_time, 0.8)
            return True
        foes = [e for e in game.targets() if e.hp > 0 and (e.pos - turret.pos).length_squared() <= reach ** 2]
        if not foes:
            return False
        target = min(foes, key=lambda e: (e.pos - turret.pos).length_squared())
        delta = target.pos - turret.pos
        direction = delta.normalize() if delta.length_squared() else V(1, 0)
        turret.aim_angle = math.degrees(math.atan2(direction.y, direction.x))
        if turret.turret_kind == "rapid":
            direction = direction.rotate(random.uniform(-4.0, 4.0))
            b = game.Bullet(turret.pos + direction * 22, direction, SHIPS["falcon"], "plasma")
            b.vel = direction * spec["speed"]
            b.color = spec["color"]
            b.radius = 3
            b.damage = dmg
            b.pierce = 0
            b.source = "raptor"
            b.life = 0.65
            game.bullets.append(b)
            return True
        if turret.turret_kind == "seeker":
            b = game.Bullet(turret.pos + direction * 22, direction, SHIPS["titan"], "missile")
            b.vel = direction * spec["speed"]
            b.color = spec["color"]
            b.radius = 7
            b.damage = dmg
            b.blast_radius = 48
            b.pierce = 0
            b.source = "titan"
            b.aim_target = target.pos.copy()
            b.life = 2.8
            game.bullets.append(b)
            game.burst(turret.pos + direction * 18, spec["color"], 4, 0.35)
            return True
        # "pulse" (default)
        b = game.Bullet(turret.pos + direction * 24, direction, SHIPS["falcon"], "plasma")
        b.vel = direction * spec["speed"]
        b.color = spec["color"]
        b.radius = 5
        b.damage = dmg
        b.pierce = spec["pierce"]
        b.source = "falcon"
        game.bullets.append(b)
        game.burst(turret.pos + direction * 20, spec["color"], 3, 0.3)
        return True

    def update(self, dt, game, hold_e=None):
        self.ensure(game)
        game.slipstream_time = max(0.0, getattr(game, "slipstream_time", 0.0) - dt)
        game.warp_cd = max(0.0, getattr(game, "warp_cd", 0.0) - dt)
        if game.stage_cleared:
            return
        from game.entities.campaign import DangerZone
        if hold_e is None:
            keys = pygame.key.get_pressed()
            interact_key = game.key_for("interact") if hasattr(game, "key_for") else pygame.K_e
            hold_e = bool(keys[interact_key]) and game.mode == "playing" and not game.card_panels.blocks_fire()

        # Find nearest channelable turret within 115px for Hold-E activation (3s) / repair (5s)
        channel_turret = None
        if hold_e:
            cands = [d for d in self.nearby(game.player, 115) if d.kind == "turret" and d.turret_state in ("idle", "destroyed")]
            if cands:
                channel_turret = min(cands, key=lambda d: (d.pos - game.player).length_squared())
        game.active_turret_channel = channel_turret

        for device in self.nearby(game.player, 760):
            if device.cooldown > 0:
                device.cooldown = max(0.0, device.cooldown - dt)
            if device.nova_flash > 0:
                device.nova_flash = max(0.0, device.nova_flash - dt)
            # 1. Boost Gate: instant free dash in the player's current movement direction (like Space!)
            if device.kind == "boost_gate" and device.cooldown <= 0 and (device.pos - game.player).length_squared() < 46 ** 2:
                device.cooldown = 4.5
                move = game.read_movement_input() if hasattr(game, "read_movement_input") else V()
                heading = move.normalize() if move.length_squared() else (
                    game.move_heading.normalize() if getattr(game, "move_heading", V()).length_squared() else game.player_facing()
                )
                if heading.length_squared():
                    game.move_heading = heading.copy()
                    game.boost_direction = heading.copy()
                    game.visual_heading = heading.copy()
                game.boost_left = max(getattr(game, "boost_left", 0.0), getattr(game, "BOOST_DURATION", 0.25) * 1.45)
                game.combat_rings.append([device.pos.copy(), 110, 0.35, device.color])
                game.burst(device.pos, device.color, 22, 0.95)
                game.combat_text(game.player - V(0, 26), "BOOST DASH!", device.color, 1.15)
                game.audio.play("boost")
                continue
            # 2. 4-Variant Defense Turret (Hold Interact 3s to activate, 5s to repair if destroyed)
            if device.kind == "turret":
                if device is channel_turret:
                    device.hold_progress += dt
                    if device.turret_state == "destroyed" and device.hold_progress >= TURRET_REPAIR_TIME:
                        device.turret_state = "idle"
                        device.used = False
                        device.hold_progress = 0.0
                        device.turret_hp = device.turret_max_hp
                        self.remember(device)
                        game.burst(device.pos, (108, 245, 164), 24, 0.9)
                        game.combat_rings.append([device.pos.copy(), 110, 0.36, (108, 245, 164)])
                        game.combat_text(device.pos - V(0, 28), "TURRET REPAIRED! HOLD E 3s", (108, 245, 164), 1.3)
                        game.audio.play("heal")
                    elif device.turret_state == "idle" and device.hold_progress >= TURRET_ACTIVATE_TIME:
                        device.turret_state = "active"
                        device.used = True
                        device.hold_progress = 0.0
                        device.turret_hp = device.turret_max_hp
                        device.hack_timer = TURRET_ACTIVE_DURATION
                        device.fire_timer = 0.0
                        self.remember(device)
                        spec = TURRET_SPECS[device.turret_kind]
                        game.burst(device.pos, spec["color"], 28, 1.1)
                        game.combat_rings.append([device.pos.copy(), 145, 0.4, spec["color"]])
                        game.combat_text(device.pos - V(0, 28), f"{spec['name']} ONLINE!", spec["color"], 1.3)
                        game.audio.play("evolve")
                else:
                    device.hold_progress = max(0.0, device.hold_progress - dt * 2.5)
                if device.turret_state == "active":
                    device.hack_timer = max(0.0, device.hack_timer - dt)
                    if device.hack_timer <= 0.0:
                        device.turret_state = "idle"
                        device.used = False
                        self.remember(device)
                        continue
                    device.fire_timer -= dt
                    if device.fire_timer <= 0 and game.mode == "playing":
                        if self._fire_turret(game, device):
                            device.fire_timer = TURRET_SPECS[device.turret_kind]["interval"]
                        else:
                            device.fire_timer = 0.15
                continue
            if (device.pos - game.player).length_squared() > 440 ** 2:
                continue
            if device.kind == "mine" and not device.used and (device.pos - game.player).length_squared() < 52 ** 2:
                self.detonate(game, device)
                if game.mode != "playing":
                    break
            elif device.kind not in ("mine", "relay") + CANISTER_KINDS + UTILITY_KINDS and not device.used:
                cycle = int((game.stage_timer + device.seed % 50) / 5.5)
                phase = (game.stage_timer + device.seed % 50) % 5.5
                if phase > 4 and device.last_trigger != cycle:
                    device.last_trigger = cycle
                    if device.kind in ("tesla", "ion", "flame"):
                        direction = game.player - device.pos
                        if direction.length_squared():
                            direction.scale_to_length(310)
                        beam_kind = "heat" if device.kind == "flame" else "blast"
                        game.danger_zones.append(DangerZone(device.pos, 12, warning=1.1, duration=.35, end=device.pos + direction, color=device.color, kind=beam_kind))
                    else:
                        point = game.player.copy() if device.kind == "meteor" else device.pos
                        kind = {"gravity": "blackhole", "stasis": "stasis", "plasma": "heat"}.get(device.kind, "blast")
                        game.danger_zones.append(DangerZone(point, 170 if kind == "blackhole" else 70 if device.kind == "meteor" else 85,
                                                            warning=1.1, duration=2.2 if kind != "blast" else .5, color=device.color, kind=kind))

    def movement_scale(self, position):
        return .58 if any(d.kind in ("spore", "ion", "stasis", "gravity") and not d.used
                          and (d.pos - position).length_squared() < 100 ** 2 for d in self.nearby(position, 110)) else 1.0

    def interact(self, game):
        # Single tap E near a turret gives clear Hold-E guidance (actual activation/repair is Hold E in update)
        turret = next((d for d in self.nearby(game.player, 115) if d.kind == "turret" and d.turret_state in ("idle", "destroyed")), None)
        if turret is not None:
            if turret.turret_state == "destroyed":
                game.save_toast, game.save_toast_timer = "HOLD [E] 5s TO REPAIR TURRET", 1.5
            else:
                game.save_toast, game.save_toast_timer = "HOLD [E] 3s TO ACTIVATE TURRET", 1.5
            return True
        relay = next((d for d in self.nearby(game.player, 90) if d.kind == "relay" and not d.used), None)
        if relay is None:
            return False
        relay.used = True
        self.remember(relay)
        game.burst(relay.pos, relay.color, 35, 1.5)
        game.combat_rings.append([relay.pos.copy(), 230, .4, relay.color])
        game.energy = min(game.energy_capacity(), game.energy + 35)
        if game.energy >= 25:
            game.energy_lock = False
        game.audio.play("shield")
        return True
