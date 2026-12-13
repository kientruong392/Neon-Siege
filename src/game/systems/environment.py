"""Bounded chapter hazards with safe openings; never replaces persistent props."""
import math
import pygame
from game.systems.hostile_ai import zone, beam, volley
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

    @property
    def storm_active(self):
        return self.storm_timer > 0 and (self.storm_duration - self.storm_timer) >= 1.1

    @property
    def radar_jammed(self):
        return self.spec.chapter == 2 and self.storm_timer > 0

    def update(self, dt, game):
        if self.spec.bonus or game.stage_cleared:
            self.storm_timer = 0.0
            self.storm_burn_tick = 0.0
            return
        game.radiation_time = max(0, game.radiation_time-dt)
        game.jam_time = max(0, game.jam_time-dt)
        self.portal_lock = max(0, self.portal_lock-dt)
        self.safe_life = max(0, self.safe_life-dt)
        self.storm_timer = max(0, self.storm_timer - dt)
        self.clock -= dt
        if self.clock <= 0:
            self.cycle += 1
            self.emit_event(game)
            intensity = {"ambient":1.35, "active":1.05, "gauntlet":.78, "surge":.9, "crosswind":.95}[self.spec.environment]
            self.clock = max(24.0, (36.0 - self.spec.number * .32) * intensity)
        if self.storm_active and game.mode == "playing":
            self.apply_storm_effects(dt, game)
        else:
            self.storm_burn_tick = 0.0
        self.apply_fields(dt, game)

    def apply_storm_effects(self, dt, game):
        kind = self.storm_kind
        if kind == "orbital":
            game.energy = max(0.0, game.energy - 4.0 * dt)
        elif kind == "plasma_storm":
            game.energy = max(0.0, game.energy - 8.0 * dt)
            game.jam_time = max(game.jam_time, 0.25)
        elif kind == "solar_flare":
            sheltered = self.safe is not None and self.safe_life > 0 and (game.player - self.safe).length_squared() <= 92 ** 2
            if not sheltered:
                self.storm_burn_tick += dt
                if self.storm_burn_tick >= 0.85:
                    self.storm_burn_tick -= 0.85
                    if game.hurt_player(12):
                        game.combat_text(game.player - V(0, 26), "SOLAR BURN", (255, 130, 68))
            else:
                self.storm_burn_tick = 0.0

    def emit_event(self, game):
        chapter=self.spec.chapter
        color=game.arena.theme["color"]
        center=game.player.copy()
        axis=V(1,0).rotate(self.cycle*71)
        self.storm_axis = axis
        if chapter==0:
            self.storm_kind = "orbital"
            self.storm_duration = self.storm_timer = 5.2
            if self.cycle%2:
                for sign in (-1,1):
                    point=center+axis.rotate(90)*sign*180
                    zone(game,point,72,1.3,1.0,color=color)
                game.notice("ORBITAL SURGE: FIRE RATE REDUCED, ENERGY DRAINING")
            else:
                origin=center-axis*360
                beam(game,origin,axis,color,720,13,1.4)
                game.notice("ORBITAL GRID LOCK: WEAPONS DISRUPTED")
        elif chapter==1:
            self.storm_kind = "meteor"
            self.storm_duration = self.storm_timer = 5.4
            # Mineral streams have a wide central passage, not a solid wall.
            for lane in (-3,-2,2,3):
                origin=center-axis*400+axis.rotate(90)*lane*78
                zone(game,origin,18,1.2,.2,origin+axis*800,color,"emp")
            game.notice("METEOR SQUALL: HEAVY CROSSWIND & DEBRIS STREAM")
            game.environment_stream = [center.copy(),axis.copy(),1.25]
        elif chapter==2:
            self.storm_kind = "plasma_storm"
            self.storm_duration = self.storm_timer = 6.2
            if self.cycle%2:
                points=[center+V(240,0).rotate(self.cycle*30+i*120) for i in range(3)]
                for a,b in zip(points,points[1:]):
                    beam(game,a,b-a,color,(b-a).length(),17,1.4)
                zone(game,center+axis*190,95,1.3,2.6,color=color,kind="emp")
                game.notice("PLASMA STORM: RADAR JAMMED, ENERGY DRAINING")
            else:
                for sign in (-1,1):
                    zone(game,center+axis*sign*170,85,1.35,.65,color=color)
                self.clouds=[(center+axis.rotate(90)*sign*130,150) for sign in (-1,1)]
                game.notice("PLASMA STORM: LOW VISIBILITY & EMP INTERFERENCE")
        elif chapter==3:
            self.storm_kind = "solar_flare"
            self.storm_duration = self.storm_timer = 5.8
            self.storm_burn_tick = 0.0
            self.safe=center+axis*95
            self.safe_life=5.8
            if self.cycle%2:
                for i in range(4):
                    zone(game,self.safe+V(240,0).rotate(i*90),130,1.5,2.4,color=color,kind="heat")
                zone(game,center-axis*180,80,1.5,2.2,color=color,kind="radiation")
                game.notice("SOLAR HEAT WAVE: TAKE COVER IN BLUE SHELTER")
            else:
                beam(game,center-axis*430+axis.rotate(90)*160,axis,color,860,27,1.6)
                zone(game,center-axis*250,410,1.4,2.1,color=color,kind="shockwave")
                game.notice("SOLAR FLARE: THERMAL BURN OUTSIDE BLUE SHELTER")
        else:
            self.storm_kind = "void_warp"
            self.storm_duration = self.storm_timer = 5.8
            if self.cycle%2:
                zone(game,center+axis*165,245,1.4,4.2,color=color,kind="blackhole")
                zone(game,center-axis*230,175,1.65,3.2,color=color,kind="repulsor")
                game.notice("VOID DISTORTION: FLIGHT SLOWED, BOOST TO ESCAPE BLACK HOLE")
            else:
                a=game.arena.clear_position(center-axis*220,45)
                b=game.arena.clear_position(center+axis*270,45)
                zone(game,a,42,1.3,4.4,b,color,"portal")
                zone(game,center+axis.rotate(90)*170,150,1.4,3.0,color=color,kind="stasis")
                game.notice("VOID DISTORTION: TIME DRAG ACTIVE, USE RIFT GATES")

    @staticmethod
    def in_blackhole(position, fields):
        for field in fields:
            if field.active and field.kind == "blackhole":
                if (field.pos - position).length_squared() < field.radius ** 2:
                    return True
        return False

    @staticmethod
    def field_force(position, fields):
        force=V()
        for field in fields:
            if not field.active or field.kind not in ("blackhole","repulsor"):
                continue
            offset=field.pos-position
            distance=offset.length()
            if 1 < distance < field.radius:
                if field.kind=="blackhole":
                    # Heavy, deliberate slow pull; gravity drag reduces walk speed so Boost/Dash is needed.
                    strength=160*(0.55+0.45*(1-distance/field.radius))
                    force+=offset/distance*strength
                else:
                    force+=offset/distance*(-180)*(1-distance/field.radius)
        if force.length_squared()>175**2:
            force.scale_to_length(175)
        return force

    def apply_fields(self,dt,game):
        fields=game.danger_zones
        for actor in game.enemies+([game.boss] if game.boss and game.boss.hp>0 else []):
            actor.pos=game.arena.move(actor.pos,self.field_force(actor.pos,fields)*dt,actor.radius)
        for shot in game.bullets+game.hostile_bullets:
            shot.vel+=self.field_force(shot.pos,fields)*dt*.9
        stream=getattr(game,"environment_stream",None)
        if stream:
            stream[2]-=dt
            if stream[2]<=0:
                center,axis,_=stream
                for lane in (-3,-2,2,3):
                    volley(game,center-axis*400+axis.rotate(90)*lane*78,axis,(0,),200,
                           (255,185,104),11,damage=28)
                game.environment_stream=None
        for field in fields:
            if not field.active:
                continue
            delta=game.player-field.pos
            if field.kind=="portal" and field.end is not None and self.portal_lock<=0:
                for source,destination in ((field.pos,field.end),(field.end,field.pos)):
                    if (game.player-source).length_squared()<34**2:
                        game.player=game.arena.clear_position(destination+V(70,0),game.player_radius)
                        game.invincible=max(game.invincible,.8)
                        self.portal_lock=1.5
                        game.burst(game.player,field.color,20,.7)
                        break
            elif field.kind=="emp" and delta.length_squared()<field.radius**2 and field.end is None:
                if game.jam_time<=0:
                    game.combat_text(game.player,"EMP INTERFERENCE",field.color)
                game.jam_time=max(game.jam_time,.3)
            elif field.kind=="radiation" and field.hits(game.player,game.player_radius):
                self.radiate(game)
            elif field.kind=="shockwave" and field.hits(game.player,game.player_radius) and delta.length_squared():
                game.player=game.arena.move(game.player,delta.normalize()*100*dt,game.player_radius)

    @staticmethod
    def radiate(game):
        if game.radiation_time<=0:
            game.combat_text(game.player,"RADIATION (4s)",(255,164,92))
        game.radiation_time=max(game.radiation_time,4.0)

    def draw(self,surface,camera,age):
        if self.spec.chapter==2 and self.clouds:
            for point,radius in self.clouds:
                center=point-camera+V(math.sin(age*.3)*25,math.cos(age*.4)*18)
                if not surface.get_rect().inflate(radius*2,radius*2).collidepoint(center):
                    continue
                cloud=pygame.Surface((radius*2,radius*2),pygame.SRCALPHA)
                for ring in range(6,0,-1):
                    pygame.draw.circle(cloud,(35,96,55,20),(radius,radius),round(radius*ring/6))
                surface.blit(cloud,center-V(radius))
        if self.safe is not None and self.safe_life>0:
            point=self.safe-camera
            pygame.draw.circle(surface,(95,219,255),point,88,2)
            for angle in range(0,360,90):
                p=point+V(92,0).rotate(angle+age*25)
                pygame.draw.circle(surface,(192,248,255),p,3)
            label(surface,"SAFE SHELTER",point+V(0,-104),(140,226,255),11)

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
            # Full-screen emerald-cyan plasma storm obscuring visibility + crackling lightning.
            layer.fill((10, 44, 24, round(150 * intensity)))
            cx, cy = w // 2, h // 2
            # Swirling storm bands sweeping across the entire viewport.
            for idx in range(7):
                sx = (cx + math.cos(age * (0.9 + idx * 0.18) + idx * 1.3) * w * 0.36)
                sy = (cy + math.sin(age * (0.7 + idx * 0.14) + idx * 2.1) * h * 0.34)
                rad = round(min(w, h) * (0.28 + (idx % 3) * 0.11))
                pygame.draw.circle(layer, (34, 155, 86, round(42 * intensity)), (round(sx), round(sy)), rad)
            # Clear a dim hazy visibility window right around the center ship.
            for r, a in ((round(min(w, h) * 0.27), round(45 * intensity)),
                         (round(min(w, h) * 0.19), round(22 * intensity))):
                pygame.draw.circle(layer, (14, 58, 32, a), (cx, cy), r)
            # Thick storm vignette around screen borders.
            pygame.draw.rect(layer, (8, 34, 18, round(185 * intensity)), (0, 0, w, h), max(28, min(w, h) // 10))
            # Crackling plasma lightning bolts flashing across the viewport.
            if int(age * 11) % 3 == 0:
                bx = int((age * 373) % max(1, w - 120)) + 60
                pts = [(bx, 0)]
                for step in range(1, 7):
                    px = bx + round(math.sin(age * 19 + step * 2.7) * 58)
                    py = round(h * step / 6)
                    pts.append((px, py))
                pygame.draw.lines(layer, (150, 255, 196, round(215 * intensity)), False, pts, 3)
                pygame.draw.lines(layer, (230, 255, 240, round(235 * intensity)), False, pts, 1)
        elif kind == "orbital":
            # Ch 1: Orbital grid surge — dim power flicker + sweeping cyan targeting scanlines.
            flicker = 0.75 + 0.25 * math.sin(age * 24)
            layer.fill((4, 16, 30, round(72 * intensity * flicker)))
            scan_y = int((age * 260) % h)
            pygame.draw.line(layer, (82, 224, 255, round(130 * intensity)), (0, scan_y), (w, scan_y), 3)
            pygame.draw.line(layer, (82, 224, 255, round(55 * intensity)), (0, (scan_y + h // 2) % h), (w, (scan_y + h // 2) % h), 1)
            pygame.draw.rect(layer, (60, 195, 255, round(110 * intensity)), (0, 0, w, h), 10)
        elif kind == "meteor":
            # Ch 2: Asteroid mineral squall — sweeping amber dust haze + fast debris streaks.
            layer.fill((42, 22, 8, round(78 * intensity)))
            axis = self.storm_axis if self.storm_axis.length_squared() else V(1, 0)
            side = axis.rotate(90)
            center = V(w / 2, h / 2)
            for i in range(28):
                prog = ((i * 0.137 + age * (1.1 + (i % 5) * 0.22)) % 1.0 - 0.5) * max(w, h) * 1.4
                lat = (((i * 73) % 100) / 100.0 - 0.5) * max(w, h) * 1.1
                p = center + axis * prog + side * lat
                q = p - axis * (38 + (i % 4) * 18)
                pygame.draw.line(layer, (255, 190, 108, round(135 * intensity)), p, q, 2)
            pygame.draw.rect(layer, (230, 130, 52, round(95 * intensity)), (0, 0, w, h), 12)
        elif kind == "solar_flare":
            # Ch 4: Supernova thermal flare — blazing amber-red glare & heat wave shimmer.
            pulse = 0.8 + 0.2 * math.sin(age * 10)
            layer.fill((120, 36, 10, round(92 * intensity * pulse)))
            for band in range(6):
                by = int((band * h / 6 + age * 140) % h)
                pygame.draw.rect(layer, (255, 145, 62, round(38 * intensity)), (0, by, w, 16))
            pygame.draw.rect(layer, (255, 92, 48, round(140 * intensity * pulse)), (0, 0, w, h), 18)
        elif kind == "void_warp":
            # Ch 5: Event Horizon cosmic distortion — dark violet edge warp & collapsing gravity rings.
            layer.fill((22, 8, 42, round(105 * intensity)))
            cx, cy = w // 2, h // 2
            max_r = round(math.hypot(cx, cy))
            for idx in range(4):
                frac = 1.0 - ((age * 0.65 + idx * 0.25) % 1.0)
                rad = max(24, round(max_r * frac))
                pygame.draw.circle(layer, (175, 102, 255, round(95 * intensity * frac)), (cx, cy), rad, 2)
            pygame.draw.rect(layer, (130, 62, 220, round(135 * intensity)), (0, 0, w, h), 18)
        surface.blit(layer, (0, 0))
