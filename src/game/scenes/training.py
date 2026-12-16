"""Isolated Training Station arena and target dummies for Workshop ship trials."""
import math
import pygame
from game.entities.campaign import Enemy
from game.entities.content import label
from game.rendering.effects import draw_neon_halo, draw_stun, draw_frozen, draw_burn
from game.systems.status_effects import update_actor_burn, FROZEN_CHILL_DURATION

V = pygame.Vector2


class TrainingDummy(Enemy):
    """Stationary target dummy that absorbs all weapon types, passives, and effects."""
    def __init__(self, position, label_text, distance_tag, max_hp=5000, armor=0, radius=22, color=(95, 231, 245)):
        super().__init__(kind="tank", chapter=0, position=position)
        self.dummy = True
        self.home = V(position)
        self.tag = label_text
        self.distance_tag = distance_tag
        self.radius = radius
        self.hp = self.max_hp = float(max_hp)
        self.armor_hp = self.max_armor = float(armor)
        self.color = color
        self.value = 0
        self.xp = 0
        self.idle_regen = 0.0
        self.last_hp = self.hp
        self.last_armor = self.armor_hp
        self.respawn_timer = 0.0

    def update(self, dt, target=None, game=None):
        self.age += dt
        self.hit_flash = max(0.0, self.hit_flash - dt)
        self.slow_time = max(0.0, self.slow_time - dt)
        self.stun_time = max(0.0, self.stun_time - dt)
        prev_frozen = getattr(self, "frozen_time", 0.0)
        if prev_frozen > 0.0:
            self.frozen_time = max(0.0, prev_frozen - dt)
            if self.frozen_time <= 0.0:
                self.frost_chill_time = max(getattr(self, "frost_chill_time", 0.0), FROZEN_CHILL_DURATION)
        else:
            self.frost_chill_time = max(0.0, getattr(self, "frost_chill_time", 0.0) - dt)
        update_actor_burn(self, dt, game)
        self.protected = False
        if self.hp <= 0:
            self.respawn_timer -= dt
            if self.respawn_timer <= 0:
                self.hp = self.max_hp
                self.armor_hp = self.max_armor
                self.last_hp = self.hp
                self.last_armor = self.armor_hp
                self.idle_regen = 0.0
                if game:
                    game.burst(self.pos, self.color, 18, 0.8)
            return
        # Track incoming damage for rolling DPS readout & idle regeneration.
        dealt = max(0.0, self.last_hp - self.hp) + max(0.0, self.last_armor - self.armor_hp)
        if dealt > 0:
            self.idle_regen = 3.0
            if game and hasattr(game, "trial_hits"):
                game.trial_hits.append((game.elapsed, dealt))
        else:
            self.idle_regen = max(0.0, self.idle_regen - dt)
            if self.idle_regen <= 0:
                self.hp = min(self.max_hp, self.hp + self.max_hp * 0.45 * dt)
                self.armor_hp = min(self.max_armor, self.armor_hp + self.max_armor * 0.45 * dt)
        self.last_hp = self.hp
        self.last_armor = self.armor_hp
        self.pos.update(self.home)

    def draw(self, surface, camera=V()):
        if self.hp <= 0:
            return
        p = self.pos - camera
        col = (255, 255, 255) if self.hit_flash > 0 else self.color
        draw_neon_halo(surface, p, col, self.radius * 1.9, 90)
        # Bullseye target rings
        pygame.draw.circle(surface, (16, 30, 48), (round(p.x), round(p.y)), self.radius)
        pygame.draw.circle(surface, col, (round(p.x), round(p.y)), self.radius, 3)
        pygame.draw.circle(surface, col, (round(p.x), round(p.y)), max(4, round(self.radius * 0.55)), 2)
        pygame.draw.circle(surface, (255, 230, 140), (round(p.x), round(p.y)), 4)
        for angle in (0, 90, 180, 270):
            d = V(1, 0).rotate(angle)
            pygame.draw.line(surface, col, p + d * (self.radius - 4), p + d * (self.radius + 5), 2)
        if self.stun_time > 0:
            draw_stun(surface, p, self.radius + 6, self.age)
        if self.slow_time > 0:
            pygame.draw.circle(surface, (130, 225, 255), (round(p.x), round(p.y)), self.radius + 6, 2)
        if getattr(self, "frozen_time", 0.0) > 0 or getattr(self, "frost_chill_time", 0.0) > 0:
            draw_frozen(surface, p, self.radius, getattr(self, "frozen_time", 0.0), getattr(self, "frost_chill_time", 0.0))
        if getattr(self, "burn_time", 0.0) > 0:
            draw_burn(surface, p, self.radius, self.burn_time, getattr(self, "burn_stacks", 0), self.age)
        label(surface, f"{self.tag} ({self.distance_tag})", p + V(0, -self.radius - 16), col, 11)
        # HP & Armor bar below dummy
        bar_w = self.radius * 2 + 16
        bar = pygame.Rect(round(p.x - bar_w / 2), round(p.y + self.radius + 8), bar_w, 5)
        pygame.draw.rect(surface, (36, 48, 66), bar, border_radius=2)
        fill = bar.copy()
        fill.width = max(0, round(bar.width * self.hp / max(1, self.max_hp)))
        if fill.width:
            pygame.draw.rect(surface, col, fill, border_radius=2)
        if self.max_armor > 0:
            abar = pygame.Rect(bar.x, bar.bottom + 2, bar.width, 3)
            pygame.draw.rect(surface, (26, 38, 56), abar)
            afill = abar.copy()
            afill.width = max(0, round(abar.width * self.armor_hp / max(1, self.max_armor)))
            if afill.width:
                pygame.draw.rect(surface, (110, 185, 255), afill)


class TrainingWorld:
    """Bounded firing range station with distance lanes and matching tactical radar."""
    BOUNDS = pygame.Rect(-1150, -800, 2300, 1600)
    SPAWN = V(0, 240)

    def __init__(self):
        self.bounds = self.BOUNDS.copy()
        self.time = 0.0
        self.obstacles = []
        self.fields = []
        self.bonus_crates = []

    def ensure(self, *_):
        pass

    def update(self, elapsed, *_args, **_kwargs):
        self.time = elapsed

    def prepare_view(self, *_args, progress=None, **_kwargs):
        if progress:
            progress(1.0, "Training range ready")

    def nearby(self, *_):
        return ()

    def blocked(self, position, radius=1):
        p = V(position)
        return (p.x < self.bounds.left + radius or p.x > self.bounds.right - radius
                or p.y < self.bounds.top + radius or p.y > self.bounds.bottom - radius)

    solid_at = blocked

    def clear_position(self, position, radius):
        p = V(position)
        return V(max(self.bounds.left + radius + 4, min(self.bounds.right - radius - 4, p.x)),
                 max(self.bounds.top + radius + 4, min(self.bounds.bottom - radius - 4, p.y)))

    def move(self, position, delta, radius):
        p = V(position) + V(delta)
        return V(max(self.bounds.left + radius, min(self.bounds.right - radius, p.x)),
                 max(self.bounds.top + radius, min(self.bounds.bottom - radius, p.y)))

    def force(self, *_):
        return V()

    def movement_scale(self, *_):
        return 1.0

    def crates_near(self, *_):
        return []

    def dangerous(self, *_):
        return False

    def draw(self, surface, elapsed, camera, stage_time=None):
        surface.fill((6, 13, 25))
        w, h = surface.get_size()
        # Subtle tactical floor grid
        step = 80
        ox = int(-camera.x) % step
        oy = int(-camera.y) % step
        for x in range(ox, w, step):
            pygame.draw.line(surface, (15, 29, 48), (x, 0), (x, h), 1)
        for y in range(oy, h, step):
            pygame.draw.line(surface, (15, 29, 48), (0, y), (w, y), 1)
        # Arena boundary frame
        border = self.bounds.move(-round(camera.x), -round(camera.y))
        pygame.draw.rect(surface, (48, 128, 160), border, 3)
        # Concentric distance rings around firing bay spawn point
        origin = self.SPAWN - camera
        for dist, tag in ((180, "180m"), (380, "380m"), (620, "620m")):
            pygame.draw.circle(surface, (28, 62, 86), (round(origin.x), round(origin.y)), dist, 1)
            label(surface, tag, (round(origin.x), round(origin.y - dist - 10)), (88, 148, 178), 11)
        # Launch pad marker
        pygame.draw.circle(surface, (63, 238, 230), (round(origin.x), round(origin.y)), 32, 1)
        label(surface, "FIRING BAY", (round(origin.x), round(origin.y + 44)), (100, 175, 198), 11)

    def draw_radar(self, surface, player, game=None, ui_scale=1.0):
        w_box = max(116, round(172 * ui_scale))
        h_box = max(96, round(143 * ui_scale))
        margin_r = round(20 * ui_scale)
        margin_b = round(68 * ui_scale)
        frame = pygame.Rect(surface.get_width() - w_box - margin_r, surface.get_height() - h_box - margin_b, w_box, h_box)
        layer = pygame.Surface(frame.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (4, 12, 24, 135), layer.get_rect())
        pygame.draw.rect(layer, (50, 78, 96, 180), layer.get_rect(), 1)
        scale = min((w_box - 12) / self.bounds.width, (h_box - 13) / self.bounds.height)

        def point(position):
            return V(frame.size) / 2 + (V(position) - V(self.bounds.center)) * scale

        for enemy in (getattr(game, "enemies", ()) if game is not None else ()):
            if enemy.hp > 0:
                p = point(enemy.pos)
                pygame.draw.circle(layer, enemy.color, (round(p.x), round(p.y)), 3)
        p_player = point(player)
        pygame.draw.circle(layer, (255, 255, 240), (round(p_player.x), round(p_player.y)), 3)
        surface.blit(layer, frame)


def spawn_training_dummies():
    """Return 7 target dummies positioned at close, medium, and long ranges from SPAWN."""
    origin = TrainingWorld.SPAWN
    return [
        # Close-range dummies (ideal for Vanguard, Reaper, Aegis melee/dash)
        TrainingDummy(origin + V(-135, -125), "CLOSE A", "180m", max_hp=4000, radius=20, color=(96, 242, 160)),
        TrainingDummy(origin + V(135, -125), "CLOSE B", "180m", max_hp=4000, radius=20, color=(96, 242, 160)),
        # Medium-range cluster (ideal for Tempest chain stun, Nova bloom, Trident/Frost spread)
        TrainingDummy(origin + V(-180, -335), "MID LEFT", "380m", max_hp=6000, radius=23, color=(255, 210, 92)),
        TrainingDummy(origin + V(0, -380), "MID CENTER", "380m", max_hp=6000, radius=24, color=(255, 210, 92)),
        TrainingDummy(origin + V(180, -335), "MID RIGHT", "380m", max_hp=6000, radius=23, color=(255, 210, 92)),
        # Long-range & armored heavy dummies (ideal for Lance Nova, Prism Ray, Titan Omega)
        TrainingDummy(origin + V(-240, -570), "LONG TARGET", "620m", max_hp=9000, radius=26, color=(255, 112, 150)),
        TrainingDummy(origin + V(240, -570), "HEAVY ARMOR", "620m", max_hp=9000, armor=2500, radius=28, color=(175, 130, 255)),
    ]
