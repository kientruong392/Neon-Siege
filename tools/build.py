"""Build a portable onedir release, always under this project's builds/."""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
DEFAULT_NAME = "Neon-Siege"
PLAYER_FILES = ("settings.json", "savegame.json", "workshop.json")


class BuildError(RuntimeError):
    pass


def folder_name(value):
    reserved = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    reserved.update(f"{prefix}{number}" for prefix in ("COM", "LPT") for number in "123456789\u00b9\u00b2\u00b3")
    if (not value or value in (".", "..") or value != value.strip()
            or value.endswith(".") or len(value) > 200
            or any(char in '<>:"/\\|?*' or ord(char) < 32 for char in value)
            or value.split(".")[0].rstrip().upper() in reserved):
        raise argparse.ArgumentTypeError("Use a folder name, not a path or a reserved Windows filename.")
    return value


def checked_path(path, deployment):
    """Validate resolved absolute targets before moving or recursively deleting."""
    resolved = path.resolve()
    base = deployment.resolve()
    if (resolved == base or not resolved.is_relative_to(base) or path.is_symlink()
            or getattr(path, "is_junction", lambda: False)()):
        raise BuildError(f"Unsafe deployment path: {path}")
    return resolved


def move_folder(source, target, deployment):
    # Windows scanners can briefly lock a freshly linked EXE/DLL directory.
    for attempt in range(20):
        try:
            return checked_path(source, deployment).rename(checked_path(target, deployment))
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(.25)


def publish(staged, target, deployment):
    staged = checked_path(staged, deployment)
    target = checked_path(target, deployment)
    previous = None
    if target.exists():
        if not target.is_dir():
            raise BuildError(f"Output exists but is not a folder: {target}")
        # Keep this release's player progress, never the developer's source saves.
        for name in PLAYER_FILES:
            for source in (target / name, target / "_internal" / name):
                if source.is_file():
                    shutil.copy2(source, staged / name)
                    break
        previous = checked_path(deployment / f".previous-{uuid.uuid4().hex}", deployment)
        print(f"Replacing previous release: {target}", flush=True)
        move_folder(target, previous, deployment)
    try:
        move_folder(staged, target, deployment)
    except (OSError, KeyboardInterrupt):
        # The old build stays intact if publishing the new one fails.
        if previous is not None:
            try:
                move_folder(previous, target, deployment)
            except OSError as exc:
                raise BuildError(f"Restore failed; the previous release is safe at {previous}") from exc
        raise
    if previous is not None:
        try:
            shutil.rmtree(checked_path(previous, deployment))
        except OSError:
            print(f"Warning: close the old game, then remove the backup folder: {previous}", file=sys.stderr)


def build(name):
    # Validate again for callers importing this script rather than using the CLI.
    name = folder_name(name)
    for module in ("PyInstaller", "pygame"):
        if importlib.util.find_spec(module) is None:
            raise BuildError(f"Missing {module}. Install dependencies with: {sys.executable} -m pip install -r requirements.txt")
    if not (ROOT / "game.py").is_file() or not (ROOT / "assets" / "images" / "ui").is_dir():
        raise BuildError("Missing game.py or assets/images/ui next to build.py.")
    from game.core.definitions import DefinitionsError, validate_all
    try:
        validate_all()
    except DefinitionsError as error:
        raise BuildError(f"Invalid game definitions: {error}") from error
    deployment = ROOT / "builds"
    if deployment.resolve() != deployment or deployment.is_symlink():
        raise BuildError("builds/ must be a real folder inside the project, not a link/junction.")
    deployment.mkdir(exist_ok=True)
    target = checked_path(deployment / name, deployment)
    if target.exists() and not target.is_dir():
        raise BuildError(f"Output exists but is not a folder: {target}")
    # Build first; a failed build never deletes the working previous release.
    # Spec, work, distribution and cache files all stay in ignored builds/.
    with tempfile.TemporaryDirectory(prefix=".build-", dir=deployment) as temporary:
        work = checked_path(Path(temporary), deployment)
        from game.audio.audio_cache import prepare_music
        # Reuse fingerprinted files across builds; ship ready-to-play PCM so
        # even a clean install never competes with gameplay to compose music.
        music = work / "music"
        music.mkdir()
        for path in prepare_music(checked_path(deployment / ".music-cache", deployment)):
            shutil.copy2(path, music / path.name)
        icon_args = []
        try:
            import io, struct, pygame
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
            pygame.init()
            from game.core.game import _build_tempest_icon
            ico_surface = _build_tempest_icon(64)
            buf = io.BytesIO()
            pygame.image.save(ico_surface, buf, "tempest.png")
            png_bytes = buf.getvalue()
            ico_path = work / "tempest.ico"
            ico_path.write_bytes(struct.pack("<HHH", 0, 1, 1)
                                 + struct.pack("<BBBBHHII", 64, 64, 0, 0, 1, 32, len(png_bytes), 22)
                                 + png_bytes)
            icon_args = ["--icon", str(ico_path)]
            pygame.quit()
        except Exception:
            pass
        command = [
            sys.executable, "-m", "PyInstaller", "--onedir", "--windowed",
            "--noconfirm", "--clean", "--noupx", "--name", name,
            *icon_args,
            "--distpath", str(work / "dist"), "--workpath", str(work / "work"),
            "--specpath", str(work), "--add-data", f"{ROOT / 'assets'}:assets",
            "--add-data", f"{ROOT / 'data' / 'definitions'}:data/definitions",
            "--add-data", f"{music}:assets/audio/music",
            "--paths", str(ROOT / "src"),
            "--hidden-import", "game.core.game",
            str(ROOT / "src" / "game" / "__main__.py"),
        ]
        environment = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work / "cache"),
                           PYTHONDONTWRITEBYTECODE="1")
        print(f"Building onedir release: {target}", flush=True)
        subprocess.run(command, cwd=ROOT / "src", env=environment, check=True)
        staged = checked_path(work / "dist" / name, deployment)
        executable_name = name + (".exe" if sys.platform == "win32" and not name.endswith(".exe") else "")
        executable = staged / executable_name
        if not executable.is_file():
            raise BuildError(f"PyInstaller did not produce the expected executable: {executable}")
        shutil.copy2(ROOT / "README.md", staged / "README.md")
        publish(staged, target, deployment)
    print(f"Build complete: {target}", flush=True)
    print("Distribute the entire folder, including _internal/. Player data is stored beside the executable.")
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", type=folder_name, help=f"Output folder/executable name (default: {DEFAULT_NAME})")
    parser.add_argument("--name", dest="named", type=folder_name, help="Alternative to the positional name")
    args = parser.parse_args(argv)
    if args.name is not None and args.named is not None:
        parser.error("Specify the name once, either positionally or with --name.")
    try:
        build(args.named or args.name or DEFAULT_NAME)
    except (BuildError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Build failed: {exc}\nClose any running release before rebuilding.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Build cancelled. Any retained previous release remains under builds/.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
