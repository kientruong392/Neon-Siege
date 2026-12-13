"""Validate game definitions without starting pygame or reading player saves."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from game.core.definitions import DEFINITIONS_ROOT, DefinitionsError, validate_all


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFINITIONS_ROOT,
                        help="Definition folder to validate (default: data/definitions).")
    args = parser.parse_args(argv)
    try:
        tables = validate_all(args.root)
    except DefinitionsError as error:
        print(f"Invalid game content: {error}", file=sys.stderr)
        return 1
    print(f"Valid content: {len(tables['ships']['ships'])} ships, "
          f"{len(tables['enemies']['enemies'])} enemy types (including minibosses), "
          f"{len(tables['campaign']['chapters'])} chapters / {len(tables['campaign']['levels'])} levels / "
          f"{sum(len(chapter['bosses']) for chapter in tables['campaign']['chapters'])} bosses, "
          f"{len(tables['upgrades']['upgrades'])} upgrades, {len(tables['items']['items'])} items.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
