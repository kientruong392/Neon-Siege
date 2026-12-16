"""Expedition cargo, station checkpoints, consumable armor and thruster energy."""
import copy
import math
import random
import secrets
import pygame
from game.systems import progression
from game.persistence import savegame
from game.systems.progression import PART_TYPES, PART_NAMES, PARENTS
from game.entities.ships import SHIPS
from game.scenes.stations import RestWorld
from game.scenes.cinematics import RetreatSequence
from game.entities.campaign import LEVELS

V = pygame.Vector2


class VoyageSystems:
    TURN_SPEED_DEGREES = 540.0
    BOOST_ENERGY_COST = 20
    BOOST_DURATION = .30
    # Restore the pre-doubling boost baseline (205 * 5.5), still independent of
    # flight-speed upgrades, debuffs, hull choice and Lance's charge penalty.
    BOOST_SPEED = 1127.5

    def init_voyage(self):
        for key, value in progression.default_voyage().items():
            setattr(self, key, copy.deepcopy(value))
        self.run_id = secrets.token_hex(12)
        self.init_expansion()
        self.armor = float(self.armor_value())
        self.boost_direction = V(1, 0)
        self.station_origin = V()
        self.dock_return = RestWorld.ENTRY.copy()
        self.dock_anim = 0.0
        self.zoom = self.camera_zoom_base() if hasattr(self, "camera_zoom_base") else 1.0
        self.nitro = False
        self.move_heading = V(1, 0)
        self.visual_heading = self.move_heading.copy()
        self.movement_input = V()
        self.info_panel = ""
        self.station_vendor = 0
        self.station_vendor_kind = "parts"
        self.station_vendor_name = "ENGINEER"
        self.station_status = ""
        self.space_devices = None
        self.phase_notice = 0.0
        self.world_layer = None
        self.dock_saved = False
        self.dock_save_retry = 0.0
        self.scene_fade = 0.0
        self.scene_fade_hold = 0.0
        self.scene_fading_in = False
        self.retreat_sequence = None
        self.capturing_retreat = False

    def voyage_snapshot(self):
        record = {key: copy.deepcopy(getattr(self, key)) for key in progression.default_voyage()
                  if key not in ("boost_direction", "station_origin", "dock_return", "devices")}
        record["boost_direction"] = list(self.boost_direction)
        record["station_origin"] = list(self.station_origin)
        record["dock_return"] = list(self.dock_return)
        record["devices"] = self.space_devices.snapshot() if self.space_devices else []
        return record

    def restore_voyage(self, record):
        for key, value in record.items():
            if key != "devices":
                setattr(self, key, copy.deepcopy(value))
        self.boost_direction = V(record["boost_direction"])
        self.station_origin = V(record["station_origin"])
        self.dock_return = V(record["dock_return"])
        self.dock_anim = 0.0
        if self.docked:
            self.player = RestWorld.DOCK.copy()
        self.zoom = self.camera_zoom_base() if hasattr(self, "camera_zoom_base") else 1.0
        self.nitro = False
        self.move_heading = V(1, 0)
        self.visual_heading = self.move_heading.copy()
        self.movement_input = V()
        self.info_panel = ""
        self.station_vendor = 0
        self.station_vendor_kind = "parts"
        self.station_vendor_name = "ENGINEER"
        self.station_status = ""
        self.phase_notice = 0.0
        self.world_layer = None
        self.dock_saved = False
        self.dock_save_retry = 0.0
        self.scene_fade = 0.0
        self.scene_fade_hold = 0.0
        self.scene_fading_in = False

    def wallet(self):
        return max(0, self.profile["parts"] - self.spent + self.currency)

    def settle_run(self, keep, state=None):
        state = state or dict(run_id=self.run_id, currency=self.currency, spent=self.spent, cargo=self.cargo)
        identity = state["run_id"]
        if identity in self.profile["settled_runs"]:
            return True
        if state["spent"] > self.profile["parts"]:
            self.settings_status = "Bank changed since checkpoint; back up your files before continuing."
            return False
        cargo = dict(self.profile["components"])
        if keep:
            for key, count in state["cargo"].items():
                cargo[key] = min(10000, cargo.get(key, 0) + count)
        candidate = dict(self.profile,
                         parts=min(100_000_000, self.profile["parts"] - state["spent"] + (state["currency"] if keep else 0)),
                         components=cargo, settled_runs=(self.profile["settled_runs"] + [identity])[-128:])
        if not self.save_profile(candidate):
            self.settings_status = self.workshop_status
            return False
        self.profile = candidate
        if identity == self.run_id:
            self.currency = self.spent = 0
            self.cargo = {}
        return True

    def chapter_restart_checkpoint(self):
        data = copy.deepcopy(self.snapshot())
        start = self.stage.chapter * 20
        run = data["run"]
        run.update(stage_index=start, completed_levels=start, bosses_defeated=self.stage.chapter * 2, stage_cleared=False,
                   stage_timer=0.0, intermission_timer=0.0, player=[0.0, 0.0],
                   world_origin=[0.0, 0.0], health=self.max_health, shield=self.max_shield,
                   shield_charge=0.0, elapsed=0.0, spawn_timer=1.2, shot_timer=.25,
                   invincible=1.5, missile_timer=.7, charge_time=0.0,
                   prism_heat=0.0, prism_idle=0.0, prism_lock=0.0, prism_cool_delay=0.0, tempest_shots=0,
                   radiation_time=0.0, jam_time=0.0,
                   level_banner=2.4, banner_title=f"CHAPTER {self.stage.chapter + 1}: REDEPLOYMENT",
                   banner_subtitle=LEVELS[start].map_name)
        data["mode"] = self.saved_run_mode() if self.saved_run_mode() in ("upgrade", "evolution") else "playing"
        systems = progression.default_systems()
        systems["perks"] = dict(self.perks)
        if data["mode"] == "upgrade":
            systems["perk_choices"] = list(self.perk_choices)
        voyage = progression.default_voyage()
        voyage.update(run_id=secrets.token_hex(12), armor=float(self.armor_value()),energy=self.energy_capacity())
        extras = self.expansion_snapshot()
        extras.update(loots=[], placed=[], rift=None, station_broken=[], station_crimes=0, mini_spawned=False, reaper_bank=0.0, reaper_hits=0)
        data.update(extras=extras, chapter_restart=True, systems=systems, voyage=voyage,
                    pending_intel=[], enemies=[], bullets=[], bullet_hits=[], hostile_bullets=[],
                    danger_zones=[], medkits=[], boss=None, pickups=[], prop_changes=[],
                    buffs={name: 0.0 for name in self.buffs})
        if data["mode"] != "evolution":
            data["upgrade_choices"] = []
        return self.validate_save(data)

    def retreat(self):
        if not self.has_run or self.saved_run_mode() not in savegame.RUN_MODES:
            return False
        checkpoint = self.chapter_restart_checkpoint()
        if not self.settle_run(keep=True):
            self.audio.play("error")
            return False
        try:
            savegame.write(self.save_path, checkpoint)
        except savegame.SaveError:
            self.settings_status = "Cargo secured, but chapter checkpoint failed. Retry Retreat."
            self.audio.play("error")
            return False
        self.save_data = checkpoint
        self.has_run = False
        self.retreat_sequence = RetreatSequence(self)
        self.focus_code(False)
        self.volume_dragging = False
        self.change_mode("retreat")
        self.audio.set_track("battle")
        self.audio.weapon(self.ship_id,"boost")
        return True

    def complete_retreat(self):
        self.retreat_sequence = None
        self.at_station = False
        self.docked = False
        self.change_mode("main_menu")
        self.audio.set_track("harbor",0)
        self.menu_status = f"CARGO SECURED: CONTINUE TO REPLAY CHAPTER {self.stage.chapter + 1}"
        self.refresh_save()

    def skip_upgrade(self):
        if self.mode == "upgrade":
            self.perk_choices = []
            self.change_mode("playing")

    def make_station_offers(self):
        rng = random.Random(self.world_seed + self.completed_levels * 19237)
        unlocked = self.profile["crafted"]
        next_hulls = [key for key in SHIPS if PARENTS.get(key) == self.ship_id and key not in unlocked]
        if not next_hulls:
            next_hulls = [key for key in SHIPS if key != "falcon" and key not in unlocked]
        focus = rng.choice(next_hulls or [key for key in SHIPS if key != "falcon"])
        arena_vendors = getattr(getattr(self, "arena", None), "vendors", None)
        if arena_vendors is not None:
            vendor_ids = [v["vendor_id"] for v in arena_vendors if v["kind"] == "parts"]
        else:
            vendor_ids = list(range(3))
        offers = []
        for slot, vendor in enumerate(vendor_ids):
            for index, kind in enumerate(PART_TYPES):
                ship_id = focus if slot == 0 else rng.choice([key for key in SHIPS if key != "falcon"])
                # Base prices x10; Tier-1 parts then reduced by 50% (900 + index * 175).
                if SHIPS[ship_id]["tier"] == 1:
                    price = 900 + index * 175
                else:
                    price = 4800 + index * 350
                offers.append(dict(part=f"{ship_id}:{kind}", price=price, vendor=vendor, sold=False))
        return offers

    def buy_station_part(self, index):
        if self.mode != "station_shop" or not self.at_station or not 0 <= index < len(self.station_offers):
            return False
        offer = self.station_offers[index]
        if offer["vendor"] != self.station_vendor or offer["sold"] or self.wallet() < offer["price"]:
            self.station_status = "Sold out or not enough credits."
            self.audio.play("error")
            return False
        previous = (self.currency, self.spent, dict(self.cargo))
        from_run = min(self.currency, offer["price"])
        self.currency -= from_run
        self.spent += offer["price"] - from_run
        self.cargo[offer["part"]] = self.cargo.get(offer["part"], 0) + 1
        offer["sold"] = True
        # All campaign writes happen at a station, including purchases and departure.
        if not self.save_game(automatic=True):
            self.currency, self.spent, self.cargo = previous
            offer["sold"] = False
            self.station_status = "Checkpoint failed; purchase rolled back."
            return False
        self.station_status = "Part stowed. Retreat to secure cargo; final death loses this run's purchases."
        self.audio.play("heal")
        return True

    def enter_rest(self):
        self.radiation_time = self.jam_time = 0.0
        self.begin_loading("REST STATION", f"SERVICE HARBOR: CHECKPOINT {self.completed_levels:02d}")
        self.loading_frame("Constructing service harbor", .10, force=True)
        self.at_station = True
        self.station_origin = self.player.copy()
        self.player = RestWorld.ENTRY.copy()
        self.docked = False
        self.dock_return = self.player.copy()
        self.dock_anim = 0.0
        self.station_age = 0.0
        self.dock_saved = False
        self.dock_save_retry = 0.0
        self.station_status = ""
        self.clear_banner = 0.0
        self.invincible = 0.0
        self.xp_gems.clear()
        self.pickups.clear()
        self.medkits.clear()
        self.enemies.clear()
        self.bullets.clear()
        self.hostile_bullets.clear()
        self.danger_zones.clear()
        self.combat_rings = []
        self.nova_blasts = []
        self.shock_arcs = []
        self.support_beams = []
        from game.systems.heavy_weapons import clear_heavy_effects
        clear_heavy_effects(self)
        self.fan_flash = 0.0
        self.nitro = False
        self.boost_left = self.dash_remaining = self.charge_time = 0
        self.reset_weapon_motion()
        self.space_devices = None
        self.arena = RestWorld(self.stage, self.world_seed)
        self.station_offers = self.make_station_offers()
        self.loading_frame("Hangar geometry ready", .35, force=True)
        self.prepare_station_expansion()
        self.change_mode("rest")
        self.begin_scene_fade()
        self.audio.set_track("harbor",self.stage.chapter)
        self.save_game(automatic=True)
        self.prepare_world_view()

    def leave_rest(self):
        if not self.at_station or self.docked:
            return
        if self.police_active:self.escape_police()
        if not self.save_game(automatic=True):
            self.station_status="Cannot checkpoint. Check your save folder before leaving."
            return
        self.begin_frozen_scene("station_jump")

    def complete_station_jump(self):
        self.at_station=False
        self.player=self.station_origin.copy()
        self.start_level(self.stage_index+1)

    def station_interact(self):
        if not self.at_station:
            return
        if self.police_active:
            if (self.player-RestWorld.GATE).length_squared()<105**2:self.leave_rest()
            else:self.notice("SECURITY LOCKDOWN: ESCAPE THROUGH THE SOUTH GATE")
            return
        if self.docked:
            self.docked = False
            self.dock_anim = 0.0
            self.player = self.arena.clear_position(self.dock_return, self.player_radius)
            self.dock_saved = False
            self.reset_weapon_motion()
            self.save_game(automatic=True)
            self.audio.play("ui")
            return
        if (self.player - RestWorld.ENTRANCE).length_squared() < 120 ** 2:
            self.dock_return = self.player.copy()
            self.docked = True
            self.dock_anim = .7
            self.dock_saved = False
            self.boost_left = self.dash_remaining = self.charge_time = 0
            self.nitro = False
            self.reset_weapon_motion()
            self.beam_end = None
            self.audio.set_laser(False)
            self.audio.play("shield")
            return
        for vendor in getattr(self.arena, "vendors", ()):
            if (self.player - vendor["pos"]).length_squared() < vendor["interact_r"] ** 2:
                self.station_vendor = vendor["vendor_id"]
                self.station_vendor_kind = vendor["kind"]
                self.station_vendor_name = vendor["name"]
                self.station_status = ""
                self.shop_tab = "parts" if vendor["kind"] == "parts" else "serums"
                self.shop_page = 0
                self.commerce.selected = None
                self.commerce.context = None
                self.change_mode("station_shop")
                return
        if (self.player - RestWorld.GATE).length_squared() < 105 ** 2:
            self.leave_rest()

    def read_movement_input(self, keys=None):
        keys = pygame.key.get_pressed() if keys is None else keys
        k_up = self.key_for("move_up") if hasattr(self, "key_for") else pygame.K_w
        k_dn = self.key_for("move_down") if hasattr(self, "key_for") else pygame.K_s
        k_lt = self.key_for("move_left") if hasattr(self, "key_for") else pygame.K_a
        k_rt = self.key_for("move_right") if hasattr(self, "key_for") else pygame.K_d
        return V(int(keys[k_rt] or keys[pygame.K_RIGHT]) - int(keys[k_lt] or keys[pygame.K_LEFT]),
                 int(keys[k_dn] or keys[pygame.K_DOWN]) - int(keys[k_up] or keys[pygame.K_UP]))

    def update_visual_heading(self, dt):
        # Aim and combat dashes stay responsive; keyboard steering eases the
        # hull along the shortest arc, independently of its actual movement.
        if (self.boost_left > 0 or self.dash_remaining > 0
                or self.firing and self.mode in ("playing", "rest") and not self.card_panels.blocks_fire()):
            self.visual_heading = self.player_facing().copy()
            return
        angle = (self.visual_heading.angle_to(self.move_heading) + 180) % 360 - 180
        step = self.TURN_SPEED_DEGREES * max(0, dt)
        if abs(angle) <= step:
            self.visual_heading = self.move_heading.copy()
        else:
            self.visual_heading.rotate_ip(math.copysign(step, angle))

    def boost(self):
        if self.docked or self.mode not in ("playing", "rest") or self.boost_left > 0:
            return False
        god = bool(getattr(self, "cheat_enabled", False) and getattr(self, "god_mode", False))
        if not god and self.boost_cd > 0:
            return False
        if not god and (self.energy_lock or self.energy < self.BOOST_ENERGY_COST):
            self.save_toast, self.save_toast_timer = f"NEED {self.BOOST_ENERGY_COST} ENERGY TO BOOST", 1.5
            return False
        # Space is handled before simulation, so sample current keys rather
        # than last frame's input or the hull/aim direction while firing.
        movement = self.read_movement_input()
        self.movement_input = movement.copy()
        if movement.length_squared():
            self.move_heading = movement.normalize()
        self.boost_direction = self.move_heading.copy()
        self.visual_heading = self.boost_direction.copy()
        self.boost_left = self.BOOST_DURATION
        if not god:
            self.energy -= self.BOOST_ENERGY_COST
            self.energy_delay = 3
            self.boost_cd = 1.2
            if self.energy <= .01:
                self.energy_lock = True
        else:
            self.boost_cd = 0.0
            self.energy = self.energy_capacity()
            self.energy_lock = False
        self.audio.play("boost")
        return True

    def update_thrusters(self, dt, shifting=False):
        god = bool(getattr(self, "cheat_enabled", False) and getattr(self, "god_mode", False))
        self.energy_delay = 0.0 if god else max(0, self.energy_delay - dt)
        self.boost_cd = 0.0 if god else max(0, self.boost_cd - dt)
        self.nitro = bool(shifting and (god or (not self.energy_lock and self.energy > 0)) and self.boost_left <= 0)
        if god:
            self.energy = self.energy_capacity()
            self.energy_lock = False
        elif self.nitro:
            self.energy = max(0, self.energy - (22 / 3) * dt)
            self.energy_delay = 2.5
            if self.energy <= .01:
                self.energy_lock = True
                self.nitro = False
        elif self.energy_delay <= 0 and self.boost_left <= 0:
            self.energy = min(self.energy_capacity(), self.energy + self.energy_recovery_rate() * dt)
        if self.energy_lock and self.energy >= 25:
            self.energy_lock = False
        base_zoom = self.camera_zoom_base() if hasattr(self, "camera_zoom_base") else 1.0
        target = base_zoom * (.80 if self.boost_left > 0 else .89 if self.nitro else 1.0)
        self.zoom += (target - self.zoom) * min(1, dt * 7)
        return 1.75 if self.nitro else 1.0

    def move_expedition_player(self, dt, movement, shifting=False):
        if self.at_station and self.docked:
            return
        self.boost_active_frame = self.boost_left > 0
        self.movement_input = V(movement)
        if movement.length_squared():
            self.move_heading = movement.normalize()
        multiplier = self.update_thrusters(dt, shifting and movement.length_squared() > 0)
        if self.boost_left > 0:
            travel = min(dt, self.boost_left)
            self.player = self.arena.move(self.player, self.boost_direction * self.BOOST_SPEED * travel, self.player_radius)
            self.boost_left = max(0, self.boost_left - dt)
            self.burst(self.player, (89, 204, 255), 1, .3)
        elif self.dash_remaining > 0:
            self.advance_dash(dt)
        else:
            direction = movement.normalize() if movement.length_squared() else V()
            terrain_scale=self.arena.movement_scale(self.player)
            if getattr(self,"radiation_time",0)>0:
                terrain_scale*=.8
            if self.space_devices:
                terrain_scale*=self.space_devices.movement_scale(self.player)
            slowed=terrain_scale<.999
            if slowed and not self.player_slowed:
                self.combat_text(self.player-V(0,25),"SLOWED",(134,226,255))
            self.player_slowed=slowed
            speed = self.move_speed() * multiplier * terrain_scale
            if self.buffs["speed"] > 0:
                from game.entities.loot import pickup_tier_stats
                speed *= pickup_tier_stats("speed", getattr(self, "buff_tiers", {}).get("speed", 1) or 1)[0]
            gravity = V()
            if self.mode == "playing" and not getattr(self, "in_trial", False):
                gravity += self.environment.total_force(self.player, self.danger_zones)
                if self.environment.in_any_blackhole(self.player, self.danger_zones):
                    speed *= .90
                if any(zone.kind=="stasis" and zone.active and (zone.pos-self.player).length_squared()<zone.radius**2
                       for zone in self.danger_zones):
                    speed*=.6
            pull = self.arena.force(self.player) + gravity
            if pull.length_squared() > 325 ** 2:
                pull.scale_to_length(325)
            self.player = self.arena.move(self.player, (direction * speed + pull) * dt, self.player_radius)
            if self.nitro:
                self.burst(self.player, (75, 185, 255), 1, .2)

    def update_rest(self, dt):
        self.elapsed += dt
        self.station_age += dt
        self.arena.update(self.station_age, self.player)
        self.shot_timer = max(0, self.shot_timer - dt)
        from game.systems.heavy_weapons import update_heavy_fx
        update_heavy_fx(self, dt)
        self.tick_dash_cooldown(dt)
        self.dock_save_retry = max(0, self.dock_save_retry - dt)
        if self.docked:
            base_zoom = self.camera_zoom_base() if hasattr(self, "camera_zoom_base") else 1.0
            self.zoom += (base_zoom - self.zoom) * min(1, dt * 5)
            self.boost_cd = max(0, self.boost_cd - dt)
            self.energy_delay = max(0, self.energy_delay - dt)
            self.firing = False
            self.beam_end = None
            self.audio.set_laser(False)
            self.update_prism(dt, False)
            if self.dock_anim > 0:
                self.player = self.player.lerp(RestWorld.DOCK, min(1, dt / self.dock_anim))
                self.dock_anim = max(0.0, self.dock_anim - dt)
                if self.dock_anim <= .000001:
                    self.dock_anim = 0.0
                    self.player = RestWorld.DOCK.copy()
                    self.save_game(automatic=True)
            else:
                self.health = min(self.max_health, self.health + 8 * dt)
                self.armor = min(self.armor_value(), self.armor + 12 * dt)
                self.energy = min(self.energy_capacity(), self.energy + 8 * dt)
                if self.energy >= 25:
                    self.energy_lock = False
                full = self.health >= self.max_health and self.armor >= self.armor_value() and self.energy >= self.energy_capacity()
                if full and not self.dock_saved and self.dock_save_retry <= 0:
                    self.dock_saved = self.save_game(automatic=True)
                    self.dock_save_retry = 5
        else:
            keys = pygame.key.get_pressed()
            movement = self.read_movement_input(keys)
            nitro = self.is_nitro_held(keys) if hasattr(self, "is_nitro_held") else (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
            self.move_expedition_player(dt, movement, nitro)
            self.update_weapons(dt)
            # Flying directly into the Exterior Launch Gate portal departs to the next section.
            if (self.player - RestWorld.GATE).length_squared() < 56 ** 2:
                self.leave_rest()
                return
        # Training fire collides visually but never calls damage/loot/XP logic here.
        for bullet in self.bullets:
            self.advance_projectile(bullet, dt)
        self.bullets = [bullet for bullet in self.bullets[-500:] if bullet.life > 0]
        self.update_cosmetics(dt)

    def update_clear_flight(self, dt):
        self.update_weapons(dt)
        props = self.arena.crates_near(self.player, 1200)
        if self.space_devices:
            self.space_devices.ensure(self)
            props += self.space_devices.nearby(self.player, 1200, only_hittable=True)
        for bullet in self.bullets:
            self.advance_projectile(bullet, dt)
            if bullet.life <= 0:
                continue
            for prop in props:
                if prop.hp <= 0 or prop.key in bullet.prop_hits:
                    continue
                if (bullet.pos - prop.pos).length_squared() < (bullet.radius + prop.radius) ** 2:
                    bullet.prop_hits.add(prop.key)
                    self.damage_target(prop, bullet.damage)
                    if bullet.pierce:
                        bullet.pierce -= 1
                    else:
                        bullet.life = 0
                        break
        self.bullets = [b for b in self.bullets[-950:] if b.life > 0]
        self.update_cosmetics(dt)

    def update_cosmetics(self, dt):
        self.shock_arcs = [(a, b, life - dt) for a, b, life in self.shock_arcs[-48:] if life > dt]
        for blast in self.nova_blasts:
            blast.update(dt)
        self.nova_blasts = [blast for blast in self.nova_blasts if blast.life > 0]
        for actor in self.particles + self.floaters:
            actor.update(dt)
        self.particles = [p for p in self.particles[-550:] if p.life > 0]
        self.floaters = [f for f in self.floaters[-100:] if f.life > 0]
        self.shake_timer = max(0, self.shake_timer - dt)
        self.thrust_flash = max(0, self.thrust_flash - dt)
        self.fan_flash = max(0, self.fan_flash - dt)
        for ring in self.combat_rings:
            ring[2] -= dt
        self.combat_rings = [ring for ring in self.combat_rings[-60:] if ring[2] > 0]
        self.support_beams = [(a, b, life - dt) for a, b, life in self.support_beams if life > dt]

    def revive_cheat_expedition(self):
        if self.run_id in self.profile["settled_runs"]:
            self.run_id = secrets.token_hex(12)
            self.currency = self.spent = 0
            self.cargo = {}
            self.lives = 3
            self.has_run = True

    def recall_distant_enemies(self):
        half = V(self.world_size()) / (2 * self.zoom)
        for enemy in self.enemies:
            delta = enemy.pos - self.player
            # Both source and destination are outside the viewport plus a safe margin.
            if abs(delta.x) > half.x + 210 or abs(delta.y) > half.y + 210:
                enemy.pos = self.enemy_spawn_position()
                toward = self.player - enemy.pos
                enemy.facing = toward.normalize() if toward.length_squared() else V(1, 0)
                enemy.charge_time = 0
                enemy.warning = False
                enemy.cooldown = max(.7, enemy.cooldown)

    def close_info(self):
        self.info_panel = ""
