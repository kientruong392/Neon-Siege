"""Ship-specific Right-Click (RMB) Heavy Attacks powered by Energy with balanced trade-offs."""
import math
import pygame
from game.entities.ships import SHIPS
from game.entities.campaign import Enemy, Boss
from game.rendering.effects import draw_neon_halo, NovaExplosion, draw_stun

V = pygame.Vector2

HEAVY_SPECS = {
    "falcon": {
        "name": "OVERCHARGE RAIL",
        "cost": 25,
        "cooldown": 3.5,
        "desc": "High-velocity piercing rail slug dealing 3.2x damage.",
    },
    "raptor": {
        "name": "CYCLONE BARRAGE",
        "cost": 30,
        "cooldown": 4.0,
        "desc": "Rapid 7-round concentrated armor-piercing micro-salvo.",
    },
    "bulwark": {
        "name": "TWIN SIEGE CANNONS",
        "cost": 35,
        "cooldown": 5.0,
        "desc": "Twin heavy explosive plasma shells with wide blast radius.",
    },
    "specter": {
        "name": "PRISM FAN VOLLEY",
        "cost": 32,
        "cooldown": 4.5,
        "desc": "9-bolt emerald scatter wave piercing through crowds.",
    },
    "vanguard": {
        "name": "SEISMIC BREAKER",
        "cost": 40,
        "cooldown": 6.0,
        "desc": "Massive shockwave blasts & knocks foes back and erases shots.",
    },
    "tempest": {
        "name": "THUNDERCLAP RECOIL",
        "cost": 45,
        "cooldown": 7.5,
        "desc": "Recoils back and fires a lightning bolt creating a 3.8s stun field.",
    },
    "prism": {
        "name": "PLASMA GRID",
        "cost": 50,
        "cooldown": 8.5,
        "desc": "Hold & drag RMB to stretch a 5s electric stun-DPS grid (up to 640m).",
    },
    "titan": {
        "name": "ORBITAL BARRAGE",
        "cost": 65,
        "cooldown": 12.0,
        "desc": "5s barrage: 30 oversized tracking rockets + continuous forward nose pellets.",
    },
    "lance": {
        "name": "STASIS SUPERNOVA",
        "cost": 20,
        "hold_drain": 10.0,
        "cooldown": 14.0,
        "desc": "Hold RMB freely: expanding slow field; release for massive blast & 5s burn zone.",
    },
    "hydra": {
        "name": "ABSOLUTE ZERO",
        "cost": 50,
        "cooldown": 18.0,
        "desc": "2s cryo slow zone snaps into a 5s solid freeze followed by post-freeze slow.",
    },
    "nova": {
        "name": "SOLAR LOTUS",
        "cost": 55,
        "cooldown": 9.5,
        "desc": "6 giant 2x bloom orbs creating 5s healing zones (18 + 25% DMG/s).",
    },
    "reaper": {
        "name": "DEMON FORM",
        "cost": 75,
        "cooldown": 18.0,
        "desc": "Transform 10s: boost all stats, 360-deg slash, 2-hit blood marks. CD starts after.",
    },
    "aegis": {
        "name": "QUAD PHANTOM STRIKE",
        "cost": 65,
        "cooldown": 13.0,
        "desc": "Target enemy: dash 4x alternating foes + 3s fire-rate & speed haste.",
    },
}

PRISM_MAX_LENGTH = 640.0
LANCE_START_RADIUS = 75.0
LANCE_MAX_RADIUS = 640.0
LANCE_MAX_AGE = 3.5
TITAN_ROCKET_COUNT = 30
TITAN_ROCKET_INTERVAL = 5.0 / TITAN_ROCKET_COUNT
TITAN_ROCKET_SPEED = 760.0
TITAN_PELLET_INTERVAL = 0.08


def init_heavy_state(game):
    game.heavy_cooldown = 0.0
    game.heavy_max_cooldown = 3.5
    game.heavy_beams = []
    game.heavy_waves = []
    game.heavy_shock_zones = []   # Tempest X stun fields
    game.heavy_grids = []         # Prism Ray dragged electric stun-DPS grids
    game.prism_drag = None        # {"start": Vec} while holding RMB on Prism Ray
    game.nova_heal_zones = []     # Nova Bloom 3s healing zones
    game.frost_zones = []         # Frost Array 2s slow zones -> 5s freeze snap
    game.frost_novas = []         # Frost Array wide AoE freeze visual bursts
    game.lance_burn_zones = []    # Lance Nova 5s post-detonation burn zones
    game.heavy_recoil_vel = V()   # Tempest X recoil push
    game.heavy_recoil_time = 0.0
    game.titan_salvo_left = 0     # Titan Omega 30-rocket 5s stream
    game.titan_salvo_timer = 0.0
    game.titan_salvo_side = 1
    game.titan_pellet_timer = 0.0
    game.lance_zone = None        # Lance Nova hull-following expanding slow+detonate zone
    game.reaper_demon_time = 0.0  # Reaper 10s Demon Form
    game.aegis_chain_left = 0     # Aegis Prime 4-dash omni-strike
    game.aegis_chain_timer = 0.0
    game.aegis_last_target_id = None
    game.aegis_hit_counts = {}
    game.aegis_trails = []        # [(a, b, life)]
    game.aegis_haste_time = 0.0   # Aegis Prime 3s fire-rate & speed boost


def clear_heavy_effects(game):
    game.heavy_beams = []
    game.heavy_waves = []
    game.heavy_shock_zones = []
    game.heavy_grids = []
    game.prism_drag = None
    game.nova_heal_zones = []
    game.frost_zones = []
    game.frost_novas = []
    game.lance_burn_zones = []
    game.heavy_recoil_vel = V()
    game.heavy_recoil_time = 0.0
    game.titan_salvo_left = 0
    game.titan_salvo_timer = 0.0
    game.titan_pellet_timer = 0.0
    game.lance_zone = None
    game.reaper_demon_time = 0.0
    game.aegis_chain_left = 0
    game.aegis_chain_timer = 0.0
    game.aegis_last_target_id = None
    game.aegis_hit_counts = {}
    game.aegis_trails = []
    game.aegis_haste_time = 0.0


def is_god_mode(game):
    return bool(getattr(game, "cheat_enabled", False) and getattr(game, "god_mode", False))


def heavy_cost(game, ship_id=None):
    key = ship_id or game.ship_id
    base = HEAVY_SPECS[key]["cost"]
    amp = game.perks.get("heavy_amp", 0)
    return max(round(base * 0.5), round(base * (1.0 - 0.10 * amp)))


def heavy_damage_scale(game):
    return 1.0 + 0.18 * game.perks.get("heavy_amp", 0)


def cursor_world_pos(game, max_range=None):
    offset = (game.mouse_position() - V(game.world_size()) / 2) / max(0.5, game.zoom)
    if max_range is not None and offset.length_squared() > max_range ** 2:
        offset.scale_to_length(max_range)
    return game.player + offset


def find_aegis_target(game):
    """Find the enemy/boss directly under the cursor within Aegis targeting range."""
    cursor = cursor_world_pos(game)
    candidates = []
    for target in game.targets():
        if target.hp <= 0:
            continue
        if (target.pos - game.player).length_squared() > 680 ** 2:
            continue
        pick_r = max(46.0, target.radius + 28.0)
        d2 = (target.pos - cursor).length_squared()
        if d2 <= pick_r ** 2:
            candidates.append((d2, target))
    if not candidates:
        return None
    return min(candidates, key=lambda pair: pair[0])[1]


def apply_frozen(game, target, duration=5.0):
    """Universal Frozen status: solid freeze for `duration`s, then thaws into 2.5s slow."""
    if not isinstance(target, (Enemy, Boss)) or target.hp <= 0:
        return
    fresh = getattr(target, "frozen_time", 0.0) <= 0.0
    target.frozen_time = max(getattr(target, "frozen_time", 0.0), float(duration))
    if fresh:
        game.combat_text(target.pos - V(0, target.radius + 14), "FROZEN!", (145, 238, 255), 1.1)


def spawn_nova_heal_zone(game, position):
    """Spawn a 5-second healing zone for Nova Bloom's Solar Lotus (scales with base + 25% ship DMG/s)."""
    zones = getattr(game, "nova_heal_zones", None)
    if zones is None:
        game.nova_heal_zones = zones = []
    heal_rate = 18.0 + 0.25 * game.weapon_damage()
    zones.append({
        "pos": V(position),
        "radius": 96.0,
        "life": 5.0,
        "max_life": 5.0,
        "heal_rate": heal_rate,
        "fx_tick": 0.0,
    })
    if len(zones) > 12:
        del zones[:-12]


def release_prism_grid(game):
    """Finalize Prism Ray's dragged electric stun-DPS grid between point 1 and point 2."""
    drag = getattr(game, "prism_drag", None)
    if drag is None:
        return False
    game.prism_drag = None
    if game.ship_id != "prism" or game.mode not in ("playing", "rest") or (game.at_station and game.docked):
        return False
    cost = heavy_cost(game, "prism")
    god = is_god_mode(game)
    if not god and (game.energy_lock or game.energy < cost):
        game.save_toast, game.save_toast_timer = f"NEED {cost} ENERGY FOR PLASMA GRID", 1.3
        game.audio.play("error")
        return False
    if not god:
        game.energy = max(0.0, game.energy - cost)
        game.energy_delay = 2.0
        if game.energy <= 0.01:
            game.energy_lock = True
    spec = HEAVY_SPECS["prism"]
    game.heavy_cooldown = 0.0 if god else spec["cooldown"]
    game.heavy_max_cooldown = spec["cooldown"]

    p1 = drag["start"].copy()
    p2 = cursor_world_pos(game, 720)
    delta = p2 - p1
    length = delta.length()
    if length < 55:
        # Short tap: auto-stretch perpendicular to aim direction at half max length.
        perp = game.aim_direction().rotate(90).normalize()
        p1 = drag["start"] - perp * 180
        p2 = drag["start"] + perp * 180
    elif length > PRISM_MAX_LENGTH:
        p2 = p1 + (delta / length) * PRISM_MAX_LENGTH

    dmg_base = game.weapon_damage() * heavy_damage_scale(game)
    game.heavy_grids.append({
        "a": p1,
        "b": p2,
        "life": 5.0,
        "max_life": 5.0,
        "tick": 0.0,
        "dmg": dmg_base * 0.65,
    })
    if not (game.prism_lock > 0 or game.prism_idle > 0):
        game.prism_heat = max(0.0, game.prism_heat - 4.0)
    col = SHIPS["prism"]["color"]
    game.burst(p1, col, 12, 0.7)
    game.burst(p2, col, 12, 0.7)
    game.audio.play("shield")
    return True


def detonate_lance_zone(game):
    """Release Lance Nova's hull-following expanding stasis zone into a devastating supernova blast + 5s burn zone."""
    from game.systems.status_effects import apply_actor_burn
    lz = getattr(game, "lance_zone", None)
    if lz is None:
        return False
    game.lance_zone = None
    pos = game.player.copy()
    radius = lz["radius"]
    frac = max(0.0, min(1.0, (radius - LANCE_START_RADIUS) / (LANCE_MAX_RADIUS - LANCE_START_RADIUS)))
    dmg = game.weapon_damage() * heavy_damage_scale(game) * (3.8 + 7.2 * frac)
    burn_power = max(14.0, game.weapon_damage() * heavy_damage_scale(game) * (0.24 + 0.16 * frac))
    game.nova_blasts.append(NovaExplosion(pos, round(radius)))
    game.combat_rings.append([pos.copy(), radius, 0.48, SHIPS["lance"]["color"]])
    game.combat_rings.append([pos.copy(), radius * 0.65, 0.38, (255, 240, 170)])
    game.area_damage(pos, dmg, radius)
    if game.mode == "playing":
        for target in list(game.targets()):
            if target.hp > 0 and (target.pos - pos).length_squared() <= (radius + target.radius) ** 2:
                apply_actor_burn(game, target, 2.0, burn_power)
    game.lance_burn_zones.append({
        "pos": pos.copy(),
        "radius": max(95.0, radius * 0.92),
        "life": 5.0,
        "max_life": 5.0,
        "tick": 0.65,
        "power": burn_power,
    })
    game.burst(pos, (255, 175, 86), 46, 1.6)
    game.shake_timer = max(game.shake_timer, 0.42)
    game.audio.play("nova_blast")
    spec = HEAVY_SPECS["lance"]
    game.heavy_cooldown = 0.0 if is_god_mode(game) else spec["cooldown"]
    game.heavy_max_cooldown = spec["cooldown"]
    return True


def _launch_titan_salvo_rocket(game):
    ship = SHIPS["titan"]
    direction = game.aim_direction()
    side = direction.rotate(90) * (game.titan_salvo_side * 28)
    game.titan_salvo_side *= -1
    origin = game.player + side - direction * 8
    cursor = cursor_world_pos(game)
    # Prioritize enemies nearest to the CURSOR (not nearest to the ship!).
    live = [t for t in game.targets() if t.hp > 0 and (t.pos - cursor).length_squared() < 900 ** 2]
    if live:
        best = min(live, key=lambda t: (t.pos - cursor).length_squared())
        target_pos = best.pos.copy()
    else:
        target_pos = cursor.copy()
    vec = target_pos - origin
    mdir = vec.normalize() if vec.length_squared() else direction
    m = game.Bullet(origin, mdir, ship, "missile")
    m.source = "titan_salvo"
    m.aim_target = V(target_pos)
    m.vel = mdir * TITAN_ROCKET_SPEED
    m.damage = game.weapon_damage() * heavy_damage_scale(game) * 1.65
    m.radius = 15
    m.blast_radius = 115
    m.pierce = 0
    game.bullets.append(m)
    game.burst(origin, ship["color"], 6, 0.55)
    game.audio.weapon("titan", "missile")


def _fire_titan_salvo_pellets(game):
    """Fire twin forward plasma pellets straight ahead from Titan Omega's nose during Orbital Barrage."""
    import random
    ship = SHIPS["titan"]
    direction = game.aim_direction()
    perp = direction.rotate(90)
    dmg = game.weapon_damage() * heavy_damage_scale(game) * 0.42
    pierce = 1 + game.perks.get("pierce", 0)
    for sign in (-1, 1):
        shot_dir = direction.rotate(random.uniform(-2.2, 2.2))
        origin = game.player + direction * 30 + perp * (sign * 13)
        p = game.Bullet(origin, shot_dir, ship, "plasma")
        p.source = "titan_pellet"
        p.vel = shot_dir * 1220.0
        p.radius = 8
        p.damage = dmg
        p.pierce = pierce
        p.bounces = 0
        p.life = 1.25
        game.bullets.append(p)


def _execute_aegis_chain_step(game, forced_target=None):
    ship = SHIPS["aegis"]
    color = ship["color"]
    dmg = game.weapon_damage() * heavy_damage_scale(game) * 2.5
    start = game.player.copy()
    victim = forced_target
    if victim is None or victim.hp <= 0:
        live = [t for t in game.targets() if t.hp > 0 and (t.pos - game.player).length_squared() <= 580 ** 2]
        if live:
            last_id = getattr(game, "aegis_last_target_id", None)
            others = [t for t in live if id(t) != last_id]
            pool = others if others else live
            counts = getattr(game, "aegis_hit_counts", {})
            # Prefer targets not hit immediately before, with fewest total hits so far, then nearest.
            victim = min(pool, key=lambda t: (counts.get(id(t), 0), (t.pos - start).length_squared()))
    if victim is not None and victim.hp > 0:
        delta = victim.pos - start
        dist = delta.length()
        direction = delta / dist if dist > 0.1 else game.aim_direction()
        dest = game.arena.clear_position(victim.pos + direction * (victim.radius + 54), game.player_radius)
        game.aegis_last_target_id = id(victim)
        game.aegis_hit_counts[id(victim)] = game.aegis_hit_counts.get(id(victim), 0) + 1
    else:
        game.aegis_chain_left = 0
        return
    game.player = dest
    game.visual_heading = direction.copy()
    game.aegis_trails.append((start, dest.copy(), 0.62))
    seg = dest - start
    seg_len2 = max(0.001, seg.length_squared())
    for target in list(game.targets(include_props=True)):
        if target.hp <= 0:
            continue
        t_proj = max(0.0, min(1.0, (target.pos - start).dot(seg) / seg_len2))
        nearest = start + seg * t_proj
        if (target.pos - nearest).length_squared() <= (target.radius + game.player_radius + 22) ** 2:
            game.damage_target(target, dmg)
            game.burst(target.pos, color, 10, 0.75)
    game.combat_rings.append([dest.copy(), 86, 0.28, color])
    game.burst(start, (190, 232, 255), 10, 0.7)
    game.audio.weapon("aegis", "dash")


def fire_heavy_attack(game):
    """Execute or begin the equipped warship's right-click heavy attack using energy."""
    if game.mode not in ("playing", "rest") or (game.at_station and game.docked):
        return False
    if getattr(game, "jam_time", 0) > 0 and not game.at_station:
        return False
    key = game.ship_id
    god = is_god_mode(game)
    if key == "lance" and getattr(game, "lance_zone", None) is not None:
        return False
    if key == "prism" and getattr(game, "prism_drag", None) is not None:
        return False
    if key == "reaper" and getattr(game, "reaper_demon_time", 0.0) > 0:
        return False
    if not god and getattr(game, "heavy_cooldown", 0.0) > 0:
        return False
    spec = HEAVY_SPECS[key]
    cost = heavy_cost(game, key)
    if not god and (game.energy_lock or game.energy < cost):
        game.save_toast, game.save_toast_timer = f"NEED {cost} ENERGY FOR {spec['name']}", 1.3
        game.audio.play("error")
        return False

    # Aegis Prime REQUIRES clicking/aiming directly on a live enemy/boss!
    aegis_initial_target = None
    if key == "aegis":
        aegis_initial_target = find_aegis_target(game)
        if aegis_initial_target is None:
            game.save_toast, game.save_toast_timer = "TARGET AN ENEMY TO USE PHANTOM STRIKE", 1.2
            game.audio.play("error")
            return False

    # Prism Ray starts drag point 1; energy & cooldown trigger cleanly on release!
    if key == "prism":
        game.prism_drag = {"start": cursor_world_pos(game, 640)}
        game.audio.play("ui")
        return True

    if not god:
        game.energy = max(0.0, game.energy - cost)
        game.energy_delay = 2.0
        if game.energy <= 0.01:
            game.energy_lock = True

    ship = SHIPS[key]
    color = ship["color"]
    direction = game.aim_direction()
    dmg_base = game.weapon_damage() * heavy_damage_scale(game)
    pierce_bonus = game.perks.get("pierce", 0)
    game.visual_heading = direction.copy()
    game.shake_timer = max(game.shake_timer, 0.16)

    # Lance Nova starts a hold-to-grow channel FOLLOWING THE SHIP HULL (up to 640 radius).
    if key == "lance":
        game.lance_zone = {
            "pos": game.player.copy(),
            "radius": LANCE_START_RADIUS,
            "age": 0.0,
            "max_age": LANCE_MAX_AGE,
        }
        game.combat_text(game.player - V(0, 32), "STASIS FIELD", color, 0.9)
        game.audio.play("shield")
        return True

    if key != "reaper":
        game.heavy_cooldown = 0.0 if god else spec["cooldown"]
    game.heavy_max_cooldown = spec["cooldown"]

    if key == "falcon":
        end = game.laser_path(direction, distance=820)
        game.heavy_beams.append((game.player.copy() + direction * 20, end.copy(), 0.22, 16, color))
        length = (end - game.player).length()
        for target in list(game.targets(include_props=True)):
            offset = target.pos - game.player
            along = offset.dot(direction)
            if 0 < along <= length and (offset - direction * along).length_squared() < (target.radius + 14) ** 2:
                game.damage_target(target, dmg_base * 3.2)
                game.burst(target.pos, color, 8, 0.7)
        bullet = game.Bullet(game.player + direction * 26, direction, ship, "plasma")
        bullet.vel = direction * 1250
        bullet.radius = 9
        bullet.damage = dmg_base * 1.4
        bullet.pierce = 4 + pierce_bonus
        bullet.source = key
        game.bullets.append(bullet)
        game.audio.play("cannon")

    elif key == "raptor":
        for idx in range(7):
            spread = (idx - 3) * 3.8
            shot_dir = direction.rotate(spread)
            b = game.Bullet(game.player + shot_dir * (24 + (idx % 3) * 10), shot_dir, ship, "plasma")
            b.vel = shot_dir * (1080 + (idx % 3) * 70)
            b.radius = 6
            b.damage = dmg_base * 1.15
            b.pierce = 1 + pierce_bonus
            b.source = key
            game.bullets.append(b)
        game.burst(game.player + direction * 22, color, 16, 0.8)
        game.audio.play("heavy")

    elif key == "bulwark":
        side = direction.rotate(90)
        for sign in (-1, 1):
            origin = game.player + direction * 26 + side * (sign * 22)
            b = game.Bullet(origin, direction, ship, "plasma")
            b.vel = direction * 760
            b.radius = 12
            b.damage = dmg_base * 2.4
            b.blast_radius = 115
            b.pierce = 0
            b.source = key
            game.bullets.append(b)
        game.burst(game.player + direction * 26, color, 20, 0.9)
        game.audio.play("cannon")

    elif key == "specter":
        for idx in range(9):
            angle = (idx - 4) * 7.5
            shot_dir = direction.rotate(angle)
            b = game.Bullet(game.player + shot_dir * 26, shot_dir, ship, "plasma")
            b.vel = shot_dir * 920
            b.radius = 6
            b.damage = dmg_base * 1.35
            b.pierce = 2 + pierce_bonus
            b.source = key
            game.bullets.append(b)
        game.burst(game.player + direction * 20, color, 18, 0.8)
        game.audio.play("heavy")

    elif key == "vanguard":
        reach = 270
        game.combat_rings.append([game.player.copy(), reach, 0.4, color])
        game.combat_rings.append([game.player.copy(), reach * 0.65, 0.3, (255, 220, 180)])
        for target in list(game.targets(include_props=True)):
            delta = target.pos - game.player
            dist = delta.length()
            if dist < reach + target.radius:
                game.damage_target(target, dmg_base * 2.6)
                if isinstance(target, Enemy) and target.hp > 0 and dist > 0.1:
                    target.pos = game.arena.move(target.pos, (delta / dist) * 115, target.radius)
        if not game.at_station:
            for hostile in game.hostile_bullets:
                if (hostile.pos - game.player).length_squared() < reach ** 2:
                    hostile.life = 0
                    game.burst(hostile.pos, color, 3, 0.4)
        game.burst(game.player, color, 30, 1.3)
        game.audio.play("nova_blast")

    elif key == "tempest":
        # Tempest X: Recoil back + fire lightning bolt hitting FIRST target -> 3.8s Shock Stun Field!
        game.heavy_recoil_vel = -direction * 980
        game.heavy_recoil_time = 0.14
        game.burst(game.player + direction * 14, color, 18, 0.9)
        wall_end = game.laser_path(direction, distance=760)
        max_len = (wall_end - game.player).length()
        first_hit = None
        first_dist = max_len
        for target in game.targets(include_props=True):
            if target.hp <= 0:
                continue
            offset = target.pos - game.player
            along = offset.dot(direction)
            if 0 < along <= first_dist and (offset - direction * along).length_squared() < (target.radius + 16) ** 2:
                first_dist = along
                first_hit = target
        impact = first_hit.pos.copy() if first_hit is not None else wall_end.copy()
        game.heavy_beams.append((game.player.copy() + direction * 18, impact.copy(), 0.28, 18, color))
        game.shock_arcs.append((game.player.copy(), impact.copy(), 0.34))
        if first_hit is not None:
            game.damage_target(first_hit, dmg_base * 2.6)
            if isinstance(first_hit, (Enemy, Boss)) and first_hit.hp > 0:
                game.apply_status(first_hit, "stun", 2.0)
        game.heavy_shock_zones.append({
            "pos": impact.copy(),
            "radius": 155.0,
            "life": 3.8,
            "max_life": 3.8,
            "tick": 0.0,
            "dmg": dmg_base * 0.45,
        })
        game.combat_rings.append([impact.copy(), 155, 0.35, color])
        game.burst(impact, color, 24, 1.1)
        game.audio.play("shield")

    elif key == "titan":
        # Titan Omega: 30 oversized high-speed rockets over 5s + continuous forward nose pellets!
        game.titan_salvo_left = TITAN_ROCKET_COUNT
        game.titan_salvo_timer = 0.0
        game.titan_salvo_side = 1
        game.titan_pellet_timer = TITAN_PELLET_INTERVAL
        game.combat_text(game.player - V(0, 30), f"ORBITAL BARRAGE ({TITAN_ROCKET_COUNT})", color, 1.3)
        _launch_titan_salvo_rocket(game)
        _fire_titan_salvo_pellets(game)
        game.titan_salvo_left -= 1
        game.titan_salvo_timer = TITAN_ROCKET_INTERVAL

    elif key == "hydra":
        # Frost Array: Creates a 2.0s cryo slow zone, then snaps into a 5.0s solid freeze!
        freeze_radius = 360.0
        game.frost_zones.append({
            "pos": game.player.copy(),
            "radius": freeze_radius,
            "timer": 2.0,
            "max_time": 2.0,
            "dmg": dmg_base * 2.2,
        })
        game.combat_rings.append([game.player.copy(), freeze_radius, 0.36, (130, 225, 255)])
        game.burst(game.player, (150, 236, 255), 22, 1.0)
        game.combat_text(game.player - V(0, 30), "CRYO FIELD (2s)", (145, 238, 255), 1.2)
        game.audio.play("shield")

    elif key == "nova":
        # Nova Bloom: 6 giant 2x-size Bloom Orbs creating 3s healing zones on impact!
        big_r = ship["bullet_radius"] * 2
        for idx in range(6):
            angle = (idx - 2.5) * 18
            shot_dir = direction.rotate(angle)
            b = game.Bullet(game.player + shot_dir * 28, shot_dir, ship, "plasma")
            b.vel = shot_dir * 740
            b.radius = big_r
            b.damage = dmg_base * 1.85
            b.blast_radius = 95
            b.bounces = 2
            b.source = "nova"
            game.bullets.append(b)
        game.combat_rings.append([game.player.copy(), 135, 0.35, color])
        game.audio.play("bloom")

    elif key == "reaper":
        # Reaper: 10s Demon Form (all stats up + 360° fan slash + 2-hit blood mark + demon visual!)
        game.reaper_demon_time = 10.0
        game.combat_rings.append([game.player.copy(), 190, 0.42, (255, 48, 86)])
        game.combat_rings.append([game.player.copy(), 120, 0.34, (195, 42, 255)])
        game.burst(game.player, (255, 58, 92), 36, 1.35)
        game.combat_text(game.player - V(0, 32), "DEMON FORM (10s)", (255, 76, 112), 1.6)
        game.audio.play("evolve")

    elif key == "aegis":
        # Aegis Prime: Targeted 4-dash alternating strike + 3s fire-rate & speed haste (NO LMB dash reset).
        game.aegis_haste_time = 3.0
        game.invincible = max(game.invincible, 0.78)
        game.aegis_last_target_id = None
        game.aegis_hit_counts = {}
        game.aegis_chain_left = 4
        game.aegis_chain_timer = 0.0
        game.combat_text(game.player - V(0, 32), "PHANTOM STRIKE + HASTE", color, 1.3)
        _execute_aegis_chain_step(game, forced_target=aegis_initial_target)
        game.aegis_chain_left -= 1
        game.aegis_chain_timer = 0.13

    game.emit_fleet_fx("muzzle", game.player + direction * 24, direction, scale=1.5)
    return True


def update_heavy_fx(game, dt):
    god = is_god_mode(game)
    if god:
        game.heavy_cooldown = 0.0
    else:
        game.heavy_cooldown = max(0.0, getattr(game, "heavy_cooldown", 0.0) - dt)
    game.heavy_beams = [(a, b, left - dt, w, c) for a, b, left, w, c in getattr(game, "heavy_beams", ()) if left > dt]
    game.heavy_waves = [[p, d, r, left - dt, c] for p, d, r, left, c in getattr(game, "heavy_waves", ()) if left > dt]
    game.aegis_trails = [(a, b, left - dt) for a, b, left in getattr(game, "aegis_trails", ()) if left > dt]

    # Frost Array 2s Slow Zones -> snap into 5s Solid Freeze
    alive_frost = []
    for fz in getattr(game, "frost_zones", ()):
        fz["timer"] -= dt
        if fz["timer"] > 0:
            if game.mode == "playing":
                for target in game.targets():
                    if target.hp > 0 and (target.pos - fz["pos"]).length_squared() <= (fz["radius"] + target.radius) ** 2:
                        target.slow_time = max(target.slow_time, 0.35)
            alive_frost.append(fz)
        else:
            # Snap freeze!
            game.frost_novas.append({
                "pos": fz["pos"].copy(),
                "radius": fz["radius"],
                "life": 0.75,
                "max_life": 0.75,
            })
            game.combat_rings.append([fz["pos"].copy(), fz["radius"], 0.42, (150, 238, 255)])
            game.combat_rings.append([fz["pos"].copy(), fz["radius"] * 0.65, 0.34, (225, 250, 255)])
            if game.mode == "playing":
                caught = [target for target in list(game.targets(include_props=True))
                          if target.hp > 0 and (target.pos - fz["pos"]).length_squared() <= (fz["radius"] + target.radius) ** 2]
                for target in caught:
                    if target.hp > 0:
                        game.damage_target(target, fz["dmg"])
                for target in list(game.targets()):
                    if target.hp > 0 and (target.pos - fz["pos"]).length_squared() <= (fz["radius"] + target.radius) ** 2:
                        apply_frozen(game, target, 5.0)
            game.burst(fz["pos"], (165, 242, 255), 34, 1.3)
            game.audio.play("shield")
    game.frost_zones = alive_frost

    # Frost Array AoE visual bursts
    game.frost_novas = [dict(f, life=f["life"] - dt) for f in getattr(game, "frost_novas", ()) if f["life"] > dt]

    # Lance Nova 5-second post-detonation Burn Zones
    from game.systems.status_effects import apply_actor_burn
    alive_burns = []
    for bz in getattr(game, "lance_burn_zones", ()):
        bz["life"] -= dt
        bz["tick"] -= dt
        if bz["life"] > 0:
            if bz["tick"] <= 0 and game.mode == "playing":
                bz["tick"] = 0.65
                for target in list(game.targets()):
                    if target.hp > 0 and (target.pos - bz["pos"]).length_squared() <= (bz["radius"] + target.radius) ** 2:
                        apply_actor_burn(game, target, 2.0, bz["power"])
            alive_burns.append(bz)
    game.lance_burn_zones = alive_burns

    # Prism Ray drag cancellation if RMB released without event or ship changed
    if getattr(game, "prism_drag", None) is not None:
        if game.ship_id != "prism" or game.mode not in ("playing", "rest") or (game.at_station and game.docked):
            game.prism_drag = None
        elif not pygame.mouse.get_pressed()[2]:
            release_prism_grid(game)

    # Nova Bloom 3-second Healing Zones
    alive_heal = []
    for hz in getattr(game, "nova_heal_zones", ()):
        hz["life"] -= dt
        if hz["life"] > 0:
            if game.mode == "playing" and (game.player - hz["pos"]).length_squared() <= (hz["radius"] + game.player_radius) ** 2:
                before = game.health
                game.health = min(game.max_health, game.health + hz["heal_rate"] * dt)
                hz["fx_tick"] += dt
                if hz["fx_tick"] >= 0.45 and game.health > before:
                    hz["fx_tick"] = 0.0
                    game.burst(game.player, (118, 255, 175), 4, 0.45)
            alive_heal.append(hz)
    game.nova_heal_zones = alive_heal

    # Tempest X Recoil movement
    if getattr(game, "heavy_recoil_time", 0.0) > 0:
        step_t = min(dt, game.heavy_recoil_time)
        game.player = game.arena.move(game.player, game.heavy_recoil_vel * step_t, game.player_radius)
        game.heavy_recoil_time = max(0.0, game.heavy_recoil_time - dt)
        game.burst(game.player, SHIPS["tempest"]["color"], 1, 0.4)

    # Tempest X Shock Stun Fields
    alive_zones = []
    for z in getattr(game, "heavy_shock_zones", ()):
        z["life"] -= dt
        z["tick"] -= dt
        if z["life"] > 0:
            if z["tick"] <= 0 and game.mode == "playing":
                z["tick"] = 0.45
                for target in list(game.targets()):
                    if target.hp > 0 and (target.pos - z["pos"]).length_squared() <= (z["radius"] + target.radius) ** 2:
                        game.damage_target(target, z["dmg"], allow_procs=False)
                        if isinstance(target, (Enemy, Boss)) and target.hp > 0:
                            game.apply_status(target, "stun", 1.5)
                            game.shock_arcs.append((z["pos"].copy(), target.pos.copy(), 0.22))
            alive_zones.append(z)
    game.heavy_shock_zones = alive_zones

    # Prism Ray Electric Stun-DPS Grids (5s)
    alive_grids = []
    for g in getattr(game, "heavy_grids", ()):
        g["life"] -= dt
        g["tick"] -= dt
        if g["life"] > 0:
            if g["tick"] <= 0 and game.mode == "playing":
                g["tick"] = 0.18
                a, b = g["a"], g["b"]
                seg = b - a
                seg_len2 = max(0.001, seg.length_squared())
                for target in list(game.targets(include_props=True)):
                    if target.hp <= 0:
                        continue
                    proj = max(0.0, min(1.0, (target.pos - a).dot(seg) / seg_len2))
                    nearest = a + seg * proj
                    if (target.pos - nearest).length_squared() <= (target.radius + 26) ** 2:
                        game.damage_target(target, g["dmg"], allow_procs=False)
                        if isinstance(target, (Enemy, Boss)) and target.hp > 0:
                            game.apply_status(target, "stun", 0.45)
                        game.burst(target.pos, SHIPS["prism"]["color"], 2, 0.35)
            alive_grids.append(g)
    game.heavy_grids = alive_grids

    # Titan Omega 30-Rocket 5s High-Speed Barrage + Continuous Forward Nose Pellets
    if getattr(game, "titan_salvo_left", 0) > 0:
        if game.ship_id != "titan" or game.mode not in ("playing", "rest") or (game.at_station and game.docked):
            game.titan_salvo_left = 0
        else:
            game.titan_salvo_timer -= dt
            while game.titan_salvo_left > 0 and game.titan_salvo_timer <= 0:
                _launch_titan_salvo_rocket(game)
                game.titan_salvo_left -= 1
                game.titan_salvo_timer += TITAN_ROCKET_INTERVAL
            game.titan_pellet_timer = getattr(game, "titan_pellet_timer", 0.0) - dt
            while game.titan_pellet_timer <= 0 and game.titan_salvo_left > 0:
                _fire_titan_salvo_pellets(game)
                game.titan_pellet_timer += TITAN_PELLET_INTERVAL

    # Lance Nova Hold-RMB Hull-Following Expanding Stasis Field (manual release only; auto-blasts on death)
    lz = getattr(game, "lance_zone", None)
    if lz is not None:
        if game.health <= 0 or game.mode in ("death_scene", "over"):
            detonate_lance_zone(game)
        elif game.ship_id != "lance" or game.mode not in ("playing", "rest") or (game.at_station and game.docked):
            game.lance_zone = None
        else:
            lz["pos"] = game.player.copy()
            rmb_held = pygame.mouse.get_pressed()[2] and not game.card_panels.blocks_fire()
            amp = game.perks.get("heavy_amp", 0)
            drain = 0.0 if god else HEAVY_SPECS["lance"]["hold_drain"] * max(0.5, 1.0 - 0.10 * amp) * dt
            if rmb_held:
                if lz["age"] < lz["max_age"] and (god or game.energy > drain):
                    lz["age"] = min(lz["max_age"], lz["age"] + dt)
                    if not god:
                        game.energy = max(0.0, game.energy - drain)
                        game.energy_delay = 2.0
                    lz["radius"] = LANCE_START_RADIUS + (LANCE_MAX_RADIUS - LANCE_START_RADIUS) * min(1.0, lz["age"] / lz["max_age"])
                if game.mode == "playing":
                    for target in game.targets():
                        if target.hp > 0 and (target.pos - lz["pos"]).length_squared() <= (lz["radius"] + target.radius) ** 2:
                            target.slow_time = max(target.slow_time, 0.45)
            else:
                detonate_lance_zone(game)

    # Reaper 10s Demon Form (cooldown begins only AFTER Demon Form ends)
    if getattr(game, "reaper_demon_time", 0.0) > 0:
        if game.ship_id != "reaper":
            game.reaper_demon_time = 0.0
        else:
            prev_demon = game.reaper_demon_time
            game.reaper_demon_time = max(0.0, game.reaper_demon_time - dt)
            if game.mode == "playing":
                game.health = min(game.max_health, game.health + 4.0 * dt)
            if int(game.elapsed * 20) % 2 == 0:
                game.burst(game.player + V(0, 8), (255, 52, 92), 1, 0.45)
            if prev_demon > 0.0 and game.reaper_demon_time <= 0.0:
                spec_cd = HEAVY_SPECS["reaper"]["cooldown"]
                game.heavy_cooldown = 0.0 if god else spec_cd
                game.heavy_max_cooldown = spec_cd

    # Aegis Prime 4-Dash Chain & 3s Haste
    if getattr(game, "aegis_haste_time", 0.0) > 0:
        if game.ship_id != "aegis":
            game.aegis_haste_time = 0.0
        else:
            game.aegis_haste_time = max(0.0, game.aegis_haste_time - dt)
            if int(game.elapsed * 18) % 2 == 0:
                game.burst(game.player, (110, 195, 255), 1, 0.35)
    if getattr(game, "aegis_chain_left", 0) > 0:
        if game.ship_id != "aegis" or game.mode not in ("playing", "rest") or (game.at_station and game.docked):
            game.aegis_chain_left = 0
        else:
            game.aegis_chain_timer -= dt
            if game.aegis_chain_timer <= 0:
                _execute_aegis_chain_step(game)
                game.aegis_chain_left -= 1
                game.aegis_chain_timer += 0.13


def draw_reaper_demon_aura(game, surface, center, angle):
    """Demonic wings, glowing horns, and spinning dark-blood rune circle for Reaper Demon Form."""
    if game.ship_id != "reaper" or getattr(game, "reaper_demon_time", 0.0) <= 0:
        return
    t = game.elapsed
    pulse = 0.85 + 0.15 * math.sin(t * 14)
    rune_r = round((game.player_radius + 32) * pulse)
    draw_neon_halo(surface, center, (255, 38, 78), rune_r + 18, 125)
    pygame.draw.circle(surface, (185, 26, 62), (round(center.x), round(center.y)), rune_r, 2)
    pts = [center + V(rune_r, 0).rotate(t * 95 + i * 60) for i in range(6)]
    pygame.draw.polygon(surface, (255, 72, 112), pts, 1)
    fwd = V(math.cos(angle), math.sin(angle))
    side = fwd.rotate(90)
    for sign in (-1, 1):
        flap = math.sin(t * 11) * 7
        wing = [
            center - fwd * 4 + side * sign * 14,
            center - fwd * 12 + side * sign * (52 + flap),
            center - fwd * 30 + side * sign * (42 + flap * 0.6),
            center - fwd * 22 + side * sign * 24,
            center - fwd * 34 + side * sign * 18,
            center - fwd * 16 + side * sign * 10,
        ]
        pygame.draw.polygon(surface, (72, 10, 26), wing)
        pygame.draw.polygon(surface, (255, 58, 96), wing, 2)
        horn = [
            center + fwd * 14 + side * sign * 10,
            center + fwd * 30 + side * sign * 19,
            center + fwd * 44 + side * sign * 11,
            center + fwd * 24 + side * sign * 6,
        ]
        pygame.draw.polygon(surface, (255, 92, 124), horn)
        pygame.draw.polygon(surface, (255, 224, 232), horn, 1)


def draw_heavy_fx(game, surface, camera):
    t = game.elapsed

    # Aegis Prime live target-lock reticle on hovered enemy when ready
    if game.ship_id == "aegis" and game.mode == "playing" and (is_god_mode(game) or getattr(game, "heavy_cooldown", 0.0) <= 0.01):
        locked = find_aegis_target(game)
        if locked is not None:
            lp = locked.pos - camera
            r = round(locked.radius + 12 + 3 * math.sin(t * 12))
            pygame.draw.circle(surface, (95, 195, 255), (round(lp.x), round(lp.y)), r, 2)
            for ang in (45, 135, 225, 315):
                d = V(1, 0).rotate(ang + t * 50)
                pygame.draw.line(surface, (220, 248, 255), lp + d * (r - 5), lp + d * (r + 7), 2)

    # Nova Bloom 3-second Healing Zones
    for hz in getattr(game, "nova_heal_zones", ()):
        p = hz["pos"] - camera
        r = round(hz["radius"])
        fade = min(1.0, hz["life"] / 0.5)
        layer = pygame.Surface((r * 2 + 12, r * 2 + 12), pygame.SRCALPHA)
        c = (r + 6, r + 6)
        pygame.draw.circle(layer, (96, 242, 168, round(46 * fade)), c, r)
        pygame.draw.circle(layer, (255, 142, 214, round(195 * fade)), c, r, 3)
        pygame.draw.circle(layer, (148, 255, 195, round(140 * fade)), c, round(r * 0.65), 1)
        for i in range(6):
            petal = V(c) + V(r * 0.42, 0).rotate(t * 48 + i * 60)
            pygame.draw.circle(layer, (255, 168, 224, round(170 * fade)), (round(petal.x), round(petal.y)), 6)
        pygame.draw.line(layer, (220, 255, 235, round(220 * fade)), (c[0] - 9, c[1]), (c[0] + 9, c[1]), 3)
        pygame.draw.line(layer, (220, 255, 235, round(220 * fade)), (c[0], c[1] - 9), (c[0], c[1] + 9), 3)
        surface.blit(layer, p - V(c))

    # Frost Array 2-second Pre-Freeze Slow Zones
    for fz in getattr(game, "frost_zones", ()):
        prog = 1.0 - max(0.0, fz["timer"] / max(0.01, fz["max_time"]))
        p = fz["pos"] - camera
        r = round(fz["radius"])
        layer = pygame.Surface((r * 2 + 16, r * 2 + 16), pygame.SRCALPHA)
        c = (r + 8, r + 8)
        pygame.draw.circle(layer, (96, 212, 255, round(26 + 34 * prog)), c, r)
        pygame.draw.circle(layer, (145, 236, 255, 195), c, r, 3)
        # Converging freeze-snap countdown ring
        snap_r = max(14, round(r * (1.0 - prog)))
        pygame.draw.circle(layer, (220, 250, 255, 215), c, snap_r, 2)
        for i in range(6):
            d = V(1, 0).rotate(i * 60 + t * 28)
            pygame.draw.line(layer, (180, 240, 255, 120), c, V(c) + d * r, 1)
        surface.blit(layer, p - V(c))

    # Lance Nova 5-second Post-Detonation Scorched Burn Zones
    for bz in getattr(game, "lance_burn_zones", ()):
        p = bz["pos"] - camera
        r = round(bz["radius"])
        fade = min(1.0, bz["life"] / 0.7)
        layer = pygame.Surface((r * 2 + 16, r * 2 + 16), pygame.SRCALPHA)
        c = (r + 8, r + 8)
        pygame.draw.circle(layer, (255, 86, 28, round(42 * fade)), c, r)
        pygame.draw.circle(layer, (255, 152, 54, round(195 * fade)), c, r, 3)
        pygame.draw.circle(layer, (255, 218, 96, round(135 * fade)), c, round(r * (0.65 + 0.06 * math.sin(t * 9))), 2)
        for i in range(10):
            ang = i * 36 + t * 32
            d = V(1, 0).rotate(ang)
            fp = V(c) + d * (r * (0.86 + 0.08 * math.sin(t * 12 + i)))
            pygame.draw.polygon(layer, (255, 120, 42, round(190 * fade)),
                                [(fp.x - 6, fp.y + 4), (fp.x, fp.y - 14), (fp.x + 6, fp.y + 4)])
        surface.blit(layer, p - V(c))

    # Frost Array Wide AoE Freeze Visual Burst
    for f in getattr(game, "frost_novas", ()):
        prog = 1.0 - max(0.0, f["life"] / f["max_life"])
        fade = max(0.0, f["life"] / f["max_life"])
        p = f["pos"] - camera
        cur_r = max(20, round(f["radius"] * min(1.0, 0.25 + 0.85 * prog)))
        layer = pygame.Surface((cur_r * 2 + 16, cur_r * 2 + 16), pygame.SRCALPHA)
        c = (cur_r + 8, cur_r + 8)
        pygame.draw.circle(layer, (125, 232, 255, round(58 * fade)), c, cur_r)
        pygame.draw.circle(layer, (205, 248, 255, round(225 * fade)), c, cur_r, 4)
        for i in range(6):
            d = V(1, 0).rotate(i * 60 + prog * 25)
            tip = V(c) + d * cur_r
            pygame.draw.line(layer, (215, 250, 255, round(190 * fade)), c, tip, 2)
            branch = V(c) + d * (cur_r * 0.65)
            for sign in (-1, 1):
                pygame.draw.line(layer, (180, 242, 255, round(175 * fade)), branch, branch + d.rotate(sign * 42) * (cur_r * 0.24), 2)
        surface.blit(layer, p - V(c))

    # Tempest X Shock Stun Fields
    for z in getattr(game, "heavy_shock_zones", ()):
        p = z["pos"] - camera
        r = round(z["radius"])
        fade = min(1.0, z["life"] / 0.45)
        layer = pygame.Surface((r * 2 + 12, r * 2 + 12), pygame.SRCALPHA)
        c = (r + 6, r + 6)
        pygame.draw.circle(layer, (255, 215, 72, round(38 * fade)), c, r)
        pygame.draw.circle(layer, (255, 230, 110, round(190 * fade)), c, r, 3)
        for i in range(6):
            ang = t * 4.5 + i * math.tau / 6
            sp = V(c) + V(math.cos(ang), math.sin(ang)) * (r * 0.82)
            mid = V(c) + V(math.cos(ang + 0.35), math.sin(ang + 0.35)) * (r * 0.45)
            pygame.draw.lines(layer, (255, 245, 165, round(210 * fade)), False, [c, mid, sp], 2)
        surface.blit(layer, p - V(c))
        draw_stun(surface, p, 30, t)

    # Prism Ray Live Drag Preview (while holding RMB)
    drag = getattr(game, "prism_drag", None)
    if drag is not None:
        p1 = drag["start"]
        p2 = cursor_world_pos(game, 720)
        delta = p2 - p1
        if delta.length() > PRISM_MAX_LENGTH:
            p2 = p1 + delta.normalize() * PRISM_MAX_LENGTH
        a, b = p1 - camera, p2 - camera
        pygame.draw.line(surface, (110, 235, 255), a, b, 3)
        pygame.draw.circle(surface, (140, 242, 255), (round(a.x), round(a.y)), 12, 2)
        pygame.draw.circle(surface, (235, 252, 255), (round(b.x), round(b.y)), 10, 2)

    # Prism Ray Active Electric Stun-DPS Grids (5s)
    for g in getattr(game, "heavy_grids", ()):
        a = g["a"] - camera
        b = g["b"] - camera
        delta = b - a
        dist = delta.length()
        if dist < 1:
            continue
        axis = delta / dist
        norm = axis.rotate(90)
        fade = min(1.0, g["life"] / 0.4)
        col = (round(100 * fade), round(225 * fade), round(255 * fade))
        for rail in (-18, -6, 6, 18):
            ra, rb = a + norm * rail, b + norm * rail
            pygame.draw.line(surface, (26, 86, 128), ra, rb, 6)
            pygame.draw.line(surface, col, ra, rb, 2)
        steps = max(6, int(dist // 42))
        for idx in range(steps):
            frac = (idx + 0.5) / steps
            mid = a.lerp(b, frac)
            jitter = math.sin(t * 28 + idx * 1.9) * 8
            pygame.draw.line(surface, (220, 248, 255), mid - norm * 18 + axis * jitter, mid + norm * 18 - axis * jitter, 1)
        for end_pt in (a, b):
            draw_neon_halo(surface, end_pt, (100, 220, 255), 28, round(150 * fade))
            pygame.draw.circle(surface, (16, 42, 68), (round(end_pt.x), round(end_pt.y)), 12)
            pygame.draw.circle(surface, (130, 236, 255), (round(end_pt.x), round(end_pt.y)), 12, 2)
            pygame.draw.circle(surface, (240, 252, 255), (round(end_pt.x), round(end_pt.y)), 4)

    # Lance Nova Hull-Following Expanding Stasis Supernova Zone (up to 640r)
    lz = getattr(game, "lance_zone", None)
    if lz is not None:
        p = game.player - camera
        r = round(lz["radius"])
        frac = min(1.0, lz["age"] / max(0.01, lz["max_age"]))
        layer = pygame.Surface((r * 2 + 16, r * 2 + 16), pygame.SRCALPHA)
        c = (r + 8, r + 8)
        pygame.draw.circle(layer, (255, 130, 52, round(32 + 44 * frac)), c, r)
        pygame.draw.circle(layer, (255, 196, 88, 225), c, r, 4)
        pygame.draw.circle(layer, (255, 240, 175, 175), c, max(12, round(r * (0.28 + 0.52 * frac))), 2)
        for idx in range(8):
            ang = t * (2.5 + 3.0 * frac) + idx * math.tau / 8
            q = V(c) + V(math.cos(ang), math.sin(ang)) * r
            pygame.draw.line(layer, (255, 210, 120, 150), c, q, 1)
        surface.blit(layer, p - V(c))
        draw_neon_halo(surface, p, (255, 155, 68), max(38, min(140, round(r * 0.35))), 145)

    # Aegis Prime Phantom Strike Lightning Trails
    for a, b, left in getattr(game, "aegis_trails", ()):
        frac = max(0.1, min(1.0, left / 0.62))
        pa, pb = a - camera, b - camera
        pygame.draw.line(surface, (36, 98, 210), pa, pb, max(2, round(20 * frac)))
        pygame.draw.line(surface, (118, 198, 255), pa, pb, max(1, round(9 * frac)))
        pygame.draw.line(surface, (235, 248, 255), pa, pb, max(1, round(3 * frac)))

    # Rail / Lightning Beams
    for a, b, left, width, color in getattr(game, "heavy_beams", ()):
        frac = max(0.15, min(1.0, left / 0.28))
        pa, pb = a - camera, b - camera
        w = max(2, round(width * frac))
        pygame.draw.line(surface, tuple(c // 3 for c in color), pa, pb, w + 12)
        pygame.draw.line(surface, color, pa, pb, w)
        pygame.draw.line(surface, (240, 250, 255), pa, pb, max(2, w // 3))

    # Sweeping Crescent Waves
    for origin, direction, reach, left, color in getattr(game, "heavy_waves", ()):
        prog = 1.0 - max(0.0, min(1.0, left / 0.34))
        cur_r = max(24, round(reach * (0.25 + 0.75 * prog)))
        center = origin - camera
        ang = math.atan2(direction.y, direction.x)
        half = math.radians(58)
        rect = pygame.Rect(round(center.x - cur_r), round(center.y - cur_r), cur_r * 2, cur_r * 2)
        pygame.draw.arc(surface, color, rect, -ang - half, -ang + half, max(2, round(10 * (1 - prog))))
        pygame.draw.arc(surface, (255, 235, 240), rect.inflate(-6, -6), -ang - half, -ang + half, max(1, round(4 * (1 - prog))))


def draw_heavy_skill_icon(surface, rect, ship_id, color):
    """Crisp, distinctive RPG vector icon for each of the 13 ships' RMB Heavy Skills."""
    cx, cy = rect.centerx, rect.centery
    r = max(10, min(rect.width, rect.height) * 0.36)
    white = (238, 250, 255)
    c = color
    if ship_id == "falcon":
        # Piercing overcharge rail slug + speed chevrons
        pygame.draw.line(surface, c, (cx - r, cy), (cx + r * 0.9, cy), 4)
        pygame.draw.polygon(surface, white, [(cx + r * 1.1, cy), (cx + r * 0.35, cy - r * 0.42), (cx + r * 0.35, cy + r * 0.42)])
        for dx in (-r * 0.75, -r * 0.25):
            pygame.draw.lines(surface, c, False, [(cx + dx - 3, cy - r * 0.45), (cx + dx + 3, cy), (cx + dx - 3, cy + r * 0.45)], 2)
    elif ship_id == "raptor":
        # Cyclone 3-streak rapid barrage
        for dy, ang in ((-r * 0.48, -14), (0, 0), (r * 0.48, 14)):
            d = V(1, 0).rotate(ang)
            p1 = V(cx - r * 0.85, cy + dy)
            p2 = p1 + d * (r * 1.55)
            pygame.draw.line(surface, c, p1, p2, 3)
            pygame.draw.circle(surface, white, (round(p2.x), round(p2.y)), 3)
    elif ship_id == "bulwark":
        # Twin heavy siege shells + blast ring
        for dy in (-r * 0.42, r * 0.42):
            pygame.draw.rect(surface, c, (cx - r * 0.75, cy + dy - 4, r * 1.15, 8), border_radius=3)
            pygame.draw.circle(surface, white, (round(cx + r * 0.42), round(cy + dy)), 4)
        pygame.draw.circle(surface, (255, 222, 118), (round(cx + r * 0.6), cy), round(r * 0.45), 2)
    elif ship_id == "specter":
        # Multi-ray emerald prism fan
        origin = V(cx - r * 0.75, cy)
        for ang in (-38, -19, 0, 19, 38):
            tip = origin + V(r * 1.7, 0).rotate(ang)
            pygame.draw.line(surface, c if ang != 0 else white, origin, tip, 2)
        pygame.draw.circle(surface, white, (round(origin.x), round(origin.y)), 4)
    elif ship_id == "vanguard":
        # Concentric crimson seismic shockwave rings
        pygame.draw.circle(surface, c, (cx, cy), round(r * 1.0), 3)
        pygame.draw.circle(surface, c, (cx, cy), round(r * 0.62), 2)
        pygame.draw.circle(surface, white, (cx, cy), round(r * 0.25))
        for ang in (0, 90, 180, 270):
            d = V(1, 0).rotate(ang)
            pygame.draw.line(surface, white, V(cx, cy) + d * (r * 0.55), V(cx, cy) + d * (r * 1.05), 2)
    elif ship_id == "tempest":
        # Thunderclap lightning bolt + electric field circle
        pygame.draw.circle(surface, c, (cx, cy), round(r * 0.95), 2)
        bolt = [(cx + r * 0.15, cy - r * 0.9), (cx - r * 0.45, cy + r * 0.05), (cx + r * 0.05, cy + r * 0.05),
                (cx - r * 0.2, cy + r * 0.9), (cx + r * 0.5, cy - r * 0.1), (cx - r * 0.02, cy - r * 0.1)]
        pygame.draw.polygon(surface, white, bolt)
    elif ship_id == "prism":
        # Twin cyan emitter nodes with parallel laser grid lines
        p1, p2 = V(cx - r * 0.85, cy), V(cx + r * 0.85, cy)
        for dy in (-r * 0.45, 0, r * 0.45):
            pygame.draw.line(surface, c if dy != 0 else white, (p1.x, cy + dy), (p2.x, cy + dy), 2)
        for pt in (p1, p2):
            pygame.draw.circle(surface, (18, 42, 68), (round(pt.x), round(pt.y)), 6)
            pygame.draw.circle(surface, white, (round(pt.x), round(pt.y)), 6, 2)
    elif ship_id == "titan":
        # Salvo of 3 tracking rockets
        for dx, dy in ((-r * 0.55, r * 0.22), (0, -r * 0.25), (r * 0.55, r * 0.22)):
            tip = V(cx + dx, cy + dy - r * 0.48)
            base = V(cx + dx, cy + dy + r * 0.48)
            pygame.draw.polygon(surface, c, [tip, (base.x - 4, base.y), (base.x + 4, base.y)])
            pygame.draw.circle(surface, white, (round(tip.x), round(tip.y + 3)), 2)
    elif ship_id == "lance":
        # Blazing Stasis Supernova core + expanding solar ring + flame rays
        pygame.draw.circle(surface, c, (cx, cy), round(r * 0.98), 2)
        for ang in range(0, 360, 45):
            d = V(1, 0).rotate(ang)
            pygame.draw.line(surface, (255, 205, 96), V(cx, cy) + d * (r * 0.5), V(cx, cy) + d * (r * 1.05), 2)
        pygame.draw.circle(surface, (255, 118, 48), (cx, cy), round(r * 0.52))
        pygame.draw.circle(surface, white, (cx, cy), round(r * 0.26))
    elif ship_id == "hydra":
        # 6-point crystalline glacial snowflake
        for ang in range(0, 360, 60):
            d = V(1, 0).rotate(ang)
            tip = V(cx, cy) + d * (r * 1.02)
            pygame.draw.line(surface, c, (cx, cy), tip, 2)
            mid = V(cx, cy) + d * (r * 0.62)
            for sgn in (-1, 1):
                pygame.draw.line(surface, white, mid, mid + d.rotate(sgn * 45) * (r * 0.34), 2)
        pygame.draw.circle(surface, white, (cx, cy), 3)
    elif ship_id == "nova":
        # Blooming 6-petal Solar Lotus + emerald heal cross
        for ang in range(0, 360, 60):
            pt = V(cx, cy) + V(r * 0.62, 0).rotate(ang)
            pygame.draw.circle(surface, c, (round(pt.x), round(pt.y)), max(3, round(r * 0.34)), 2)
        pygame.draw.line(surface, (118, 255, 175), (cx - r * 0.42, cy), (cx + r * 0.42, cy), 3)
        pygame.draw.line(surface, (118, 255, 175), (cx, cy - r * 0.42), (cx, cy + r * 0.42), 3)
    elif ship_id == "reaper":
        # Crimson Demon Form horns + 360 blood ring
        pygame.draw.circle(surface, (210, 36, 72), (cx, cy), round(r * 0.95), 2)
        for sgn in (-1, 1):
            horn = [(cx + sgn * r * 0.22, cy + r * 0.1), (cx + sgn * r * 0.78, cy - r * 0.78), (cx + sgn * r * 0.55, cy + r * 0.25)]
            pygame.draw.polygon(surface, c, horn)
            pygame.draw.polygon(surface, white, horn, 1)
        pygame.draw.circle(surface, white, (cx, round(cy + r * 0.15)), max(3, round(r * 0.25)))
    elif ship_id == "aegis":
        # Quad Phantom Strike zig-zag lightning dashes + lock reticle
        pts = [(cx - r * 0.85, cy + r * 0.55), (cx - r * 0.2, cy - r * 0.65),
               (cx + r * 0.22, cy + r * 0.55), (cx + r * 0.88, cy - r * 0.65)]
        pygame.draw.lines(surface, c, False, pts, 4)
        pygame.draw.lines(surface, white, False, pts, 2)
        pygame.draw.circle(surface, c, (round(pts[-1][0]), round(pts[-1][1])), 5, 2)
    else:
        pygame.draw.circle(surface, c, (cx, cy), round(r * 0.75), 2)
