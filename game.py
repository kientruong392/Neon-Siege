import importlib.util
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

if __name__ == "__main__":
    runpy.run_module("game.core.game", run_name="__main__")
else:
    spec = importlib.util.spec_from_file_location("game", Path(__file__).resolve().parent / "src" / "game" / "__init__.py")
    package = importlib.util.module_from_spec(spec)
    sys.modules[__name__] = package
    spec.loader.exec_module(package)
