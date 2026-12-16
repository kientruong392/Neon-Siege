"""Golden vaults and deceptive red mimics exclusive to timed Golden Salvage levels."""
import math
import random
from functools import lru_cache
import pygame
from game.entities.loot import SupplyCrate
from game.rendering.effects import draw_neon_halo

V = pygame.Vector2
SIZES = ("small", "medium", "large", "colossal")
WEIGHTS = (71.5, 23.0, 5.0, 0.5)
MIMIC_SIZES = ("small", "medium", "large")
MIMIC_WEIGHTS = (68.0, 25.0, 7.0)
CREDITS = {
    "small": (1, 20),
    "medium": (40, 70),
    "large": (100, 200),
    "colossal": (650, 1100),
}
RADII = {"small": 17, "medium": 26, "large": 37, "colossal": 185}
BASE_HP = {"small": 65, "medium": 190, "large": 440, "colossal": 2200}
MIMIC_BLAST = {
    "small":  (135, 18.0, 0.22),
    "medium": (220, 34.0, 0.36),
    "large":  (325, 56.0, 0.52),
}


@lru_cache(maxsize=8)
def golden_sprite(size):
    radius = RADII[size]
    pad = 24 if size == "colossal" else 16
    image = pygame.Surface((radius * 2 + pad, radius * 2 + pad), pygame.SRCALPHA)
    center = V(image.get_rect().center)
    corners = [center + V(radius, 0).rotate(22.5 + i * 45) for i in range(8)]
    pygame.draw.polygon(image, (37, 29, 20), corners)
    pygame.draw.polygon(image, (255, 211, 80), corners, 5 if size == "colossal" else 3)
    if size == "colossal":
        # Ornate multi-ring legendary golden mega-vault (5x large).
        inner = [center + V(radius * 0.82, 0).rotate(22.5 + i * 45) for i in range(8)]
        pygame.draw.polygon(image, (56, 42, 22), inner)
        pygame.draw.polygon(image, (255, 236, 145), inner, 3)
        for sign in (-1, 1):
            for offset in (0.34, 0.62):
                x = center.x + sign * radius * offset
                pygame.draw.line(image, (255, 188, 60), (x, center.y - radius * 0.72), (x, center.y + radius * 0.72), 6)
                pygame.draw.line(image, (255, 242, 185), (x, center.y - radius * 0.64), (x, center.y + radius * 0.64), 2)
        pygame.draw.rect(image, (255, 232, 130), (center.x - radius * 0.44, center.y - radius * 0.44, radius * 0.88, radius * 0.88), 4, border_radius=12)
        for i in range(8):
            rivet = center + V(radius * 0.90, 0).rotate(i * 45)
            pygame.draw.circle(image, (255, 245, 200), (round(rivet.x), round(rivet.y)), 5)
        diamond = [center + V(0, -48), center + V(48, 0), center + V(0, 48), center + V(-48, 0)]
        pygame.draw.polygon(image, (255, 214, 72), diamond, 4)
        pygame.draw.circle(image, (255, 248, 210), (round(center.x), round(center.y)), 18)
        pygame.draw.circle(image, (255, 198, 64), (round(center.x), round(center.y)), 28, 3)
    else:
        pygame.draw.rect(image, (255, 238, 153), (*(center - V(radius * .5)), radius, radius), 2, border_radius=3)
        for sign in (-1, 1):
            pygame.draw.line(image, (255, 184, 55), center + V(sign * radius * .7, -radius * .65), center + V(sign * radius * .7, radius * .65), 3)
        pygame.draw.circle(image, (255, 246, 199), center, 3)
    return image


@lru_cache(maxsize=6)
def mimic_sprite(size):
    """Crimson spiked-octagon mimic vault with a bold central X."""
    radius = RADII[size]
    image = pygame.Surface((radius * 2 + 20, radius * 2 + 20), pygame.SRCALPHA)
    center = V(image.get_rect().center)
    # 16-vertex jagged/toothed octagon silhouette
    pts = []
    for i in range(16):
        r = radius * (1.06 if i % 2 == 0 else 0.84)
        pts.append(center + V(r, 0).rotate(i * 22.5))
    pygame.draw.polygon(image, (46, 14, 20), pts)
    pygame.draw.polygon(image, (255, 72, 86), pts, 3)
    # Bold central X (no eye, no inner diamond)
    d = radius * 0.54
    thick = max(5, round(radius * 0.24))
    inner_thick = max(2, thick // 3)
    pygame.draw.line(image, (255, 62, 78), center + V(-d, -d), center + V(d, d), thick)
    pygame.draw.line(image, (255, 62, 78), center + V(d, -d), center + V(-d, d), thick)
    pygame.draw.line(image, (255, 204, 150), center + V(-d * 0.88, -d * 0.88), center + V(d * 0.88, d * 0.88), inner_thick)
    pygame.draw.line(image, (255, 204, 150), center + V(d * 0.88, -d * 0.88), center + V(-d * 0.88, d * 0.88), inner_thick)
    return image


class GoldenSupply(SupplyCrate):
    def __init__(self, key, position, size, chapter=0, mimic=False):
        super().__init__(key, position)
        self.bonus = True
        self.mimic = bool(mimic and size in MIMIC_SIZES)
        self.size = size if not self.mimic else (size if size in MIMIC_SIZES else "large")
        self.chapter = chapter
        self.radius = RADII[self.size]
        if self.mimic:
            # One-hit / one-touch explosive mimic: no HP pool.
            self.hp = self.max_hp = 1.0
        else:
            self.hp = self.max_hp = BASE_HP[self.size] * (1 + chapter * .32)
        self.color = (255, 76, 90) if self.mimic else (255, 214, 83)
        self.sprite = mimic_sprite(self.size) if self.mimic else golden_sprite(self.size)
        self.velocity = V(random.uniform(-32, 32), random.uniform(-32, 32))
        self.sway_phase = random.uniform(0.0, math.tau)
        self.sway_amp = (18.0 + chapter * 11.0) * (0.45 if self.size == "colossal" else 1.0)
        self.sway_freq = random.uniform(1.6, 2.5) + chapter * 0.18

    def nudge(self, direction, distance):
        if self.mimic:
            # Never push a mimic out of contact range; let first touch detonate it immediately.
            return
        if self.size == "colossal":
            # Massive 5x vault barely budges when bumped by a ship.
            self.pos += direction * min(3, max(0.5, distance * 0.15))
            return
        super().nudge(direction, distance)

    def drift(self, dt):
        self.age += dt
        perp = self.velocity.normalize().rotate(90) if self.velocity.length_squared() > 1 else V(0, 1)
        sway = perp * (math.sin(self.age * self.sway_freq + self.sway_phase) * self.sway_amp)
        self.pos += (self.velocity + sway) * dt
        spin = 6.0 if self.size == "colossal" else (18.0 if self.mimic else 14.0)
        self.angle += dt * spin

    def draw(self, surface, camera=V()):
        if self.hp <= 0:
            return
        p = self.pos - camera
        halo_r = round(self.radius * (1.55 if self.size == "colossal" else 2.2))
        draw_neon_halo(surface, p, self.color, halo_r, 145 if self.size == "colossal" else 125)
        if self.size == "colossal":
            pulse = 1.0 + 0.04 * math.sin(self.age * 4.0)
            pygame.draw.circle(surface, (255, 224, 110), (round(p.x), round(p.y)), round((self.radius + 14) * pulse), 2)
        image = pygame.transform.rotate(self.sprite, self.angle)
        surface.blit(image, image.get_rect(center=p))
        if not self.mimic and self.hp < self.max_hp:
            bar_w = min(220, self.radius * 2)
            rect = pygame.Rect(round(p.x - bar_w / 2), round(p.y + self.radius + 7), bar_w, 6 if self.size == "colossal" else 4)
            pygame.draw.rect(surface, (60, 50, 28), rect)
            rect.width = max(0, round(rect.width * self.hp / self.max_hp))
            pygame.draw.rect(surface, self.color, rect)


def trigger_mimic_blast(game, crate):
    """Detonate a red Mimic crate: 3 distinct explosion tiers, damages ONLY the player (never other crates)."""
    from game.rendering.effects import NovaExplosion
    from game.systems.status_effects import apply_player_burn
    tier_key = crate.size if crate.size in MIMIC_BLAST else "small"
    blast_r, base_dmg, shake = MIMIC_BLAST[tier_key]
    dmg = base_dmg * (1.0 + game.stage.chapter * 0.15)
    crate.hp = 0.0
    game.nova_blasts.append(NovaExplosion(crate.pos, blast_r))
    game.combat_rings.append([crate.pos.copy(), blast_r, 0.45, (255, 68, 82)])
    game.combat_rings.append([crate.pos.copy(), blast_r * 0.68, 0.34, (255, 162, 74)])
    if tier_key == "large":
        game.combat_rings.append([crate.pos.copy(), blast_r * 0.38, 0.25, (255, 232, 165)])
    burst_n = {"small": 24, "medium": 38, "large": 56}[tier_key]
    game.burst(crate.pos, (255, 68, 82), burst_n, 1.35)
    game.burst(crate.pos, (255, 174, 78), burst_n // 2, 1.1)
    game.shake_timer = max(game.shake_timer, shake)
    game.audio.play("nova_blast" if tier_key == "large" else "explosion")
    game.combat_text(crate.pos - V(0, 22), "MIMIC BLAST!", (255, 86, 98), 1.3)
    # Damage ONLY the player if inside blast radius; NEVER damage other Golden Salvage crates!
    if game.mode == "playing" and (game.player - crate.pos).length_squared() <= (blast_r + game.player_radius) ** 2:
        game.hurt_player(dmg)
        if tier_key == "large" and game.health > 0:
            apply_player_burn(game, 2.0)


def update_bonus(game, dt):
    world = game.arena
    world.bonus_crates = [crate for crate in world.bonus_crates if crate.hp > 0
                          and (crate.pos - game.player).length_squared() < 2050 ** 2]
    for crate in list(world.bonus_crates):
        crate.drift(dt)
        # Direct collision with a live red Mimic triggers its blast immediately!
        if getattr(crate, "mimic", False) and crate.hp > 0 and game.mode == "playing":
            if (crate.pos - game.player).length_squared() <= (crate.radius + game.player_radius + 6) ** 2:
                trigger_mimic_blast(game, crate)
    world.bonus_crates = [crate for crate in world.bonus_crates if crate.hp > 0]
    game.spawn_timer -= dt
    chapter = game.stage.chapter
    if game.stage_timer < game.stage.duration and game.spawn_timer <= 0 and len(world.bonus_crates) < 26:
        half = V(game.world_view_size()) * .5
        mimic_chance = 0.20 + chapter * 0.025
        for _ in range(2):
            is_mimic = random.random() < mimic_chance
            if is_mimic:
                size = random.choices(MIMIC_SIZES, weights=MIMIC_WEIGHTS, k=1)[0]
            else:
                size = random.choices(SIZES, weights=WEIGHTS, k=1)[0]
            margin = RADII[size] + 28
            edge = random.randrange(4)
            if edge == 0:    # Left edge drifting right
                point = game.player + V(-half.x - margin, random.uniform(-half.y * .85, half.y * .85))
            elif edge == 1:  # Right edge drifting left
                point = game.player + V(half.x + margin, random.uniform(-half.y * .85, half.y * .85))
            elif edge == 2:  # Top edge drifting down
                point = game.player + V(random.uniform(-half.x * .85, half.x * .85), -half.y - margin)
            else:            # Bottom edge drifting up
                point = game.player + V(random.uniform(-half.x * .85, half.x * .85), half.y + margin)
            target = game.player + V(random.uniform(-half.x * .45, half.x * .45), random.uniform(-half.y * .45, half.y * .45))
            inward = target - point
            # Faster drift that scales strongly with chapter (harder to keep up each chapter).
            chapter_mult = 1.0 + chapter * 0.34
            size_mult = {"small": 1.12, "medium": 1.0, "large": 0.90, "colossal": 0.72}[size]
            speed = random.uniform(105.0, 165.0) * chapter_mult * size_mult
            key = f"gold:{game.stage_index}:{game.total_spawned}"
            crate = GoldenSupply(key, point, size, chapter, mimic=is_mimic)
            crate.velocity = (inward.normalize() * speed) if inward.length_squared() else V(speed, 0)
            world.bonus_crates.append(crate)
            game.total_spawned += 1
            if not is_mimic and size == "colossal":
                game.save_toast, game.save_toast_timer = "LEGENDARY GOLDEN VAULT SPOTTED!", 3.5
                game.audio.play("evolve")
        game.spawn_timer = max(0.48, 0.68 - chapter * 0.04)
    if game.stage_timer >= game.stage.duration:
        game.finish_level()


def reward_bonus(game, crate):
    if getattr(crate, "mimic", False):
        trigger_mimic_blast(game, crate)
        return
    from game.systems.progression import PART_KEYS
    from game.rendering.effects import NovaExplosion
    value = random.randint(*CREDITS[crate.size])
    burst_spd = {"small": 145.0, "medium": 195.0, "large": 240.0, "colossal": 330.0}[crate.size]
    game.add_world_loot(crate.pos, "credits", value, burst_speed=burst_spd)
    part_chance = 0.35 if crate.size == "colossal" else 0.01
    if random.random() < part_chance:
        game.add_world_loot(crate.pos + V(24, 0), "part", 1, random.choice(sorted(PART_KEYS)), burst_speed=170.0)
    ring_r = {"small": 68, "medium": 105, "large": 148, "colossal": 265}[crate.size]
    game.nova_blasts.append(NovaExplosion(crate.pos, ring_r))
    game.combat_rings.append([crate.pos.copy(), ring_r, .48 if crate.size == "colossal" else .42, (255, 214, 83)])
    game.combat_rings.append([crate.pos.copy(), ring_r * .65, .36 if crate.size == "colossal" else .32, (255, 248, 196)])
    game.burst(crate.pos, (255, 218, 96), {"small": 18, "medium": 30, "large": 44, "colossal": 80}[crate.size], 1.5 if crate.size == "colossal" else 1.2)
    game.shake_timer = max(game.shake_timer, {"small": .14, "medium": .24, "large": .38, "colossal": .62}[crate.size])
    if crate.size == "colossal":
        game.combat_text(crate.pos - V(0, 32), f"JACKPOT +{value} CR!", (255, 232, 118), 1.8)
        game.audio.play("nova_blast")
