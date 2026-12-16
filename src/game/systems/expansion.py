"""Expedition events, consumable loadouts, recoveries and ship passives."""
import copy
import math
import random
import pygame
from game.systems import progression
from game.persistence import expansion_state
from game.entities.content import ITEMS, TUNING, tuning_limit, tuning_ranks, WorldLoot, StationJunk, tuned_value, apply_level_scale, draw_item, label, wrapped
from game.entities.ships import SHIPS, draw_ship
from game.entities.campaign import ENEMY_TYPES, MINIBOSS_TYPES, Enemy, Boss
from game.entities.loot import SupplyCrate
from game.rendering.effects import draw_neon_halo, NovaExplosion, draw_stun

V = pygame.Vector2
WHITE, CYAN, GOLD = (230,247,255), (91,231,243), (255,219,99)
SCENES = ("respawn", "death_scene", "police_scene", "station_jump")


class ExpeditionExpansion:
    def expansion_event(self, event):
        if self.mode in SCENES:
            return True
        if self.mode in ("codex","upgrade_index"):
            return self.catalog.handle(event)
        if self.mode=="workshop":
            return self.catalog.handle_workshop(event)
        if self.mode=="station_shop":
            return self.shop_event(event)
        if self.mode=="introduction":
            skip_all = event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE
            accepted = event.type==pygame.KEYDOWN and event.key in (pygame.K_RETURN,pygame.K_KP_ENTER,pygame.K_SPACE)
            if event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                pos = self.ui_mouse_position(event.pos)
                if len(self.intro_queue)>1 and pygame.Rect(624,499,116,34).collidepoint(pos):
                    skip_all = True
                else:
                    accepted = pygame.Rect(354,494,252,44).collidepoint(pos)
            if skip_all:
                self.intro_queue.clear()
                self.change_mode(self.intro_return)
            elif accepted:
                if self.intro_queue:
                    self.intro_queue.pop(0)
                if not self.intro_queue:
                    self.change_mode(self.intro_return)
            return True
        if self.pilot_panels.handle_live(event):
            return True
        return self.loadout_event(event)

    def init_expansion(self):
        from game.ui.commerce import CommerceUI
        self.commerce = CommerceUI(self)
        from game.rendering.fleet_fx import FleetVisuals
        self.fleet_visuals = FleetVisuals(self)
        self.extra = expansion_state.defaults()
        self.extra["cache_timer"] = random.uniform(300,900)
        self.world_loot = []
        self.rift_cache = None
        self.placed_items = []
        self.intro_queue = []
        self.intro_return = "playing"
        self.intro_queued = set()
        self.scene_clock = 0.0
        self.scene_frame = None
        self.scene_scaled = None
        self.scene_size = None
        self.scene_blast = None
        self.inventory_tab = "items"
        self.inventory_page = 0
        self.inventory_selected = None
        self.drag_item = None
        self.bind_slot = None
        self.shop_tab = "parts"
        self.shop_page = 0
        self.passive_flash = 0.0
        self.nova_chain_effects = []
        self.titan_beams = []
        self.rocket_target = self.player.copy()
        self.boost_active_frame = False
        self.heal_effects=[]
        self.blood_recall=self.blood_recall_amount=0.0
        self.police_active=False
        self.police_pos=V()
        self.police_age=0.0
        self.player_slowed=False
        self.drag_candidate=None
        self.drag_origin=None
        self.drag_start=None
        self.drop_quantity=None
        self.drop_count=1

    def combat_text(self,position,message,color=WHITE,life=1.2):
        self.floaters.append(self.FloatingText(V(position)-V(0,32),message,color,life))
        self.floaters=self.floaters[-160:]

    def apply_status(self,target,kind,duration):
        if not isinstance(target,(Enemy,Boss)) or target.hp<=0:return False
        field=kind+"_time"
        fresh=getattr(target,field,0)<=0
        setattr(target,field,max(getattr(target,field,0),duration))
        if fresh:
            other=getattr(target,"slow_time" if kind=="stun" else "stun_time",0)>0
            self.combat_text(target.pos-V(0,target.radius+5+18*other),"STUNNED" if kind=="stun" else "SLOWED",
                             GOLD if kind=="stun" else (134,226,255),1.1)
        return fresh

    def heal_feedback(self,amount):
        gained=min(max(0,amount),max(0,self.max_health-self.health))
        self.health=min(self.max_health,self.health+max(0,amount))
        self.combat_text(self.player-V(0,20),f"+{gained:.0f} HP",(105,255,155),1.5)
        self.heal_effects.append([self.player.copy(),1.25])
        self.heal_effects=self.heal_effects[-12:]
        return gained

    def reaper_charge_fraction(self,bank=None):
        # Preserve saved 0..30 charge units, marks and their damage bonus.
        ship=SHIPS["reaper"]
        bank=self.extra["reaper_bank"] if bank is None else bank
        return max(0,min(1,bank/(ship["blood_levels"]*ship["blood_step"])))

    def reaper_heal_amount(self,bank=None):
        ship=SHIPS["reaper"]
        fraction=self.reaper_charge_fraction(bank)
        marks=fraction*ship["blood_levels"]
        missing=max(0,self.max_health-self.health)
        per_mark=max(0,self.weapon_damage())*ship["blood_damage_ratio"]+missing*ship["blood_missing_hp_ratio"]
        # Apply every mark to the current damage and pre-release missing HP.
        # Only the normal full-health boundary limits the resulting heal.
        return min(missing,marks*per_mark)

    def expansion_snapshot(self):
        data = copy.deepcopy(self.extra)
        data["forge"] = tuning_ranks(SHIPS[self.ship_id],self.profile["tuning"].get(self.ship_id, {}))
        data["loots"] = [dict(pos=list(x.pos),kind=x.kind,amount=x.amount,key=x.key,life=x.life,age=x.age)
                         for x in self.world_loot if x.life>0][:256]
        data["rift"] = (dict(pos=list(self.rift_cache.pos),hp=self.rift_cache.hp,age=self.rift_cache.age)
                        if self.rift_cache is not None and self.rift_cache.hp>0 else None)
        data["placed"] = [dict(x,pos=list(x["pos"]),target=list(x["target"])) for x in self.placed_items if x["life"]>0]
        return data

    def restore_expansion(self, record):
        self.init_expansion()
        self.extra = copy.deepcopy(record)
        self.clean_loadout()
        for item in record["loots"]:
            loot = WorldLoot(item["pos"],item["kind"],item["amount"],item["key"])
            loot.life, loot.age = item["life"], item["age"]
            self.world_loot.append(loot)
        if record["rift"]:
            self.rift_cache = self.make_rift_cache(record["rift"]["pos"])
            self.rift_cache.hp, self.rift_cache.age = record["rift"]["hp"], record["rift"]["age"]
            progress=min(1,max(0,(self.rift_cache.age-.4)/1.6))
            self.rift_cache.portal_pos-=self.rift_cache.eject_direction*160*(1-(1-progress)**3)
        self.placed_items = [dict(item,pos=V(item["pos"]),target=V(item["target"])) for item in record["placed"]]

    def emit_fleet_fx(self,kind,position,direction=None,ship_id=None,scale=1):
        self.fleet_visuals.emit(kind,position,direction,ship_id,scale)

    def stat_override(self,key,base):
        return getattr(self,"extra",{}).get("cheats",{}).get(key,base) if self.cheat_enabled else base

    def energy_capacity(self):
        return self.stat_override("energy_cap", 100 + 20 * self.perks.get("energy_core", 0))

    def energy_recovery_rate(self):
        ranks = tuning_ranks(SHIPS[self.ship_id], self.profile["tuning"].get(self.ship_id, {}))
        core_bonus = 1 + .20 * self.perks.get("energy_core", 0)
        anomaly_bonus = 1.80 if getattr(getattr(self, "sector_mission", None), "anomaly", "") == "energy_surge" else 1.0
        lm_bonus = 2.0 if getattr(self, "landmark_buff", "") == "dreadnought" else 1.0
        return self.stat_override("energy_regen", 3.6 * (1 + .04 * ranks.get("core", 0)) * core_bonus * anomaly_bonus * lm_bonus)

    def hp_regen(self):
        return self.stat_override("regen",SHIPS[self.ship_id]["regen"]+.6*self.perks.get("repair",0)) * (.35 if getattr(self,"radiation_time",0)>0 else 1)

    def record_discovery(self,key):
        if key not in self.profile["discoveries"]:
            candidate=dict(self.profile,discoveries=self.profile["discoveries"]+[key])
            if self.save_profile(candidate):
                self.profile=candidate

    def hull_stat(self, stat, ship_id=None):
        key = ship_id or self.ship_id
        value = tuned_value(SHIPS[key],stat,tuning_ranks(SHIPS[key],self.profile.get("tuning",{}).get(key,{})))
        if ship_id is None:
            return apply_level_scale(stat, value, getattr(self, "level", 1))
        return value

    def tune_ship(self, ship_id, kind):
        if ship_id not in self.profile["crafted"] or ship_id=="falcon" or kind not in TUNING:
            return False
        rank = self.profile["tuning"].get(ship_id,{}).get(kind,0)
        cheat_free = bool(getattr(self, "cheat_enabled", False))
        count = 0 if cheat_free else rank+1
        key = f"{ship_id}:{kind}"
        if rank>=tuning_limit(SHIPS[ship_id]):
            self.workshop_status = f"Tier {SHIPS[ship_id]['tier']} upgrade is maxed at rank {tuning_limit(SHIPS[ship_id])}."
            return False
        if not cheat_free and self.profile["components"].get(key,0)<count:
            self.workshop_status = "Need more secured parts for this upgrade rank."
            return False
        candidate = copy.deepcopy(self.profile)
        if not cheat_free:
            candidate["components"][key] -= count
            if not candidate["components"][key]:
                del candidate["components"][key]
        candidate["tuning"].setdefault(ship_id,{})[kind] = rank+1
        if not self.save_profile(candidate):
            return False
        self.profile = candidate
        self.workshop_status = f"{TUNING[kind]['label']} upgraded to rank {rank+1}." + (" (CHEAT: FREE)" if cheat_free else "")
        self.audio.play("evolve")
        return True

    def discover(self, key):
        if getattr(self,"initializing",False) or key in self.profile["discoveries"]:
            return
        candidate = dict(self.profile,discoveries=self.profile["discoveries"]+[key])
        if self.save_profile(candidate):
            self.profile = candidate
        if key not in self.intro_queued:
            self.intro_queue.append(key)
            self.intro_queued.add(key)

    def introduce_ship(self, key):
        if getattr(self,"initializing",False) or key in self.profile["introduced_ships"]:
            return
        candidate = dict(self.profile,introduced_ships=self.profile["introduced_ships"]+[key])
        if self.save_profile(candidate):
            self.profile = candidate
        token = "ship:"+key
        if token not in self.intro_queued:
            self.intro_queue.append(token)
            self.intro_queued.add(token)

    def present_intro(self):
        if self.mode in ("playing","rest") and self.intro_queue:
            self.intro_return = self.mode
            self.change_mode("introduction")

    def maybe_spawn_miniboss(self):
        if self.stage.boss or self.stage.bonus or self.extra["mini_spawned"] or self.wave<1:
            return
        self.extra["mini_spawned"] = True
        if random.random() < self.stage.miniboss_chance:
            key = random.choice(MINIBOSS_TYPES[self.stage.chapter])
            self.spawn_enemy(key)
            self.save_toast, self.save_toast_timer = "RARE SIGNAL: MINI BOSS", 4

    def notice(self, message):
        self.save_toast, self.save_toast_timer = message, 2.5

    def add_world_loot(self, position, kind, amount=1, key="", burst_speed=0.0):
        origin = V(position)
        if kind == "credits":
            remaining = max(1, int(amount))
            chunks = []
            while remaining > 0:
                if remaining <= 20:
                    if remaining >= 7 and len(chunks) < 28 and random.random() < 0.6:
                        piece = random.randint(1, remaining - 1)
                    else:
                        piece = remaining
                elif len(chunks) >= 32:
                    piece = min(20, remaining)
                else:
                    piece = random.randint(1, min(20, remaining))
                piece = min(remaining, max(1, piece))
                chunks.append(piece)
                remaining -= piece
            random.shuffle(chunks)
            count = len(chunks)
            base_ang = random.uniform(0, 360)
            for idx, piece in enumerate(chunks):
                if len(self.world_loot) < 256:
                    if count > 1 or burst_speed > 0:
                        ang = base_ang + (360.0 * idx / max(1, count)) + random.uniform(-18, 18)
                        spd = (burst_speed if burst_speed > 0 else random.uniform(135, 240)) * random.uniform(0.72, 1.25)
                        vel = V(1, 0).rotate(ang) * spd
                        pos = origin + V(1, 0).rotate(ang) * random.uniform(6, 18)
                    else:
                        vel = V()
                        pos = origin.copy()
                    self.world_loot.append(WorldLoot(pos, "credits", piece, key, vel=vel))
                else:
                    self.award_parts(piece)
            return
        if len(self.world_loot) < 256:
            vel = V(1, 0).rotate(random.uniform(0, 360)) * burst_speed if burst_speed > 0 else V()
            self.world_loot.append(WorldLoot(origin, kind, amount, key, vel=vel))
        elif kind == "credits":
            self.award_parts(amount)

    def make_rift_cache(self, position):
        cache = SupplyCrate("rift:cache", position, "armored")
        cache.pos = V(position)
        cache.radius = 48
        cache.rift = True
        cache.sprite = cache.make_sprite()
        cache.hp = cache.max_hp = 1500+self.stage.chapter*350
        cache.age = 0.0
        cache.portal_pos=V(position)
        toward=self.player-cache.pos
        cache.eject_direction=toward.normalize().rotate(25) if toward.length_squared() else V(1,0)
        return cache

    def spawn_rift_cache(self):
        half = V(self.world_view_size())*.36
        for _ in range(24):
            point = self.player+V(random.uniform(-half.x,half.x),random.uniform(-half.y,half.y))
            if (point-self.player).length_squared()>120**2 and not self.arena.blocked(point,42):
                self.rift_cache = self.make_rift_cache(point)
                self.notice("RIFT SUPPLY DETECTED: DESTROY TO CLAIM")
                return True
        return False

    def open_rift_cache(self, crate):
        from game.rendering.effects import NovaExplosion
        total = random.randint(160 + self.stage.chapter * 35, 260 + self.stage.chapter * 50)
        self.add_world_loot(crate.pos, "credits", total, burst_speed=275.0)
        if random.random() < .18:
            self.add_world_loot(crate.pos + V(32, 0), "part", 1, random.choice(tuple(progression.PART_KEYS)), burst_speed=175.0)
        self.nova_blasts.append(NovaExplosion(crate.pos, 155))
        self.combat_rings.append([crate.pos.copy(), 155, .48, (191, 136, 255)])
        self.combat_rings.append([crate.pos.copy(), 110, .38, (255, 222, 102)])
        self.combat_rings.append([crate.pos.copy(), 68, .28, (245, 250, 255)])
        self.burst(crate.pos, (191, 136, 255), 42, 1.5)
        self.burst(crate.pos, (255, 222, 102), 34, 1.35)
        self.combat_text(crate.pos - V(0, 26), f"RIFT SUPPLY +{total} CR", (255, 222, 102), 1.45)
        self.shake_timer = max(self.shake_timer, .42)
        self.audio.play("nova_blast")
        self.rift_cache = None

    def on_new_stage_expansion(self):
        if not hasattr(self,"extra"):
            return
        self.extra["mini_spawned"] = False
        self.extra["elite_wave"] = -1
        self.rift_cache = None
        self.placed_items.clear()
        self.world_loot = [x for x in self.world_loot if x.kind in ("part","item")]
        if self.boss is not None:
            self.discover(f"boss:{self.stage.chapter}:{self.stage.boss_rank}")

    def spend_credits(self, amount):
        if self.wallet()<amount:
            self.notice("NOT ENOUGH CREDITS")
            return False
        from_run = min(self.currency,amount)
        self.currency -= from_run
        self.spent += amount-from_run
        return True

    def buy_item(self, key):
        if self.mode!="station_shop" or key not in ITEMS or self.extra["items"].get(key,0)>=999:
            return False
        old = self.currency,self.spent,dict(self.extra["items"])
        if not self.spend_credits(ITEMS[key]["price"]):
            return False
        self.extra["items"][key] = self.extra["items"].get(key,0)+1
        if not self.save_game(automatic=True):
            self.currency,self.spent,self.extra["items"] = old
            return False
        self.station_status = "Item stowed. Press B for inventory or drag to quick slots."
        self.audio.play("ui")
        return True

    def assign_item(self, slot, key):
        if key not in ITEMS or not self.extra["items"].get(key,0):
            return
        slots = self.extra["hotbar"]
        previous = slots[slot]
        if key in slots:
            slots[slots.index(key)] = previous
        slots[slot] = key
        self.inventory_selected = previous
        self.notice(f"QUICK SLOT {slot+1} ASSIGNED")

    def use_item(self, key):
        if self.mode not in ("playing","rest") or key not in ITEMS or not self.extra["items"].get(key,0):
            return False
        data = ITEMS[key]
        if data["effect"] in ("mine","frost_trap","tesla_trap","grenade","emp"):
            if self.docked or len(self.placed_items)>=32:
                return False
            offset = (self.mouse_position()-V(self.world_size())/2)/max(.5,self.zoom)
            if offset.length_squared()>500**2:
                offset.scale_to_length(500)
            point = self.player+offset
            self.placed_items.append(dict(kind=key,pos=self.player.copy(),target=point,life=data["duration"],pulse=0.0))
        elif data["effect"] in ("heal","energy"):
            self.extra["serums"][data["effect"]] = [float(data["duration"]),data["amount"]/data["duration"]]
        else:
            self.apply_buff(data["effect"], data["duration"], data.get("tier", 2))
        self.extra["items"][key] -= 1
        if not self.extra["items"][key]:
            del self.extra["items"][key]
            self.inventory_selected = None
        self.clean_loadout()
        self.burst(self.player,data["color"],15,.5)
        self.audio.play("heal" if data["effect"] in ("heal","energy") else "shield")
        return True

    def drop_item(self, key, amount=1):
        if key not in ITEMS or not self.extra["items"].get(key,0):
            return False
        amount=max(1,min(int(amount),self.extra["items"][key]))
        if len(self.world_loot)+math.ceil(amount/100)>256:return False
        self.extra["items"][key] -= amount
        if not self.extra["items"][key]:
            del self.extra["items"][key]
        remaining=amount
        while remaining:
            stack=min(100,remaining)
            self.add_world_loot(self.player+self.move_heading*90,"item",stack,key)
            remaining-=stack
        self.clean_loadout()
        self.inventory_selected = None
        return True

    def prepare_station_expansion(self, restoring=False):
        if not restoring:
            self.extra["station_broken"] = []
        broken = set(self.extra["station_broken"])
        self.arena.junk = [junk for junk in self.arena.junk if junk.key not in broken]
        self.shop_tab = "parts"
        self.shop_page = 0
        self.police_active=False
        if restoring and self.extra["station_crimes"]>=30:self.start_police_chase()

    def break_station_junk(self, junk):
        if junk.key in self.extra["station_broken"]:
            return
        self.extra["station_broken"].append(junk.key)
        self.extra["station_crimes"] += 1
        self.award_parts(1,junk.pos)
        self.burst(junk.pos,junk.color,7,.35)
        if self.extra["station_crimes"]==15:
            self.save_toast="SPACE POLICE WARNING: STOP DESTROYING STATION PROPERTY"
            self.save_toast_timer=6
        if self.extra["station_crimes"]>=30 and self.mode=="rest" and not self.police_active:
            self.start_police_chase()

    def start_police_chase(self):
        self.police_active=True
        self.police_age=0.0
        self.police_pos=self.player+V(0,-max(self.world_view_size())*.85)
        self.docked=False
        self.notice("SPACE POLICE PURSUIT: REACH THE SOUTH GATE TO ESCAPE")
        self.audio.set_siren(True)

    def escape_police(self):
        self.police_active=False
        self.extra["station_crimes"]=0
        self.audio.set_siren(False)
        self.notice("PURSUIT EVADED: NO FINE")

    def update_police(self,dt):
        if not self.police_active or self.mode!="rest":return
        self.police_age+=dt
        from game.scenes.stations import RestWorld
        if (self.player-RestWorld.GATE).length_squared()<105**2:
            self.escape_police()
            self.leave_rest()
            return
        offset=self.player-self.police_pos
        distance=offset.length()
        # Arrival warning gives the pilot time to run; pursuing ships then move
        # much faster than normal flight and are not trapped by station props.
        if self.police_age>.9 and distance:
            self.police_pos+=offset/distance*min(distance,(620+self.police_age*28)*dt)
        if self.police_age>1 and (self.player-self.police_pos).length_squared()<72**2:
            self.police_active=False
            self.begin_frozen_scene("police_scene")

    def begin_frozen_scene(self, mode):
        self.scene_frame = self.capture_retreat_frame()
        self.scene_scaled, self.scene_size = None,None
        self.scene_clock = 0.0
        if mode=="station_jump":
            self.audio.play("boost")
        if mode=="police_scene":self.audio.set_siren(True)
        self.scene_heading = self.player_facing().copy()
        self.scene_blast = NovaExplosion((0,0),135)
        self.change_mode(mode)
        self.audio.set_laser(False)
        self.charge_time = self.boost_left = self.dash_remaining = 0.0

    def begin_player_death(self):
        from game.systems.heavy_weapons import detonate_lance_zone
        from game.systems.status_effects import clear_player_burn
        if getattr(self, "lance_zone", None) is not None:
            detonate_lance_zone(self)
        clear_player_burn(self)
        self.lives -= 1
        if self.lives>0:
            self.begin_frozen_scene("respawn")
        else:
            self.audio.set_siren(False)
            self.settle_run(keep=False)
            self.terminal_save("defeated")
            self.begin_frozen_scene("death_scene")
            self.audio.play("nova_blast")

    def update_frozen_scene(self, dt):
        if self.mode not in SCENES:
            return False
        self.scene_clock += max(0,dt)
        if self.mode=="police_scene" and self.scene_clock>=6:self.audio.set_siren(False)
        limit = 3.0 if self.mode=="respawn" else 3.5 if self.mode=="death_scene" else 3.0 if self.mode=="station_jump" else 11.0
        if self.scene_clock<limit:
            return True
        if self.mode=="respawn":
            self.health = self.max_health
            self.shield = self.max_shield
            self.invincible = 5.0
            self.change_mode("playing")
            self.audio.play("shield")
            self.notice(f"REDEPLOYED: {self.lives} LIVES (5s INVULNERABLE)")
        elif self.mode=="death_scene":
            self.change_mode("over")
            self.audio.play("over")
        elif self.mode=="station_jump":
            self.complete_station_jump()
        else:
            penalty = min(200,self.wallet())
            self.spend_credits(penalty)
            self.extra["fine_debt"] += 200-penalty
            self.extra["station_crimes"] = 0
            self.player = self.arena.clear_position(self.arena.ENTRY,self.player_radius)
            self.change_mode("rest")
            self.station_status = "STATION VANDALISM: 200 CR FINE. Outstanding fines deduct future earnings."
            self.save_game(automatic=True)
        self.scene_frame = self.scene_scaled = None
        return True

    def fire_titan_beam(self):
        ship=SHIPS["titan"]
        direction=self.aim_direction()
        end=self.laser_path(direction)
        length=(end-self.player).length()
        candidates=[]
        for target in self.targets(include_props=True):
            offset=target.pos-self.player
            along=offset.dot(direction)
            if 0<along<=length and (offset-direction*along).length_squared()<(target.radius+7)**2:
                candidates.append((along,target))
        for _,target in sorted(candidates,key=lambda x:x[0])[:3]:
            self.damage_target(target,self.weapon_damage())
        self.titan_beams.append((self.player.copy()+direction*25,end.copy(),.14))
        for sign in (-1,1):
            side=direction.rotate(90)*sign*33
            laser=self.Bullet(self.player+direction*30+side,direction,ship)
            laser.radius=ship["side_bullet_radius"]
            laser.vel=direction*ship["side_bullet_speed"]
            laser.damage=self.weapon_damage();laser.source="titan"
            self.bullets.append(laser)
        # Fire 1 homing missile per primary shot; after 4 shots, reload for 3.0s.
        rack = getattr(self, "titan_missiles_left", 4)
        if rack > 0:
            slot_idx = max(0, min(3, 4 - rack))
            sign = (-1.5, -0.5, 0.5, 1.5)[slot_idx]
            position = self.player + direction.rotate(90) * (sign * 28)
            targets = sorted((target for target in self.targets() if (target.pos - self.player).length_squared() < 680 ** 2),
                             key=lambda target: (target.pos - self.player).length_squared())
            target_pos = targets[0].pos if targets else self.player + (self.mouse_position() - V(self.world_size()) / 2) / max(.5, self.zoom)
            mvec = target_pos - position
            if not mvec.length_squared():
                mvec = direction.copy()
                target_pos = position + direction * 120
            mdir = mvec.normalize()
            missile = self.Bullet(position, mdir, ship, "missile")
            missile.source = "titan"
            missile.aim_target = V(target_pos)
            missile.vel = mdir * ship.get("rocket_speed", 270)
            missile.damage = ship["missile_damage"] * self.weapon_damage() / ship["damage"]
            missile.radius = 8
            missile.blast_radius = 95
            missile.pierce = 0
            self.bullets.append(missile)
            self.titan_missiles_left = rack - 1
            if self.titan_missiles_left <= 0:
                self.missile_timer = ship.get("missile_delay", 3.0)
            self.audio.weapon(self.ship_id, "missile")
        self.shot_timer=self.weapon_delay()
        self.audio.weapon(self.ship_id)
        self.emit_fleet_fx("muzzle",self.player+direction*25,direction,scale=1.1)

    def nova_flower_heal(self, base=20):
        return base + 0.35 * self.weapon_damage()

    def nova_chain(self, victim, bullet):
        center = victim.pos.copy() if victim is not None else bullet.pos.copy()
        self.nova_chain_effects.append((center.copy(),center.copy(),.65))
        self.burst(center,(255,142,218),12,.7)
        is_heavy_orb = bullet.radius >= SHIPS["nova"]["bullet_radius"] * 2
        if is_heavy_orb:
            from game.systems.heavy_weapons import spawn_nova_heal_zone
            spawn_nova_heal_zone(self, center)
        elif victim is None or isinstance(victim,(Enemy,Boss)):
            if random.random()<.05:
                self.add_world_loot(center,"flower",20)
        candidates = sorted((x for x in self.targets() if x is not victim and (x.pos-center).length_squared()<175**2),
                            key=lambda x:(x.pos-center).length_squared())[:3]
        for index,target in enumerate(candidates):
            self.nova_chain_effects.append((center.copy(),target.pos.copy(),.65))
            self.damage_target(target,bullet.damage*.40)
            if not is_heavy_orb and random.random()<.05:
                self.add_world_loot(target.pos,"flower",20)
            self.burst(target.pos,(255,137,212),12,.7)
        self.audio.play("bloom")
        self.nova_chain_effects=self.nova_chain_effects[-48:]

    def update_expansion(self, dt):
        if self.mode not in ("playing","rest"):
            return
        self.fleet_visuals.update(dt)
        self.heal_effects=[[p,left-dt] for p,left in self.heal_effects if left>dt]
        self.blood_recall=max(0,self.blood_recall-dt)
        self.update_police(dt)
        if self.mode not in ("playing","rest"):return
        self.passive_flash = max(0,self.passive_flash-dt)
        self.titan_beams=[(a,b,left-dt) for a,b,left in self.titan_beams if left>dt]
        for key,(remaining,rate) in list(self.extra["serums"].items()):
            amount=min(remaining,dt)*rate
            if key=="heal":
                self.health=min(self.max_health,self.health+amount)
            else:
                self.energy=min(self.energy_capacity(),self.energy+amount)
                if self.energy>=25:
                    self.energy_lock=False
            remaining-=dt
            if remaining<=0:
                del self.extra["serums"][key]
            else:
                self.extra["serums"][key][0]=remaining
        self.nova_chain_effects = [(a,b,life-dt) for a,b,life in self.nova_chain_effects if life>dt]
        for loot in self.world_loot:
            loot.update(dt,self.player,self.pickup_radius())
            if (loot.pos-self.player).length_squared()<(self.player_radius+16)**2:
                if loot.kind=="credits":
                    self.award_parts(loot.amount,loot.pos)
                elif loot.kind=="part":
                    self.cargo[loot.key] = min(10000,self.cargo.get(loot.key,0)+1)
                    self.notice("SHIP PART RECOVERED: RETREAT TO SECURE")
                elif loot.kind=="item":
                    self.extra["items"][loot.key] = min(999,self.extra["items"].get(loot.key,0)+loot.amount)
                else:
                    self.heal_feedback(self.nova_flower_heal(loot.amount) if loot.kind=="flower" else loot.amount)
                loot.life = 0
                self.audio.play("heal" if loot.kind=="flower" else "ui")
        self.world_loot = [loot for loot in self.world_loot if loot.life>0
                           and (loot.pos-self.player).length_squared()<2400**2]
        if self.mode=="playing" and not self.stage_cleared and not self.stage.bonus:
            self.extra["cache_timer"] = max(0,self.extra["cache_timer"]-dt)
            if self.extra["cache_timer"]<=0 and self.rift_cache is None:
                if self.spawn_rift_cache():
                    self.extra["cache_timer"] = random.uniform(300,900)
            if self.rift_cache is not None:
                self.rift_cache.age += dt
                cache=self.rift_cache
                progress=min(1,max(0,(cache.age-.4)/1.6))
                cache.pos=cache.portal_pos+cache.eject_direction*160*(1-(1-progress)**3)
                cache.angle=math.sin(cache.age*.7)*7
        self.update_placed_items(dt)
        self.introduce_ship(self.ship_id)

    def update_placed_items(self, dt):
        targets = self.targets() if not self.at_station else [x for x in self.arena.junk if x.hp>0]
        for prop in self.placed_items:
            kind = prop["kind"]
            prop["life"] -= dt
            prop["pulse"] = max(0,prop["pulse"]-dt)
            if kind in ("grenade","emp"):
                prop["pos"] += (prop["target"]-prop["pos"])*min(1,dt/max(.01,prop["life"]+dt))
                triggered = prop["life"]<=0
                radius = 155
            else:
                triggered = prop["pulse"]<=0 and any((x.pos-prop["pos"]).length_squared()<100**2 for x in targets)
                radius = 135 if kind=="mine" else 115
            if triggered:
                for target in list(targets):
                    if target.hp>0 and (target.pos-prop["pos"]).length_squared()<(radius+target.radius)**2:
                        self.damage_target(target,ITEMS[kind]["amount"])
                        if isinstance(target,(Enemy,Boss)):
                            if kind in ("emp","tesla_trap"):
                                self.apply_status(target,"stun",1.5)
                            if kind=="frost_trap":
                                self.apply_status(target,"slow",2.5)
                            if kind=="grenade":
                                from game.systems.status_effects import apply_actor_burn
                                apply_actor_burn(self, target, 2.0, 14.0)
                self.combat_rings.append([prop["pos"].copy(),radius,.4,ITEMS[kind]["color"]])
                prop["pulse"] = 1.0
                if kind in ("grenade","emp","mine"):
                    prop["life"] = 0
                    self.burst(prop["pos"],ITEMS[kind]["color"],18,.7)
                    self.audio.play("explosion")
        self.placed_items = [x for x in self.placed_items if x["life"]>0]

    def draw_expansion_world(self, surface, camera):
        self.fleet_visuals.draw(surface,camera)
        for origin,left in self.heal_effects:
            age=1.25-left
            for index in range(9):
                phase=index*2.399
                p=origin-camera+V(math.cos(phase)*(18+index*3),12-index*3-age*45)
                size=3+index%3
                color=(80,round(150+105*left/1.25),125)
                draw_neon_halo(surface,p,(80,255,145),size*3,round(125*left/1.25))
                pygame.draw.line(surface,color,p-V(size,0),p+V(size,0),3)
                pygame.draw.line(surface,color,p-V(0,size),p+V(0,size),3)
        if self.police_active:
            p=self.police_pos-camera
            direction=self.player-self.police_pos
            angle=math.atan2(direction.y,direction.x)
            draw_ship(surface,p,"titan",angle,1.65,self.elapsed)
            for sign in (-1,1):
                light=p+V(0,sign*30).rotate_rad(angle)
                color=(80,163,255) if (int(self.police_age*8)+sign)%2 else (255,70,100)
                draw_neon_halo(surface,light,color,38,220)
            label(surface,"SPACE POLICE",p-V(0,62),(128,199,255),14)
        for start,end,left in self.titan_beams:
            a,b=start-camera,end-camera
            pygame.draw.line(surface,(64,33,104),a,b,14)
            pygame.draw.line(surface,(180,131,255),a,b,7)
            pygame.draw.line(surface,(241,227,255),a,b,3)
            draw_neon_halo(surface,b,(180,131,255),25,180)

        view = surface.get_rect().inflate(120,120)
        for loot in self.world_loot:
            if view.collidepoint(loot.pos-camera):
                loot.draw(surface,camera)
        for prop in self.placed_items:
            if view.collidepoint(prop["pos"]-camera):
                draw_item(surface,prop["kind"],prop["pos"]-camera,38,self.elapsed)
                if prop["kind"] not in ("grenade","emp"):
                    pygame.draw.circle(surface,ITEMS[prop["kind"]]["color"],prop["pos"]-camera,70,1)
        if self.rift_cache is not None:
            cache = self.rift_cache
            p = cache.pos-camera
            if view.collidepoint(p):
                opening=min(1,cache.age/.45)*max(0,min(1,(3-cache.age)/.7))
                portal=cache.portal_pos-camera
                if opening>0:
                    draw_neon_halo(surface,portal,(175,110,255),round(75*opening+10),130)
                    pygame.draw.ellipse(surface,(5,3,15),(portal.x-58*opening,portal.y-32*opening,116*opening,64*opening))
                    for index in range(3):
                        pygame.draw.arc(surface,(171+index*22,106+index*20,255),
                            (portal.x-62*opening,portal.y-35*opening,124*opening+1,70*opening+1),
                            self.elapsed*(index+1),self.elapsed*(index+1)+3.6,3)
                if cache.age>=.4:
                    cache.draw(surface,camera)
                    label(surface,f"RIFT SUPPLY {math.ceil(cache.hp)}/{cache.max_hp}",p+V(0,-58),(207,166,255),12)
        for a,b,life in self.nova_chain_effects:
            color=(255,130+round(80*life/.65),224)
            pygame.draw.line(surface,color,a-camera,b-camera,3)
            p=b-camera
            fade=max(0,min(1,life/.65));reach=round(12+(1-fade)*68)
            draw_neon_halo(surface,p,(243,91,196),reach+12,round(135*fade))
            pygame.draw.circle(surface,color,p,reach,max(1,round(4*fade)))
            pygame.draw.circle(surface,(255,226,248),p,max(1,round(reach*.65)),max(1,round(2*fade)))
            for index in range(6):
                petal=p+V((1-life/.65)*42,0).rotate(index*60+self.elapsed*55)
                draw_neon_halo(surface,petal,color,17,95)
                pygame.draw.circle(surface,(255,222,247),petal,3)

    def hit_station_projectile(self, bullet, previous):
        if not self.at_station or self.mode!="rest":
            return False
        if bullet.kind=="charged":return False  # Cannon sweep handles impact + full explosion.
        delta=bullet.pos-previous
        length2=delta.length_squared()
        hits=[]
        for junk in self.arena.junk:
            if junk.hp<=0:
                continue
            projected=max(0,min(1,(junk.pos-previous).dot(delta)/length2)) if length2 else 0
            if (junk.pos-(previous+delta*projected)).length_squared()<(junk.radius+bullet.radius)**2:
                hits.append((projected,junk))
        if not hits:
            return False
        t,victim=min(hits,key=lambda pair:pair[0])
        bullet.pos=previous+delta*t
        self.damage_target(victim,bullet.damage)
        if bullet.blast_radius:
            for junk in list(self.arena.junk):
                if junk is not victim and (junk.pos-bullet.pos).length_squared()<bullet.blast_radius**2:
                    self.damage_target(junk,bullet.damage*.65)
            self.combat_rings.append([bullet.pos.copy(),bullet.blast_radius,.4,bullet.color])
        bullet.life=0
        return True

    def draw_passive(self, surface, center):
        ship = SHIPS[self.ship_id]
        key = self.ship_id
        color = ship["color"]
        radius = self.player_radius+26
        phase = self.elapsed*80
        if self.boost_left>0 or self.boost_active_frame:
            pygame.draw.circle(surface,(132,231,255),center,self.player_radius+14,3)
            draw_neon_halo(surface,center,(74,174,255),self.player_radius+30,110)
        if key=="tempest":
            for index in range(10):
                p=center+V(radius,0).rotate(190+index*16)
                pygame.draw.circle(surface,GOLD if self.tempest_shots>=index*5+5 else (61,55,35),p,3)
            if self.tempest_shots>=50:
                draw_stun(surface,center,radius*.7,self.elapsed)
        elif key=="reaper":
            self.fleet_visuals.reaper_blood(surface,center,radius)
        elif key=="prism":
            fraction=1-self.prism_heat/20
            rect=pygame.Rect(center.x-radius,center.y-radius,radius*2,radius*2)
            pygame.draw.arc(surface,(255,129,75) if self.prism_lock or self.prism_idle else color,rect,math.pi,math.pi+max(.01,fraction)*math.pi,3)
            if self.prism_lock>0 or self.prism_idle>0:
                label(surface,"OVERHEAT",center-V(0,radius+15),(255,139,86),14)
        elif key in ("lance","aegis"):
            fraction=self.charge_time/max(.01,ship.get("charge_max",1))
            if key=="aegis" and self.dash_cooldown>0:
                fraction=1-min(1,self.aegis_recovery_left()/ship.get("dash_recovery",5))
            pygame.draw.arc(surface,color,(center.x-radius,center.y-radius,radius*2,radius*2),math.pi,
                            math.pi+max(.01,fraction)*math.pi,3)
        elif key=="titan":
            rack = getattr(self, "titan_missiles_left", 4)
            if rack > 0:
                fraction = rack / 4.0
            else:
                fraction = 1 - min(1, self.missile_timer / max(.01, ship.get("missile_delay", 3.0)))
            for idx, sign in enumerate((-1.5, -.5, .5, 1.5)):
                p = center + V(sign * 14, -radius)
                loaded = idx < rack
                pygame.draw.polygon(surface, color, [p + V(0, -7), p + V(5, 5), p + V(-5, 5)], 0 if loaded else 1)
            pygame.draw.arc(surface, color, (center.x - radius, center.y - radius, radius * 2, radius * 2), math.pi,
                            math.pi + max(.01, fraction) * math.pi, 2)
        else:
            count = 5 if key=="hydra" else 6 if key=="nova" else 2 if key in ("titan","bulwark","raptor") else 3 if key=="specter" else 1
            for index in range(count):
                angle=200+index*140/max(1,count-1)
                p=center+V(radius,0).rotate(angle)
                pygame.draw.circle(surface,color,p,3 if self.firing else 2)
            if key=="hydra":
                for index in range(3):
                    p=center+V(radius+5,0).rotate(phase+index*120)
                    pygame.draw.line(surface,(190,242,255),p-V(3,0),p+V(3,0),2)

    def draw_frozen_scene(self, surface):
        if self.mode not in SCENES:
            return False
        if self.scene_size!=surface.get_size():
            self.scene_size=surface.get_size()
            self.scene_scaled=pygame.transform.smoothscale(self.scene_frame,self.scene_size)
        surface.blit(self.scene_scaled,(0,0))
        center=V(surface.get_size())/2
        if self.mode=="station_jump":
            t=self.scene_clock
            surface.fill((3,7,20))
            direction=V(0,1)
            for index in range(100):
                x=(index*137.508)%surface.get_width()
                y=(index*79-t*(250+index%7*80))%surface.get_height()
                pygame.draw.line(surface,(60,150,220),(x,y),(x,y+30+t*45),1+index%2)
            draw_ship(surface,center+V(0,min(1,t/3)*70),self.ship_id,math.pi/2,.85,self.scene_clock)
            from game.rendering.effects import draw_exhaust
            draw_exhaust(surface,center+V(0,min(1,t/3)*70),direction,(100,221,255),length=80+50*t,width=4)
            label(surface,"HYPERSPACE: NEXT SECTION",(center.x,62),CYAN,25)
            if t<.5:
                self.scene_scaled.set_alpha(round(255*(1-t/.5)));surface.blit(self.scene_scaled,(0,0))
            if t>2.6:
                fade=pygame.Surface(surface.get_size());fade.set_alpha(round(255*(t-2.6)/.4));surface.blit(fade,(0,0))
            return True
        if self.mode=="police_scene" and self.scene_clock>=6:
            surface.fill((0,0,0))
            label(surface,"SPACE AUTHORITY: PENALTY NOTICE",center-V(0,70),(112,182,255),27)
            label(surface,"DESTRUCTION OF STATION PROPERTY",center-V(0,18),WHITE,17)
            label(surface,"FINE: 200 CREDITS",center+V(0,35),GOLD,30)
            label(surface,f"RETURNING TO STATION IN {max(1,math.ceil(11-self.scene_clock))}s",center+V(0,90),WHITE,14)
            return True
        shade=pygame.Surface(surface.get_size(),pygame.SRCALPHA)
        shade.fill((3,8,22,110))
        surface.blit(shade,(0,0))
        if self.mode=="respawn":
            label(surface,"HULL LOST: REDEPLOYING",center-V(0,80),GOLD,29)
            label(surface,str(max(1,math.ceil(3-self.scene_clock))),center,CYAN,66)
            label(surface,f"{self.lives} LIVES REMAIN",center+V(0,70),WHITE,16)
        elif self.mode=="death_scene":
            if self.scene_clock<.4:
                draw_ship(surface,center,self.ship_id,self.scene_clock*9,1.0,self.scene_clock)
            blast=self.scene_blast
            blast.pos=center
            blast.life=max(0,blast.maximum-max(0,self.scene_clock-.25))
            if blast.life>0:
                blast.draw(surface,V())
            label(surface,"SIGNAL LOST",center+V(0,150),(255,108,135),32)
        else:
            t=min(1,self.scene_clock/2)
            departing=max(0,min(1,(self.scene_clock-4)/2))
            ship=center+V(0,-surface.get_height()*.6*(1-t)-95-departing*surface.get_height()*.7)
            taken=max(0,min(1,(self.scene_clock-2)/1.5))
            prisoner=center.lerp(ship+V(0,75),taken)
            draw_ship(surface,prisoner,self.ship_id,-math.pi/2,1.0,self.scene_clock)
            if taken>0:
                pygame.draw.line(surface,(115,199,255),ship+V(0,35),prisoner,2)
            draw_ship(surface,ship,"titan",math.pi/2,1.8,self.scene_clock)
            for sign in (-1,1):
                light=ship+V(sign*37,-12)
                draw_neon_halo(surface,light,(75,154,255) if int(self.scene_clock*7)%2 else (255,86,111),42,200)
            band=pygame.Surface((surface.get_width(),108),pygame.SRCALPHA)
            band.fill((12,4,8,185))
            surface.blit(band,(0,round(center.y-54)))
            pygame.draw.line(surface,(255,68,86),(0,round(center.y-54)),(surface.get_width(),round(center.y-54)),2)
            pygame.draw.line(surface,(255,68,86),(0,round(center.y+54)),(surface.get_width(),round(center.y+54)),2)
            label(surface,"BUSTED",center,(255,68,86),86)
            if self.scene_clock>5:
                fade=pygame.Surface(surface.get_size());fade.set_alpha(round(255*min(1,self.scene_clock-5)));surface.blit(fade,(0,0))
        return True
