"""Static PNG sources; animation, glow and transforms remain in their renderers."""
from pathlib import Path
import pygame
from game import RESOURCE_ROOT

SPRITES_ROOT = RESOURCE_ROOT / "assets" / "sprites"


def load_sprite(relative_path, renderer, root=SPRITES_ROOT):
    """Load once through the caller's cache; missing art has a native fallback."""
    try:
        return pygame.image.load(str(Path(root) / relative_path))
    except (OSError, pygame.error):
        return renderer()
