"""Chapter-specific hostile behavior; shared primitives, distinct counterplay."""
import math
import pygame
from game.entities.campaign import ENEMY_TYPES, DangerZone

V = pygame.Vector2


def enemy_stats(kind, chapter, number=1, elite=False, fragment=False):
    data = ENEMY_TYPES[kind]
    progress = chapter * 20 + number - 1
    return dict(hp=(20 if fragment else data["hp"] * 20) * (1 + progress * .026) * (2.4 if elite else 1),
                speed=(220 if fragment else data["speed"]) * (1 + chapter * .05 + (number - 1) * .004) * (1.18 if elite else 1),
                xp=max(1, round((6 if fragment else data["xp"]) * .55 * (1 + progress * .016))) * (3 if elite else 1),
                damage=data["damage"] * (1 + progress * .013) * (1.5 if elite else 1))


def zone(game, point, radius=60, warning=.9, duration=.4, end=None, color=(255, 120, 110), kind="blast"):
    if len(game.danger_zones) < 90:
        result = DangerZone(point, radius, warning, duration, end, color, kind)
        game.danger_zones.append(result)
        return result


def volley(game, origin, direction, angles, speed, color, radius=5, damage=None, turn=0, status=""):
    for angle in angles:
        before = len(game.hostile_bullets)
        game.emit_hostile(origin, V(direction).rotate(angle), speed, radius, color)
        if len(game.hostile_bullets) > before:
            shot = game.hostile_bullets[-1]
            shot.turn_rate, shot.status = turn, status
            if damage is not None:
                shot.damage = damage


def ring(game, origin, count, rotation, speed, color, gap=90, turn=0):
    # At least a 60-degree escape wedge in every circular pattern.
    angles = [rotation + i * 360 / count for i in range(count)
              if abs((i * 360 / count - gap + 180) % 360 - 180) > 34]
    volley(game, origin, (1, 0), angles, speed, color, turn=turn)


def beam(game, origin, direction, color, length=700, width=12, warning=.85, kind="blast"):
    direction = V(direction)
    if not direction.length_squared():
        return
    zone(game, origin, width, warning, .3, V(origin) + direction.normalize() * length, color, kind)


def avoid_obstacles(actor, movement, dt, game):
    """Steer smoothly around blocking terrain before resuming pursuit."""
    speed = movement.length()
    if speed < 1.0 or not game or not hasattr(game.arena, "blocked"):
        return movement
    desired = movement / speed
    pad = actor.radius + 5
    near_probe = actor.radius + 26
    far_probe = actor.radius + 68
    ahead_blocked = (game.arena.blocked(actor.pos + desired * near_probe, pad)
                     or game.arena.blocked(actor.pos + desired * far_probe, pad))
    avoid_timer = max(0.0, getattr(actor, "_avoid_timer", 0.0) - dt)
    avoid_sign = getattr(actor, "_avoid_sign", 1)
    if ahead_blocked:
        best = None
        for mag in (35, 65, 95, 130, 160):
            for sign in (avoid_sign, -avoid_sign):
                cand = desired.rotate(sign * mag)
                if not game.arena.blocked(actor.pos + cand * near_probe, pad):
                    if not game.arena.blocked(actor.pos + cand * far_probe, pad):
                        best = (cand, sign)
                        break
                    if best is None:
                        best = (cand, sign)
            if best is not None and not game.arena.blocked(actor.pos + best[0] * far_probe, pad):
                break
        if best is not None:
            cand, sign = best
            actor._avoid_sign = sign
            actor._avoid_timer = 0.42
            movement = cand * speed
    elif avoid_timer > 0:
        # Keep slight lateral clearance briefly while rounding a corner so we don't oscillate.
        actor._avoid_timer = avoid_timer
        side = desired.rotate(avoid_sign * 35)
        if not game.arena.blocked(actor.pos + side * near_probe, pad):
            movement = (desired * 0.68 + side * 0.32).normalize() * speed
    else:
        actor._avoid_timer = 0.0
    # Gentle contour repulsion from very close solid blocks.
    if hasattr(game.arena, "nearby"):
        repel = V()
        for obstacles, _ in game.arena.nearby(actor.pos, actor.radius + 55):
            for rect in obstacles:
                closest = V(max(rect.left, min(actor.pos.x, rect.right)),
                            max(rect.top, min(actor.pos.y, rect.bottom)))
                away = actor.pos - closest
                dist = away.length()
                clearance = actor.radius + 16
                if 0.01 < dist < clearance:
                    repel += (away / dist) * ((clearance - dist) / clearance)
        if repel.length_squared():
            movement = (movement + repel.normalize() * speed * 0.65)
            if movement.length() > speed * 1.15:
                movement.scale_to_length(speed * 1.15)
    return movement


def update_enemy(actor, dt, target, game):
    from game.systems.status_effects import update_actor_burn, FROZEN_CHILL_DURATION
    actor.age += dt
    actor.hit_flash = max(0, actor.hit_flash - dt)
    update_actor_burn(actor, dt, game)
    if actor.hp <= 0:
        return
    frozen = getattr(actor, "frozen_time", 0.0)
    if frozen > 0.0:
        actor.frozen_time = max(0.0, frozen - dt)
        if actor.frozen_time <= 0.0:
            actor.frost_chill_time = max(getattr(actor, "frost_chill_time", 0.0), FROZEN_CHILL_DURATION)
        actor.slow_time = max(0, actor.slow_time - dt)
        return
    chill = getattr(actor, "frost_chill_time", 0.0)
    if chill > 0.0:
        actor.frost_chill_time = max(0.0, chill - dt)
    slow = actor.slow_time > 0 or chill > 0.0
    actor.slow_time = max(0, actor.slow_time - dt)
    if actor.stun_time > 0:
        actor.stun_time = max(0, actor.stun_time - dt)
        return
    actor.rotation += dt * 1.1
    actor.cooldown -= dt
    actor.state_time = max(0, actor.state_time - dt)
    if getattr(actor, "pull_time", 0.0) > 0.0:
        actor.pull_time = max(0.0, actor.pull_time - dt)
        if game and game.mode == "playing" and not getattr(game, "in_trial", False):
            actor._pull_target = game.player.copy()
            to_actor = actor.pos - game.player
            pdist = to_actor.length()
            if getattr(game, "boost_left", 0.0) <= 0.0 and actor.radius + game.player_radius + 14 < pdist < 395:
                pull_spd = 175.0 * (0.48 + 0.52 * (1.0 - pdist / 395.0))
                game.player = game.arena.move(game.player, (to_actor / pdist) * (pull_spd * dt), game.player_radius)
        else:
            actor._pull_target = None
    # Nearby enemies prioritize attacking and destroying active defense turrets!
    turret_target = None
    if game and getattr(game, "space_devices", None):
        near_turrets = game.space_devices.active_turrets(actor.pos, 340.0)
        if near_turrets:
            turret_target = min(near_turrets, key=lambda t: (t.pos - actor.pos).length_squared())
            target = turret_target.pos
            hit_cd = max(0.0, getattr(actor, "_turret_hit_cd", 0.0) - dt)
            if hit_cd <= 0.0 and (turret_target.pos - actor.pos).length_squared() <= (actor.radius + turret_target.radius + 10) ** 2:
                dmg = ENEMY_TYPES[actor.kind]["damage"] * (1 + game.stage_index * 0.013) * (1.5 if actor.elite else 1.0)
                game.space_devices.damage_turret(game, turret_target, dmg)
                hit_cd = 0.65
            actor._turret_hit_cd = hit_cd
    offset = V(target) - actor.pos
    distance = offset.length()
    direction = offset / distance if distance else V(1, 0)
    data = ENEMY_TYPES[actor.kind]
    attack = data["attack"]
    previous_warning = actor.warning
    actor.warning = actor.cooldown < .85
    if actor.charge_time<=0 and actor.state_time<=0 and (not previous_warning or actor.cooldown > .45):
        actor.locked_direction = direction
    pursuit = 1.32 if distance > 420 else 1.0
    effective_speed = actor.speed * pursuit
    movement = direction * effective_speed
    if attack=="wraith" and actor.warning and not previous_warning and game:
        actor.teleport_target=game.arena.clear_position(V(target)+direction.rotate(110)*280,actor.radius)
        zone(game,actor.teleport_target,34,.85,.4,color=actor.color,kind="emp")
    if data.get("miniboss"):
        movement = update_miniboss(actor, movement, direction, distance, game)
    elif attack == "patrol":
        movement += direction.rotate(90) * math.sin(actor.age * 2.4) * effective_speed * .35
    elif attack == "runner":
        movement += direction.rotate(90) * math.sin(actor.age * 7) * effective_speed * .40
    elif attack in ("turret", "drill", "crystal", "heat_beam", "radiation"):
        movement *= 1 if distance > data["range"] * .78 else -.3 if distance < 150 else 0
        if actor.warning:
            movement *= .2
    elif attack == "shield":
        actor.protected = actor.age % 5 < 3.1
        movement *= .45 if actor.protected and distance < 140 else 1
    elif attack == "repair" and game:
        allies = [a for a in game.enemies if a is not actor and a.hp > 0 and a.hp < a.max_hp]
        if allies:
            patient = min(allies, key=lambda a: (a.pos-actor.pos).length_squared())
            delta = patient.pos - actor.pos
            movement = delta.normalize() * effective_speed if delta.length_squared() > 100**2 else V()
        else:
            movement = -direction * effective_speed * .45 if distance < 300 else movement * .6
    elif attack == "crawler" and game:
        rocks = [r for obstacles, _ in game.arena.nearby(actor.pos, 280) for r in obstacles]
        if rocks:
            center = V(min(rocks, key=lambda r: (V(r.center)-actor.pos).length_squared()).center)
            radial = center - actor.pos
            if radial.length_squared():
                radial = radial.normalize()
                movement = (radial.rotate(90) * .55 + direction * .85) * effective_speed
    elif attack == "bomber":
        movement = direction.rotate(32 if int(actor.age / 3) % 2 else -32) * effective_speed
    elif attack == "armor":
        movement *= .9 if actor.armor_hp > 0 else .75
    elif attack in ("plasma", "splitter"):
        movement *= 1 if distance > 270 else -.35 if distance < 165 else 0
        movement += direction.rotate(90) * effective_speed * .6
    elif attack in ("hunter", "jumper"):
        movement *= .35 if actor.warning else 1.0
        if actor.warning and not previous_warning and game:
            side = 1 if int(actor.age) % 2 else -1
            actor.teleport_target = V(target) + direction.rotate(side * 100) * 230
            actor.teleport_target = game.arena.clear_position(actor.teleport_target, actor.radius)
            zone(game, actor.teleport_target, 34, .85, .4, color=actor.color, kind="emp")
    elif attack == "leech":
        movement *= 1.25 if distance > 180 else -.15
    elif attack == "magma":
        movement += direction.rotate(90) * math.sin(actor.age * 1.9) * effective_speed * .4
    elif attack == "charge":
        movement = charge_movement(actor, movement, game, 560)
    elif attack == "shockwave":
        movement *= 1 if distance > 310 else -.2
    elif attack in ("gravity", "singularity"):
        movement *= .95 if distance > 250 else -.2
    elif attack == "stealth":
        actor.armed = 1.4 < actor.age % 5 < 3.6
        movement = direction.rotate(28 if actor.armed else 0) * effective_speed * (1.35 if actor.armed else .95)
    elif attack == "guardian":
        actor.protected = actor.age % 6 < 2.8
        movement *= .35 if actor.protected else 1
    if actor.cooldown <= 0 and game and not data.get("miniboss"):
        fire_enemy(actor, direction, distance, game)
        actor.cooldown = data["period"] + (3.2 if attack == "singularity" else 0.0)
    if slow:
        movement *= .55
    if game:
        if actor.charge_time <= 0:
            movement = avoid_obstacles(actor, movement, dt, game)
        previous = actor.pos.copy()
        actor.pos = game.arena.move(actor.pos, movement * dt, actor.radius)
        if movement.length_squared() and (actor.pos-previous).length_squared() < movement.length_squared()*dt*dt*.15:
            sign = getattr(actor, "_avoid_sign", 1)
            fallback = direction.rotate(sign * 90)
            if game.arena.blocked(actor.pos + fallback * (actor.radius + 16), actor.radius + 2):
                sign = -sign
                actor._avoid_sign = sign
                fallback = direction.rotate(sign * 90)
            actor.pos = game.arena.move(actor.pos, fallback * actor.speed * dt, actor.radius)
    else:
        actor.pos += movement * dt
    if movement.length_squared():
        heading=movement.normalize()
        if attack in ("shield","custodian"):
            turn=actor.facing.angle_to(heading)
            actor.facing.rotate_ip(max(-90*dt,min(90*dt,turn)))
        else:
            actor.facing=heading


def charge_movement(actor, movement, game, speed):
    if actor.state_time>0:
        return V()
    if actor.charge_time > 0:
        actor.charge_time = max(0, actor.charge_time - getattr(game, "combat_dt", 1/60))
        if actor.charge_time<=0 and ENEMY_TYPES[actor.kind]["attack"]=="reaver" and actor.armed and game:
            actor.armed=False
            actor.state_time=.7
            actor.charge_time=.42
            delta=game.player-actor.pos
            actor.locked_direction=delta.normalize() if delta.length_squared() else V(1,0)
            zone(game,actor.pos,16,.7,.15,actor.pos+actor.locked_direction*220,actor.color)
        return actor.locked_direction * speed
    if actor.cooldown < .85:
        return V()
    return movement


def fire_enemy(actor, direction, distance, game):
    data = ENEMY_TYPES[actor.kind]
    attack, color = data["attack"], actor.color
    damage = enemy_stats(actor.kind, actor.chapter, game.stage.number, actor.elite)["damage"]
    if attack in ("patrol", "runner", "crawler", "shield", "stealth"):
        return
    if attack == "repair":
        for ally in game.enemies:
            if ally.hp > 0 and (ally.pos-actor.pos).length_squared() < 190**2:
                ally.hp = min(ally.max_hp, ally.hp + ally.max_hp*.035)
                game.combat_rings.append([ally.pos.copy(), 32, .3, (105,255,160)])
    elif attack == "turret":
        volley(game, actor.pos, actor.locked_direction, (-7,0,7), 245, color, damage=damage)
    elif attack == "drill":
        volley(game, actor.pos, actor.locked_direction, (0,), 380, color, 8, damage)
    elif attack == "bomber":
        zone(game, actor.pos, 90, 1.3, 2.6, color=color)
    elif attack == "armor":
        volley(game, actor.pos, direction, (-25,25) if actor.armor_hp > 0 else (0,), 210, color, damage=damage)
    elif attack == "crystal":
        volley(game, actor.pos, direction, (-42,-28,-14,14,28,42), 215, color, 7, damage)
    elif attack in ("plasma", "splitter"):
        volley(game, actor.pos, direction, (-20,20) if attack=="splitter" else (0,), 150, color, 11, damage, turn=8)
    elif attack == "lightning":
        points = [actor.pos] + [a.pos for a in game.enemies if a is not actor and a.hp>0
                                and (a.pos-actor.pos).length_squared()<240**2][:2] + [game.player.copy()]
        for a, b in zip(points, points[1:]):
            beam(game, a, b-a, color, min(460, (b-a).length()), 9, 1.05)
    elif attack in ("hunter", "jumper"):
        old = actor.pos.copy()
        actor.pos = actor.teleport_target.copy()
        game.burst(old, color, 12, .6)
        aim = game.player - actor.pos
        if attack == "jumper":
            zone(game, old, 40, .5, 1.5, actor.pos, color, "portal")
        volley(game, actor.pos, aim, (-13,13) if attack=="jumper" else (0,), 240, color, damage=damage)
    elif attack == "leech":
        if distance < data["range"]:
            game.energy = max(0, game.energy - 12)
            game.shock_arcs.append((actor.pos.copy(), game.player.copy(), .35))
            game.combat_text(game.player, "ENERGY DRAIN", color)
    elif attack == "heat_beam":
        beam(game, actor.pos, actor.locked_direction, color, 780, 15, .95, kind="heat")
    elif attack == "magma":
        zone(game, actor.pos, 76, .85, 3.5, color=color, kind="heat")
    elif attack == "radiation":
        volley(game, actor.pos, direction, (-18,0,18), 205, color, 7, damage, status="radiation")
    elif attack == "charge":
        actor.charge_time = .58
        zone(game, actor.pos, 14, 0, .14, actor.pos+actor.locked_direction*260, color, "emp")
    elif attack == "shockwave":
        zone(game, actor.pos, 390, 1.05, 2.0, color=color, kind="shockwave")
    elif attack == "gravity":
        beam(game, actor.pos, actor.locked_direction, color, 580, 12, 1.0)
        volley(game, actor.pos, actor.locked_direction, (-22, 22), 215, color, 8, damage)
    elif attack == "singularity":
        if distance < 420:
            actor.pull_time = 1.65
            actor._pull_target = game.player.copy()
            game.combat_text(actor.pos - V(0, 22), "GRAVITY PULL", color, 0.75)
        ring(game, actor.pos, 6, actor.age * 28, 175, color, turn=18)
    elif attack == "guardian" and not actor.protected:
        ring(game, actor.pos, 14, actor.age*10, 195, color, gap=direction.as_polar()[1])


def update_miniboss(actor, movement, direction, distance, game):
    attack = ENEMY_TYPES[actor.kind]["attack"]
    if not game:
        return movement
    if attack in ("reaver", "juggernaut", "gravity_reaper"):
        movement = charge_movement(actor, movement, game, 640 if attack=="reaver" else 540)
    elif attack == "manta":
        movement = (direction * (1.0 if distance > 300 else math.sin(actor.age * 1.4)) + direction.rotate(90) * math.cos(actor.age * .75) * .7) * actor.speed * (1.25 if distance > 420 else 1.0)
    else:
        movement *= 1 if distance > 340 else -.25 if distance < 185 else .2
    actor.protected = attack=="custodian" and actor.age%6<3
    if actor.cooldown > 0:
        return movement
    color = actor.color
    if attack == "custodian":
        for side in (-1,1):
            beam(game, actor.pos+direction.rotate(90)*side*52, direction.rotate(side*14), color, 650, 12, 1.1+side*.16)
    elif attack == "interdictor":
        if int(actor.age/3.6)%2:
            ring(game, actor.pos, 18, actor.age*13, 170, color, turn=-12)
        else:
            for angle in (0,90):
                axis=direction.rotate(angle)
                beam(game, actor.pos-axis*340, axis, color, 680, 11, 1.1+angle/300)
    elif attack == "reaver":
        actor.charge_time = .62
        zone(game, actor.pos, 16, .7, .2, actor.pos+direction*400, color)
        actor.state_time = .7
        actor.armed = True
    elif attack == "bulwark":
        for side in (-1,1):
            volley(game, actor.pos+V(side*90,0), direction, (-38,-19,19,38), 220, color, 8)
    elif attack == "weaver":
        points=[game.player+V(200,0).rotate(i*120+actor.age*10) for i in range(3)]
        for a,b in zip(points,points[1:]):
            beam(game,a,b-a,color,(b-a).length(),12,1.2)
    elif attack == "manta":
        volley(game,actor.pos,direction,(-55,-30,30,55),175,color,10,turn=22)
    elif attack == "juggernaut":
        actor.charge_time=.7
        actor.state_time=1.0
        for i in range(1,4):
            zone(game,actor.pos+direction*i*90,58,1.0+i*.15,2.2,color=color,kind="heat")
    elif attack == "harbinger":
        for i in range(6):
            zone(game,game.player+V(170,0).rotate(i*60),62,1.3+i*.06,.6,color=color,kind="radiation")
    elif attack == "gravity_reaper":
        zone(game,actor.pos,235,1.1,1.7,color=color,kind="blackhole")
        zone(game,actor.pos+direction*150,70,1.55,.45,color=color)
    elif attack == "wraith":
        old=actor.pos.copy()
        actor.pos=actor.teleport_target.copy()
        zone(game,old,36,1.1,2.1,actor.pos,color,"portal")
        before=len(game.hostile_bullets)
        ring(game,actor.pos,18,actor.age*15,200,color,gap=direction.as_polar()[1])
        for shot in game.hostile_bullets[before:]:
            shot.hold_time=1.2
    actor.cooldown=ENEMY_TYPES[actor.kind]["period"]
    return movement
