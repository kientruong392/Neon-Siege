"""Run progression, finite encounters, fabrication and accessory combat."""
import math
import random
import pygame
from game.persistence import savegame
from game.systems import progression
from game.systems.progression import UPGRADES, SHIP_COSTS, PARENTS
from game.entities.ships import SHIPS, EVOLUTION_LEVELS
from game.entities.campaign import Enemy, Boss, ENEMY_TYPES, CHAPTER_ENEMIES
from game.systems.hostile_ai import enemy_stats
from game.entities.loot import ExperienceGem, Pickup

V = pygame.Vector2


class SurvivalSystems:
    def init_systems(self):
        self.perks = {}
        self.perk_choices = []
        self.lives = 3
        self.wave = self.spawned = self.total_spawned = 0
        self.wave_delay = self.clear_timer = 0.0
        self.boss_summon = 6.0
        self.cloak_time = 0.0
        self.cloak_clock = 8.0
        self.support_clock = 0.0
        self.nova_burst_clock = 5.0
        self.dash_cooldown = self.dash_remaining = 0.0
        self.dash_power = 1.0
        self.dash_direction = V(1, 0)
        self.dash_hits = set()
        self.dash_energy_refunded = False
        self.xp_gems = []
        self.support_beams = []
        from game.systems.heavy_weapons import init_heavy_state
        init_heavy_state(self)
        self.shake_timer = 0.0
        self.fan_flash = 0.0
        self.dash_contact_frame = False
        self.reset_weapon_motion()

    def reset_weapon_motion(self):
        self.burst_remaining = 0
        self.burst_timer = 0.0
        self.burst_ship = ""
        self.burst_direction = V(1, 0)
        self.thrust_flash = 0.0
        self.thrust_direction = V(1, 0)
        self.firing = False
        self.fan_hold = 0.0

    def systems_snapshot(self, enemies):
        state = {key: getattr(self, key) for key in progression.default_systems()}
        indices = {id(enemy): index for index, enemy in enumerate(enemies)}
        state.update(perks=dict(self.perks), perk_choices=list(self.perk_choices),
                     dash_direction=list(self.dash_direction),
                     dash_hits=[indices[key] for key in self.dash_hits if key in indices],
                     xp_gems=[dict(pos=list(gem.pos), value=gem.value, life=gem.life, phase=gem.phase, rarity=gem.rarity)
                              for gem in self.xp_gems if gem.life > 0])
        return state

    def restore_systems(self, state, enemies):
        for name in progression.default_systems():
            if name not in ("dash_direction", "dash_hits", "xp_gems"):
                setattr(self, name, state[name].copy() if isinstance(state[name], (dict, list)) else state[name])
        self.dash_direction = V(state["dash_direction"])
        self.dash_hits = {id(enemies[index]) for index in state["dash_hits"]}
        # Existing save records already identify previously rewarded enemies.
        self.dash_energy_refunded = bool(self.dash_hits)
        self.xp_gems = []
        for record in state["xp_gems"]:
            gem = ExperienceGem(record["pos"], record["value"], record["rarity"])
            gem.life, gem.phase = record["life"], record["phase"]
            self.xp_gems.append(gem)
        self.support_beams = []
        self.shake_timer = self.fan_flash = 0.0
        self.dash_contact_frame = False
        self.reset_weapon_motion()

    def armor_value(self):
        return self.stat_override("armor_cap",self.hull_stat("armor") + self.perks.get("armor", 0) * 20)

    def move_speed(self):
        speed=self.stat_override("speed",self.hull_stat("move_speed") * (1 + .08 * self.perks.get("speed", 0)))
        if self.ship_id=="reaper" and getattr(self,"reaper_demon_time",0)>0:
            speed*=1.30
        if self.ship_id=="aegis" and getattr(self,"aegis_haste_time",0)>0:
            speed*=1.35
        if getattr(self, "slipstream_time", 0) > 0:
            speed *= 1.55
        if getattr(getattr(self, "sector_mission", None), "anomaly", "") == "overcharged":
            speed *= 1.15
        if getattr(self, "landmark_buff", "") == "void_ring":
            speed *= 1.35
        return speed*(.35 if self.ship_id=="lance" and self.charge_time>0 else 1)

    def pickup_radius(self):
        return self.stat_override("magnet", 60 + self.perks.get("magnet", 0) * 42)

    def crit_chance(self, ship_id=None):
        base_pct = self.hull_stat("crit_chance", ship_id) * 100.0
        bonus_pct = self.perks.get("crit", 0) * 7.0 if ship_id is None else 0.0
        if ship_id is None and getattr(self, "buffs", {}).get("crit_chance", 0) > 0:
            from game.entities.loot import pickup_tier_stats
            tier = getattr(self, "buff_tiers", {}).get("crit_chance", 1) or 1
            bonus_pct += pickup_tier_stats("crit_chance", tier)[0]
        if ship_id is None and getattr(self, "landmark_buff", "") == "caldera":
            bonus_pct += 15.0
        pct = self.stat_override("crit_chance", base_pct + bonus_pct) if ship_id is None else base_pct
        return max(0.0, min(1.0, pct / 100.0))

    def crit_damage(self, ship_id=None):
        base_pct = self.hull_stat("crit_damage", ship_id) * 100.0
        bonus_pct = self.perks.get("crit_damage", 0) * 25.0 if ship_id is None else 0.0
        if ship_id is None and getattr(self, "buffs", {}).get("crit_damage", 0) > 0:
            from game.entities.loot import pickup_tier_stats
            tier = getattr(self, "buff_tiers", {}).get("crit_damage", 1) or 1
            bonus_pct += pickup_tier_stats("crit_damage", tier)[0]
        pct = self.stat_override("crit_damage", base_pct + bonus_pct) if ship_id is None else base_pct
        return max(1.0, pct / 100.0)

    def save_profile(self, candidate=None):
        if self.profile_error:
            self.workshop_status = self.profile_error
            return False
        try:
            savegame.write(self.profile_path, self.profile if candidate is None else candidate)
            return True
        except savegame.SaveError as exc:
            self.workshop_status = str(exc)
            return False

    def award_parts(self, amount, position=None):
        amount = max(0,int(amount))
        bounty_rank = self.perks.get("bounty", 0)
        if bounty_rank > 0 and amount > 0 and not getattr(self, "at_station", False):
            amount = max(amount + 1, round(amount * (1 + 0.20 * bounty_rank)))
        if amount > 0 and not getattr(self, "at_station", False) and getattr(getattr(self, "sector_mission", None), "anomaly", "") == "rich_salvage":
            amount = max(amount + 1, round(amount * 1.35))
        previous=self.currency
        debt = min(self.extra["fine_debt"],amount)
        self.extra["fine_debt"] -= debt
        self.currency = min(100_000_000, self.currency + amount-debt)
        if amount>0:
            self.combat_text(self.player if position is None else position,
                             f"+{self.currency-previous} CREDIT"+(f" ({debt} FINE PAID)" if debt else ""),(255,221,105),1.4)

    def craft_ship(self, ship_id):
        if ship_id not in SHIPS or self.profile_error:
            return False
        if ship_id in self.profile["crafted"]:
            self.workshop_status = "Hull already unlocked."
            return False
        cheat_free = bool(getattr(self, "cheat_enabled", False))
        parent = PARENTS.get(ship_id)
        if not cheat_free and parent and parent not in self.profile["crafted"]:
            self.workshop_status = "Unlock " + SHIPS[parent]["name"] + " first."
            return False
        required = {} if cheat_free else progression.recipe(ship_id)
        if any(self.profile["components"].get(key, 0) < count for key, count in required.items()):
            self.workshop_status = "Buy this hull's frame, weapon and core at a station, then retreat to secure them."
            return False
        cargo = dict(self.profile["components"])
        for key, count in required.items():
            cargo[key] -= count
            if not cargo[key]:
                del cargo[key]
        candidate = dict(self.profile, components=cargo, crafted=self.profile["crafted"] + [ship_id])
        if not self.save_profile(candidate):
            return False
        self.profile = candidate
        self.workshop_status = SHIPS[ship_id]["name"] + (" unlocked (CHEAT: FREE)." if cheat_free else " unlocked. Deploy at an XP tier milestone.")
        self.audio.play("evolve")
        return True

    def evolution_options(self):
        next_tier = SHIPS[self.ship_id]["tier"] + 1
        if next_tier > min(2, self.level // 10):
            return ()
        branches = next((tree[self.ship_id] for tree in EVOLUTION_LEVELS.values() if self.ship_id in tree), ())
        return tuple(name for name in branches if name in self.profile["crafted"])

    def select_upgrade(self, name):
        if self.mode != "upgrade" or name not in self.perk_choices:
            return
        if self.perks.get(name, 0) >= UPGRADES[name]["limit"]:
            return
        self.perks[name] = self.perks.get(name, 0) + 1
        self.record_discovery("upgrade:"+name)
        self.perk_choices = []
        self.sync_health()
        self.max_shield = int(self.stat_override("max_shield", SHIPS[self.ship_id].get("max_shield", 0) + self.perks.get("shield", 0)))
        if name == "shield":
            self.shield = min(self.max_shield, self.shield + 1)
        self.audio.play("evolve")
        self.change_mode("playing")

    def skip_evolution(self):
        if self.mode == "evolution":
            self.upgrade_choices = ()
            self.change_mode("playing")

    def drop_xp(self, amount, position):
        if self.level >= progression.MAX_LEVEL:
            return
        if len(self.xp_gems) >= 500:
            gem = min(self.xp_gems, key=lambda item: (item.pos - position).length_squared())
            gem.value = min(1_000_000, gem.value + int(amount))
            gem.life = 60
        else:
            self.xp_gems.append(ExperienceGem(position, amount))

    def update_xp_gems(self, dt):
        for gem in self.xp_gems:
            gem.update(dt, self.player, self.pickup_radius())
            if gem.life > 0 and (gem.pos - self.player).length_squared() < (self.player_radius + 8) ** 2:
                gem.life = 0
                self.audio.play("xp")
                self.add_xp(gem.value, self.player)
                if self.mode != "playing":
                    break
        self.xp_gems = [gem for gem in self.xp_gems if gem.life > 0]

    def spawn_enemy(self, kind, position=None, fragment=False):
        enemy = Enemy(kind=kind, chapter=self.stage.chapter, position=position if position is not None else self.formation_spawn(), fragment=fragment)
        if (not fragment and not ENEMY_TYPES[kind].get("miniboss") and self.stage.number>=6
                and (self.extra["elite_wave"]!=self.wave or random.random()<self.stage.elite_chance)):
            enemy.elite=True
            enemy.value=round(enemy.value*2.5)
            self.extra["elite_wave"]=self.wave
            self.record_discovery("elite:"+kind)
        stats = enemy_stats(kind, self.stage.chapter, self.stage.number, enemy.elite, fragment)
        enemy.hp = enemy.max_hp = stats["hp"]
        enemy.speed, enemy.xp = stats["speed"], stats["xp"]
        toward = self.player - enemy.pos
        enemy.facing = toward.normalize() if toward.length_squared() else V(1, 0)
        self.enemies.append(enemy)
        self.discover("enemy:" + kind)
        return enemy

    def formation_spawn(self):
        formation = self.stage.formation
        half = V(self.world_view_size()) / 2 + V(85)
        serial = self.total_spawned
        if formation in ("pincer", "convoy", "escort", "battery", "gauntlet"):
            side = (-1 if serial % 2 else 1) if formation == "pincer" else (1 if self.wave % 2 else -1)
            offset = (V(side * half.x, random.uniform(-half.y, half.y))
                      if formation != "battery" else V(random.uniform(-half.x, half.x), -half.y))
            point = self.player + offset
            return self.arena.clear_position(point, 34)
        return self.enemy_spawn_position()

    def summon_reinforcements(self, copies=2):
        if (self.boss is None or self.boss.hp <= 0 or self.boss.stun_time > 0
                or self.boss_summon > 0 or any(e.hp > 0 for e in self.enemies)):
            return
        cap = 6 + self.stage.chapter
        kinds = list(CHAPTER_ENEMIES[self.stage.chapter]) * max(2, copies)
        self.total_spawned = 0
        for index, kind in enumerate(kinds[:cap]):
            position = self.boss.pos + V(125, 0).rotate(index * 360 / min(cap, len(kinds)))
            self.spawn_enemy(kind, position)
            self.total_spawned += 1
            self.burst(position, (180, 100, 255), 5, .45)
        self.boss_summon = 7.0

    def update_encounter(self, dt):
        if getattr(self, "in_trial", False):
            self.trial_hits = [(t, d) for t, d in self.trial_hits if self.elapsed - t <= 3.0]
            return
        if self.stage.bonus:
            from game.entities.salvage import update_bonus
            update_bonus(self, dt)
            return
        self.maybe_spawn_miniboss()
        if self.stage.boss:
            if self.boss and self.boss.hp > 0:
                if self.boss.stun_time > 0:
                    return
                if any(e.hp > 0 for e in self.enemies):
                    self.boss_summon = 7.0
                else:
                    self.boss_summon = max(0.0, self.boss_summon - dt)
                    if self.boss_summon <= 0:
                        self.summon_reinforcements()

                return
            for enemy in list(self.enemies):
                if enemy.hp > 0:
                    enemy.hp = 0
                    enemy.fragment = True
                    self.destroy_enemy(enemy)
            self.finish_level()
            return
        else:
            # Non-wave mission sectors (Anchors, Beacon, Bounty, Siege) manage their own enemy spawns & win conditions!
            mission = getattr(self, "sector_mission", None)
            if self.stage_timer > 0 and mission is not None and not mission.uses_waves():
                return
            quota = progression.wave_size(self.stage, self.wave)
            self.spawn_timer -= dt
            if self.spawned < quota and self.spawn_timer <= 0:
                count = min(2, quota - self.spawned, self.stage.live_cap - len(self.enemies))
                for _ in range(max(0, count)):
                    self.spawn_enemy(random.choices(self.stage.pool, weights=self.stage.weights, k=1)[0])
                    self.spawned += 1
                    self.total_spawned += 1
                self.spawn_timer = self.stage.spawn_interval
            complete = self.spawned >= quota and not any(enemy.hp > 0 for enemy in self.enemies)
            if complete and self.wave < self.stage.waves - 1:
                self.wave_delay += dt
                if self.wave_delay >= 1.5:
                    self.wave += 1
                    self.spawned = 0
                    self.spawn_timer = .35
                    self.wave_delay = 0
                return
        if complete:
            self.clear_timer += dt
            if self.clear_timer >= 1.0:
                self.finish_level()
        else:
            self.clear_timer = 0

    def terminal_save(self, reason):
        try:
            savegame.write(self.save_path, dict(version=savegame.VERSION, ended=True, reason=reason))
            self.save_data = None
        except savegame.SaveError:
            self.save_toast = "Could not update terminal save. Previous checkpoint remains."
            self.save_toast_timer = 5

    def fan_geometry(self):
        ship = SHIPS[self.ship_id]
        fraction = min(1, self.fan_hold / ship.get("fan_charge", 2.5))
        reach = ship["melee_range"] + (ship.get("fan_max", 260) - ship["melee_range"]) * fraction
        if self.ship_id == "reaper" and getattr(self, "reaper_demon_time", 0) > 0:
            return reach * 1.25, math.pi
        return reach, math.radians(35 + 60 * fraction)

    def aegis_rate_scale(self):
        return max(.01, self.weapon_delay() / SHIPS[self.ship_id]["fire_delay"])

    def tick_dash_cooldown(self, dt):
        # Dash travel stays physical; only recovery uses the fire-rate clock.
        travel = min(dt, self.dash_remaining)
        recovery = (dt - travel) / self.aegis_rate_scale()
        self.dash_cooldown = max(0, self.dash_cooldown - travel - recovery)

    def aegis_recovery_left(self):
        return max(0, self.dash_cooldown - self.dash_remaining) * self.aegis_rate_scale()

    def fire_thrust(self):
        if self.dash_remaining > 0 or self.shot_timer > 0:
            return
        self.thrust_direction = self.aim_direction()
        self.thrust_flash = .14
        self.shot_timer = SHIPS[self.ship_id].get("thrust_delay", .42) * self.aegis_rate_scale()
        reach = SHIPS[self.ship_id].get("thrust_range", 118)
        for target in list(self.targets(include_props=True)):
            offset = target.pos - self.player
            along = offset.dot(self.thrust_direction)
            lateral = offset - self.thrust_direction * along
            if 0 < along < reach + target.radius and lateral.length_squared() < (target.radius + 12) ** 2:
                alive=target.hp>0
                self.damage_target(target, self.weapon_damage() * .45)
                if alive:
                    self.dash_cooldown=max(0,self.dash_cooldown-.5/self.aegis_rate_scale())
        self.audio.weapon(self.ship_id,"thrust")
        self.emit_fleet_fx("slash",self.player,self.thrust_direction)

    def fire_dash(self):
        god = bool(getattr(self, "cheat_enabled", False) and getattr(self, "god_mode", False))
        if (not god and self.dash_cooldown > 0) or self.dash_remaining > 0:
            self.charge_time = 0
            return
        fraction = min(1, self.charge_time / 2)
        self.dash_remaining = .14 + .3 * fraction
        self.dash_direction = self.aim_direction()
        self.dash_power = .8 + fraction * 1.6
        self.dash_speed = (120 + 420 * fraction) / self.dash_remaining
        self.dash_cooldown = self.dash_remaining if god else (SHIPS[self.ship_id].get("dash_recovery",5) + self.dash_remaining)
        self.dash_hits = set()
        self.charge_time = 0
        self.dash_energy_refunded = False
        self.audio.weapon(self.ship_id,"dash")
        self.emit_fleet_fx("ring",self.player,self.dash_direction,scale=1.5)

    def advance_dash(self, dt):
        old = self.player.copy()
        self.dash_contact_frame = True
        # Recompute from saved duration/power, so an active dash also resumes safely.
        fraction = max(0, min(1, (self.dash_power - .8) / 1.6))
        duration = .14 + .3 * fraction
        distance = 120 + 420 * fraction
        self.player = self.arena.move(self.player, self.dash_direction * (distance / duration) * min(dt, self.dash_remaining), self.player_radius)
        self.dash_remaining = max(0, self.dash_remaining - dt)
        segment = self.player - old
        for target in self.targets(include_props=True):
            key = id(target)
            if key in self.dash_hits:
                continue
            fraction_on_path = max(0, min(1, (target.pos - old).dot(segment) / max(.0001, segment.length_squared())))
            nearest = old + segment * fraction_on_path
            if (target.pos - nearest).length_squared() < (target.radius + self.player_radius + 14) ** 2:
                self.dash_hits.add(key)
                enemy_hit = isinstance(target, (Enemy, Boss)) and target.hp > 0
                self.damage_target(target, self.weapon_damage() * self.dash_power)
                if enemy_hit and self.ship_id == "aegis" and getattr(self, "heavy_cooldown", 0.0) > 0:
                    max_cd = getattr(self, "heavy_max_cooldown", 13.0)
                    self.heavy_cooldown = max(0.0, self.heavy_cooldown - max_cd * 0.10)
                if enemy_hit and not self.dash_energy_refunded:
                    self.dash_energy_refunded = True
                    ship = SHIPS[self.ship_id]
                    refund = ship["dash_energy_min"] + (ship["dash_energy_max"] - ship["dash_energy_min"]) * fraction
                    recovered = min(refund, max(0, self.energy_capacity() - self.energy))
                    self.energy = min(self.energy_capacity(), self.energy + recovered)
                    if self.energy >= 25:
                        self.energy_lock = False
                    if recovered > .01:
                        self.combat_text(self.player, f"+{recovered:.1f} ENERGY", (102,218,255))
        self.burst(old, (107, 170, 255), 1, .35)

    def support_position(self, name, index=0):
        """One world-space anchor shared by support artwork and attacks."""
        if name in ("melee_drone", "ranged_drone", "laser"):
            radius, rate = {"melee_drone": (78, 65), "ranged_drone": (60, -45), "laser": (56, 38)}[name]
            return self.player + V(radius, 0).rotate(self.elapsed * rate)
        if name == "orbs":
            count = self.perks.get("orbs", 0) + 1
            return self.player + V(92, 0).rotate(self.elapsed * 75 + index * 360 / count)
        forward = self.player_facing()
        side = forward.rotate(90)
        offsets = {"missiles": (-39, 0), "shield": (-18, 35),
                   "cloak": (-18, -35), "repair": (-53, 0)}
        rear, lateral = offsets[name]
        return self.player + forward * rear + side * lateral

    def support_facing(self, name):
        origin = self.support_position(name)
        nearby = [target for target in self.targets() if (target.pos - self.player).length_squared() < 650 ** 2]
        if nearby:
            delta = min(nearby, key=lambda target: (target.pos - self.player).length_squared()).pos - origin
            if delta.length_squared():
                return delta.normalize()
        return self.player_facing()

    def update_support(self, dt):
        self.support_beams = [(a, b, life - dt) for a, b, life in self.support_beams if life > dt]
        self.support_clock = max(0, self.support_clock - dt)
        self.cloak_time = max(0, self.cloak_time - dt)
        self.cloak_clock = max(0, self.cloak_clock - dt)
        if self.perks.get("cloak") and self.cloak_clock <= 0:
            self.cloak_time = 2
            self.cloak_clock = max(6, 15 - self.perks["cloak"] * 2)
        nova_rank = self.perks.get("nova_burst", 0)
        if nova_rank > 0 and self.mode == "playing":
            self.nova_burst_clock = max(0.0, getattr(self, "nova_burst_clock", 5.0) - dt)
            if self.nova_burst_clock <= 0:
                reach = 155 + nova_rank * 28
                dmg = self.weapon_damage() * (0.9 + 0.35 * nova_rank)
                hit_any = False
                for target in list(self.targets()):
                    delta = target.pos - self.player
                    dist = delta.length()
                    if dist < reach + target.radius:
                        hit_any = True
                        self.damage_target(target, dmg)
                        if isinstance(target, Enemy) and target.hp > 0 and dist > 0.1:
                            target.pos = self.arena.move(target.pos, (delta / dist) * (55 + nova_rank * 14), target.radius)
                if hit_any:
                    self.combat_rings.append([self.player.copy(), reach, .38, UPGRADES["nova_burst"]["color"]])
                    self.burst(self.player, UPGRADES["nova_burst"]["color"], 18, .9)
                    self.audio.play("shield")
                    self.nova_burst_clock = max(3.4, 8.2 - nova_rank * 1.1)
                else:
                    self.nova_burst_clock = 0.6
        if self.support_clock > 0:
            return
        self.support_clock = 1.4
        targets = sorted(self.targets(), key=lambda target: (target.pos - self.player).length_squared())
        nearest = next((target for target in targets if (target.pos - self.player).length_squared() < 650 ** 2), None)
        for name in ("melee_drone", "ranged_drone", "missiles", "laser", "orbs"):
            rank = self.perks.get(name, 0)
            if not rank:
                continue
            if name == "melee_drone":
                center = self.support_position(name)
                for target in list(self.targets()):
                    if (target.pos - center).length_squared() < (target.radius + 48) ** 2:
                        self.damage_target(target, (12 + self.level * .18) * (1 + .30 * (rank - 1)))
            elif name in ("ranged_drone", "missiles") and nearest:
                origin = self.support_position(name)
                direction = nearest.pos - origin
                ship = dict(SHIPS[self.ship_id], damage=1, bullet_radius=5, shots=1, pierce=0, blast_radius=0, ricochets=0)
                bullet = self.Bullet(origin, direction.normalize() if direction.length_squared() else V(1, 0), ship,
                                     "missile" if name == "missiles" else "plasma")
                bullet.source = "support"
                bullet.damage = (4 + self.level * .10) * (1 + .25 * (rank - 1))
                bullet.homing = name == "missiles"
                bullet.vel = (direction.normalize() if direction.length_squared() else V(1, 0)) * (390 if bullet.homing else 600)
                bullet.blast_radius = 24 if bullet.homing else 0
                self.bullets.append(bullet)
            elif name == "laser" and nearest:
                origin = self.support_position(name)
                direction = nearest.pos - origin
                if direction.length_squared():
                    end = self.laser_path(direction.normalize(), origin=origin, distance=720)
                    if direction.length() <= (end - origin).length() + nearest.radius:
                        self.damage_target(nearest, (3.4 + self.level * .09) * (1 + .2 * (rank - 1)))
                        self.support_beams.append((origin.copy(), nearest.pos.copy(), .18))
            elif name == "orbs":
                for index in range(rank + 1):
                    center = self.support_position(name, index)
                    for target in list(self.targets()):
                        if (target.pos - center).length_squared() < (target.radius + 18) ** 2:
                            self.damage_target(target, 3.4 + self.level * .10)
