"""Cached player hull sprites; live effects and collision stay in the game.

Native exports are 512x512 RGBA, centered, facing right (+X). The canvas is
128 world units wide: higher-resolution replacements keep the same scale.
"""
from collections import OrderedDict
import math

import pygame
from game.rendering.assets import SPRITES_ROOT, load_sprite

BODY_LOGICAL_SIZE = 128
BODY_IMAGE_SIZE = 512
BODY_SOURCE_SCALE = BODY_IMAGE_SIZE / BODY_LOGICAL_SIZE


class ShipArt:
    def __init__(self, renderer, root=SPRITES_ROOT):
        self.renderer = renderer
        self.root = root
        self.sources = {}
        self.cache = OrderedDict()
        self.limit = 128
        self.byte_limit = 8 * 1024 * 1024
        self.cache_bytes = 0

    def source(self, ship_id):
        if ship_id not in self.sources:
            self.sources[ship_id] = load_sprite(f"ships/player/{ship_id}.png",
                                               lambda: self.renderer(ship_id), self.root)
        return self.sources[ship_id]

    def get(self, ship_id, angle, scale):
        key = (ship_id, round(angle, 2), round(scale, 2))
        if key not in self.cache:
            source = self.source(ship_id)
            zoom = scale * BODY_LOGICAL_SIZE / source.get_width()
            image = pygame.transform.rotozoom(source, -math.degrees(angle), zoom)
            self.cache[key] = image
            self.cache_bytes += image.get_pitch() * image.get_height()
            while len(self.cache) > self.limit or self.cache_bytes > self.byte_limit and len(self.cache) > 1:
                _, expired = self.cache.popitem(last=False)
                self.cache_bytes -= expired.get_pitch() * expired.get_height()
        self.cache.move_to_end(key)
        return self.cache[key]

    def draw(self, surface, center, ship_id, angle, scale):
        image = self.get(ship_id, angle, scale)
        surface.blit(image, image.get_rect(center=center))
