"""Streamed drifting mines, explosive pods and energy-only charging relays."""
import math
import random
import pygame
from game.rendering.terrain_art import float_offset, stable_seed
from game.rendering.environment_art import ART
V = pygame.Vector2
COLORS = {"mine": (255,95,110), "barrel": (255,194,99), "relay": (101,227,255),
          "tesla": (101,196,255), "meteor": (255,185,104), "spore": (112,248,164),
          "ion": (105,245,145), "plasma": (255,117,88), "flame": (255,175,82),
          "gravity": (182,127,255), "stasis": (155,177,255)}
THEMES = (("mine","tesla"),("mine","meteor"),("spore","ion"),("plasma","flame"),("gravity","stasis"))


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
        self.last_trigger = -1

    def draw(self, surface, camera):
        point = self.pos-camera
        if self.kind in ("mine","barrel","relay"):
            ART.draw(surface,self.kind,point,{"mine":48,"barrel":42,"relay":65}[self.kind],self.seed%360,dim=self.used)
        else:
            from game.rendering.effects import draw_neon_halo
            draw_neon_halo(surface,point,self.color,48,110)
            t=self.age
            dark=(13,30,22) if self.kind in ("spore","ion") else (13,25,43)
            kind=self.kind
            if kind in ("tesla","ion"):
                for sign in (-1,1):
                    p=point+V(sign*21,0)
                    pygame.draw.rect(surface,dark,(p.x-7,p.y-18,14,36),border_radius=4)
                    pygame.draw.rect(surface,self.color,(p.x-7,p.y-18,14,36),2,border_radius=4)
                arc=[point+V(-19,0),point+V(-7,math.sin(t*13)*12),point+V(6,-math.sin(t*17)*10),point+V(19,0)]
                pygame.draw.lines(surface,self.color,False,arc,3)
            elif kind=="meteor":
                vertices=[point+V(r,0).rotate(i*60+17) for i,r in enumerate((25,18,30,22,29,19))]
                pygame.draw.polygon(surface,dark,vertices)
                pygame.draw.polygon(surface,self.color,vertices,2)
                pygame.draw.lines(surface,(255,234,184),False,[point+V(-12,-8),point+V(0,4),point+V(10,-13)],2)
            elif kind=="spore":
                for i in range(5):
                    p=point+V(17,0).rotate(i*72+t*12)
                    pygame.draw.circle(surface,self.color,p,8,2)
                pygame.draw.circle(surface,dark,point,12)
                pygame.draw.circle(surface,self.color,point,12,2)
            elif kind in ("plasma","flame"):
                triangle=[point+V(29,0).rotate(i*120-90) for i in range(3)]
                pygame.draw.polygon(surface,dark,triangle)
                pygame.draw.polygon(surface,self.color,triangle,3)
                for sign in (-1,1):
                    pygame.draw.lines(surface,(255,221,118),False,[point+V(sign*11,10),point+V(sign*6,-4),point+V(0,-17)],2)
            elif kind=="gravity":
                pygame.draw.circle(surface,(2,3,12),point,19)
                for r in (20,28):
                    pygame.draw.arc(surface,self.color,(point.x-r,point.y-r,r*2,r*2),t,t+4.6,3)
                pygame.draw.ellipse(surface,(229,186,255),(point.x-34,point.y-9,68,18),2)
            else:
                for sign in (-1,1):
                    pygame.draw.lines(surface,self.color,False,[point+V(-20,sign*24),point+V(20,sign*24),point+V(-14,-sign*17)],2)
                pygame.draw.circle(surface,(218,236,255),point,5)
            if (self.age+self.seed%50)%5.5>4:
                pygame.draw.circle(surface,(255,226,149),point,42,2)
            pygame.draw.circle(surface,(3,5,16) if self.kind=="gravity" else self.color,point,14 if self.kind=="gravity" else 4)
        if not self.used:
            pygame.draw.circle(surface,self.color,point,2)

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
            # Few early hazards, ramping independently within each chapter.
            number=game.stage.number
            hazards=int(rng.random()<.12+.038*(number-1))+int(number>=6 and rng.random()<(number-5)*.04)
            for slot in range(hazards+1):
                anchor = V(key[0] * 512 + rng.randint(50, 462), key[1] * 512 + rng.randint(50, 462))
                if (anchor - arena.origin).length_squared() < (470 if game.stage.boss else 150) ** 2:
                    continue
                kind = rng.choice(THEMES[game.stage.chapter]) if slot<hazards else ("relay" if rng.random()<.07 else "barrel")
                devices.append(SpaceDevice(f"{key[0]}:{key[1]}:{slot}", anchor, kind))
            if arena.key(arena.origin) == key and not game.stage.boss:
                for slot, (offset, kind) in enumerate(((V(-170, 180), "mine"), (V(245, 75), "barrel"), (V(-240, -85), "relay")), 100):
                    # Opening a sector no longer guarantees a free energy refill.
                    if kind=="mine" and (number<3 or rng.random()>.1*number):
                        continue
                    if kind=="relay" and rng.random()>=.20:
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
        if device.kind == "barrel":
            game.add_world_loot(device.pos,"credits",random.randint(8,20))
            game.burst(device.pos,device.color,8,.35)
            game.audio.play("ui")
            return
        radius = 155 if device.kind == "mine" else 135
        game.burst(device.pos, device.color, 32, 1.3)
        game.combat_rings.append([device.pos.copy(), radius, .4, device.color])
        from game.rendering.effects import NovaExplosion
        game.nova_blasts.append(NovaExplosion(device.pos,radius))
        game.shake_timer=max(game.shake_timer,.32)
        game.audio.play("mine_blast")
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
            elif device.kind in ("mine", "barrel"):
                self.detonate(game, device)
            else:
                device.used = True
                self.remember(device)
                game.burst(device.pos,device.color,12,.5)
        else:
            self.remember(device)

    def update(self, dt, game):
        self.ensure(game)
        if game.stage_cleared:
            return
        from game.entities.campaign import DangerZone
        for device in self.nearby(game.player, 440):
            if device.kind == "mine" and not device.used and (device.pos - game.player).length_squared() < 52 ** 2:
                self.detonate(game, device)
                if game.mode != "playing":
                    break
            elif device.kind not in ("mine","barrel","relay") and not device.used:
                cycle = int((game.stage_timer+device.seed%50)/5.5)
                phase = (game.stage_timer+device.seed%50)%5.5
                if phase > 4 and device.last_trigger != cycle:
                    device.last_trigger = cycle
                    if device.kind in ("tesla","ion","flame"):
                        direction = game.player-device.pos
                        if direction.length_squared():
                            direction.scale_to_length(310)
                        game.danger_zones.append(DangerZone(device.pos,12,warning=1.1,duration=.35,end=device.pos+direction,color=device.color))
                    else:
                        point = game.player.copy() if device.kind=="meteor" else device.pos
                        kind={"gravity":"blackhole","stasis":"stasis","plasma":"heat"}.get(device.kind,"blast")
                        game.danger_zones.append(DangerZone(point,170 if kind=="blackhole" else 70 if device.kind=="meteor" else 85,
                                                          warning=1.1,duration=2.2 if kind!="blast" else .5,color=device.color,kind=kind))

    def movement_scale(self, position):
        return .58 if any(d.kind in ("spore","ion","stasis","gravity") and not d.used
                          and (d.pos-position).length_squared()<100**2 for d in self.nearby(position,110)) else 1.0

    def interact(self, game):
        relay = next((d for d in self.nearby(game.player, 85) if d.kind == "relay" and not d.used), None)
        if relay is None:
            return False
        relay.used = True
        self.remember(relay)
        game.burst(relay.pos, relay.color, 35, 1.5)
        game.combat_rings.append([relay.pos.copy(), 230, .4, relay.color])
        # Charging only: never damage, stun or erase hostile projectiles.
        game.energy = min(game.energy_capacity(), game.energy + 35)
        if game.energy >= 25:
            game.energy_lock = False
        game.audio.play("shield")
        return True
