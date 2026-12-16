"""Sector variety systems: escalating missions, rare colossal landmarks with center vaults, and anomalies."""
import math
import random
import pygame
from game.entities.content import label
from game.rendering.effects import draw_neon_halo, NovaExplosion
from game.rendering.terrain_art import stable_seed

V = pygame.Vector2
WHITE = (232, 248, 255)
CYAN = (91, 231, 243)
GOLD = (255, 220, 92)
RED = (255, 86, 102)
PURPLE = (188, 126, 255)
GREEN = (98, 244, 164)
ORANGE = (255, 168, 86)

# ---------------------------------------------------------------------------
# 1. SECTOR ANOMALIES
# ---------------------------------------------------------------------------
ANOMALIES = {
    "none": {"name": "", "short": "", "color": CYAN, "desc": ""},
    "energy_surge": {
        "name": "HIGH-ENERGY ZONE",
        "short": "ANOMALY: +80% ENERGY REGEN",
        "color": (92, 232, 255),
        "desc": "Energy recovers 80% faster across this sector.",
    },
    "debris_stream": {
        "name": "DEBRIS STREAM",
        "short": "ANOMALY: FAST CROSSWIND",
        "color": (255, 192, 98),
        "desc": "High-speed cosmic dust currents sweep diagonally.",
    },
    "low_vis": {
        "name": "LOW-VISIBILITY FOG",
        "short": "ANOMALY: DENSE NEBULA FOG",
        "color": (106, 236, 162),
        "desc": "Outer sightlines are shrouded in deep-space mist.",
    },
    "rich_salvage": {
        "name": "RICH SALVAGE",
        "short": "ANOMALY: +35% CREDITS",
        "color": (255, 222, 96),
        "desc": "Credit drops yield +35% bonus & Rift Supplies arrive sooner.",
    },
    "overcharged": {
        "name": "OVERCHARGED SECTOR",
        "short": "ANOMALY: +15% RATE & SPEED",
        "color": (205, 138, 255),
        "desc": "Both player and hostiles move and engage faster.",
    },
}
ANOMALY_ROTATION = ("energy_surge", "debris_stream", "low_vis", "rich_salvage", "overcharged")


def sector_anomaly_for(spec, seed=1):
    if spec.bonus or spec.boss or spec.number == 1:
        return "none"
    rng = random.Random(stable_seed(seed, spec.index, "anomaly"))
    if rng.random() > 0.72:
        return "none"
    idx = (spec.index + rng.randrange(len(ANOMALY_ROTATION))) % len(ANOMALY_ROTATION)
    return ANOMALY_ROTATION[idx]


# ---------------------------------------------------------------------------
# 2. ULTRA-RARE COLOSSAL DETAILED LANDMARKS + DESTRUCTIBLE CENTER VAULT
# ---------------------------------------------------------------------------
LANDMARK_SPECS = (
    {"kind": "dreadnought_arch", "name": "SOVEREIGN DREADNOUGHT WRECK", "radius": 370, "color": (92, 218, 255),
     "buff_tag": "REACTOR SIPHON (+25% DMG, +100% EN)", "risk_tag": "ARC DISCHARGE"},
    {"kind": "mining_rig",       "name": "TITAN ORE REFINERY",          "radius": 350, "color": (255, 184, 88),
     "buff_tag": "BREAK CENTER VAULT FOR ORE",           "risk_tag": "TWIN MINING LASERS"},
    {"kind": "stealth_nebula",   "name": "BIOLUMINESCENT SANCTUARY",    "radius": 365, "color": (98, 244, 164),
     "buff_tag": "SANCTUARY (+8 HP/s, +12 EN/s)",        "risk_tag": "EMP ION PULSE"},
    {"kind": "magma_fissure",    "name": "SOLAR CRUCIBLE CALDERA",      "radius": 360, "color": (255, 118, 68),
     "buff_tag": "SOLAR OVERDRIVE (+40% DMG, +15% CRIT)","risk_tag": "SOLAR BURN"},
    {"kind": "void_ring",        "name": "OBELISK OF EVENT HORIZON",    "radius": 385, "color": (196, 126, 255),
     "buff_tag": "CHRONO WARP (+35% SPD, FAST CD)",      "risk_tag": "VOID SINGULARITY"},
)
LANDMARK_BY_CHAPTER = tuple(row["kind"] for row in LANDMARK_SPECS)
LANDMARK_MACRO_CHUNKS = 4  # At most 1 landmark per 4x4 chunk (2048x2048px) macro-region!


class LandmarkVault:
    """Destructible gilded treasure vault positioned at the heart of every colossal landmark."""
    def __init__(self, key, pos, chapter, color):
        self.key = key
        self.pos = V(pos)
        self.radius = 30
        self.max_hp = float(260 + max(0, int(chapter)) * 150)
        self.hp = self.max_hp
        self.color = color
        self.chapter = chapter
        self.cracked = False


def crack_landmark_vault(game, vault):
    if vault.cracked:
        return
    vault.cracked = True
    vault.hp = 0.0
    total = random.randint(120 + vault.chapter * 35, 195 + vault.chapter * 50)
    game.add_world_loot(vault.pos, "credits", total, burst_speed=255.0)
    if random.random() < 0.22:
        from game.systems.progression import PART_KEYS
        game.add_world_loot(vault.pos + V(28, 0), "part", 1, random.choice(sorted(PART_KEYS)), burst_speed=175.0)
    game.nova_blasts.append(NovaExplosion(vault.pos, 150))
    game.combat_rings.append([vault.pos.copy(), 155, 0.46, GOLD])
    game.combat_rings.append([vault.pos.copy(), 105, 0.34, vault.color])
    game.burst(vault.pos, GOLD, 40, 1.45)
    game.burst(vault.pos, vault.color, 26, 1.2)
    game.combat_text(vault.pos - V(0, 28), f"VAULT CRACKED +{total} CR!", GOLD, 1.55)
    game.shake_timer = max(game.shake_timer, 0.38)
    game.audio.play("nova_blast")


def generate_chunk_landmark(spec, seed, origin, cx, cy, chunk_size=512):
    if spec.bonus:
        return None
    # Macro-region partitioning guarantees landmarks NEVER spawn adjacent to each other
    # and raises rarity (~18% per 4x4 macro-region -> ~1.1% per chunk).
    mx = math.floor(cx / LANDMARK_MACRO_CHUNKS)
    my = math.floor(cy / LANDMARK_MACRO_CHUNKS)
    mrng = random.Random(stable_seed(seed, spec.index, mx, my, "mega_macro"))
    if mrng.random() > 0.18:
        return None
    # Pick a single interior chunk (1..2) inside the 4x4 macro cell so two neighboring regions
    # always have at least 2 full chunks (>= 1,024-1,536px) between landmark centers!
    target_cx = mx * LANDMARK_MACRO_CHUNKS + mrng.randint(1, LANDMARK_MACRO_CHUNKS - 2)
    target_cy = my * LANDMARK_MACRO_CHUNKS + mrng.randint(1, LANDMARK_MACRO_CHUNKS - 2)
    if cx != target_cx or cy != target_cy:
        return None
    center = V(cx * chunk_size + chunk_size * 0.5, cy * chunk_size + chunk_size * 0.5)
    safe = 950 if spec.boss else 560
    if (center - origin).length_squared() < safe ** 2:
        return None
    info = LANDMARK_SPECS[max(0, min(4, spec.chapter))]
    vault = LandmarkVault(f"lmv:{cx}:{cy}", center, spec.chapter, info["color"])
    return {
        "key": f"lm:{cx}:{cy}",
        "kind": info["kind"],
        "name": info["name"],
        "color": info["color"],
        "buff_tag": info["buff_tag"],
        "anchor": center.copy(),
        "pos": center.copy(),
        "angle": mrng.uniform(0.0, 360.0),
        "phase": mrng.uniform(0.0, 6.0),
        "radius": info["radius"],
        "tick": 0.0,
        "vault": vault,
        "discovered": False,
    }


def live_landmark_vaults(arena, position=None, distance=1200):
    if not hasattr(arena, "landmarks"):
        return []
    out = []
    d2 = distance ** 2
    for lm in arena.landmarks.values():
        if lm is None:
            continue
        vault = lm.get("vault")
        if vault is not None and vault.hp > 0:
            if position is None or (vault.pos - position).length_squared() <= d2:
                out.append(vault)
    return out


def update_landmarks(game, dt):
    arena = game.arena
    game.landmark_buff = ""
    game.in_stealth_nebula = False
    if not hasattr(arena, "landmarks") or game.stage.bonus or game.stage_cleared:
        return
    flow = arena.flow
    for lm in arena.landmarks.values():
        if lm is None:
            continue
        lm["pos"] = lm["anchor"] + flow
        vault = lm.get("vault")
        if vault is not None:
            vault.pos.update(lm["pos"])
        kind = lm["kind"]
        r = lm["radius"]
        delta = game.player - lm["pos"]
        dist2 = delta.length_squared()
        if dist2 > (r + 580) ** 2:
            continue
        if not lm["discovered"] and dist2 <= (r + 220) ** 2:
            lm["discovered"] = True
            game.save_toast, game.save_toast_timer = f"MEGASTRUCTURE: {lm['name']}", 3.2
        inside = dist2 <= r ** 2
        cycle = (game.stage_timer + lm["phase"]) % 6.6
        lm["tick"] = max(0.0, lm["tick"] - dt)

        if kind == "dreadnought_arch":
            if inside:
                game.landmark_buff = "dreadnought"
            if 5.2 <= cycle <= 6.4 and lm["tick"] <= 0 and game.mode == "playing":
                lm["tick"] = 0.40
                d = V(1, 0).rotate(lm["angle"])
                a, b = lm["pos"] - d * (r * 0.85), lm["pos"] + d * (r * 0.85)
                seg = b - a
                seg_l2 = max(1.0, seg.length_squared())
                t = max(0.0, min(1.0, (game.player - a).dot(seg) / seg_l2))
                if (game.player - (a + seg * t)).length_squared() <= (game.player_radius + 46) ** 2:
                    if game.hurt_player(22):
                        game.combat_text(game.player - V(0, 26), "REACTOR ARC!", (110, 224, 255))
                for target in list(game.targets()):
                    t = max(0.0, min(1.0, (target.pos - a).dot(seg) / seg_l2))
                    if (target.pos - (a + seg * t)).length_squared() <= (target.radius + 46) ** 2:
                        game.damage_target(target, 48.0, allow_procs=False)

        elif kind == "mining_rig":
            if inside:
                game.landmark_buff = "mining_rig"
            if 4.8 <= cycle <= 6.4 and lm["tick"] <= 0 and game.mode == "playing":
                lm["tick"] = 0.25
                for offset_ang in (0.0, 90.0):
                    d = V(1, 0).rotate(lm["angle"] + offset_ang)
                    a, b = lm["pos"] - d * (r * 0.88), lm["pos"] + d * (r * 0.88)
                    seg = b - a
                    seg_l2 = max(1.0, seg.length_squared())
                    t = max(0.0, min(1.0, (game.player - a).dot(seg) / seg_l2))
                    if (game.player - (a + seg * t)).length_squared() <= (game.player_radius + 18) ** 2:
                        if game.hurt_player(18):
                            game.combat_text(game.player - V(0, 26), "REFINERY LASER!", ORANGE)
                    for target in list(game.targets()):
                        t = max(0.0, min(1.0, (target.pos - a).dot(seg) / seg_l2))
                        if (target.pos - (a + seg * t)).length_squared() <= (target.radius + 18) ** 2:
                            game.damage_target(target, 45.0, allow_procs=False)

        elif kind == "stealth_nebula":
            if inside:
                game.in_stealth_nebula = True
                game.landmark_buff = "sanctuary"
                if game.mode == "playing":
                    game.health = min(game.max_health, game.health + 8.0 * dt)
                    game.energy = min(game.energy_capacity(), game.energy + 12.0 * dt)
                if 5.5 <= cycle <= 6.4 and lm["tick"] <= 0 and game.mode == "playing":
                    lm["tick"] = 2.0
                    game.energy = max(0.0, game.energy - 35.0)
                    game.jam_time = max(getattr(game, "jam_time", 0.0), 1.4)
                    game.combat_rings.append([lm["pos"].copy(), r, 0.45, GREEN])
                    game.combat_text(game.player - V(0, 28), "SANCTUARY EMP SURGE!", GREEN, 1.2)
                    game.audio.play("shield")

        elif kind == "magma_fissure":
            if inside:
                game.landmark_buff = "caldera"
                if lm["tick"] <= 0 and game.mode == "playing":
                    lm["tick"] = 2.2
                    from game.systems.status_effects import apply_player_burn
                    apply_player_burn(game, 2.0)
                    if 4.8 <= cycle <= 6.4:
                        game.hurt_player(16)
                        game.combat_text(game.player - V(0, 26), "CALDERA ERUPTION!", RED)
            if 4.8 <= cycle <= 6.4 and game.mode == "playing":
                from game.systems.status_effects import apply_actor_burn
                for target in list(game.targets()):
                    if (target.pos - lm["pos"]).length_squared() <= r ** 2 and random.random() < dt * 2.5:
                        apply_actor_burn(game, target, 2.0, 18.0)

        elif kind == "void_ring":
            if inside:
                game.landmark_buff = "void_ring"
                if getattr(game, "heavy_cooldown", 0.0) > 0:
                    game.heavy_cooldown = max(0.0, game.heavy_cooldown - dt * 0.65)
                dist = math.sqrt(dist2)
                if 20 < dist < r:
                    inward = -delta / dist
                    swirl = inward.rotate(90)
                    pull = (inward * 0.72 + swirl * 0.69) * (185.0 * (1.0 - dist / r) + 65.0)
                    game.player = game.arena.move(game.player, pull * dt, game.player_radius)
                if dist < 95 and lm["tick"] <= 0 and game.mode == "playing":
                    lm["tick"] = 0.85
                    if game.hurt_player(20):
                        game.combat_text(game.player - V(0, 26), "SINGULARITY CRUSH!", PURPLE)


def draw_landmark_vault(surface, p, vault, elapsed):
    """Render a glowing shootable gilded Vault right in the center of a colossal landmark."""
    pulse = 1.0 + 0.07 * math.sin(elapsed * 5.0)
    r = vault.radius
    draw_neon_halo(surface, p, GOLD, round(r * 2.4 * pulse), 135)
    oct_pts = [p + V(r, 0).rotate(i * 45 + 22.5 + elapsed * 14) for i in range(8)]
    pygame.draw.polygon(surface, (42, 30, 14), oct_pts)
    pygame.draw.polygon(surface, GOLD, oct_pts, 3)
    diamond = [p + V(r * 0.56, 0).rotate(i * 90 - elapsed * 20) for i in range(4)]
    pygame.draw.polygon(surface, (255, 242, 175), diamond, 2)
    pygame.draw.circle(surface, WHITE, (round(p.x), round(p.y)), 6)
    label(surface, "VAULT", p - V(0, r + 13), GOLD, 11)
    if vault.hp < vault.max_hp:
        bar = pygame.Rect(round(p.x - 32), round(p.y + r + 8), 64, 5)
        pygame.draw.rect(surface, (52, 42, 22), bar)
        fill = bar.copy()
        fill.width = max(0, round(64 * vault.hp / max(1.0, vault.max_hp)))
        pygame.draw.rect(surface, GOLD, fill)


def draw_landmarks(surface, arena, camera, elapsed, stage_time):
    if not hasattr(arena, "landmarks"):
        return
    view = surface.get_rect().inflate(900, 900)
    for lm in arena.landmarks.values():
        if lm is None:
            continue
        p = lm["pos"] - camera
        if not view.collidepoint(p):
            continue
        kind = lm["kind"]
        r = lm["radius"]
        ang = lm["angle"]
        d = V(1, 0).rotate(ang)
        s = d.rotate(90)
        cycle = (stage_time + lm["phase"]) % 6.6

        if kind == "dreadnought_arch":
            for sign in (-1, 1):
                c = p + s * (sign * 135)
                hull = [
                    c - d * (r * 0.92) - s * (sign * 42),
                    c + d * (r * 0.95) - s * (sign * 28),
                    c + d * (r * 0.72) + s * (sign * 56),
                    c - d * (r * 0.78) + s * (sign * 52),
                ]
                pygame.draw.polygon(surface, (12, 24, 42), hull)
                pygame.draw.polygon(surface, (76, 174, 224), hull, 3)
                inner_hull = [c + (pt - c) * 0.76 for pt in hull]
                pygame.draw.polygon(surface, (20, 40, 64), inner_hull)
                pygame.draw.polygon(surface, (52, 132, 178), inner_hull, 1)
                for frac in (-0.68, -0.42, -0.16, 0.10, 0.36, 0.62):
                    rib = c + d * (r * frac)
                    pygame.draw.line(surface, (92, 204, 245), rib - s * 34, rib + s * 34, 2)
                for end_sign in (-1, 1):
                    beacon = c + d * (end_sign * r * 0.80)
                    blink = 180 if int(elapsed * 3 + sign + end_sign) % 2 else 65
                    draw_neon_halo(surface, beacon, (92, 224, 255), 32, blink)
                    pygame.draw.circle(surface, WHITE, (round(beacon.x), round(beacon.y)), 4)
            a, b = p - d * (r * 0.85), p + d * (r * 0.85)
            draw_neon_halo(surface, p, (92, 225, 255), 110, 120)
            pygame.draw.circle(surface, (16, 36, 62), (round(p.x), round(p.y)), 48)
            pygame.draw.circle(surface, CYAN, (round(p.x), round(p.y)), 48, 2)
            if 3.2 <= cycle < 5.2:
                pygame.draw.line(surface, (145, 232, 255), a, b, 2 if int(elapsed * 14) % 2 else 1)
            elif 5.2 <= cycle <= 6.4:
                pygame.draw.line(surface, (60, 175, 255), a, b, 34)
                pygame.draw.line(surface, (150, 238, 255), a, b, 14)
                pygame.draw.line(surface, WHITE, a, b, 4)

        elif kind == "mining_rig":
            outer = [p + V(r, 0).rotate(i * 45 + ang) for i in range(8)]
            mid = [p + V(r * 0.72, 0).rotate(i * 45 + ang + 22.5) for i in range(8)]
            pygame.draw.polygon(surface, (28, 18, 12), outer)
            pygame.draw.polygon(surface, (210, 138, 68), outer, 4)
            pygame.draw.polygon(surface, (42, 26, 16), mid)
            pygame.draw.polygon(surface, (255, 192, 92), mid, 2)
            for i in range(4):
                arm_d = V(1, 0).rotate(ang + i * 90)
                arm_p = p + arm_d * (r * 0.86)
                pygame.draw.line(surface, (165, 102, 48), p, arm_p, 10)
                pygame.draw.line(surface, (255, 202, 108), p, arm_p, 2)
                pylon = [arm_p + V(28, 0).rotate(k * 60 + ang) for k in range(6)]
                pygame.draw.polygon(surface, (48, 30, 18), pylon)
                pygame.draw.polygon(surface, (255, 186, 86), pylon, 3)
            draw_neon_halo(surface, p, ORANGE, 96, 125)
            pygame.draw.circle(surface, (52, 28, 14), (round(p.x), round(p.y)), 54)
            pygame.draw.circle(surface, GOLD, (round(p.x), round(p.y)), 54, 2)
            for offset_ang in (0.0, 90.0):
                ld = V(1, 0).rotate(ang + offset_ang)
                la, lb = p - ld * (r * 0.88), p + ld * (r * 0.88)
                if 2.4 <= cycle < 4.8:
                    pygame.draw.line(surface, (255, 200, 92), la, lb, 2 if int(elapsed * 12) % 2 else 1)
                elif 4.8 <= cycle <= 6.4:
                    pygame.draw.line(surface, (255, 78, 36), la, lb, 20)
                    pygame.draw.line(surface, (255, 196, 88), la, lb, 8)
                    pygame.draw.line(surface, (255, 250, 220), la, lb, 3)

        elif kind == "stealth_nebula":
            layer = pygame.Surface((r * 2 + 16, r * 2 + 16), pygame.SRCALPHA)
            c = V(r + 8, r + 8)
            pygame.draw.circle(layer, (24, 132, 82, 34), c, r)
            pygame.draw.circle(layer, (48, 196, 124, 30), c + V(math.sin(elapsed * .6) * 28, math.cos(elapsed * .5) * 22), round(r * 0.76))
            pygame.draw.circle(layer, (88, 245, 164, 24), c, round(r * 0.48))
            warn = 3.7 <= cycle < 5.5
            ring_col = (255, 224, 108, 175) if (warn and int(elapsed * 10) % 2) else (112, 255, 176, 145)
            pygame.draw.circle(layer, ring_col, c, r, 3)
            pygame.draw.circle(layer, (148, 255, 198, 95), c, round(r * 0.65), 1)
            surface.blit(layer, p - c)
            for i in range(6):
                node = p + V(r * 0.90, 0).rotate(ang + i * 60 + elapsed * 4)
                crystal = [node + V(18, 0).rotate(k * 90 + i * 30) for k in range(4)]
                pygame.draw.polygon(surface, (18, 56, 38), crystal)
                pygame.draw.polygon(surface, GREEN, crystal, 2)
                draw_neon_halo(surface, node, GREEN, 30, 120)

        elif kind == "magma_fissure":
            layer = pygame.Surface((r * 2 + 16, r * 2 + 16), pygame.SRCALPHA)
            c = V(r + 8, r + 8)
            erupting = 4.8 <= cycle <= 6.4
            pygame.draw.circle(layer, (165, 38, 22, 48 if erupting else 28), c, r)
            pygame.draw.circle(layer, (255, 118, 52, 165 if erupting else 105), c, r, 3)
            pygame.draw.circle(layer, (255, 196, 86, 85), c, round(r * 0.56), 2)
            surface.blit(layer, p - c)
            for i in range(6):
                vd = V(1, 0).rotate(ang + i * 60)
                vp = vd.rotate(90)
                vein = [p, p + vd * (r * 0.35) + vp * 24, p + vd * (r * 0.68) - vp * 18, p + vd * (r * 0.92)]
                pygame.draw.lines(surface, (255, 86, 36) if erupting else (195, 68, 34), False, vein, 10 if erupting else 5)
                pygame.draw.lines(surface, (255, 224, 120), False, vein, 3 if erupting else 1)
            for i in range(4):
                pylon = p + V(r * 0.85, 0).rotate(ang + i * 90 + 45)
                tri = [pylon + V(26, 0).rotate(k * 120 + i * 90) for k in range(3)]
                pygame.draw.polygon(surface, (52, 18, 16), tri)
                pygame.draw.polygon(surface, ORANGE, tri, 3)

        elif kind == "void_ring":
            rot = elapsed * 0.45 + lm["phase"]
            for idx, (rad, spd, width) in enumerate(((r, 1.0, 5), (round(r * 0.74), -1.4, 3), (round(r * 0.46), 2.1, 2))):
                col = (176, 110, 255) if idx == 0 else (216, 158, 255) if idx == 1 else (242, 212, 255)
                for seg in range(4):
                    a0 = rot * spd + seg * (math.tau / 4)
                    pygame.draw.arc(surface, col, (p.x - rad, p.y - rad, rad * 2, rad * 2), a0, a0 + 1.05, width)
            for i in range(8):
                md = V(1, 0).rotate(i * 45 + math.degrees(rot * 0.35))
                mp = p + md * (r * 0.88)
                ms = md.rotate(90)
                ob = [mp + md * 28, mp + ms * 12, mp - md * 28, mp - ms * 12]
                pygame.draw.polygon(surface, (28, 12, 52), ob)
                pygame.draw.polygon(surface, PURPLE, ob, 2)
            draw_neon_halo(surface, p, (168, 92, 255), 115, 155)
            pygame.draw.circle(surface, (6, 2, 16), (round(p.x), round(p.y)), 54)
            pygame.draw.circle(surface, (226, 178, 255), (round(p.x), round(p.y)), 56, 3)

        # Draw shootable Vault right at the center of EVERY landmark!
        vault = lm.get("vault")
        if vault is not None and vault.hp > 0:
            draw_landmark_vault(surface, p, vault, elapsed)

        label(surface, lm["name"], p - V(0, r + 18), lm["color"], 13)
        sub = "VAULT CRACKED" if (vault is None or vault.hp <= 0) else lm["buff_tag"]
        label(surface, sub, p - V(0, r + 4), GOLD if (vault is not None and vault.hp > 0) else (130, 155, 175), 10)


# ---------------------------------------------------------------------------
# 3. ESCALATING SECTOR MISSION OBJECTIVES (Non-Wave Missions Drive Own Spawns!)
# ---------------------------------------------------------------------------
class RiftAnchor:
    """Heavily armored, dense-spawning Rift Anchor pylon."""
    def __init__(self, key, pos, chapter, number):
        self.key = key
        self.pos = V(pos)
        self.radius = 34
        self.max_hp = float(1450 + chapter * 950 + number * 85)
        self.hp = self.max_hp
        self.max_armor = float(320 + chapter * 220)
        self.armor_hp = self.max_armor
        self.color = (224, 96, 255)
        self.spawn_interval = max(2.8, 4.4 - chapter * 0.32 - number * 0.02)
        self.pack_size = 2 if chapter < 2 else 3 if chapter < 4 else 4
        self.pulse_timer = random.uniform(1.4, 2.8)
        self.age = 0.0


class SignalBeacon:
    """Grand wide capture beacon ringed by 4 unactivated rapid-fire turrets."""
    def __init__(self, index, pos, chapter):
        self.index = index
        self.pos = V(pos)
        self.radius = 235.0
        self.duration = 28.0 + chapter * 4.0
        self.progress = 0.0
        self.captured = False
        self.turrets = []
        self.surge_timer = 2.5


def mission_kind_for(spec):
    if spec.bonus:
        return "salvage"
    if spec.boss:
        return "boss"
    num = spec.number
    if num in (2, 6, 13, 18):
        return "anchors"
    if num in (3, 9, 14):
        return "beacon"
    if num in (5, 11, 15):
        return "bounty"
    if num in (8, 16):
        return "siege"
    return "waves"


class SectorMission:
    """Per-sector escalating mission objective + anomaly controller."""
    def __init__(self, game):
        spec = game.stage
        ch = spec.chapter
        num = spec.number
        self.kind = mission_kind_for(spec)
        self.anomaly = sector_anomaly_for(spec, game.world_seed)
        self.completed = False
        self.anchors = []
        self.beacons = []
        self.bounty_targets = []
        self.bounty_total = 0
        self.bounty_spawned = False
        self.bounty_reinforce_timer = 6.0
        self.siege_total = float(45 + ch * 10 + (10 if num >= 16 else 0))
        self.siege_left = self.siege_total
        self.siege_spawn_timer = 1.2
        self.wind_dir = V(1, 0.35).normalize()

        if self.anomaly == "debris_stream":
            rng = random.Random(stable_seed(game.world_seed, spec.index, "wind"))
            self.wind_dir = V(1, 0).rotate(rng.uniform(-35, 35) + (180 if rng.random() < 0.5 else 0))

        if self.kind == "anchors":
            count = min(5, 2 + (ch + (1 if num >= 13 else 0)))
            rng = random.Random(stable_seed(game.world_seed, spec.index, "anchors"))
            base_ang = rng.uniform(0, 360)
            for idx in range(count):
                ang = base_ang + idx * (360.0 / count) + rng.uniform(-18, 18)
                dist = rng.uniform(500, 820)
                pos = game.arena.clear_position(game.player + V(dist, 0).rotate(ang), 48)
                self.anchors.append(RiftAnchor(f"anchor:{spec.index}:{idx}", pos, ch, num))

        elif self.kind == "beacon":
            count = 1 if (ch == 0 and num <= 3) else (3 if (ch >= 4 and num >= 14) else 2)
            rng = random.Random(stable_seed(game.world_seed, spec.index, "beacons"))
            base_ang = rng.uniform(0, 360)
            for idx in range(count):
                ang = base_ang + idx * (360.0 / max(1, count)) + rng.uniform(-20, 20)
                dist = rng.uniform(380, 520) if idx == 0 else rng.uniform(760, 980)
                pos = game.arena.clear_position(game.player + V(dist, 0).rotate(ang), 80)
                beacon = SignalBeacon(idx, pos, ch)
                if getattr(game, "space_devices", None) is not None:
                    for ti, tang in enumerate((45, 135, 225, 315)):
                        tpos = pos + V(190, 0).rotate(tang)
                        tur = game.space_devices.add_mission_turret(f"beacon:{spec.index}:{idx}:{ti}", tpos, "rapid", chapter=ch)
                        beacon.turrets.append(tur)
                self.beacons.append(beacon)

        elif self.kind == "bounty":
            if ch == 0:
                self.bounty_total = 1 if num <= 5 else 2
            elif ch == 1:
                self.bounty_total = 2
            elif ch == 2:
                self.bounty_total = 2 if num <= 5 else 3
            elif ch == 3:
                self.bounty_total = 3
            else:
                self.bounty_total = 3 if num <= 5 else 4

    def uses_waves(self):
        return self.kind == "waves"

    def banner_subtitle(self, map_name):
        mission_titles = {
            "anchors": f"DESTROY {len(self.anchors)} RIFT ANCHORS",
            "beacon": f"CAPTURE {len(self.beacons)} SIGNAL BEACON" + ("S" if len(self.beacons) > 1 else ""),
            "bounty": f"ELIMINATE {self.bounty_total} BOUNTY TARGET" + ("S" if self.bounty_total > 1 else ""),
            "siege": f"SURVIVE THE SIEGE ({int(self.siege_total)}s)",
        }
        parts = [map_name]
        if self.kind in mission_titles:
            parts.append(mission_titles[self.kind])
        anom = ANOMALIES[self.anomaly]["name"]
        if anom:
            parts.append(anom)
        return "  |  ".join(parts)

    def live_anchors(self):
        return [a for a in self.anchors if a.hp > 0]

    def live_bounties(self):
        return [v for v in self.bounty_targets if v.hp > 0]

    def on_anchor_destroyed(self, game, anchor):
        game.nova_blasts.append(NovaExplosion(anchor.pos, 155))
        game.combat_rings.append([anchor.pos.copy(), 160, 0.48, anchor.color])
        game.burst(anchor.pos, anchor.color, 42, 1.5)
        game.shake_timer = max(game.shake_timer, 0.40)
        game.audio.play("nova_blast")
        game.add_world_loot(anchor.pos, "credits", random.randint(45, 78) + game.stage.chapter * 15, burst_speed=220.0)
        game.drop_xp(40 + game.stage.chapter * 14, anchor.pos)
        remaining = len(self.live_anchors())
        if remaining > 0:
            game.combat_text(anchor.pos - V(0, 26), f"ANCHOR DOWN ({remaining} LEFT)", GOLD, 1.4)
        else:
            self._complete_objective(game, "ALL ANCHORS DESTROYED!", 95 + game.stage.chapter * 25)

    def _complete_objective(self, game, banner, bonus_credits):
        if self.completed or game.stage_cleared:
            return
        self.completed = True
        game.combat_rings.append([game.player.copy(), 420, 0.55, GOLD])
        game.combat_text(game.player - V(0, 38), f"{banner} +{bonus_credits} CR", GOLD, 1.8)
        game.award_parts(bonus_credits, game.player)
        game.wave = max(game.wave, game.stage.waves - 1)
        game.spawned = max(game.spawned, game.stage.quota)
        game.finish_level()

    def update(self, game, dt):
        if game.mode != "playing" or game.stage_cleared or getattr(game, "in_trial", False):
            return
        if self.anomaly == "debris_stream" and not game.at_station:
            game.player = game.arena.move(game.player, self.wind_dir * (38.0 * dt), game.player_radius)

        if self.kind == "anchors":
            # Spawning driven strictly by live Rift Anchors (no wave quota!)
            for anchor in self.live_anchors():
                anchor.age += dt
                anchor.pulse_timer -= dt
                if anchor.pulse_timer <= 0:
                    anchor.pulse_timer = anchor.spawn_interval
                    room = max(0, game.stage.live_cap - len(game.enemies))
                    spawn_n = min(anchor.pack_size, room)
                    for i in range(spawn_n):
                        kind = random.choices(game.stage.pool, weights=game.stage.weights, k=1)[0]
                        spawn_pt = anchor.pos + V(58, 0).rotate(i * (360.0 / max(1, spawn_n)) + random.uniform(-25, 25))
                        game.spawn_enemy(kind, spawn_pt)
                    if spawn_n > 0:
                        game.combat_rings.append([anchor.pos.copy(), 110, 0.38, anchor.color])
                        game.burst(anchor.pos, anchor.color, 12, 0.7)

        elif self.kind == "beacon" and self.beacons:
            # Spawning driven strictly by Beacon defense surges (no wave quota!)
            all_captured = True
            for b in self.beacons:
                if b.captured:
                    continue
                all_captured = False
                inside = (game.player - b.pos).length_squared() <= b.radius ** 2
                b.surge_timer -= dt
                if inside:
                    b.progress = min(100.0, b.progress + (100.0 / b.duration) * dt)
                    if b.surge_timer <= 0:
                        b.surge_timer = max(2.2, 3.6 - game.stage.chapter * 0.25)
                        pack = min(2 + (1 if game.stage.chapter >= 2 else 0), max(0, game.stage.live_cap - len(game.enemies)))
                        for _ in range(pack):
                            kind = random.choices(game.stage.pool, weights=game.stage.weights, k=1)[0]
                            edge = b.pos + V(b.radius + 170, 0).rotate(random.uniform(0, 360))
                            game.spawn_enemy(kind, edge)
                    if b.progress >= 100.0:
                        b.captured = True
                        game.nova_blasts.append(NovaExplosion(b.pos, 260))
                        game.combat_rings.append([b.pos.copy(), 300, 0.55, GOLD])
                        game.add_world_loot(b.pos, "credits", 55 + game.stage.chapter * 18, burst_speed=220.0)
                        game.combat_text(b.pos - V(0, 34), f"BEACON {b.index + 1} CAPTURED!", GOLD, 1.6)
                        game.audio.play("evolve")
                else:
                    if b.progress > 0:
                        b.progress = max(0.0, b.progress - 1.5 * dt)
                    # Light perimeter patrol when outside beacon
                    if b.surge_timer <= 0 and len(game.enemies) < max(4, game.stage.live_cap // 2):
                        b.surge_timer = 4.6
                        kind = random.choices(game.stage.pool, weights=game.stage.weights, k=1)[0]
                        edge = b.pos + V(b.radius + 140, 0).rotate(random.uniform(0, 360))
                        game.spawn_enemy(kind, edge)
            if all_captured and not self.completed:
                self._complete_objective(game, "ALL BEACONS CAPTURED!", 90 + game.stage.chapter * 25)

        elif self.kind == "bounty":
            # Spawning driven strictly by Bounty Targets + their escort bodyguards (no wave quota!)
            if not self.bounty_spawned and game.stage_timer >= 0.8:
                self.bounty_spawned = True
                for idx in range(self.bounty_total):
                    kind = random.choice(game.stage.pool)
                    ang = idx * (360.0 / max(1, self.bounty_total)) + random.uniform(-25, 25)
                    pos = game.arena.clear_position(game.player + V(random.uniform(460, 660), 0).rotate(ang), 38)
                    vip = game.spawn_enemy(kind, pos)
                    vip.elite = True
                    vip.is_bounty = True
                    vip.bounty_rewarded = False
                    vip.max_hp = round(vip.max_hp * (2.5 + game.stage.chapter * 0.18))
                    vip.hp = float(vip.max_hp)
                    vip.radius = min(38, vip.radius + 7)
                    vip.color = GOLD
                    vip.value = round(vip.value * 3.5)
                    self.bounty_targets.append(vip)
                    # Spawn escort wingmen around each VIP
                    escort_n = 2 + (1 if game.stage.chapter >= 3 else 0)
                    for ei in range(escort_n):
                        if len(game.enemies) < game.stage.live_cap:
                            ekind = random.choices(game.stage.pool, weights=game.stage.weights, k=1)[0]
                            epos = pos + V(78, 0).rotate(ei * (360.0 / escort_n))
                            game.spawn_enemy(ekind, epos)
                game.save_toast, game.save_toast_timer = f"BOUNTY HUNT: ELIMINATE {self.bounty_total} VIP TARGETS", 3.2
            elif self.bounty_spawned and not self.completed:
                from game.entities.loot import Pickup
                for vip in self.bounty_targets:
                    if vip.hp <= 0 and not getattr(vip, "bounty_rewarded", False):
                        vip.bounty_rewarded = True
                        buff_kind = random.choice(("damage", "crit_chance", "crit_damage", "rapid", "speed"))
                        game.pickups.append(Pickup(vip.pos.copy(), buff_kind, tier=random.choice((2, 3))))
                        game.add_world_loot(vip.pos, "credits", 45 + game.stage.chapter * 15, burst_speed=200.0)
                live_vips = self.live_bounties()
                if not live_vips:
                    self._complete_objective(game, "ALL BOUNTIES ELIMINATED!", 110 + game.stage.chapter * 28)
                else:
                    # Periodic escort reinforcements around remaining VIPs
                    self.bounty_reinforce_timer -= dt
                    if self.bounty_reinforce_timer <= 0:
                        self.bounty_reinforce_timer = max(4.5, 7.0 - game.stage.chapter * 0.4)
                        if len(game.enemies) < game.stage.live_cap:
                            anchor_vip = random.choice(live_vips)
                            ekind = random.choices(game.stage.pool, weights=game.stage.weights, k=1)[0]
                            game.spawn_enemy(ekind, anchor_vip.pos + V(85, 0).rotate(random.uniform(0, 360)))

        elif self.kind == "siege":
            # Continuous timed onslaught spawning until survival countdown hits 0s!
            self.siege_left = max(0.0, self.siege_left - dt)
            self.siege_spawn_timer -= dt
            if self.siege_spawn_timer <= 0 and self.siege_left > 0:
                self.siege_spawn_timer = max(1.4, 2.4 - game.stage.chapter * 0.18)
                pack = min(2 + (1 if game.stage.chapter >= 2 else 0), max(0, game.stage.live_cap - len(game.enemies)))
                for _ in range(pack):
                    kind = random.choices(game.stage.pool, weights=game.stage.weights, k=1)[0]
                    game.spawn_enemy(kind)
            if self.siege_left <= 0.0:
                self._complete_objective(game, "SIEGE SURVIVED!", 85 + game.stage.chapter * 22)

    def draw_world(self, surface, game, camera):
        view = surface.get_rect().inflate(240, 240)
        t = game.elapsed
        if self.anomaly == "debris_stream" and game.mode == "playing":
            w, h = surface.get_size()
            d = self.wind_dir
            for i in range(28):
                seed = i * 97 + 13
                px = (seed * 73 + t * 520 * d.x) % (w + 120) - 60
                py = (seed * 131 + t * 520 * d.y) % (h + 120) - 60
                pygame.draw.line(surface, (220, 175, 115), (px, py), (px - d.x * 26, py - d.y * 26), 1)

        for anchor in self.live_anchors():
            p = anchor.pos - camera
            if view.collidepoint(p):
                pulse = 1.0 + 0.09 * math.sin(t * 4.5 + anchor.radius)
                draw_neon_halo(surface, p, anchor.color, round(68 * pulse), 145)
                outer = [p + V(anchor.radius, 0).rotate(i * 60 + t * 24) for i in range(6)]
                inner = [p + V(anchor.radius * 0.58, 0).rotate(i * 60 - t * 44) for i in range(6)]
                pygame.draw.polygon(surface, (30, 14, 48), outer)
                pygame.draw.polygon(surface, anchor.color, outer, 3)
                pygame.draw.polygon(surface, (255, 200, 255), inner, 2)
                if anchor.armor_hp > 0:
                    pygame.draw.circle(surface, (118, 198, 255), (round(p.x), round(p.y)), anchor.radius + 7, 2)
                pygame.draw.circle(surface, WHITE, (round(p.x), round(p.y)), 7)
                label(surface, "RIFT ANCHOR", p - V(0, anchor.radius + 16), anchor.color, 11)
                bar = pygame.Rect(round(p.x - 38), round(p.y + anchor.radius + 8), 76, 5)
                pygame.draw.rect(surface, (42, 22, 58), bar)
                hp_fill = bar.copy(); hp_fill.width = max(0, round(76 * anchor.hp / anchor.max_hp))
                pygame.draw.rect(surface, anchor.color, hp_fill)
                if anchor.armor_hp > 0:
                    abar = pygame.Rect(bar.x, bar.bottom + 2, 76, 3)
                    pygame.draw.rect(surface, (28, 44, 66), abar)
                    afill = abar.copy(); afill.width = max(0, round(76 * anchor.armor_hp / max(1.0, anchor.max_armor)))
                    pygame.draw.rect(surface, (118, 198, 255), afill)
            else:
                self._draw_edge_pointer(surface, p, anchor.color, "ANCHOR")

        if self.kind == "beacon":
            for b in self.beacons:
                p = b.pos - camera
                r = round(b.radius)
                inside = (not b.captured) and (game.player - b.pos).length_squared() <= b.radius ** 2
                col = GREEN if b.captured else (GOLD if inside else CYAN)
                if view.inflate(r + 40, r + 40).collidepoint(p):
                    layer = pygame.Surface((r * 2 + 24, r * 2 + 24), pygame.SRCALPHA)
                    c = V(r + 12, r + 12)
                    oct_pts = [c + V(r, 0).rotate(i * 45 + 22.5) for i in range(8)]
                    pygame.draw.polygon(layer, (*col, 24 if b.captured else 34 if inside else 16), oct_pts)
                    pygame.draw.polygon(layer, (*col, 210), oct_pts, 3)
                    pygame.draw.circle(layer, (*col, 85), c, round(r * 0.72), 1)
                    pygame.draw.circle(layer, (*col, 65), c, round(r * 0.40), 1)
                    for k in range(3):
                        a0 = t * (1.2 if inside else 0.5) + k * (math.tau / 3)
                        pygame.draw.arc(layer, (*col, 155), (14, 14, r * 2 - 4, r * 2 - 4), a0, a0 + 0.55, 3)
                    if b.progress > 0:
                        arc_rect = pygame.Rect(22, 22, r * 2 - 20, r * 2 - 20)
                        pygame.draw.arc(layer, (255, 236, 128, 245) if not b.captured else (118, 255, 186, 235),
                                        arc_rect, -math.pi / 2, -math.pi / 2 + math.tau * (b.progress / 100.0), 6)
                    for tang in (45, 135, 225, 315):
                        pad = c + V(190, 0).rotate(tang)
                        pygame.draw.line(layer, (*col, 95), c, pad, 2)
                        pygame.draw.circle(layer, (*col, 140), (round(pad.x), round(pad.y)), 28, 1)
                    if inside:
                        in_r = max(24, round(r * (1.0 - (t * 0.9) % 1.0)))
                        pygame.draw.circle(layer, (255, 235, 130, 120), c, in_r, 2)
                    surface.blit(layer, p - c)
                    draw_neon_halo(surface, p, col, 64, 155)
                    beam_h = round(20 + (b.progress / 100.0) * 95)
                    pygame.draw.line(surface, col, p, p - V(0, beam_h), 6 if b.captured else 4)
                    pygame.draw.line(surface, WHITE, p, p - V(0, beam_h), 2)
                    spire = [p + V(0, -24), p + V(16, 0), p + V(0, 24), p + V(-16, 0)]
                    pygame.draw.polygon(surface, (16, 36, 56), spire)
                    pygame.draw.polygon(surface, col, spire, 3)
                    pygame.draw.circle(surface, WHITE, (round(p.x), round(p.y)), 6)
                    tag = f"BEACON {b.index + 1}: SECURED" if b.captured else f"BEACON {b.index + 1}: {b.progress:.0f}%"
                    label(surface, tag, p - V(0, 36), col, 13)
                    if not b.captured and not inside:
                        label(surface, "ENTER ZONE TO CAPTURE", p + V(0, 34), (175, 212, 235), 10)
                elif not b.captured:
                    self._draw_edge_pointer(surface, p, col, f"BEACON {b.index + 1} ({b.progress:.0f}%)")

        if self.kind == "bounty":
            for vip in self.live_bounties():
                p = vip.pos - camera
                if view.collidepoint(p):
                    pygame.draw.circle(surface, GOLD, (round(p.x), round(p.y)), vip.radius + 10, 2)
                    pygame.draw.arc(surface, RED, (p.x - vip.radius - 15, p.y - vip.radius - 15,
                                                   (vip.radius + 15) * 2, (vip.radius + 15) * 2), t * 3, t * 3 + 2.4, 2)
                    label(surface, "BOUNTY TARGET", p - V(0, vip.radius + 36), GOLD, 11)
                else:
                    self._draw_edge_pointer(surface, p, GOLD, "BOUNTY")

    def _draw_edge_pointer(self, surface, screen_pos, color, tag):
        w, h = surface.get_size()
        center = V(w / 2, h / 2)
        delta = screen_pos - center
        if delta.length_squared() < 1:
            return
        d = delta.normalize()
        margin = 44
        tx = ((w / 2 - margin) / abs(d.x)) if abs(d.x) > 1e-4 else 1e9
        ty = ((h / 2 - margin) / abs(d.y)) if abs(d.y) > 1e-4 else 1e9
        edge = center + d * min(tx, ty)
        perp = d.rotate(90)
        pts = [edge + d * 10, edge - d * 8 + perp * 7, edge - d * 8 - perp * 7]
        pygame.draw.polygon(surface, color, pts)
        label(surface, tag, edge - d * 24, color, 9)

    def draw_hud(self, surface, game):
        w, h = surface.get_size()
        s = game.hud_scale_factor() if hasattr(game, "hud_scale_factor") else 1.0
        # 1. Low-Visibility Fog vignette
        if self.anomaly == "low_vis" and game.mode == "playing" and not game.at_station:
            fog = pygame.Surface((w, h), pygame.SRCALPHA)
            fog.fill((4, 14, 10, 145))
            clear_r = round(min(w, h) * 0.42)
            pygame.draw.circle(fog, (0, 0, 0, 0), (w // 2, h // 2), clear_r)
            for ring in range(4):
                rad = clear_r + ring * 24
                alpha = 32 + ring * 26
                pygame.draw.circle(fog, (4, 14, 10, alpha), (w // 2, h // 2), rad, 24)
            surface.blit(fog, (0, 0))

        # 2. Unified top-center objective pill for ALL combat mission types (including WAVES!)
        box = None
        if not game.stage_cleared and not game.stage.bonus and not game.stage.boss:
            box_w = round(256 * s)
            box_h = round(44 * s)
            min_x = round(376 * s)
            max_x = max(min_x, w - round(225 * s) - box_w)
            bx = max(min_x, min(max_x, (w - box_w) // 2))
            box = pygame.Rect(bx, round(12 * s), box_w, box_h)
            col = CYAN
            title = ""
            frac = 0.0
            if self.kind == "waves":
                from game.systems import progression
                total_q = max(1, progression.wave_budget(game.stage))
                rem = max(0, total_q - game.total_spawned) + sum(e.hp > 0 for e in game.enemies)
                title = f"WAVE {game.wave + 1}/{game.stage.waves}: {rem} HOSTILES"
                frac = max(0.0, min(1.0, (total_q - rem) / total_q))
                col = CYAN
            elif self.kind == "anchors":
                alive = len(self.live_anchors())
                total = max(1, len(self.anchors))
                title = f"RIFT ANCHORS: {total - alive}/{total}"
                frac = (total - alive) / total
                col = PURPLE
            elif self.kind == "beacon":
                done = sum(1 for b in self.beacons if b.captured)
                total = max(1, len(self.beacons))
                avg_pct = sum(b.progress for b in self.beacons) / total
                title = f"BEACONS: {done}/{total} ({avg_pct:.0f}%)"
                frac = avg_pct / 100.0
                col = GOLD if avg_pct > 0 else CYAN
            elif self.kind == "bounty":
                alive = len(self.live_bounties())
                total = max(1, self.bounty_total)
                done = total - alive if self.bounty_spawned else 0
                title = f"BOUNTIES: {done}/{total}" if self.bounty_spawned else "LOCATING BOUNTIES..."
                frac = done / total if self.bounty_spawned else 0.0
                col = GOLD
            elif self.kind == "siege":
                title = f"SURVIVE SIEGE: {math.ceil(self.siege_left)}s"
                frac = max(0.0, min(1.0, 1.0 - self.siege_left / max(1.0, self.siege_total)))
                col = RED if self.siege_left <= 10 else GOLD
            pygame.draw.rect(surface, (8, 18, 34), box, border_radius=8)
            pygame.draw.rect(surface, col, box, 2, border_radius=8)
            label(surface, title, (box.centerx, box.y + round(14 * s)), col, max(10, round(12 * s)))
            bar = pygame.Rect(box.x + round(14 * s), box.bottom - round(10 * s), box.width - round(28 * s), max(3, round(4 * s)))
            pygame.draw.rect(surface, (24, 38, 56), bar, border_radius=2)
            fill = bar.copy()
            fill.width = max(0, round(bar.width * max(0.0, min(1.0, frac))))
            pygame.draw.rect(surface, col, fill, border_radius=2)

        # 3. Anomaly & Active Landmark Buff badges directly below top-center pill
        ay = round(64 * s) if box is not None else round(18 * s)
        ax = box.centerx if box is not None else (w // 2)
        if self.anomaly != "none" and not game.stage_cleared:
            anom = ANOMALIES[self.anomaly]
            label(surface, anom["short"], (ax, ay), anom["color"], max(10, round(11 * s)))
            ay += round(16 * s)
        lb = getattr(game, "landmark_buff", "")
        if lb and not game.stage_cleared:
            buff_texts = {
                "dreadnought": ("REACTOR SIPHON: +25% DMG, +100% EN", CYAN),
                "mining_rig":  ("ORE REFINERY: BREAK CENTER VAULT!", ORANGE),
                "sanctuary":   ("SANCTUARY: +8 HP/s, +12 EN/s (WATCH EMP)", GREEN),
                "caldera":     ("SOLAR OVERDRIVE: +40% DMG, +15% CRIT (BURNING!)", RED),
                "void_ring":   ("CHRONO WARP: +35% SPD, FAST SKILL CD", PURPLE),
            }
            if lb in buff_texts:
                txt, col = buff_texts[lb]
                label(surface, txt, (ax, ay), col, max(10, round(11 * s)))
