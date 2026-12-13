"""Export the existing neon art, not new designs. Runtime animation stays native.

Default: create missing static scenery/freighter PNGs; preserve existing artwork.
Player hulls are also exported under sprites/ships/player/: centered 512x512
RGBA, facing right (+X), without live glow, exhaust, beacons or rotating effects.
--previews also exports still references of ships, enemies, minibosses and bosses;
these are art references, not replacements for their live animations.
--check only verifies that the requested images exist and can be decoded.
--overwrite explicitly replaces existing images with the native renderer output.
"""
import argparse
import math
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _preview(kind, key):
    import pygame
    from game.entities.ships import draw_ship
    from game.entities.campaign import Enemy, Boss
    image = pygame.Surface((384, 384), pygame.SRCALPHA)
    state = random.getstate()
    try:
        random.seed(f"neon-preview:{kind}:{key}")
        if kind == "ships":
            draw_ship(image, (192, 192), key, -math.pi / 2, 2, 1.25)
        else:
            actor = (Boss(*key) if isinstance(key,tuple) else Boss(key)) if kind == "bosses" else Enemy(kind=key, position=(192, 192))
            actor.pos = pygame.Vector2(192, 192)
            actor.age = 1.25
            actor.radius *= 2
            if kind != "bosses":
                actor.facing = pygame.Vector2(0, -1)
            actor.draw(image)
    finally:
        random.setstate(state)
    return image


def targets(previews=False):
    from game.rendering.environment_art import COLORS, render_environment
    from game.rendering.merchant_art import _render_freighter_sprite
    from game.entities.ships import SHIPS, render_ship_body
    result = {f"sprites/environment/{key}.png": lambda key=key: render_environment(key) for key in COLORS}
    result["sprites/ships/supply_freighter.png"] = _render_freighter_sprite
    for key in SHIPS:
        result[f"sprites/ships/player/{key}.png"] = lambda key=key: render_ship_body(key)
    if previews:
        from game.entities.campaign import ENEMY_TYPES, CHAPTERS
        for key in SHIPS:
            result[f"images/previews/ships/{key}.png"] = lambda key=key: _preview("ships", key)
        for key, data in ENEMY_TYPES.items():
            group = "minibosses" if data.get("miniboss") else "enemies"
            result[f"images/previews/{group}/{key}.png"] = lambda key=key: _preview("enemies", key)
        for chapter in range(len(CHAPTERS)):
            result[f"images/previews/bosses/chapter_{chapter + 1:02d}.png"] = lambda chapter=chapter: _preview("bosses", chapter)
            result[f"images/previews/bosses/chapter_{chapter + 1:02d}_midpoint.png"] = lambda chapter=chapter: _preview("bosses", (chapter,1))
    return result


def bake(output, previews=False, check=False, overwrite=False):
    import pygame
    pygame.font.init()
    images = targets(previews)
    for relative, render in images.items():
        destination = Path(output) / relative
        if check:
            try:
                image = pygame.image.load(str(destination))
            except (OSError, pygame.error) as error:
                raise ValueError(f"{destination}: {error}") from error
            if not image.get_flags() & pygame.SRCALPHA:
                raise ValueError(f"{destination}: sprite must have an alpha channel")
            if relative.startswith("sprites/ships/player/") and image.get_width() != image.get_height():
                raise ValueError(f"{destination}: player hulls need a square, centered canvas facing right")
        else:
            if destination.exists() and not overwrite:
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(render(), str(destination))
    return len(images)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "assets", help="Asset root (default: project assets/).")
    parser.add_argument("--previews", action="store_true", help="Also export still actor references, keeping runtime animation unchanged.")
    parser.add_argument("--check", action="store_true", help="Validate existing PNGs without replacing artwork.")
    parser.add_argument("--overwrite", action="store_true", help="Replace existing PNGs; this discards artist edits.")
    args = parser.parse_args(argv)
    if args.check and args.overwrite:
        parser.error("--check cannot be combined with --overwrite")
    try:
        count = bake(args.output, args.previews, args.check, args.overwrite)
    except (OSError, ValueError) as error:
        print(f"Asset export failed: {error}", file=sys.stderr)
        return 1
    verb = "Checked" if args.check else "Rebuilt" if args.overwrite else "Prepared"
    print(f"{verb} {count} PNGs under {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
