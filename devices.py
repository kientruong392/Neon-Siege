"""Streamed drifting mines, explosive pods and energy-only charging relays."""
import math
import random
import pygame
from terrain_art import float_offset, stable_seed
from environment_art import ART
V = pygame.Vector2
COLORS = {"mine": (255, 95, 110), "barrel": (255, 173, 75), "relay": (101, 227, 255)}


class SpaceDevice:
    def __init__(self, key, anchor, kind):
        self.key, self.anchor, self.kind = key, V(anchor), kind
        self.pos = V(anchor)
        self.radius = 15 if kind == "mine" else 21
        self.hp = 22.0 if kind == "mine" else 38.0 if kind == "barrel" else 80.0
        self.used = False
        self.color = COLORS[kind]
        self.seed = stable_seed(key)
        self.age = 0.0

    def draw(self, surface, camera):
        point = self.pos - camera
        size = {"mine": 48, "barrel": 48, "relay": 65}[self.kind]
        ART.draw(surface, self.kind, point, size, self.seed % 360, dim=self.used)
        if not self.used:
            color = self.color if self.kind != "mine" or math.sin(self.age * 7) > 0 else (92, 35, 30)
            pygame.draw.circle(surface, color, point, 2)

class SpaceDevices:
    def __init__(self, records=()):
        self.chunks = {}
        self.history = {item["key"]: dict(item) for item in records}

    def snapshot(self):
        return list(self.history.values())[-512:]

    def remember(self, device):
        self.history[device.key] = dict(key=device.key, hp=max(0, device.hp), used=device.used)
        while len(self.history) > 512:
            del self.history[next(iter(self.history))]

    def ensure(self, game):
        arena = game.arena
        for key in list(self.chunks):
            if key not in arena.chunks:
                del self.chunks[key]
        for key in arena.chunks:
            if key in self.chunks:
                continue
            rng = random.Random(stable_seed(arena.seed, game.stage_index, *key, "devices"))
            devices = []
            # At least one device per source chunk, with a mixed interaction palette.
            for slot in range(rng.randint(1, 3)):
                anchor = V(key[0] * 512 + rng.randint(50, 462), key[1] * 512 + rng.randint(50, 462))
                if (anchor - arena.origin).length_squared() < (470 if game.stage.boss else 150) ** 2:
                    continue
                kind = rng.choices(("mine", "barrel", "relay"), (5, 4, 1), k=1)[0]
                devices.append(SpaceDevice(f"{key[0]}:{key[1]}:{slot}", anchor, kind))
            if arena.key(arena.origin) == key and not game.stage.boss:
                for slot, (offset, kind) in enumerate(((V(-170, 180), "mine"), (V(245, 75), "barrel"), (V(-240, -85), "relay")), 100):
                    # Opening a sector no longer guarantees a free energy refill.
                    if kind == "relay" and rng.random() >= .25:
                        continue
                    devices.append(SpaceDevice(f"{key[0]}:{key[1]}:{slot}", arena.origin + offset, kind))
            for device in devices:
                state = self.history.get(device.key)
                if state:
                    device.hp, device.used = state["hp"], state["used"]
            self.chunks[key] = devices
        for devices in self.chunks.values():
            for device in devices:
                device.age = game.stage_timer
                device.pos.update(device.anchor + arena.flow + float_offset(device.seed, game.stage_timer, 25))

    def nearby(self, position, distance=1000):
        return [device for items in self.chunks.values() for device in items
                if device.hp > 0 and (device.pos - position).length_squared() < distance ** 2]

    def detonate(self, game, device):
        if device.used:
            return
        device.used = True
        device.hp = 0
        self.remember(device)
        radius = 90 if device.kind == "mine" else 135
        game.burst(device.pos, device.color, 32, 1.3)
        game.combat_rings.append([device.pos.copy(), radius, .4, device.color])
        game.audio.play("explosion")
        if (game.player - device.pos).length_squared() < (radius + game.player_radius) ** 2:
            game.hurt_player(24 if device.kind == "mine" else 32)
        # Explosions can be used against enemies, but do not recursively chain props.
        for target in list(game.targets()):
            if (target.pos - device.pos).length_squared() < (radius + target.radius) ** 2:
                game.damage_target(target, 65 if device.kind == "mine" else 110)

    def hit(self, game, device):
        if device.hp <= 0:
            if device.kind == "relay":
                device.used = True
                self.remember(device)
                game.burst(device.pos, device.color, 15)
            else:
                self.detonate(game, device)
        else:
            self.remember(device)

    def update(self, dt, game):
        self.ensure(game)
        if game.stage_cleared:
            return
        for device in self.nearby(game.player, 120):
            if device.kind == "mine" and not device.used and (device.pos - game.player).length_squared() < 52 ** 2:
                self.detonate(game, device)
                if game.mode != "playing":
                    break

    def interact(self, game):
        relay = next((d for d in self.nearby(game.player, 85) if d.kind == "relay" and not d.used), None)
        if relay is None:
            return False
        relay.used = True
        self.remember(relay)
        game.burst(relay.pos, relay.color, 35, 1.5)
        game.combat_rings.append([relay.pos.copy(), 230, .4, relay.color])
        # Charging only: never damage, stun or erase hostile projectiles.
        game.energy = min(100, game.energy + 35)
        if game.energy >= 25:
            game.energy_lock = False
        game.audio.play("shield")
        return True
