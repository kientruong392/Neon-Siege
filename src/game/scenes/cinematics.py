"""Ten-second extraction cinematic; gameplay state never advances during flight."""
import math
import random
import pygame
from game.scenes.stations import RestWorld
from game.entities.ships import SHIPS, draw_ship
from game.rendering.effects import draw_exhaust

V = pygame.Vector2


def smooth(value):
    value = max(0, min(1, value))
    return value * value * (3 - 2 * value)


class RetreatSequence:
    DURATION = 10.0

    def __init__(self, game):
        self.time = 0.0
        self.departure = game.capture_retreat_frame()
        self.ship_id = game.ship_id
        self.color = SHIPS[self.ship_id]["color"]
        self.direction = V(game.move_heading)
        if not self.direction.length_squared():
            self.direction = V(1, 0)
        self.direction.normalize_ip()
        self.side = self.direction.rotate(90)
        self.origin_zoom = game.zoom
        self.arrival = RestWorld(game.stage, game.world_seed + 7919)
        self.canvas_size = None
        self.font = pygame.font.SysFont("consolas", 21, bold=True)
        self.small = pygame.font.SysFont("consolas", 14, bold=True)
        rng = random.Random(game.world_seed + 487)
        self.stars = [(rng.random(), rng.uniform(-1, 1), rng.uniform(.3, 1), rng.uniform(.5, 1.4))
                      for _ in range(170)]
        self.launched = self.arrived = False

    def prepare_frames(self, size):
        if self.canvas_size == size:
            return
        self.canvas_size = size
        width, height = size
        factor = max(width / self.departure.get_width(), height / self.departure.get_height())
        image = pygame.transform.smoothscale(self.departure,
                                             tuple(max(1, round(v * factor)) for v in self.departure.get_size()))
        self.frozen = pygame.Surface(size)
        self.frozen.blit(image, image.get_rect(center=(width / 2, height / 2)))
        self.arrival_zoom = min(.70, width / 1100, max(.15, (height - 120) / 850))
        world_size = tuple(math.ceil(v / self.arrival_zoom) for v in size)
        self.arrival_camera = V(0, 65) - V(world_size) / 2
        world = pygame.Surface(world_size)
        self.arrival.draw(world, 0, self.arrival_camera)
        self.harbor = pygame.transform.smoothscale(world, size)
        self.berth = (RestWorld.ENTRANCE + V(0, 95) - self.arrival_camera) * self.arrival_zoom

    def update(self, dt, game):
        self.time = min(self.DURATION, self.time + max(0, dt))
        if self.time >= 1.35 and not self.launched:
            self.launched = True
            game.audio.play("boost")
        if self.time >= 7.25 and not self.arrived:
            self.arrived = True
            game.audio.play("shield")
        return self.time >= self.DURATION - .000001

    def draw(self, surface, game):
        self.prepare_frames(surface.get_size())
        width, height = surface.get_size()
        center = V(width / 2, height / 2)
        t = self.time
        surface.fill((3, 7, 20))
        warp = smooth((t - 1.2) / 1.8) * (1 - smooth((t - 6.7) / .8))
        # Keep the actual departure scene visible and frozen while engines spool.
        if t < 3.0:
            map_alpha = round(255 * (1 - smooth((t - 1.8) / 1.2)))
            self.frozen.set_alpha(map_alpha)
            displacement = self.direction * (max(0, t - 1.25) ** 3 * 240)
            surface.blit(self.frozen, -displacement)
        if t < 1.4:
            pulse = round(20 + min(1, t / 1.4) * min(width, height) * .8)
            pygame.draw.circle(surface, (75, 156, 186), center, pulse, 2)
            pygame.draw.circle(surface, (154, 239, 255), center, max(1, pulse - 17), 1)
        # Top-down hyperspace streaks stream opposite the ship's heading.
        for phase, lateral, luminosity, speed in self.stars:
            distance = ((phase - t * (.025 + warp * .65) * speed) % 1 - .5) * width * 1.8
            p = center + self.direction * distance + self.side * lateral * height * .72
            length = 2 + warp * (45 + 160 * luminosity)
            brightness = round(65 + 160 * luminosity)
            color = (round(brightness * .35), round(brightness * .75), brightness)
            if t > 1.5 and t < 7.5:
                pygame.draw.line(surface, color, p, p + self.direction * length, 1 + int(luminosity > .8))
        if warp > .01:
            vanishing = center + self.direction * width * .36
            for index in range(5):
                progress = (t * .65 + index / 5) % 1
                radius = max(1, round((.1 + progress ** 2) * width))
                color = (14, round(30 + 70 * warp * (1 - progress)), round(65 + 110 * warp * (1 - progress)))
                rect = pygame.Rect(vanishing.x - radius * .27, vanishing.y - radius * .7,
                                   max(2, radius * .54), max(2, radius * 1.4))
                pygame.draw.ellipse(surface, color, rect, 2)
        heading = self.direction
        scale = self.origin_zoom * (1 - .28 * warp)
        position = center + self.direction * (smooth((t - .6) / 1.4) * min(width, height) * .12)
        if t >= 7.15:
            reveal = smooth((t - 7.15) / .55)
            self.harbor.set_alpha(round(255 * reveal))
            surface.blit(self.harbor, (0, 0))
            # Curve under the hangar, then turn north and brake at its entrance.
            u = smooth((t - 7.3) / 1.8)
            a = V(-90, height * .78)
            b = self.berth + V(-50, 155)
            c = self.berth
            position = (1 - u) ** 2 * a + 2 * (1 - u) * u * b + u * u * c
            tangent = (b - a) * (1 - u) + (c - b) * u
            heading = tangent.normalize() if tangent.length_squared() else V(0, -1)
            scale = self.arrival_zoom
            warp *= 1 - reveal
        angle = math.atan2(heading.y, heading.x)
        length = (22 + 155 * warp) * scale
        if t >= 9.1:
            length = 13 * scale
        draw_exhaust(surface, position, heading, (90, 215, 255),
                     rear=20 * scale, lateral=8 * scale, length=length, width=max(2, 4 * scale))
        draw_ship(surface, position, self.ship_id, angle, scale, t, True)
        # A brief jump flash masks the handoff from hyperspace to the arrival map.
        flash = max(0, 1 - abs(t - 7.2) / .23)
        if flash:
            layer = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            layer.fill((181, 234, 255, round(flash * 170)))
            surface.blit(layer, (0, 0))
        if t < 1.35:
            title, subtitle = "EXTRACTION REQUESTED", "LOCAL TIME SUSPENDED"
        elif t < 7.15:
            title, subtitle = "HYPERSPACE TRANSIT", "RETURNING TO SAFE HARBOR"
        else:
            title, subtitle = "SAFE HARBOR REACHED", "CREDITS AND SHIP PARTS SECURED"
        pygame.draw.rect(surface, (2, 6, 15), (0, 0, width, 42))
        pygame.draw.rect(surface, (2, 6, 15), (0, height - 58, width, 58))
        for message, font, y, color in ((title, self.font, 22, (174, 240, 255)),
                                        (subtitle, self.small, height - 36, (200, 225, 239))):
            image = font.render(message, True, color)
            surface.blit(image, image.get_rect(center=(width / 2, y)))
        pygame.draw.rect(surface, (35, 62, 86), (width * .25, height - 17, width * .5, 3))
        pygame.draw.rect(surface, (90, 222, 245), (width * .25, height - 17, width * .5 * t / self.DURATION, 3))
        if t > 9.35:
            curtain = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            curtain.fill((0, 0, 0, round(255 * smooth((t - 9.35) / .65))))
            surface.blit(curtain, (0, 0))
