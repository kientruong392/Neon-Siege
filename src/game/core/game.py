"""
NEON SIEGE — a five-chapter 2D campaign shooter made with Pygame.

Install:  pip install pygame
Run:      python game.py

Controls:
  WASD / Arrow keys  Move
  Mouse              Aim
  Hold left mouse    Shoot
  1 - 4 or click     Choose a ship evolution
  ESC                Open / close settings
  U / C / F1         Upgrades / pilot stats / shortcut guide (live)
  B                  Expedition cargo (live)
  Shift / Space      Nitro / energy boost
  E                  Station / energy relay interaction
  F11                Toggle fullscreen
  H                  Open special controls after unlocking the access code
  Enter / Space      Confirm intel / briefing, continue to the next sector
  R                  Restart after game over
  Window X           Quit (Settings offers retreat)
"""

# Frozen music helpers must exit before pygame.init(), display or save loading.
import sys
if __name__ == "__main__" and sys.argv[1:2] == ["--render-score"]:
    from game.audio.audio_cache import worker_main
    raise SystemExit(worker_main(sys.argv[2:]))

from array import array
from game.audio.soundtrack import FleetAudio
from game.rendering.fleet_fx import draw_projectile
import json
import math
from pathlib import Path
from game import PROJECT_ROOT
import random
import time

import pygame
from game.persistence import savegame
from game.ui.player_panels import PilotPanels
from game.entities.ships import SHIPS, EVOLUTION_LEVELS, draw_ship as render_ship
from game.scenes.world import StreamingWorld
from game.entities.loot import (SupplyCrate, Pickup, PICKUPS, CRATE_TYPES, BUFF_DURATIONS,
                               TIER_ROMAN, roll_pickup_tier, pickup_tier_stats, pickup_display_text)
from game.rendering.terrain_art import free_velocity, steer_free_velocity
from game.systems.systems import SurvivalSystems
from game.systems.voyage import VoyageSystems
from game.scenes.stations import RestWorld
from game.entities.devices import SpaceDevice, SpaceDevices
from game.ui.ui_assets import IconLibrary
from game.ui.ui_cards import CardPanels
from game.rendering.effects import draw_exhaust, NovaExplosion, draw_neon_halo
from game.systems.expansion import ExpeditionExpansion
from game.ui.inventory_ui import LoadoutUI
from game.ui.catalog import CatalogUI
from game.ui.loading import LoadingScreen
from game.entities.content import StationJunk
from game.systems import progression
from game.core.campaign_rules import LEVELS_PER_CHAPTER, bosses_before
from game.systems.environment import ChapterEnvironment
from game.systems.heavy_weapons import (
    HEAVY_SPECS, heavy_cost, fire_heavy_attack, update_heavy_fx, draw_heavy_fx,
    apply_frozen, detonate_lance_zone, release_prism_grid, draw_reaper_demon_aura,
    clear_heavy_effects, cursor_world_pos, TITAN_ROCKET_SPEED,
)
from game.systems.progression import UPGRADES, SHIP_COSTS, PARENTS

from game.entities.campaign import (Boss, CHAPTERS, DangerZone, ENEMY_TYPES, Enemy,
                      HostileBullet, LEVELS, SKILL_NAMES, SKILL_TIPS, )

import os

if sys.platform == "win32" and os.environ.get("SDL_VIDEODRIVER") != "dummy":
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("NeonSiege.Game.App")
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

pygame.mixer.pre_init(22050, -16, 1, 512)
pygame.init()

WIDTH, HEIGHT = 960, 640
FPS = 60
Vec = pygame.math.Vector2
SCREEN_CENTER = Vec(WIDTH / 2, HEIGHT / 2)

BG = (9, 13, 30)
GRID = (25, 37, 58)
WHITE = (231, 248, 255)
MUTED = (135, 156, 186)
CYAN = (63, 238, 230)
BLUE = (76, 151, 255)
PINK = (255, 82, 155)
PURPLE = (169, 105, 255)
ORANGE = (255, 176, 85)
GREEN = (96, 242, 160)
GOLD = (255, 220, 92)
RED = (255, 92, 105)

# Menus keep a readable 960 x 640 design; the world expands with the window.
# Display uses a uniform zoom, rather than stretching/cropping the old arena.
screen = pygame.Surface((WIDTH, HEIGHT))
pygame.display.set_caption("NEON SIEGE  |  Arcade Survival")
clock = pygame.time.Clock()

FONT_SMALL = pygame.font.SysFont("consolas", 17, bold=True)
FONT_MED = pygame.font.SysFont("consolas", 23, bold=True)
FONT_BIG = pygame.font.SysFont("consolas", 54, bold=True)
FONT_TITLE = pygame.font.SysFont("consolas", 70, bold=True)
FONT_TIMER = pygame.font.SysFont("consolas", 40, bold=True)
FONT_TINY = pygame.font.SysFont("consolas", 14, bold=True)


RESOLUTIONS = ((800, 600), (960, 640), (1280, 720), (1440, 900),
               (1600, 900), (1920, 1080), (1920, 1200), (2560, 1440),
               (2560, 1600), (3440, 1440), (3840, 2160))
GAME_SPEEDS = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
HUD_SCALES = ("small", "medium", "large")
HUD_PRESETS = {
    "small": (0.82, 0.84),
    "medium": (1.0, 1.0),
    "large": (1.18, 1.18),
}
_HUD_FONTS = {}


def hud_font(base_size, scale=1.0):
    sz = max(9, round(base_size * scale))
    if sz not in _HUD_FONTS:
        _HUD_FONTS[sz] = pygame.font.SysFont("consolas", sz, bold=True)
    return _HUD_FONTS[sz]


# Bundled artwork stays under _internal; portable player data belongs beside
# the executable so it survives replacing a release and is easy to back up.
DATA_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else PROJECT_ROOT / "data"
SETTINGS_PATH = DATA_DIR / "settings.json" if getattr(sys, "frozen", False) else DATA_DIR / "configs" / "settings.json"
SAVE_PATH = DATA_DIR / "savegame.json" if getattr(sys, "frozen", False) else DATA_DIR / "saves" / "savegame.json"
PROFILE_PATH = DATA_DIR / "workshop.json" if getattr(sys, "frozen", False) else DATA_DIR / "saves" / "workshop.json"
KEYBINDING_ITEMS = (
    ("move_up", "MOVE UP"),
    ("move_down", "MOVE DOWN"),
    ("move_left", "MOVE LEFT"),
    ("move_right", "MOVE RIGHT"),
    ("nitro", "NITRO THRUST"),
    ("boost", "BOOST DASH"),
    ("interact", "INTERACT"),
    ("inventory", "INVENTORY BAG"),
    ("character", "CHARACTER & PERKS"),
    ("help", "SHORTCUT GUIDE"),
    ("fullscreen", "FULLSCREEN"),
)
DEFAULT_KEYBINDINGS = {
    "move_up": pygame.K_w,
    "move_down": pygame.K_s,
    "move_left": pygame.K_a,
    "move_right": pygame.K_d,
    "nitro": pygame.K_LSHIFT,
    "boost": pygame.K_SPACE,
    "interact": pygame.K_e,
    "inventory": pygame.K_b,
    "character": pygame.K_c,
    "help": pygame.K_F1,
    "fullscreen": pygame.K_F11,
}
FIXED_HOTBAR_KEYS = (
    pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5,
    pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9,
    pygame.K_KP1, pygame.K_KP2, pygame.K_KP3, pygame.K_KP4, pygame.K_KP5,
    pygame.K_KP6, pygame.K_KP7, pygame.K_KP8, pygame.K_KP9,
)
DEFAULT_SETTINGS = {"volume": .65, "game_volume": 1.0, "music_volume": .7, "resolution": [1280, 720],
                    "fullscreen": False, "borderless": False, "game_speed": 1.0, "hud_scale": "medium",
                    "keybindings": dict(DEFAULT_KEYBINDINGS)}


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    settings["keybindings"] = dict(DEFAULT_KEYBINDINGS)
    try:
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        if not isinstance(saved, dict):
            return settings
        for key in ("volume", "game_volume", "music_volume"):
            volume = saved.get(key)
            if isinstance(volume, (int, float)) and not isinstance(volume, bool) and math.isfinite(volume):
                settings[key] = max(0.0, min(1.0, volume))
        resolution = saved.get("resolution")
        if (isinstance(resolution, list) and len(resolution) == 2
                and all(type(value) is int for value in resolution)
                and 320 <= resolution[0] <= 7680 and 240 <= resolution[1] <= 7680):
            settings["resolution"] = resolution
        for key in ("fullscreen", "borderless"):
            if isinstance(saved.get(key), bool):
                settings[key] = saved[key]
        speed = saved.get("game_speed")
        if isinstance(speed, (int, float)) and not isinstance(speed, bool) and speed in GAME_SPEEDS:
            settings["game_speed"] = speed
        hud = saved.get("hud_scale")
        if isinstance(hud, str) and hud in HUD_SCALES:
            settings["hud_scale"] = hud
        raw_binds = saved.get("keybindings")
        if isinstance(raw_binds, dict):
            for action, default_code in DEFAULT_KEYBINDINGS.items():
                code = raw_binds.get(action, default_code)
                if (type(code) is int and 1 <= code <= 2 ** 31 - 1
                        and code != pygame.K_ESCAPE and code not in FIXED_HOTBAR_KEYS):
                    settings["keybindings"][action] = code
    except (OSError, ValueError, TypeError):
        pass
    return settings


_WINDOW_ICON = None
_WIN32_ICON_HANDLES = []


def _build_tempest_icon(size=64):
    """Build a crisp Tempest X emblem for the window titlebar and Windows taskbar."""
    global _WINDOW_ICON
    if _WINDOW_ICON is not None and _WINDOW_ICON.get_size() == (size, size):
        return _WINDOW_ICON
    canvas = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.rect(canvas, (10, 18, 36, 255), (0, 0, size, size), border_radius=size // 5)
    pygame.draw.rect(canvas, (255, 220, 92, 235), (1, 1, size - 2, size - 2), 2, border_radius=size // 5)
    try:
        from game.rendering.assets import SPRITES_ROOT
        path = SPRITES_ROOT / "ships" / "player" / "tempest.png"
        if path.is_file():
            raw = pygame.image.load(str(path))
            bounds = raw.get_bounding_rect()
            cropped = raw.subsurface(bounds) if bounds.width > 0 and bounds.height > 0 else raw
            # Rotate Tempest X slightly upward-right for an iconic emblem silhouette.
            rotated = pygame.transform.rotozoom(cropped, 45, 1.0)
            rb = rotated.get_bounding_rect()
            if rb.width > 0 and rb.height > 0:
                rotated = rotated.subsurface(rb)
            max_dim = max(1, rotated.get_width(), rotated.get_height())
            scale = (size * 0.78) / max_dim
            scaled = pygame.transform.smoothscale(
                rotated, (max(1, round(rotated.get_width() * scale)), max(1, round(rotated.get_height() * scale))))
            canvas.blit(scaled, scaled.get_rect(center=(size // 2, size // 2)))
        else:
            draw_ship(canvas, (size // 2, size // 2), "tempest", -math.pi / 4, size / 70, 0)
    except Exception:
        draw_ship(canvas, (size // 2, size // 2), "tempest", -math.pi / 4, size / 70, 0)
    if size == 64:
        _WINDOW_ICON = canvas
    return canvas


def apply_window_icon():
    """Apply the Tempest X icon to SDL window and Windows taskbar/titlebar."""
    try:
        icon = _build_tempest_icon(64)
        pygame.display.set_icon(icon)
    except Exception:
        return
    if sys.platform != "win32" or os.environ.get("SDL_VIDEODRIVER") == "dummy":
        return
    try:
        import ctypes, io, struct, tempfile
        hwnd = pygame.display.get_wm_info().get("window")
        if not hwnd:
            return
        cache_root = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "Neon-Siege"
        cache_root.mkdir(parents=True, exist_ok=True)
        ico_path = cache_root / "tempest_icon.ico"
        buf = io.BytesIO()
        pygame.image.save(icon, buf, "tempest.png")
        png_bytes = buf.getvalue()
        header = struct.pack("<HHH", 0, 1, 1)
        entry = struct.pack("<BBBBHHII", 64, 64, 0, 0, 1, 32, len(png_bytes), 22)
        ico_path.write_bytes(header + entry + png_bytes)
        user32 = ctypes.windll.user32
        IMAGE_ICON, LR_LOADFROMFILE = 1, 0x0010
        WM_SETICON, ICON_SMALL, ICON_BIG = 0x0080, 0, 1
        h_small = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        h_big = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 64, 64, LR_LOADFROMFILE)
        if h_small:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_small)
            _WIN32_ICON_HANDLES.append(h_small)
        if h_big:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_big)
            _WIN32_ICON_HANDLES.append(h_big)
    except Exception:
        pass


class Display:
    MIN_WINDOW_SIZE = (320, 240)

    def __init__(self, settings):
        self.settings = settings
        self.window = None
        self.window_size = None
        self.scaled_frame = None
        self.current_flags = 0
        self.revision = 0
        self.transition_until = 0
        # Capture the desktop before creating/changing any display modes.
        try:
            self.desktop_size = pygame.display.get_desktop_sizes()[0]
        except (pygame.error, IndexError):
            info = pygame.display.Info()
            self.desktop_size = (info.current_w or 1280, info.current_h or 720)
        self.apply()

    @property
    def transitioning(self):
        return pygame.time.get_ticks() < self.transition_until

    def fitted_window_size(self, requested):
        # A saved 4K window on a smaller monitor puts the camera/player offscreen.
        # Leave room for the title bar and taskbar, retaining the chosen aspect.
        desktop_w, desktop_h = self.desktop_size
        available = (max(320, desktop_w - 32), max(240, desktop_h - 80))
        width, height = requested
        scale = min(1.0, available[0] / max(1, width), available[1] / max(1, height))
        return (max(320, round(width * scale)), max(240, round(height * scale)))

    def _safe_set_mode(self, size, flags):
        # On Windows SDL2, switching directly between FULLSCREEN and NOFRAME
        # can corrupt or crash the display surface; bounce cleanly through windowed.
        switching_fs_borderless = (
            bool(self.current_flags & pygame.FULLSCREEN) and bool(flags & pygame.NOFRAME)
        ) or (
            bool(self.current_flags & pygame.NOFRAME) and bool(flags & pygame.FULLSCREEN)
        )
        if switching_fs_borderless:
            safe = self.fitted_window_size(self.settings["resolution"])
            pygame.display.set_mode(safe, pygame.RESIZABLE)
            pygame.event.pump()
        surface = pygame.display.set_mode(size, flags)
        self.current_flags = flags
        return surface

    def apply(self):
        # Refresh desktop dimensions when not in exclusive fullscreen.
        if not (self.current_flags & pygame.FULLSCREEN):
            try:
                sizes = pygame.display.get_desktop_sizes()
                if sizes and sizes[0][0] >= 320 and sizes[0][1] >= 240:
                    self.desktop_size = sizes[0]
            except (pygame.error, IndexError):
                pass
        size = (self.desktop_size if self.settings["fullscreen"] else
                self.fitted_window_size(self.settings["resolution"]))
        flags = ((pygame.NOFRAME if self.settings.get("borderless") else pygame.FULLSCREEN)
                 if self.settings["fullscreen"] else pygame.RESIZABLE)
        self.transition_until = pygame.time.get_ticks() + 650
        self.scaled_frame = None
        success = True
        try:
            self.window = self._safe_set_mode(size, flags)
            if not self.settings["fullscreen"] and self.window.get_size() != size:
                self.window = self._safe_set_mode(size, flags)
        except (pygame.error, OSError, RuntimeError):
            # Fallback: try borderless fullscreen first if exclusive fullscreen failed.
            if self.settings["fullscreen"] and not self.settings.get("borderless"):
                try:
                    self.settings["borderless"] = True
                    self.window = self._safe_set_mode(self.desktop_size, pygame.NOFRAME)
                    flags = pygame.NOFRAME
                except (pygame.error, OSError, RuntimeError):
                    self.settings["fullscreen"] = False
                    self.settings["borderless"] = False
                    size = self.fitted_window_size(DEFAULT_SETTINGS["resolution"])
                    self.window = self._safe_set_mode(size, pygame.RESIZABLE)
                    success = False
            else:
                self.settings["fullscreen"] = False
                self.settings["borderless"] = False
                size = self.fitted_window_size(DEFAULT_SETTINGS["resolution"])
                self.window = self._safe_set_mode(size, pygame.RESIZABLE)
                success = False
        # Position non-exclusive windows safely; never touch SDL2 Window during exclusive fullscreen.
        try:
            if not self.settings["fullscreen"] or self.settings.get("borderless"):
                from pygame._sdl2.video import Window
                win = Window.from_display_module()
                if not self.settings["fullscreen"]:
                    win.position = tuple(
                        max(0, (desktop - extent) // 2) for desktop, extent in zip(self.desktop_size, size))
                else:
                    win.position = (0, 0)
        except Exception:
            pass
        try:
            pygame.event.clear([pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED])
        except pygame.error:
            pass
        apply_window_icon()
        if not self.settings["fullscreen"]:
            self.settings["resolution"] = list(size)
        self.sync_canvas()
        return success

    def sync_canvas(self):
        global screen
        try:
            window = pygame.display.get_surface()
        except pygame.error:
            return False
        if window is None:
            return False
        try:
            window_w, window_h = window.get_size()
        except pygame.error:
            return False
        if not (self.MIN_WINDOW_SIZE[0] <= window_w <= 7680
                and self.MIN_WINDOW_SIZE[1] <= window_h <= 7680):
            return False
        zoom = min(1.0, window_w / WIDTH, window_h / HEIGHT)
        size = (max(WIDTH, round(window_w / zoom)), max(HEIGHT, round(window_h / zoom)))
        if max(size) > 8192:
            return False
        changed = screen.get_size() != size or self.window_size != (window_w, window_h)
        if screen.get_size() != size:
            screen = pygame.Surface(size)
        SCREEN_CENTER.update(size[0] / 2, size[1] / 2)
        self.window = window
        self.window_size = (window_w, window_h)
        if changed:
            self.scaled_frame = None
            self.revision += 1
        return True

    def viewport(self):
        return pygame.Rect((0, 0), self.window_size or screen.get_size())

    def ui_rect(self):
        return pygame.Rect(max(0, (screen.get_width() - WIDTH) // 2),
                           max(0, (screen.get_height() - HEIGHT) // 2),
                           min(WIDTH, screen.get_width()), min(HEIGHT, screen.get_height()))

    def mouse_position(self, position=None):
        x, y = pygame.mouse.get_pos() if position is None else position
        view = self.viewport()
        return Vec(x * screen.get_width() / max(1, view.width), y * screen.get_height() / max(1, view.height))

    def present(self, canvas):
        try:
            window = pygame.display.get_surface()
            if window is None or window.get_size() != self.window_size:
                return False
            self.window = window
            view = self.viewport()
            if view.size == canvas.get_size():
                self.window.blit(canvas, view)
            else:
                if self.scaled_frame is None or self.scaled_frame.get_size() != view.size:
                    self.scaled_frame = pygame.Surface(view.size)
                pygame.transform.smoothscale(canvas, view.size, self.scaled_frame)
                self.window.blit(self.scaled_frame, view)
            pygame.display.flip()
            return True
        except pygame.error:
            self.scaled_frame = None
            return False


class Audio(FleetAudio):
    """Small original synth soundtrack and arcade effects, with no asset files."""
    GAINS = {"shot": 0.26, "heavy": 0.38, "hit": 0.25, "explosion": 0.45,
             "hurt": 0.6, "heal": 0.5, "shield": 0.5, "level": 0.5,
             "evolve": 0.6, "over": 0.55, "ui": 0.35, "error": 0.35, "laser": .30, "armor_break": .5, "boost": .34,
             "cannon": .65, "nova_blast": .70, "bloom": .44, "xp": .24, "mine_blast": .65}

    def __init__(self, volume, progress=None):
        self.available = False
        self.effects = {}
        self.last_played = {}
        self.volume = volume
        self.game_volume = 1.0
        self.music_volume = .7
        self.laser_active = False
        self.ducked = False
        self.loading_progress = progress
        self.loading_fraction = 0.0
        self.loading_status = "Preparing flight audio"
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            self.rate, sample_format, self.channels = pygame.mixer.get_init()
            if sample_format != -16:
                return
            pygame.mixer.set_num_channels(28)
            pygame.mixer.set_reserved(8)
            self.music_channel = pygame.mixer.Channel(0)
            self.laser_channel = pygame.mixer.Channel(1)
            self.cannon_channel = pygame.mixer.Channel(2)
            self.nova_channel = pygame.mixer.Channel(3)
            self.noise = random.Random(2718)
            specs = {
                "shot": (0.075, 1100, 210, 0.08), "heavy": (0.15, 230, 45, 0.25),
                "hit": (0.07, 330, 90, 0.45), "explosion": (0.28, 100, 28, 0.7),
                "hurt": (0.24, 210, 60, 0.35), "heal": (0.32, 500, 1150, 0.0),
                "shield": (0.23, 900, 300, 0.12), "level": (0.45, 440, 1320, 0.0),
                "evolve": (0.8, 220, 1760, 0.02), "over": (0.8, 440, 55, 0.07),
                "ui": (0.065, 650, 950, 0.0), "error": (0.16, 150, 110, 0.0),
                "armor_break": (.34, 1600, 65, .88), "boost": (.24, 120, 1700, .24),
                "bloom": (.48, 980, 280, .10),
                "xp": (.09, 1550, 2900, 0.0), "mine_blast": (.65, 130, 22, .65),
            }
            self.effects = {}
            total = len(specs) + 3
            for index, (name, spec) in enumerate(specs.items()):
                self.effects[name] = self.make_effect(*spec)
                self._report_loading(.3 * (index + 1) / total, "Audio effects: " + name.replace("_", " "))
            self.effects["laser"] = self.make_laser()
            self._report_loading(.3 * (len(specs) + 1) / total, "Laser audio ready")
            self.effects["cannon"] = self.make_cannon(False)
            self._report_loading(.3 * (len(specs) + 2) / total, "Cannon audio ready")
            self.effects["nova_blast"] = self.make_cannon(True)
            self._report_loading(.3, "Impact audio ready")
            self.init_fleet_audio(progress=lambda fraction, status: self._report_loading(.3 + .68 * fraction, status),
                                  pulse=self._report_loading)
            self.missile_launch_sound = self.make_effect(.26,350,65,.48)
            self.available = True
            self.set_volume(volume)
            self.music_channel.play(self.music, loops=-1)
            self._report_loading(1.0, "Flight audio ready")
        except (pygame.error, ValueError):
            self.available = False
        finally:
            self.loading_progress = None

    def _report_loading(self, fraction=None, status=None):
        if fraction is not None:
            self.loading_fraction = fraction
        if status is not None:
            self.loading_status = status
        if self.loading_progress:
            self.loading_progress(self.loading_fraction, self.loading_status)

    def sound(self, samples):
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def make_cannon(self, impact):
        """Original layered artillery crack/thump and a long, rolling detonation."""
        duration = 1.35 if impact else .48
        samples = array("h")
        phase = low = 0.0
        for index in range(round(duration * self.rate)):
            if index % 4096 == 0:
                self._report_loading()
            t = index / self.rate
            noise = self.noise.uniform(-1, 1)
            low += .12 * (noise - low)
            phase += math.tau * (34 + (90 if impact else 175) * math.exp(-t * 22)) / self.rate
            crack = noise * math.exp(-t * (27 if impact else 65)) * .55
            body = math.sin(phase) * math.exp(-t * (3.4 if impact else 10)) * .48
            rumble = low * math.exp(-t * (2.5 if impact else 12)) * 1.2
            metal = math.sin(t * math.tau * 670) * math.exp(-t * 30) * .14
            fade = min(1, index / max(1, self.rate * .001)) * min(1, (duration - t) / .04)
            value = round(30000 * max(-1, min(1, crack + body + rumble + metal)) * fade)
            samples.extend([value] * self.channels)
        return self.sound(samples)

    def make_effect(self, duration, start, end, noise):
        samples = array("h")
        phase = 0.0
        count = int(duration * self.rate)
        for index in range(count):
            if index % 4096 == 0:
                self._report_loading()
            fraction = index / count
            phase += math.tau * (start + (end - start) * fraction) / self.rate
            envelope = min(1.0, index / (self.rate * 0.006)) * (1 - fraction) ** 1.6
            tone = math.sin(phase) * 0.75 + math.sin(phase * 2.01) * 0.25
            value = int(23000 * envelope * ((1 - noise) * tone + noise * self.noise.uniform(-1, 1)))
            samples.extend([value] * self.channels)
        return self.sound(samples)



    def set_volume(self, volume):
        self.set_levels(volume, self.game_volume, self.music_volume)

    def set_levels(self, master, game_volume, music_volume):
        self.volume = max(0, min(1, master))
        self.game_volume = max(0, min(1, game_volume))
        self.music_volume = max(0, min(1, music_volume))
        if not self.available:
            return
        for name, sound in self.effects.items():
            sound.set_volume(self.volume * self.game_volume * self.GAINS[name])
        self.music_channel.set_volume(self.volume * self.music_volume * (.14 if self.ducked else .28))
        self.fleet_levels()

    def make_laser(self):
        samples = array("h")
        for index in range(int(self.rate * .4)):
            if index % 4096 == 0:
                self._report_loading()
            t = index / self.rate
            carrier = math.sin(math.tau * 880 * t + 2.7 * math.sin(math.tau * 10 * t))
            carrier += .3 * math.sin(math.tau * 1760 * t)
            value = int(13000 * carrier * (.72 + .28 * math.sin(math.tau * 40 * t)))
            samples.extend([value] * self.channels)
        return self.sound(samples)

    def set_laser(self, active):
        if not self.available:
            return
        if active and not self.laser_active:
            self.laser_channel.play(self.effects["laser"], loops=-1, fade_ms=35)
        elif not active and self.laser_active:
            self.laser_channel.fadeout(65)
        self.laser_active = bool(active)



    def set_track(self, track, chapter=None):
        super().set_track(track,chapter)

    def set_ducked(self, ducked):
        if ducked != self.ducked:
            self.ducked = ducked
            self.set_volume(self.volume)

    def play(self, name):
        if not self.available:
            return
        now = pygame.time.get_ticks()
        cooldown = 45 if name in ("hit", "explosion") else 20
        if now - self.last_played.get(name, -1000) < cooldown:
            return
        self.last_played[name] = now
        if name == "cannon":
            self.cannon_channel.play(self.effects[name])
        elif name in ("nova_blast","mine_blast"):
            self.nova_channel.play(self.effects[name])
        else:
            self.effects[name].play()


def text(surface, message, font, color, center=None, topleft=None):
    image = font.render(str(message), True, color)
    rect = image.get_rect()
    if center is not None:
        rect.center = (int(center[0]), int(center[1]))
    elif topleft is not None:
        rect.topleft = (int(topleft[0]), int(topleft[1]))
    surface.blit(image, rect)
    return rect


def wrapped_text(surface, message, font, color, center, width, line_height=24):
    lines = []
    line = ""
    for word in message.split():
        candidate = f"{line} {word}".strip()
        if line and font.size(candidate)[0] > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    lines.append(line)
    for index, line in enumerate(lines):
        text(surface, line, font, color, center=(center[0], center[1] + index * line_height))


def glow(surface, position, color, radius, strength=64):
    draw_neon_halo(surface, position, color, radius * 2.5, strength)


def polygon_points(center, sides, radius, rotation=0):
    return [
        (
            int(center[0] + math.cos(rotation + i * math.tau / sides) * radius),
            int(center[1] + math.sin(rotation + i * math.tau / sides) * radius),
        )
        for i in range(sides)
    ]


class Particle:
    __slots__ = ("pos", "vel", "color", "life", "maximum", "size")

    def __init__(self, pos, color, intensity=1.0):
        self.pos = Vec(pos)
        angle = random.uniform(0, math.tau)
        speed = random.uniform(55, 240) * intensity
        self.vel = Vec(math.cos(angle), math.sin(angle)) * speed
        self.color = color
        self.life = random.uniform(0.25, 0.65)
        self.maximum = self.life
        self.size = random.randint(2, 5)

    def update(self, dt):
        self.pos += self.vel * dt
        self.vel *= max(0, 1 - dt * 3.0)
        self.life -= dt

    def draw(self, surface, camera=Vec()):
        if self.life > 0:
            size = max(1, int(self.size * self.life / self.maximum))
            pygame.draw.circle(surface, self.color, self.pos - camera, size)


class Bullet:
    icons = IconLibrary()
    __slots__ = ("pos", "vel", "life", "radius", "damage", "pierce", "color", "hit_ids", "kind", "blast_radius", "homing", "prop_hits", "bounces", "shock", "source", "aim_target", "frost", "arrived")

    def __init__(self, pos, direction, ship, kind="plasma"):
        self.pos = Vec(pos)
        self.vel = Vec(direction) * ship["bullet_speed"]
        self.life = 3.0 if kind == "missile" else 1.7
        self.radius = ship["bullet_radius"]
        self.damage = ship["damage"]
        self.pierce = ship["pierce"]
        self.color = ship["color"]
        self.hit_ids = set()
        self.prop_hits = set()
        self.kind = kind
        self.blast_radius = ship.get("blast_radius", 0)
        self.homing = kind == "missile"
        self.bounces = ship.get("ricochets", 0) if kind == "plasma" else 0
        self.shock = False
        self.source = ""
        self.aim_target = None
        self.frost = False
        self.arrived = False

    def update(self, dt, targets=()):
        if self.homing:
            if self.source == "titan_salvo":
                anchor = self.aim_target if self.aim_target is not None else self.pos
                nearby = [target for target in targets if target.hp > 0 and (target.pos - anchor).length_squared() < 900 ** 2]
                target = min(nearby, key=lambda item: (item.pos - anchor).length_squared()).pos if nearby else self.aim_target
            else:
                nearby=[target for target in targets if target.hp>0 and (target.pos-self.pos).length_squared()<800**2]
                target=min(nearby,key=lambda item:(item.pos-self.pos).length_squared()).pos if nearby else self.aim_target
            if target is not None:
                offset=target-self.pos
                if not nearby and offset.length_squared()<max(12,self.vel.length()*dt)**2:
                    self.pos=Vec(target)
                    self.arrived=True
                    return
                if offset.length_squared():
                    speed = TITAN_ROCKET_SPEED if self.source == "titan_salvo" else (SHIPS["titan"]["rocket_speed"] if self.source == "titan" else 510)
                    turn = 11.5 if self.source == "titan_salvo" else 6.0
                    self.vel=self.vel.lerp(offset.normalize()*speed,min(1,dt*turn))
        self.pos+=self.vel*dt
        self.life-=dt
        if self.homing and self.life <= 0:
            self.arrived = True

    def draw(self, surface, camera=Vec()):
        pos = self.pos - camera
        if draw_projectile(surface,self,camera):
            return
        if self.homing:
            angle = math.atan2(self.vel.y, self.vel.x) if self.vel.length_squared() else 0
            forward = self.vel.normalize() if self.vel.length_squared() else Vec(1, 0)
            if self.source == "titan_salvo":
                draw_neon_halo(surface, pos, self.color, 52, 175)
                draw_neon_halo(surface, pos, (255, 224, 155), 30, 150)
                draw_exhaust(surface, pos, forward, (255, 192, 118), rear=18, lateral=6, length=34, width=6)
                self.icons.draw(surface, "support", "missile", pos, 62, angle=angle)
            else:
                draw_neon_halo(surface, pos, self.color, 28, 135)
                draw_exhaust(surface, pos, forward, self.color, rear=11, lateral=3, length=18, width=3)
                self.icons.draw(surface, "support", "missile", pos, 34, angle=angle)
            return
        if self.kind == "charged":
            direction = self.vel.normalize() if self.vel.length_squared() else Vec(1, 0)
            for index in range(5, 0, -1):
                trail = pos - direction * self.radius * index * .65
                pygame.draw.circle(surface, (94 + index * 12, 38, 19), trail,
                                   max(2, round(self.radius * (1 - index / 7))))
            glow(surface, pos, (255, 146, 55), self.radius + 22, 125)
            pygame.draw.circle(surface, (255, 114, 34), pos, self.radius)
            pygame.draw.circle(surface, (255, 216, 112), pos, round(self.radius * .8))
            pygame.draw.circle(surface, (255, 254, 229), pos, round(self.radius * .53))
            pygame.draw.circle(surface, (255, 241, 175), pos, self.radius + 6, 3)
            return
        if self.shock:
            glow(surface, pos, GOLD, self.radius + 9, 150)
        glow(surface, pos, self.color, self.radius + 3, 65)
        pygame.draw.circle(surface, WHITE, pos, self.radius)
        pygame.draw.circle(surface, self.color, pos, self.radius, 2)

class FloatingText:
    def __init__(self, pos, message, color=WHITE, life=0.85):
        self.pos = Vec(pos)
        self.message = message
        self.color = color
        self.life = life
        self.maximum = life
        self.image = pygame.Surface((180, 30), pygame.SRCALPHA)
        label = FONT_TINY.render(self.message, True, self.color)
        self.image.blit(label, label.get_rect(center=(90, 15)))

    def update(self, dt):
        self.pos.y -= 38 * dt
        self.life -= dt

    def draw(self, surface, camera=Vec()):
        if self.life > 0:
            alpha = min(255, int(255 * self.life / self.maximum * 1.7))
            self.image.set_alpha(alpha)
            surface.blit(self.image, (self.pos.x - camera.x - 90, self.pos.y - camera.y - 15))


class Medkit:
    def __init__(self, position):
        self.pos = Vec(position)
        self.life = 9
        self.phase = random.uniform(0, math.tau)
        self.vel = free_velocity(position, "medkit")
        self.pulling = False
        self.pull_speed = 0.0
        self.pull_target = None
        self.trail = []

    def update(self, dt, player=None, radius=60):
        self.life -= dt
        self.phase += dt * 4
        steer_free_velocity(self.vel, self.phase, dt)
        self.pos += self.vel * dt
        if player is not None:
            offset = player - self.pos
            dist = offset.length()
            if 1 < dist < max(60, radius):
                self.pulling = True
                self.pull_target = Vec(player)
                self.trail.append(self.pos.copy())
                if len(self.trail) > 5:
                    self.trail.pop(0)
                self.pull_speed = min(650.0, max(160.0, self.pull_speed + 920.0 * dt))
                self.pos += (offset / dist) * min(dist, self.pull_speed * dt)
            else:
                self.pulling = False
                self.pull_speed = 0.0
                self.pull_target = None
                if self.trail:
                    self.trail.pop(0)

    def draw(self, surface, camera=Vec()):
        pos = self.pos - camera
        if getattr(self, "pulling", False) or getattr(self, "trail", None):
            from game.entities.loot import draw_magnet_pull
            draw_magnet_pull(surface, pos, (self.pull_target - camera) if self.pull_target is not None else None,
                             [p - camera for p in self.trail], GREEN, self.phase)
        pulse = 1 + 0.12 * math.sin(self.phase)
        radius = int(13 * pulse)
        glow(surface, pos, GREEN, radius, 45)
        pygame.draw.circle(surface, (23, 63, 54), pos, radius)
        pygame.draw.circle(surface, GREEN, pos, radius, 2)
        x, y = pos
        pygame.draw.line(surface, WHITE, (x - 6, y), (x + 6, y), 3)
        pygame.draw.line(surface, WHITE, (x, y - 6), (x, y + 6), 3)


class Game(ExpeditionExpansion, LoadoutUI, VoyageSystems, SurvivalSystems):
    Bullet = Bullet
    FloatingText = FloatingText

    def workshop_card(self, index):
        return pygame.Rect(52 + index % 4 * 138, 132 + index // 4 * 95, 128, 85)

    def draw_workshop(self, surface):
        self.catalog.draw_workshop(surface)

    def upgrade_card(self, index):
        count = max(1, len(self.perk_choices))
        left = (WIDTH - (count * 266 + (count - 1) * 14)) // 2
        return pygame.Rect(left + index * 280, 190, 266, 330)

    def draw_upgrade(self, surface):
        text(surface, "SYSTEM UPGRADE", FONT_BIG, GOLD, center=(480, 90))
        text(surface, f"XP LEVEL {self.level}: CHOOSE ONE RUN UPGRADE", FONT_SMALL, WHITE, center=(480, 145))
        for index, name in enumerate(self.perk_choices):
            perk = UPGRADES[name]
            rect = self.upgrade_card(index)
            hovered = rect.collidepoint(self.ui_mouse_position())
            pygame.draw.rect(surface, (25, 43, 65) if hovered else (13, 27, 46), rect, border_radius=15)
            pygame.draw.rect(surface, WHITE if hovered else perk["color"], rect, 2, border_radius=15)
            text(surface, f"[{index + 1}]  RANK {self.perks.get(name, 0) + 1}/{perk['limit']}",
                 FONT_SMALL, GOLD, center=(rect.centerx, rect.y + 30))
            self.icons.draw(surface, "upgrades", name, (rect.centerx, rect.y + 98), 108)
            wrapped_text(surface, perk["name"], FONT_MED, perk["color"], (rect.centerx, rect.y + 167), 240, 25)
            wrapped_text(surface, perk["text"], FONT_SMALL, WHITE, (rect.centerx, rect.y + 235), 228, 23)
        text(surface, "CLICK A CARD OR PRESS 1-3", FONT_TINY, MUTED, center=(480, 542))
        self.button(surface, self.evolution_skip_button, "SKIP", CYAN, small=True)

    def draw_support(self, surface):
        if self.at_station and self.docked:
            return
        camera = self.camera
        center = self.player - camera
        for a, b, life in self.support_beams:
            pygame.draw.line(surface, (75, 234, 240), a - camera, b - camera, 5)
            pygame.draw.line(surface, WHITE, a - camera, b - camera, 1)
        for name, size in (("melee_drone", 40), ("ranged_drone", 38), ("laser", 36),
                           ("missiles", 34), ("shield", 29), ("cloak", 29), ("repair", 28)):
            if not self.perks.get(name):
                continue
            if name == "repair" and self.health >= self.max_health:
                continue
            point = self.support_position(name) - camera
            if name in ("melee_drone", "ranged_drone", "laser"):
                pygame.draw.line(surface, (27, 49, 66), center, point, 1)
            direction = self.support_facing(name) if name in ("melee_drone", "ranged_drone", "laser") else self.player_facing()
            draw_neon_halo(surface, point, UPGRADES[name]["color"], size*.8, 145)
            self.icons.draw(surface, "upgrades", name, point, size, angle=math.atan2(direction.y, direction.x))
        rank = self.perks.get("orbs", 0)
        if rank:
            pygame.draw.circle(surface, (54, 39, 85), center, 92, 1)
            for index in range(rank + 1):
                point = self.support_position("orbs", index) - camera
                self.icons.draw(surface, "support", "orb", point, 33)

    def __init__(self):
        self.settings = load_settings()
        self.display = Display(self.settings)
        self.loading_screen = LoadingScreen()
        self._startup_loading = True
        self.loading_screen.begin("NEON SIEGE", "PREPARING FLIGHT SYSTEMS")
        self.loading_frame("Preparing interface", .02, force=True)
        self.icons = IconLibrary()
        self.card_panels = CardPanels(self)
        self.catalog = CatalogUI(self)
        self.pilot_panels = PilotPanels(self)
        self.loading_frame("Preparing flight audio", .08, force=True)
        self.audio = Audio(self.settings["volume"], progress=lambda fraction, status:
                           self.loading_frame(status, .08 + .7 * fraction))
        self.audio.set_levels(self.settings["volume"], self.settings["game_volume"], self.settings["music_volume"])
        self.profile_path, self.save_path = PROFILE_PATH, SAVE_PATH
        self.profile_error = ""
        self.loading_frame("Reading pilot profile", .80, force=True)
        try:
            self.profile = progression.load_profile(PROFILE_PATH)
        except savegame.SaveError as exc:
            self.profile = progression.empty_profile()
            self.profile_error = str(exc)
        self.workshop_selected = "falcon"
        self.workshop_status = self.profile_error
        self.running = True
        self.focus_lost = False
        self.in_trial = False
        self._trial_backup = None
        self.trial_hits = []
        self.initializing = True
        self.has_run = False
        self.save_data = None
        self.menu_selection = 0
        self.menu_status = ""
        self.menu_time = 0.0
        self.save_toast = ""
        self.save_toast_timer = 0.0
        self.god_mode = False
        self.cheat_unlocked = False
        self.cheat_enabled = False
        self.cheat_damage = self.cheat_rate = self.cheat_health = 0.0
        self.cheat_tab = "stats"
        self.cheat_focus = None
        self.cheat_input = ""
        self.cheat_status = ""
        self.cheat_reset_confirm = False
        self.cheat_return_mode = "playing"
        self.cheat_tabs = {name: pygame.Rect(68 + i * 208, 132, 200, 37)
                           for i, name in enumerate(("stats", "upgrades", "ships", "levels"))}
        self.settings_return_mode = "playing"
        self.hangar_return_mode = "playing"
        self.code_input = ""
        self.code_focused = False
        self.volume_dragging = False
        self.resolution_open = False
        self.resolution_scroll = 0
        self.keybinds_open = False
        self.rebinding_action = None
        self.settings_status = "Changes apply immediately."
        self.controls = {
            "volume": pygame.Rect(360, 138, 330, 10),
            "game_volume": pygame.Rect(360, 172, 330, 10),
            "music_volume": pygame.Rect(360, 206, 330, 10),
            "resolution": pygame.Rect(350, 236, 440, 28),
            "fullscreen": pygame.Rect(350, 270, 440, 28),
            "borderless": pygame.Rect(350, 304, 440, 28),
            "hud_small": pygame.Rect(350, 338, 140, 28),
            "hud_medium": pygame.Rect(500, 338, 140, 28),
            "hud_large": pygame.Rect(650, 338, 140, 28),
            "speed_down": pygame.Rect(350, 372, 40, 28),
            "speed_up": pygame.Rect(750, 372, 40, 28),
            "code": pygame.Rect(350, 406, 300, 28),
            "activate": pygame.Rect(666, 406, 124, 28),
            "keybindings": pygame.Rect(350, 440, 440, 28),
            "back": pygame.Rect(148, 536, 316, 34),
            "main_menu": pygame.Rect(480, 536, 332, 34),
        }
        self.menu_buttons = {name: pygame.Rect(112, 248 + index * 43, 320, 35)
                             for index, name in enumerate(("new_game", "continue", "workshop", "codex", "upgrade_index", "settings", "quit"))}
        self.evolution_skip_button = pygame.Rect(354, 565, 252, 36)
        self.end_menu_button = pygame.Rect(494, 411, 222, 48)
        self.new_confirm_button = pygame.Rect(228, 374, 238, 48)
        self.new_cancel_button = pygame.Rect(494, 374, 238, 48)
        self.hangar_back_button = pygame.Rect(354, 565, 252, 38)
        self.continue_button = pygame.Rect(330, 505, 300, 48)
        self.best = 0
        self.stars = [
            (random.randint(0, WIDTH), random.randint(0, HEIGHT),
             random.choice((1, 1, 1, 2)), random.uniform(0, math.tau))
            for _ in range(95)
        ]
        self.restart_button = pygame.Rect(244, 411, 222, 48)
        self.loading_frame("Preparing navigation data", .84, force=True)
        self.reset()
        self.initializing = False
        self.has_run = False
        self.loading_frame("Checking checkpoint", .98, force=True)
        self.refresh_save()
        if self.save_data:
            self.best = self.save_data["run"]["best"]
        self.change_mode("main_menu")
        self.audio.update()
        self._startup_loading = False
        self.finish_loading()

    def begin_loading(self, title=None, subtitle=None, ship_id=None, chapter=None):
        if self._startup_loading:
            return
        chapter = self.stage.chapter if chapter is None else chapter
        theme = CHAPTERS[chapter]
        title = title or ("REST STATION" if self.at_station else self.stage.map_name)
        subtitle = subtitle or f"CHAPTER {chapter + 1:02d}: {theme['name']}"
        self.loading_screen.begin(title, subtitle, ship_id or self.ship_id, theme["color"])
        self.loading_frame("Plotting flight route", 0, force=True)

    def loading_frame(self, message=None, progress=None, force=False):
        """Keep the loading UI and window events on the SDL/main thread."""
        self.loading_screen.advance(progress, message)
        now = time.perf_counter()
        if not force and now - self.loading_screen.last_frame < 1 / 30:
            return
        for event in pygame.event.get((pygame.QUIT, pygame.WINDOWCLOSE, pygame.VIDEORESIZE,
                                       pygame.WINDOWRESIZED, pygame.WINDOWSIZECHANGED)):
            if event.type in (pygame.QUIT, pygame.WINDOWCLOSE):
                self.running = False
                if hasattr(self, "audio"):
                    self.audio.close()
                raise SystemExit
        self.display.sync_canvas()
        self.loading_screen.draw(screen, now)
        self.display.present(screen)
        self.loading_screen.last_frame = time.perf_counter()

    def finish_loading(self):
        self.loading_frame("Flight route ready", 1.0, force=True)
        until = max(self.loading_screen.started + self.loading_screen.minimum_duration,
                    time.perf_counter() + self.loading_screen.completion_hold)
        loading_clock = pygame.time.Clock()
        while time.perf_counter() < until:
            self.loading_frame()
            loading_clock.tick(60)
        self.loading_screen.release()
        clock.tick()

    def prepare_world_view(self):
        # First-use sky tiles, planets and neon scenery used to be generated
        # during the first interactive frame (a visible >100ms hitch).
        if not self.loading_screen.active:
            self.begin_loading()
        base, span = (.86, .11) if self._startup_loading else (.50, .49)
        self.loading_frame("Preparing viewport", base, force=True)
        size = self.world_view_size()
        self.arena.ensure(self.player, size)
        target = screen if size == screen.get_size() else pygame.Surface(size)
        if isinstance(self.arena, StreamingWorld):
            self.arena.prepare_view(target, self.elapsed, self.camera, self.stage_timer,
                                    progress=lambda fraction, status: self.loading_frame(status, base + span * fraction))
        else:
            self.loading_frame("Rendering station equipment", base + span * .25, force=True)
            self.arena.draw(target, self.elapsed, self.camera, self.stage_timer)
            self.loading_frame("Station viewport ready", base + span, force=True)
        if not self._startup_loading:
            self.finish_loading()

    def reset(self):
        self.has_run = True
        self.init_systems()
        self.player = Vec()
        self.world_seed = random.randrange(1_000_000_000)
        self.world_origin = Vec()
        self.missile_timer = 0.0
        self.titan_missiles_left = 4
        self.charge_time = 0.0
        self.prism_heat = self.prism_idle = self.prism_lock = self.prism_cool_delay = 0.0
        self.player_burn_time = 0.0
        self.player_burn_stacks = 0
        self.player_burn_tick = 0.0
        self.player_fire_contact_cd = 0.0
        self.sector_mission = None
        self.slipstream_time = 0.0
        self.warp_cd = 0.0
        self.in_stealth_nebula = False
        self.landmark_buff = ""
        self.active_turret_channel = None
        self.tempest_shots = 0
        self.beam_end = None
        self.combat_rings = []
        self.nova_blasts = []
        self.shock_arcs = []
        self.pickups = []
        self.buffs = {kind: 0.0 for kind in BUFF_DURATIONS}
        self.buff_tiers = {kind: 0 for kind in BUFF_DURATIONS}
        self.cheat_focus = None
        self.ship_id = "falcon"
        self.player_radius = SHIPS[self.ship_id]["radius"]
        self.health = SHIPS[self.ship_id]["max_health"]
        self.max_health = self.health
        self.shield = 0
        self.max_shield = 0
        self.shield_charge = 0.0
        self.level = 1
        self.xp = 0
        self.xp_needed = self.xp_for_level(self.level)
        self.upgrade_choices = ()
        self.level_banner = 0.0
        self.banner_title = ""
        self.banner_subtitle = ""
        self.score = 0
        self.elapsed = 0.0
        self.spawn_timer = 1.1
        self.shot_timer = 0
        self.invincible = 0
        self.bullets = []
        self.enemies = []
        self.particles = []
        self.floaters = []
        self.medkits = []
        self.mode = "playing"
        self.code_focused = False
        self.volume_dragging = False
        pygame.key.stop_text_input()
        self.audio.set_ducked(False)
        pygame.mouse.set_visible(False)
        self.stage_index = 0
        self.completed_levels = 0
        self.seen_enemies = set()
        self.total_kills = 0
        self.bosses_defeated = 0
        if self.cheat_enabled:
            self.sync_health(heal=True)
        self.init_voyage()
        self.start_level(0)

    @property
    def camera(self):
        shake = Vec(math.sin(self.elapsed * 103), math.cos(self.elapsed * 137)) * min(8, self.shake_timer * 24)
        return self.player - Vec(self.world_view_size()) / 2 + shake

    def hud_scale_factor(self):
        return HUD_PRESETS.get(self.settings.get("hud_scale", "medium"), (1.0, 1.0))[0]

    def camera_zoom_base(self):
        return HUD_PRESETS.get(self.settings.get("hud_scale", "medium"), (1.0, 1.0))[1]

    def set_hud_scale(self, preset):
        if preset not in HUD_PRESETS:
            return
        self.settings["hud_scale"] = preset
        self.zoom = self.camera_zoom_base()
        self.world_layer = None
        self.save_settings()
        self.settings_status = f"HUD & Camera Zoom set to {preset.upper()}."
        self.audio.play("ui")

    @property
    def settings_button(self):
        s = self.hud_scale_factor()
        w = max(98, round(120 * s))
        h = max(21, round(25 * s))
        return pygame.Rect(screen.get_width() - w - round(20 * s), screen.get_height() - h - round(15 * s), w, h)

    @property
    def is_invulnerable(self):
        return self.cheat_enabled and self.god_mode or self.buffs["invulnerable"] > 0

    def aim_direction(self):
        center = Vec(self.world_view_size()) / 2
        direction = (self.mouse_position() - SCREEN_CENTER) / max(.5, self.zoom) + center - (self.player - self.camera)
        return direction.normalize() if direction.length_squared() else Vec(1, 0)

    def enemy_spawn_position(self):
        direction = Vec(1, 0).rotate(random.uniform(0, 360))
        half = SCREEN_CENTER / max(.5, self.zoom)
        distances = [(half[axis] + 95) / abs(direction[axis]) for axis in (0, 1) if abs(direction[axis]) > .000001]
        return self.player + direction * min(distances)

    def world_size(self):
        return screen.get_size()

    def world_view_size(self):
        if abs(self.zoom - 1) <= .002:
            return screen.get_size()
        return tuple(max(1, math.ceil(size / max(.5, self.zoom))) for size in screen.get_size())

    def apply_buff(self, kind, duration, tier=1):
        if kind not in self.buffs:
            return
        tier = max(1, min(3, int(tier or 1)))
        cur_time = self.buffs.get(kind, 0.0)
        cur_tier = self.buff_tiers.get(kind, 0) if cur_time > 0 else 0
        if cur_time <= 0 or tier > cur_tier:
            self.buff_tiers[kind] = tier
            self.buffs[kind] = max(cur_time, float(duration))
        elif tier == cur_tier:
            self.buffs[kind] = max(cur_time, float(duration))
        else:
            # Lower-tier pickup never downgrades an active stronger tier; grants a modest grace extension.
            cap = max(float(duration), pickup_tier_stats(kind, cur_tier)[1])
            self.buffs[kind] = min(cap, max(cur_time + 2.5, float(duration)))

    def damage_multiplier(self):
        if self.buffs["damage"] > 0:
            return pickup_tier_stats("damage", self.buff_tiers.get("damage", 1) or 1)[0]
        return 1.0

    def weapon_damage(self, include_buffs=True):
        base = self.cheat_damage if self.cheat_enabled and self.cheat_damage > 0 else self.hull_stat("damage")
        blood=1+.5*self.reaper_charge_fraction() if self.ship_id=="reaper" else 1
        demon = 1.40 if include_buffs and self.ship_id == "reaper" and getattr(self, "reaper_demon_time", 0) > 0 else 1.0
        lm_buff = getattr(self, "landmark_buff", "") if include_buffs else ""
        lm_mult = 1.40 if lm_buff == "caldera" else 1.25 if lm_buff == "dreadnought" else 1.0
        return base * (1 + .12 * self.perks.get("damage", 0)) * (self.damage_multiplier() if include_buffs else 1) * blood * demon * lm_mult

    def weapon_delay(self, include_buffs=True):
        base = 1 / self.cheat_rate if self.cheat_enabled and self.cheat_rate > 0 else self.hull_stat("fire_delay")
        rapid_mult = pickup_tier_stats("rapid", self.buff_tiers.get("rapid", 1) or 1)[0] if include_buffs and self.buffs["rapid"] > 0 else 1.0
        delay = base / (1 + .10 * self.perks.get("firerate", 0)) / rapid_mult
        if include_buffs and self.ship_id == "reaper" and getattr(self, "reaper_demon_time", 0) > 0:
            delay /= 1.35
        if include_buffs and self.ship_id == "aegis" and getattr(self, "aegis_haste_time", 0) > 0:
            delay /= 1.40
        if include_buffs and not self.at_station and not self.in_trial and self.environment.storm_active:
            if self.environment.storm_kind == "orbital":
                delay *= 1.33
        if include_buffs and getattr(getattr(self, "sector_mission", None), "anomaly", "") == "overcharged":
            delay /= 1.15
        return delay

    def sync_health(self, heal=False):
        previous = self.max_health
        base = self.hull_stat("max_health") + 20 * self.perks.get("hull", 0)
        self.max_health = self.cheat_health if self.cheat_enabled and self.cheat_health > 0 else base
        self.health = self.max_health if heal else min(self.max_health, self.health + max(0, self.max_health - previous))

    def saved_run_mode(self):
        mode = self.mode
        if mode == "settings":
            mode = self.settings_return_mode
        if mode == "station_shop":
            mode = "rest"
        if mode == "hangar":
            mode = self.hangar_return_mode
        if mode == "cheats":
            mode = self.cheat_return_mode
        return mode

    def can_save_game(self):
        return self.has_run and self.at_station and self.health > 0 and self.saved_run_mode() == "rest"

    def validate_save(self, data):
        return savegame.validate(savegame.migrate(data, SHIPS, ENEMY_TYPES), SHIPS, ENEMY_TYPES, LEVELS, EVOLUTION_LEVELS)

    def snapshot(self):
        enemies = [enemy for enemy in self.enemies if enemy.hp > 0]
        enemy_indices = {id(enemy): index for index, enemy in enumerate(enemies)}
        bullets = [bullet for bullet in self.bullets if bullet.life > 0]
        return {
            "version": savegame.VERSION, "saved_at": savegame.timestamp(), "mode": self.saved_run_mode(),
            "run": savegame.pack(self, savegame.GAME_FIELDS),
            "seen_enemies": sorted(self.seen_enemies), "pending_intel": list(self.pending_intel),
            "upgrade_choices": list(self.upgrade_choices),
            "enemies": [savegame.pack(enemy, savegame.ENEMY_FIELDS) for enemy in enemies],
            "bullets": [savegame.pack(bullet, savegame.BULLET_FIELDS) for bullet in bullets],
            "bullet_hits": [[enemy_indices[target] for target in bullet.hit_ids if target in enemy_indices]
                            for bullet in bullets],
            "hostile_bullets": [savegame.pack(bullet, savegame.HOSTILE_FIELDS)
                                for bullet in self.hostile_bullets if bullet.life > 0],
            "danger_zones": [savegame.pack(zone, savegame.ZONE_FIELDS) for zone in self.danger_zones if zone.alive],
            "medkits": [savegame.pack(medkit, savegame.MEDKIT_FIELDS) for medkit in self.medkits if medkit.life > 0],
            "boss": savegame.pack(self.boss, savegame.BOSS_FIELDS) if self.boss is not None else None,
            "random_state": random.getstate(),
            "buffs": dict(self.buffs),
            "pickups": [dict(savegame.pack(pickup, savegame.PICKUP_FIELDS), tier=pickup.tier) for pickup in self.pickups if pickup.life > 0],
            "prop_changes": list(self.arena.prop_changes.values()),
            "systems": self.systems_snapshot(enemies),
            "voyage": self.voyage_snapshot(),
            "extras": self.expansion_snapshot(),
        }

    def refresh_save(self):
        try:
            candidate = self.validate_save(savegame.read(self.save_path))
            if candidate["voyage"]["run_id"] in self.profile["settled_runs"]:
                raise savegame.SaveError("Expedition has already ended.")
            self.save_data = candidate
        except (savegame.SaveError, TypeError, KeyError, OverflowError):
            self.save_data = None
        return self.save_data is not None

    def save_game(self, automatic=False):
        if getattr(self,"police_active",False):
            self.station_status="SECURITY PURSUIT: REACH THE SOUTH GATE TO ESCAPE"
            return False
        if not automatic or not self.can_save_game():
            self.settings_status = "Checkpoint saving is automatic at rest stations only."
            return False
        try:
            data = self.validate_save(self.snapshot())
            savegame.write(self.save_path, data)
        except (savegame.SaveError, TypeError, KeyError, OverflowError):
            self.settings_status = "Save failed. Your previous save is still available."
            self.save_toast = "SAVE FAILED - CHECK SETTINGS"
            self.save_toast_timer = 4.0
            if not automatic:
                self.audio.play("error")
            return False
        self.save_data = data
        self.settings_status = f"Station checkpoint: after section {self.completed_levels:02d}."
        self.save_toast = "STATION CHECKPOINT SAVED"
        self.save_toast_timer = 2.8
        if not automatic:
            self.audio.play("ui")
        return True

    def continue_game(self):
        # Validate first so an unreadable save cannot overwrite the current session.
        if not self.refresh_save():
            self.menu_status = "No valid save found. Start a new campaign."
            self.audio.play("error")
            return False
        data = self.save_data
        run = data["run"]
        ship = SHIPS[run["ship_id"]]
        destination = LEVELS[run["stage_index"]]
        self.begin_loading("REST STATION" if data["voyage"]["at_station"] else destination.map_name,
                           ship_id=run["ship_id"], chapter=destination.chapter)
        self.loading_frame("Restoring encounter data", .10, force=True)
        enemies = [savegame.restore(Enemy(kind=record["kind"], chapter=record["chapter"]),
                                    record, savegame.ENEMY_FIELDS, Vec) for record in data["enemies"]]
        bullets = [savegame.restore(Bullet((0, 0), (1, 0), ship), record, savegame.BULLET_FIELDS, Vec)
                   for record in data["bullets"]]
        for bullet, hits in zip(bullets, data["bullet_hits"]):
            bullet.hit_ids = {id(enemies[index]) for index in hits}
        hostiles = [savegame.restore(HostileBullet((0, 0), (1, 0)), record, savegame.HOSTILE_FIELDS, Vec)
                    for record in data["hostile_bullets"]]
        zones = [savegame.restore(DangerZone((0, 0)), record, savegame.ZONE_FIELDS, Vec)
                 for record in data["danger_zones"]]
        medkits = [savegame.restore(Medkit((0, 0)), record, savegame.MEDKIT_FIELDS, Vec)
                   for record in data["medkits"]]
        boss = (savegame.restore(Boss(destination.chapter, destination.boss_rank), data["boss"], savegame.BOSS_FIELDS, Vec)
                if data["boss"] is not None else None)
        best = self.best
        savegame.restore(self, run, savegame.GAME_FIELDS, Vec)
        self.best = max(best, self.best)
        self.max_health = run["cheat_health"] if run["cheat_enabled"] and run["cheat_health"] else self.hull_stat("max_health") + 20 * data["systems"]["perks"].get("hull", 0)
        self.player_radius = ship["radius"]
        self.xp_needed = self.xp_for_level(self.level)
        self.seen_enemies = set(data["seen_enemies"])
        self.pending_intel = list(data["pending_intel"])
        self.upgrade_choices = tuple(data["upgrade_choices"])
        self.restore_systems(data["systems"], enemies)
        self.restore_voyage(data["voyage"])
        self.restore_expansion(data["extras"])
        self.cheat_enabled = self.cheat_unlocked
        known = set(self.profile["discoveries"]) | {"enemy:"+kind for kind in self.seen_enemies}
        known.update(f"boss:{LEVELS[index].chapter}:{LEVELS[index].boss_rank}"
                     for index in range(self.completed_levels) if LEVELS[index].boss)
        known.update("upgrade:"+key for key in self.perks)
        candidate = dict(self.profile, discoveries=sorted(known))
        if candidate != self.profile and self.save_profile(candidate):
            self.profile = candidate
        self.sync_health()
        # Legacy checkpoints may still carry tier-1 armor from ranks 11..20.
        self.armor = min(self.armor, self.armor_value())
        self.max_shield = int(self.stat_override("max_shield",ship.get("max_shield", 0) + self.perks.get("shield", 0)))
        self.buffs = {kind: float(data["buffs"].get(kind, 0.0)) for kind in BUFF_DURATIONS}
        self.buff_tiers = {kind: (1 if self.buffs[kind] > 0 else 0) for kind in BUFF_DURATIONS}
        self.pickups = [savegame.restore(Pickup((0, 0), record["kind"], record.get("tier", 1)), record, savegame.PICKUP_FIELDS, Vec)
                        for record in data["pickups"]]
        self.loading_frame("Reconstructing world geometry", .30, force=True)
        self.arena = (RestWorld(self.stage, self.world_seed) if self.at_station else
                      StreamingWorld(self.stage, self.world_seed, self.world_origin, data["prop_changes"],
                                     self.elapsed, motion_age=self.stage_timer))
        self.space_devices = None if self.at_station or self.stage.bonus else SpaceDevices(data["voyage"]["devices"])
        self.environment = ChapterEnvironment(self.stage, self.stage_timer)
        self.environment_stream = None
        if self.space_devices:
            self.space_devices.ensure(self)
        from game.systems.sector_features import SectorMission
        self.sector_mission = None if self.at_station else SectorMission(self)
        self.slipstream_time = 0.0
        self.warp_cd = 0.0
        self.in_stealth_nebula = False
        self.landmark_buff = ""
        self.active_turret_channel = None
        self.loading_frame("Checkpoint state restored", .48, force=True)
        self.arena.ensure(self.player, self.world_view_size())
        if self.at_station:
            self.prepare_station_expansion(restoring=True)
            self.arena.update(self.station_age)
            if not self.docked:
                self.player = self.arena.clear_position(self.player, self.player_radius)
        self.intel_timer, self.intel_notice = 0.0, ""
        self.enemies, self.bullets = enemies, bullets
        for enemy in self.enemies:
            if enemy.chapter == 2:
                enemy.color = ENEMY_TYPES[enemy.kind]["color"]
            toward = self.player - enemy.pos
            enemy.facing = (enemy.locked_direction.normalize() if enemy.charge_time > 0 and enemy.locked_direction.length_squared()
                            else toward.normalize() if toward.length_squared() else Vec(1, 0))
        self.hostile_bullets, self.danger_zones, self.medkits = hostiles, zones, medkits
        self.boss = boss
        self.particles, self.floaters = [], []
        self.combat_rings = []
        self.nova_blasts = []
        self.shock_arcs = []
        self.beam_end = None
        self.charge_time = 0.0
        self.cheat_focus = None
        self.has_run = True
        self.focus_code(False)
        self.volume_dragging = False
        self.audio.set_track(
            "harbor" if self.at_station else "salvage" if self.stage.bonus and not self.stage_cleared
            else "boss" if self.stage.boss and not self.stage_cleared else "battle", self.stage.chapter)
        self.change_mode(data["mode"])
        if self.mode == "evolution":
            self.upgrade_choices = tuple(self.evolution_options())
        if self.mode in ("playing", "rest"):
            self.open_settings()
        if data.get("legacy_fleet") or data.get("migrated"):
            crafted = set(self.profile["crafted"])
            current = self.ship_id
            while current:
                crafted.add(current)
                current = PARENTS.get(current)
            candidate = dict(self.profile, crafted=[key for key in SHIPS if key in crafted])
            if crafted != set(self.profile["crafted"]) and self.save_profile(candidate):
                self.profile = candidate
        self.save_toast = ("OLD SAVE IMPORTED AT SECTOR CHECKPOINT" if data.get("migrated") else
                           "SAVE RESTORED - CLOSE SETTINGS TO RESUME" if self.mode == "settings" else "SAVE RESTORED")
        self.save_toast_timer = 4.0
        self.menu_status = ""
        random.setstate(savegame.tuple_tree(data["random_state"]))
        self.audio.play("ui")
        self.prepare_world_view()
        return True

    def start_trial(self, ship_id):
        from game.scenes.training import TrainingWorld, spawn_training_dummies
        if ship_id not in SHIPS:
            return
        self._trial_backup = (
            self.ship_id, self.arena, self.enemies, self.boss, self.bullets, self.hostile_bullets,
            self.danger_zones, self.pickups, self.medkits, self.xp_gems, self.level, dict(self.perks),
            self.health, self.max_health, self.armor, self.energy, self.player.copy(), self.at_station,
            self.has_run, self.stage_cleared, self.space_devices, self.rift_cache,
        )
        self.in_trial = True
        self.trial_hits = []
        self.at_station = False
        self.has_run = False
        self.stage_cleared = False
        self.info_panel = ""
        self.level = 1
        self.perks = {}
        self.space_devices = None
        self.rift_cache = None
        self.boss = None
        self.bullets = []
        self.hostile_bullets = []
        self.danger_zones = []
        self.pickups = []
        self.medkits = []
        self.xp_gems = []
        self.particles = []
        self.floaters = []
        self.combat_rings = []
        self.nova_blasts = []
        self.shock_arcs = []
        self.arena = TrainingWorld()
        self.player = TrainingWorld.SPAWN.copy()
        self.enemies = spawn_training_dummies()
        self.equip_ship(ship_id, fully_heal=True)
        self.energy = self.energy_capacity()
        self.energy_lock = False
        self.invincible = 0.0
        self.level_banner = 0.0
        self.intel_timer = 0.0
        self.clear_banner = 0.0
        self.scene_fade = 0.0
        self.audio.set_track("harbor", 0)
        self.change_mode("playing")
        self.audio.play("ui")

    def exit_trial(self):
        if not self.in_trial:
            return
        self.in_trial = False
        self.trial_hits = []
        self.audio.set_laser(False)
        self.audio.charge(self.ship_id, 0, False)
        if self._trial_backup is not None:
            (self.ship_id, self.arena, self.enemies, self.boss, self.bullets, self.hostile_bullets,
             self.danger_zones, self.pickups, self.medkits, self.xp_gems, self.level, self.perks,
             self.health, self.max_health, self.armor, self.energy, self.player, self.at_station,
             self.has_run, self.stage_cleared, self.space_devices, self.rift_cache) = self._trial_backup
            self._trial_backup = None
        self.info_panel = ""
        self.change_mode("workshop")
        self.audio.set_track("harbor", 0)
        self.audio.play("ui")

    def show_main_menu(self, save_current=True):
        if save_current and self.has_run and self.saved_run_mode() in savegame.RUN_MODES:
            return self.retreat()
        self.save_settings()
        self.focus_code(False)
        self.volume_dragging = False
        self.refresh_save()
        self.menu_selection = 1 if self.save_data else 0
        self.audio.set_track("harbor")
        self.change_mode("main_menu")
        return True

    def choose_main_menu(self, name):
        if name == "new_game":
            if self.save_data is not None:
                self.change_mode("confirm_new")
            else:
                self.start_new_game()
        elif name == "continue":
            self.continue_game()
        elif name == "workshop":
            self.change_mode("workshop")
        elif name in ("codex", "upgrade_index"):
            self.catalog.page = 0
            self.catalog.selected = None
            self.change_mode(name)
        elif name == "settings":
            self.open_settings()
        elif name == "quit":
            self.running = False
        self.audio.play("ui")

    def start_new_game(self):
        previous = None
        if self.has_run and self.saved_run_mode() in savegame.RUN_MODES:
            previous = self.voyage_snapshot()
        elif self.save_data:
            previous = self.save_data["voyage"]
        if previous:
            if not self.settle_run(keep=False, state=previous):
                self.menu_status = "Cannot abandon expedition: " + self.settings_status
                return False
            self.terminal_save("abandoned")
        self.god_mode = False
        self.cheat_enabled = self.cheat_unlocked
        self.cheat_damage = self.cheat_rate = self.cheat_health = 0.0
        self.menu_status = ""
        self.reset()
        return True

    @property
    def stage(self):
        return LEVELS[self.stage_index]

    def start_level(self, index):
        destination = LEVELS[index]
        self.begin_loading(destination.map_name, chapter=destination.chapter)
        self.loading_frame("Building sector geometry", .08)
        if index // LEVELS_PER_CHAPTER != self.stage_index // LEVELS_PER_CHAPTER:
            self.lives = 3
        self.wave = self.spawned = self.total_spawned = 0
        self.reset_weapon_motion()
        self.wave_delay = self.clear_timer = 0.0
        self.boss_summon = 6.0
        self.dash_remaining = self.dash_cooldown = 0.0
        self.dash_hits.clear()
        self.at_station = False
        self.docked = False
        self.dock_anim = 0.0
        self.clear_banner = 0.0
        self.boost_left = 0.0
        self.stage_index = index
        self.completed_levels = index
        self.stage_timer = 0.0
        self.stage_cleared = False
        self.intermission_timer = 0.0
        self.world_origin = self.player.copy()
        self.arena = StreamingWorld(self.stage, self.world_seed, self.world_origin,
                                    elapsed=self.elapsed, motion_age=0)
        if not self._startup_loading:
            self.loading_frame("Sector geometry ready", .25, force=True)
        self.boss = Boss(self.stage.chapter, self.stage.boss_rank) if self.stage.boss else None
        self.environment = ChapterEnvironment(self.stage)
        self.environment_stream = None
        self.radiation_time = self.jam_time = 0.0
        self.player_burn_time = 0.0
        self.player_burn_stacks = 0
        self.player_burn_tick = 0.0
        self.player_fire_contact_cd = 0.0
        if self.boss:
            self.boss.pos = self.player + Vec(0, -220)
        self.enemies = []
        self.bullets = []
        self.hostile_bullets = []
        self.danger_zones = []
        self.medkits = []
        self.pickups = []
        self.missile_timer = 0.0
        self.titan_missiles_left = 4
        self.charge_time = 0.0
        self.beam_end = None
        self.combat_rings = []
        self.nova_blasts = []
        self.shock_arcs = []
        self.spawn_timer = 1.2
        self.shot_timer = 0.25
        self.invincible = 1.5
        self.level_banner = 2.0
        self.banner_title = f"CH {self.stage.chapter + 1}: SECTOR {self.stage.number:02d}"
        self.space_devices = None if self.stage.bonus else SpaceDevices()
        if self.space_devices:
            self.space_devices.ensure(self)
        from game.systems.sector_features import SectorMission
        self.sector_mission = None if self.in_trial else SectorMission(self)
        self.slipstream_time = 0.0
        self.warp_cd = 0.0
        self.in_stealth_nebula = False
        self.landmark_buff = ""
        self.active_turret_channel = None
        self.banner_subtitle = self.sector_mission.banner_subtitle(self.stage.map_name) if self.sector_mission else self.stage.map_name
        if self.sector_mission and self.sector_mission.anomaly == "rich_salvage" and hasattr(self, "extra"):
            self.extra["cache_timer"] = min(self.extra.get("cache_timer", 120.0), random.uniform(40.0, 95.0))
        self.pending_intel = [kind for kind in self.stage.pool if kind not in self.seen_enemies]
        self.audio.set_track("salvage" if self.stage.bonus else "boss" if self.stage.boss else "battle", self.stage.chapter)
        if not self._startup_loading:
            self.loading_frame("Encounter and interactables ready", .48, force=True)
        new_kinds = [kind for kind in self.stage.pool if kind not in self.seen_enemies]
        self.seen_enemies.update(new_kinds)
        self.intel_notice = ""
        self.intel_timer = 0.0
        self.pending_intel = []
        if not getattr(self, "initializing", False) and not self.in_trial:
            if self.sector_mission is not None and self.sector_mission.kind in ("waves", "anchors", "beacon", "bounty", "siege", "salvage"):
                self.discover(f"mission:{self.sector_mission.kind}")
            for kind in new_kinds:
                token = "enemy:" + kind
                if token not in self.intro_queue:
                    self.intro_queue.append(token)
            if self.stage.boss:
                boss_token = f"boss:{self.stage.chapter}:{self.stage.boss_rank}"
                if boss_token not in self.intro_queued and boss_token not in self.intro_queue:
                    self.intro_queue.append(boss_token)
                    self.intro_queued.add(boss_token)
        self.change_mode("playing")
        self.begin_scene_fade()
        self.on_new_stage_expansion()
        self.prepare_world_view()

    def advance_briefing(self):
        if self.mode == "briefing":
            self.change_mode("intel" if self.pending_intel else "playing")
        elif self.mode == "intel":
            self.seen_enemies.add(self.pending_intel.pop(0))
            self.change_mode("intel" if self.pending_intel else "playing")
        self.audio.play("ui")

    def finish_level(self):
        if self.stage_cleared:
            return
        self.stage_cleared = True
        self.completed_levels = self.stage_index + 1
        self.award_parts(4*(8 + self.stage.chapter * 3 + self.stage.number // 2 + (25 if self.stage.boss else 0)))
        self.score += 150 + self.stage.chapter * 50 + (600 if self.stage.boss else 0)
        self.best = max(self.best, self.score)
        if self.stage.bonus:
            self.arena.bonus_crates.clear()
        self.enemies.clear()
        self.bullets.clear()
        self.hostile_bullets.clear()
        self.danger_zones.clear()
        self.clear_banner = 10.0 if self.stage.boss else 2.8
        self.charge_time = 0
        self.beam_end = None
        self.audio.set_laser(False)
        self.audio.play("evolve" if self.stage.boss else "level")
        self.audio.set_track("battle")
        if self.stage.boss:
            self.bosses_defeated += 1
        # Keep playing, collecting and moving under a non-modal clear banner.

    def advance_level(self):
        if self.stage_cleared and self.stage_index < len(LEVELS) - 1:
            self.start_level(self.stage_index + 1)

    def emit_hostile(self, position, direction, speed=205, radius=5, color=RED):
        if len(self.hostile_bullets) < 450:
            # Hostile projectiles accelerate across chapters so they keep pace with fast late-game ships.
            speed_scale = min(2.15, 1.38 + self.stage.chapter * 0.14 + (self.stage.number - 1) * 0.006)
            bullet = HostileBullet(position, direction, speed * speed_scale, radius, color)
            bullet.damage *= 1 + self.stage_index * .018
            self.hostile_bullets.append(bullet)

    def hurt_player(self, damage=20, contact=False):
        if (self.in_trial or self.is_invulnerable or self.invincible > 0 or self.cloak_time > 0 or self.stage_cleared
                or self.mode != "playing" or self.boost_left > 0 or self.boost_active_frame
                or (not contact and getattr(self, "slipstream_time", 0) > 0)
                or contact and (self.dash_contact_frame or self.dash_remaining > 0)):
            return False
        self.shield_charge = 0.0
        self.shake_timer = .34
        if self.shield > 0:
            self.shield -= 1
            self.burst(self.player, BLUE, 20, 1)
            self.audio.play("shield")
        else:
            before = self.armor
            blocked = min(1, max(0, before) / 100)
            self.health = max(0, self.health - damage * (1 - blocked))
            self.armor = max(0, self.armor - damage * 5)
            self.burst(self.player, BLUE if before else PINK, 20, 1.2)
            self.audio.play("hurt")
            if before > 0 and self.armor <= 0:
                self.burst(self.player, (120, 198, 255), 50, 1.8)
                self.combat_rings.append([self.player.copy(), 80, .4, BLUE])
                self.floaters.append(FloatingText(self.player, "ARMOR SHATTERED", BLUE, 1.6))
                self.audio.play("armor_break")
        self.invincible = .65
        thorns_rank = self.perks.get("thorns", 0)
        if thorns_rank > 0 and self.health > 0:
            thorns_rad = 145 + thorns_rank * 22
            thorns_dmg = 60 + thorns_rank * 45
            self.combat_rings.append([self.player.copy(), thorns_rad, .36, UPGRADES["thorns"]["color"]])
            for foe in list(self.targets()):
                if (foe.pos - self.player).length_squared() < (thorns_rad + foe.radius) ** 2:
                    self.damage_target(foe, thorns_dmg, allow_procs=False)
        if self.health <= 0:
            self.begin_player_death()
        return True

    def destroy_enemy(self, enemy):
        if getattr(enemy, "dummy", False):
            enemy.respawn_timer = 1.6
            self.burst(enemy.pos, enemy.color, 22, 1.1)
            self.audio.play("explosion")
            return
        self.heal_on_kill()
        self.score += enemy.value
        self.total_kills += 1
        self.best = max(self.best, self.score)
        self.drop_xp(enemy.xp, enemy.pos)
        self.burst(enemy.pos, enemy.color, 18, 1.2)
        self.audio.play("explosion")
        if ENEMY_TYPES[enemy.kind].get("splits_into") and not enemy.fragment:
            for offset in (-1, 1):
                if sum(e.hp > 0 for e in self.enemies) >= 28:
                    break
                if self.stage.boss and (sum(e.hp > 0 for e in self.enemies) >= 8 + self.stage.chapter * 2
                                        or self.total_spawned >= 1500):
                    break
                self.spawn_enemy(ENEMY_TYPES[enemy.kind]["splits_into"], enemy.pos + Vec(offset * 23, 0), fragment=True)
                if self.stage.boss:
                    self.total_spawned += 1
        if random.random() < .25:
            self.add_world_loot(enemy.pos, "credits", 5, burst_speed=95.0)

    def heal_on_kill(self):
        if self.mode != "playing" or self.health <= 0:
            return
        amount = self.stat_override("lifesteal",.4 * self.perks.get("lifesteal", 0))
        recovered = min(amount, self.max_health - self.health)
        if recovered > 0:
            self.health += recovered
            self.burst(self.player, UPGRADES["lifesteal"]["color"], 3, .3)

    def break_crate(self, crate):
        if getattr(crate, "rift", False):
            self.open_rift_cache(crate)
            return
        if getattr(crate, "bonus", False):
            if not getattr(crate, "mimic", False):
                self.audio.play("explosion")
            from game.entities.salvage import reward_bonus
            reward_bonus(self, crate)
            return
        # Regular supply crates drop only standard buff pickups with no explosion or credit shower.
        self.burst(crate.pos, crate.color, 10, .45)
        self.audio.play("ui")
        kinds = tuple(kind for kind in PICKUPS if kind != "parts")
        count = CRATE_TYPES[crate.kind]["drops"]
        for index, kind in enumerate(random.sample(kinds, count)):
            if len(self.pickups) >= 128:
                break
            offset = Vec((index - (count - 1) / 2) * 38, 0)
            tier = roll_pickup_tier(crate.kind)
            self.pickups.append(Pickup(crate.pos + offset, kind, tier=tier))

    def collect_pickup(self, pickup):
        if pickup.life <= 0:
            return False
        kind = pickup.kind
        tier = max(1, min(3, int(getattr(pickup, "tier", 1) or 1)))
        val, dur = pickup_tier_stats(kind, tier)
        if kind == "parts":
            self.award_parts(5)
        elif kind == "heal":
            self.health = min(self.max_health, self.health + val)
        elif kind == "energy":
            self.energy = min(self.energy_capacity(), self.energy + val)
            if self.energy >= 25:
                self.energy_lock = False
        else:
            self.apply_buff(kind, dur, tier)
        pickup.life = 0
        self.burst(pickup.pos, PICKUPS[kind]["color"], 14 + tier * 5, .55 + tier * .12)
        stacked = min(4, sum(floater.maximum >= 1.2 and floater.life > .6 for floater in self.floaters))
        self.floaters.append(FloatingText(self.player - Vec(0, 35 + stacked * 19), pickup_display_text(kind, tier), PICKUPS[kind]["color"], 1.25))
        self.audio.play("shield" if kind == "invulnerable" else "heal")
        return True

    def update_pickups(self, dt):
        radius = self.pickup_radius()
        for pickup in self.pickups:
            pickup.update(dt, self.player, radius)
            if (pickup.pos - self.player).length_squared() < (self.player_radius + 14) ** 2:
                self.collect_pickup(pickup)
        self.pickups = [pickup for pickup in self.pickups if pickup.life > 0
                        and (pickup.pos - self.player).length_squared() < 1600 ** 2]

    def mouse_position(self, position=None):
        return self.display.mouse_position(position)

    def ui_mouse_position(self, position=None):
        return self.mouse_position(position) - Vec(self.display.ui_rect().topleft)

    def change_mode(self, mode):
        self.resolution_open = False
        if self.mode in ("playing", "rest") and mode not in ("playing", "rest"):
            self.charge_time = 0.0
            self.fan_hold = 0.0
            self.firing = False
            self.burst_remaining = 0
            self.beam_end = None
        if mode != "playing":
            self.audio.set_laser(False)
        self.info_panel = ""
        if hasattr(self, "card_panels"):
            self.card_panels.capture = False
        if hasattr(self,"drag_item"):
            self.drag_item = None
            self.drag_candidate=self.drag_origin=self.drag_start=None
            self.drop_quantity=None
        self.mode = mode
        if mode in ("main_menu","retreat","over","victory"):
            self.police_active=False
            self.audio.set_siren(False)
        if mode=="main_menu":
            self.audio.set_track("harbor",0)
        if mode not in ("playing","rest"):
            self.audio.charge(self.ship_id,0,False)
        pygame.mouse.set_visible(mode not in ("playing", "retreat"))
        self.audio.set_ducked(mode != "playing")

    def save_settings(self):
        try:
            SETTINGS_PATH.write_text(json.dumps(self.settings, indent=2) + "\n", encoding="utf-8")
            return True
        except OSError:
            self.settings_status = "Cannot save settings; current changes still apply."
            return False

    def key_for(self, action):
        binds = self.settings.get("keybindings") or DEFAULT_KEYBINDINGS
        return binds.get(action, DEFAULT_KEYBINDINGS[action])

    def key_label(self, action):
        code = self.key_for(action)
        short = {
            pygame.K_LSHIFT: "LSHIFT", pygame.K_RSHIFT: "RSHIFT",
            pygame.K_LCTRL: "LCTRL", pygame.K_RCTRL: "RCTRL",
            pygame.K_LALT: "LALT", pygame.K_RALT: "RALT",
            pygame.K_SPACE: "SPACE", pygame.K_TAB: "TAB",
            pygame.K_RETURN: "ENTER", pygame.K_BACKSPACE: "BKSP",
        }
        if code in short:
            return short[code]
        return pygame.key.name(code).upper()[:10]

    def is_nitro_held(self, keys=None):
        keys = pygame.key.get_pressed() if keys is None else keys
        code = self.key_for("nitro")
        if code == pygame.K_LSHIFT:
            return bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        return bool(keys[code])

    def set_keybinding(self, action, code):
        if action not in DEFAULT_KEYBINDINGS:
            return False
        if code == pygame.K_ESCAPE or code in FIXED_HOTBAR_KEYS or not (1 <= code <= 2 ** 31 - 1):
            self.settings_status = "ESC and 1-9 (fixed quick slots) cannot be bound."
            self.audio.play("ui")
            return False
        binds = self.settings.setdefault("keybindings", dict(DEFAULT_KEYBINDINGS))
        old = binds.get(action, DEFAULT_KEYBINDINGS[action])
        for other, existing in list(binds.items()):
            if other != action and existing == code:
                binds[other] = old
        binds[action] = code
        self.rebinding_action = None
        self.save_settings()
        label_name = dict(KEYBINDING_ITEMS)[action]
        self.settings_status = f"{label_name} bound to {self.key_label(action)}."
        self.audio.play("ui")
        return True

    def reset_keybindings(self):
        self.settings["keybindings"] = dict(DEFAULT_KEYBINDINGS)
        self.rebinding_action = None
        self.save_settings()
        self.settings_status = "All key bindings reset to defaults."
        self.audio.play("ui")

    @staticmethod
    def keybinding_button_rect(index):
        col, row = divmod(index, 6)
        x = 148 + col * 344
        y = 132 + row * 56
        return pygame.Rect(x + 206, y + 6, 114, 32)

    def open_settings(self):
        if self.mode == "cheats":
            self.commit_cheat_input()
        self.settings_return_mode = self.mode
        self.settings_status = "Changes apply immediately."
        self.code_focused = False
        self.volume_dragging = False
        self.keybinds_open = False
        self.rebinding_action = None
        self.change_mode("settings")
        self.audio.play("ui")

    def close_settings(self):
        self.save_settings()
        self.code_focused = False
        self.volume_dragging = False
        self.keybinds_open = False
        self.rebinding_action = None
        pygame.key.stop_text_input()
        self.change_mode(self.settings_return_mode)
        self.audio.play("ui")

    def apply_display(self):
        # Release the old zoom target before allocating a different native frame.
        self.world_layer = None
        success = self.display.apply()
        self.settings_status = ("Display updated." if success else
                                "Display mode unavailable; restored a safe window size.")

    def sync_display(self):
        """Commit the final SDL size once all this frame's events are processed."""
        revision = self.display.revision
        if not self.display.sync_canvas():
            return False
        if revision != self.display.revision:
            self.world_layer = None
        if not self.settings["fullscreen"] and not self.display.transitioning:
            self.settings["resolution"] = list(self.display.window_size)
        # Changing display modes generates temporary focus events. Only pause
        # if focus is still lost after the transition, not on its stale events.
        if self.focus_lost and not self.display.transitioning:
            self.focus_lost = False
            if self.mode in ("playing", "rest"):
                self.open_settings()
        return True

    def toggle_fullscreen(self):
        self.settings["fullscreen"] = not self.settings["fullscreen"]
        self.apply_display()
        self.save_settings()
        self.audio.play("ui")

    def change_resolution(self, step):
        current = tuple(self.settings["resolution"])
        index = RESOLUTIONS.index(current) if current in RESOLUTIONS else 1
        self.settings["resolution"] = list(RESOLUTIONS[(index + step) % len(RESOLUTIONS)])
        self.apply_display()
        self.audio.play("ui")

    def resolution_choices(self):
        choices = list(RESOLUTIONS)
        current = tuple(self.settings["resolution"])
        for size in (tuple(self.display.desktop_size), current):
            if size not in choices:
                choices.append(size)
        return sorted(choices, key=lambda size: (size[0]*size[1], size[0]))

    def resolution_list_rect(self):
        return pygame.Rect(350, 283, 440, min(7,len(self.resolution_choices()))*31)

    def handle_resolution_dropdown(self, event):
        pos = self.ui_mouse_position(getattr(event,"pos",None))
        choices = self.resolution_choices()
        if self.resolution_open:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.resolution_open = False
                return True
            if event.type == pygame.MOUSEWHEEL:
                self.resolution_scroll = max(0,min(len(choices)-7,self.resolution_scroll-event.y))
                return True
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button in (4,5):
                    self.resolution_scroll = max(0,min(len(choices)-7,self.resolution_scroll+(-1 if event.button==4 else 1)))
                    return True
                if event.button != 1:
                    return True
                box = self.resolution_list_rect()
                if box.collidepoint(pos):
                    index = self.resolution_scroll + int((pos.y-box.y)//31)
                    if index < len(choices):
                        self.settings["resolution"] = list(choices[index])
                        self.resolution_open = False
                        self.apply_display()
                        self.save_settings()
                        self.audio.play("ui")
                else:
                    self.resolution_open = False
                return True
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.controls["resolution"].collidepoint(pos):
            self.resolution_open = True
            index = choices.index(tuple(self.settings["resolution"]))
            self.resolution_scroll = max(0,min(len(choices)-7,index-3))
            self.focus_code(False)
            return True
        return False

    def draw_resolution_dropdown(self, surface):
        choices = self.resolution_choices()
        box = self.resolution_list_rect()
        pygame.draw.rect(surface,(7,18,34),box,border_radius=5)
        pygame.draw.rect(surface,CYAN,box,2,border_radius=5)
        mouse = self.ui_mouse_position()
        for row,size in enumerate(choices[self.resolution_scroll:self.resolution_scroll+7]):
            rect = pygame.Rect(box.x+3,box.y+row*31+2,box.width-6,29)
            chosen = tuple(self.settings["resolution"]) == size
            if rect.collidepoint(mouse) or chosen:
                pygame.draw.rect(surface,(28,65,88),rect)
            label = f"{size[0]} x {size[1]}" + (" (DESKTOP)" if size==tuple(self.display.desktop_size) else "")
            text(surface,label,FONT_SMALL,WHITE if chosen else CYAN,topleft=(rect.x+12,rect.y+5))
        text(surface,"SCROLL FOR MORE",FONT_TINY,MUTED,center=(box.right-99,box.bottom-10))

    def change_speed(self, step):
        index = GAME_SPEEDS.index(self.settings["game_speed"])
        self.settings["game_speed"] = GAME_SPEEDS[max(0, min(len(GAME_SPEEDS) - 1, index + step))]
        self.audio.play("ui")

    def set_volume_from_mouse(self, position, key="volume"):
        slider = self.controls[key]
        self.settings[key] = max(0.0, min(1.0, (position[0] - slider.x) / slider.width))
        self.audio.set_levels(self.settings["volume"], self.settings["game_volume"], self.settings["music_volume"])

    def focus_code(self, focused):
        self.code_focused = focused
        if focused:
            pygame.key.start_text_input()
        else:
            pygame.key.stop_text_input()

    def activate_code(self):
        if self.code_input.strip().upper() != "IMANOOB":
            self.settings_status = "Unknown code. Check the spelling and try again."
            self.audio.play("error")
            return
        self.cheat_unlocked = True
        self.code_input = ""
        self.focus_code(False)
        self.cheat_enabled = True
        self.settings_status = "Access granted. Close Settings, then press H for Cheat Control."
        self.audio.play("evolve")



    def open_cheats(self, return_mode=None, tab=None):
        if not self.cheat_enabled or self.in_trial:
            return
        mode = return_mode or (self.settings_return_mode if self.mode == "settings" else self.mode)
        if mode == "cheats":
            mode = self.cheat_return_mode
        if mode == "settings":
            mode = self.settings_return_mode
        self.cheat_return_mode = "playing" if mode == "over" else mode
        if mode == "over":
            self.revive_cheat_expedition()
        if self.health <= 0:
            self.health = self.max_health
        self.cheat_focus = None
        self.cheat_status = "Changes apply immediately. Press H or ESC to return."
        if tab:
            self.cheat_tab = tab
        self.focus_code(False)
        self.change_mode("cheats")

    def close_cheats(self):
        self.commit_cheat_input()
        self.cheat_focus = None
        self.cheat_reset_confirm = False
        pygame.key.stop_text_input()
        self.change_mode(self.cheat_return_mode)

    def open_hangar(self, return_mode=None):
        self.open_cheats(return_mode, "ships")

    @staticmethod
    def hangar_card(index):
        row, column = divmod(index, 5)
        return pygame.Rect(44 + column * 175 + (175 if row == 2 else 0), 185 + row * 122, 168, 114)

    @staticmethod
    def evolution_card(index, count):
        width = 210 if count == 4 else 270 if count == 3 else 360
        gap = 18 if count >= 3 else 30
        left = (WIDTH - (width * count + gap * (count - 1))) // 2
        return pygame.Rect(left + index * (width + gap), 183, width, 340)

    def select_hangar_ship(self, ship_id):
        if not self.cheat_enabled or ship_id not in SHIPS:
            return
        self.equip_ship(ship_id, fully_heal=True)
        self.upgrade_choices = ()
        if self.cheat_return_mode == "evolution":
            self.cheat_return_mode = "playing"
        self.cheat_status = f"{SHIPS[ship_id]['name']} deployed."
        self.audio.play("evolve")

    @staticmethod
    def cheat_field(index):
        return pygame.Rect(385, 222 + index * 64, 220, 40)

    def cheat_value(self, name):
        return self.pilot_panels.value(name)

    def apply_cheat_value(self, name, value):
        self.pilot_panels.apply(name,value)

    def commit_cheat_input(self):
        if self.cheat_focus:
            try:
                value = float(self.cheat_input)
                if not math.isfinite(value):
                    raise ValueError
                self.apply_cheat_value(self.cheat_focus, value)
            except ValueError:
                self.cheat_status = "Enter a valid positive number."
            self.cheat_focus = None
            pygame.key.stop_text_input()

    @staticmethod
    def cheat_level_rect(index):
        return pygame.Rect(153 + (index % 20) * 36, 202 + (index // 20) * 50, 32, 40)

    @staticmethod
    def cheat_station_rect(index):
        return pygame.Rect(153 + index * 38, 477, 34, 32)

    def select_cheat_station(self, completed):
        if not self.cheat_enabled or completed not in range(5, len(LEVELS), 5):
            return False
        self.cheat_focus = None
        pygame.key.stop_text_input()
        self.upgrade_choices = ()
        self.perk_choices = []
        self.revive_cheat_expedition()
        self.start_level(completed - 1)
        self.stage_cleared = True
        self.completed_levels = completed
        self.bosses_defeated = bosses_before(completed)
        self.lives = 3
        if self.boss:
            self.boss.hp = 0
        # Teleport is not a fake clear: no score, XP or currency rewards.
        self.enter_rest()
        return True

    def select_cheat_level(self, index):
        if not self.cheat_enabled or not 0 <= index < len(LEVELS):
            return
        self.cheat_focus = None
        pygame.key.stop_text_input()
        self.upgrade_choices = ()
        self.perk_choices = []
        self.health = self.max_health
        self.shield = self.max_shield
        self.bosses_defeated = bosses_before(index)
        self.revive_cheat_expedition()
        self.start_level(index)

    def handle_cheat_event(self, event):
        if self.cheat_reset_confirm:
            self.pilot_panels.handle_reset_confirm(event)
            return
        if self.cheat_tab == "stats" and event.type == pygame.MOUSEWHEEL:
            self.pilot_panels.handle_stats(event)
            return
        if self.cheat_tab == "upgrades" and event.type == pygame.MOUSEWHEEL:
            self.pilot_panels.handle_upgrades_cheat(event)
            return
        if event.type == pygame.TEXTINPUT and self.cheat_focus:
            self.cheat_input = (self.cheat_input + "".join(char for char in event.text if char in "0123456789."))[:10]
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.commit_cheat_input()
            elif event.key == pygame.K_BACKSPACE and self.cheat_focus:
                self.cheat_input = self.cheat_input[:-1]
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.ui_mouse_position(event.pos)
            for tab, rect in self.cheat_tabs.items():
                if rect.collidepoint(pos):
                    self.commit_cheat_input()
                    self.cheat_tab = tab
                    return
            if self.hangar_back_button.collidepoint(pos):
                self.close_cheats()
                return
            if self.cheat_tab == "stats":
                self.pilot_panels.handle_stats(event)
            elif self.cheat_tab == "upgrades":
                self.pilot_panels.handle_upgrades_cheat(event)
            elif self.cheat_tab == "ships":
                for index, ship_id in enumerate(SHIPS):
                    if self.hangar_card(index).collidepoint(pos):
                        self.select_hangar_ship(ship_id)
                        return
            elif self.cheat_tab == "levels":
                for index in range(len(LEVELS)):
                    if self.cheat_level_rect(index).collidepoint(pos):
                        self.select_cheat_level(index)
                        return
                for slot, completed in enumerate(range(5, len(LEVELS), 5)):
                    if self.cheat_station_rect(slot).collidepoint(pos):
                        self.select_cheat_station(completed)
                        return
                if pygame.Rect(325, 522, 310, 34).collidepoint(pos):
                    self.select_cheat_level(min(len(LEVELS) - 1, self.stage_index + 1))

    def handle_settings_event(self, event):
        if self.keybinds_open:
            if self.rebinding_action is not None:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.rebinding_action = None
                        self.settings_status = "Rebind cancelled."
                    else:
                        self.set_keybinding(self.rebinding_action, event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.rebinding_action = None
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = self.ui_mouse_position(event.pos)
                for idx, (action, _) in enumerate(KEYBINDING_ITEMS):
                    if self.keybinding_button_rect(idx).collidepoint(pos):
                        self.rebinding_action = action
                        self.settings_status = f"Press a new key for {dict(KEYBINDING_ITEMS)[action]} (ESC: Cancel)."
                        self.audio.play("ui")
                        return
                if self.controls["back"].collidepoint(pos):
                    self.reset_keybindings()
                    return
                if self.controls["main_menu"].collidepoint(pos):
                    self.keybinds_open = False
                    self.rebinding_action = None
                    self.settings_status = "Changes apply immediately."
                    self.audio.play("ui")
                    return
            return
        if self.handle_resolution_dropdown(event):
            return
        if event.type == pygame.TEXTINPUT and self.code_focused:
            self.code_input = (self.code_input + "".join(c for c in event.text if c.isascii() and c.isalnum()))[:24]
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE and self.code_focused:
                self.code_input = self.code_input[:-1]
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.code_focused:
                self.activate_code()
            elif event.key == pygame.K_TAB:
                self.focus_code(not self.code_focused)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            position = self.ui_mouse_position(event.pos)
            self.focus_code(self.controls["code"].collidepoint(position))
            slider = next((key for key in ("volume", "game_volume", "music_volume")
                           if self.controls[key].inflate(24, 20).collidepoint(position)), None)
            if slider:
                self.volume_dragging = slider
                self.set_volume_from_mouse(position, slider)
                self.audio.play("ui")
            elif self.controls["fullscreen"].collidepoint(position):
                self.toggle_fullscreen()
            elif self.controls["borderless"].collidepoint(position):
                self.settings["borderless"] = not self.settings["borderless"]
                if self.settings["borderless"]:
                    self.settings["fullscreen"] = True
                self.apply_display()
                self.save_settings()
            elif self.controls["hud_small"].collidepoint(position):
                self.set_hud_scale("small")
            elif self.controls["hud_medium"].collidepoint(position):
                self.set_hud_scale("medium")
            elif self.controls["hud_large"].collidepoint(position):
                self.set_hud_scale("large")
            elif self.controls["speed_down"].collidepoint(position):
                self.change_speed(-1)
            elif self.controls["speed_up"].collidepoint(position):
                self.change_speed(1)
            elif self.controls["activate"].collidepoint(position):
                self.activate_code()
            elif self.controls["keybindings"].collidepoint(position):
                self.focus_code(False)
                self.keybinds_open = True
                self.rebinding_action = None
                self.settings_status = "Click any key button to rebind. Quick slots 1-9 stay fixed."
                self.audio.play("ui")
            elif self.controls["back"].collidepoint(position):
                self.close_settings()
            elif self.controls["main_menu"].collidepoint(position):
                if self.in_trial:
                    self.close_settings()
                    self.exit_trial()
                elif self.at_station:
                    self.save_game(automatic=True)
                    self.show_main_menu(save_current=False)
                elif self.has_run and self.saved_run_mode() in savegame.RUN_MODES:
                    self.retreat()
                else:
                    self.show_main_menu(save_current=False)
        elif event.type == pygame.MOUSEMOTION and self.volume_dragging:
            self.set_volume_from_mouse(self.ui_mouse_position(event.pos), self.volume_dragging)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.volume_dragging = False

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.WINDOWFOCUSLOST:
            self.volume_dragging = False
            self.focus_lost = True
            if not self.display.transitioning and self.mode in ("playing", "rest"):
                self.open_settings()
            return
        if event.type == pygame.WINDOWFOCUSGAINED:
            self.focus_lost = False
            return
        if event.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
            # Resize events queued before F11 can describe the previous mode.
            # sync_display reads the actual final surface after the whole batch.
            return
        if event.type == pygame.KEYDOWN and event.key == self.key_for("fullscreen") and self.rebinding_action is None:
            if not getattr(event, "repeat", False):
                self.toggle_fullscreen()
            return
        if self.mode == "retreat":
            return
        if self.expansion_event(event):
            return
        if self.mode in ("over", "victory"):
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_m):
                    self.show_main_menu(save_current=False)
                    return
                if event.key in (pygame.K_r, pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.start_new_game()
                    return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                position = self.ui_mouse_position(event.pos)
                if self.end_menu_button.collidepoint(position):
                    self.show_main_menu(save_current=False)
                    return
                if self.restart_button.collidepoint(position):
                    self.start_new_game()
                    return
        if self.mode == "workshop":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.change_mode("main_menu")
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                position = self.ui_mouse_position(event.pos)
                for index, key in enumerate(SHIPS):
                    if self.workshop_card(index).collidepoint(position):
                        self.workshop_selected = key
                        self.workshop_status = self.profile_error
                        self.audio.play("ui")
                        return
                if pygame.Rect(644, 482, 244, 36).collidepoint(position):
                    self.craft_ship(self.workshop_selected)
                    return
                if pygame.Rect(52, 564, 190, 34).collidepoint(position):
                    self.change_mode("main_menu")
                    return
        if event.type == pygame.KEYDOWN:
            if self.mode == "settings" and self.keybinds_open and event.key == pygame.K_ESCAPE:
                if self.rebinding_action is not None:
                    self.rebinding_action = None
                    self.settings_status = "Rebind cancelled."
                else:
                    self.keybinds_open = False
                    self.settings_status = "Changes apply immediately."
                return
            if self.mode == "settings" and self.resolution_open and event.key == pygame.K_ESCAPE:
                self.resolution_open = False
                return
            if self.mode == "settings" and self.keybinds_open and self.rebinding_action is not None:
                self.handle_settings_event(event)
                return
            if event.key == pygame.K_ESCAPE:
                if self.mode == "confirm_new":
                    self.change_mode("main_menu")
                elif self.mode == "settings":
                    self.close_settings()
                elif self.mode == "cheats":
                    if self.cheat_reset_confirm:
                        self.cheat_reset_confirm = False
                    else:
                        self.close_cheats()
                elif self.mode == "station_shop":
                    self.change_mode("rest")
                else:
                    self.open_settings()
                return
        if self.card_panels.handle(event):
            return
        if self.mode == "settings":
            self.handle_settings_event(event)
            return
        if self.mode == "cheats":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_h:
                if self.cheat_reset_confirm:
                    self.cheat_reset_confirm = False
                else:
                    self.close_cheats()
            else:
                self.handle_cheat_event(event)
            return
        if self.mode == "station_shop":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = self.ui_mouse_position(event.pos)
                if pygame.Rect(354, 552, 252, 38).collidepoint(pos):
                    self.change_mode("rest")
                    return
                offers = [i for i, offer in enumerate(self.station_offers) if offer["vendor"] == self.station_vendor]
                for slot, index in enumerate(offers):
                    if pygame.Rect(110 + slot * 255, 230, 235, 275).collidepoint(pos):
                        self.buy_station_part(index)
                        return
            return
        if self.mode in ("playing", "rest") and event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            if not self.card_panels.blocks_fire():
                fire_heavy_attack(self)
                return
        if self.mode in ("playing", "rest") and event.type == pygame.MOUSEBUTTONUP and event.button == 3:
            if getattr(self, "lance_zone", None) is not None:
                detonate_lance_zone(self)
                return
            if getattr(self, "prism_drag", None) is not None:
                release_prism_grid(self)
                return
        if self.mode in ("playing", "rest") and event.type == pygame.KEYDOWN:
            if event.key == self.key_for("boost"):
                self.boost()
                return
            if event.key == self.key_for("interact"):
                if self.at_station:
                    self.station_interact()
                elif self.space_devices:
                    self.space_devices.interact(self)
                return
        if self.mode == "confirm_new":
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.start_new_game()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                position = self.ui_mouse_position(event.pos)
                if self.new_confirm_button.collidepoint(position):
                    self.start_new_game()
                elif self.new_cancel_button.collidepoint(position):
                    self.change_mode("main_menu")
            return
        if self.mode == "main_menu":
            if event.type == pygame.KEYDOWN:
                names = tuple(self.menu_buttons)
                if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                    direction = -1 if event.key in (pygame.K_UP, pygame.K_w) else 1
                    self.menu_selection = (self.menu_selection + direction) % len(names)
                    if names[self.menu_selection] == "continue" and self.save_data is None:
                        self.menu_selection = (self.menu_selection + direction) % len(names)
                    self.audio.play("ui")
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    self.choose_main_menu(names[self.menu_selection])
            elif event.type == pygame.MOUSEMOTION:
                for index, (name, rect) in enumerate(self.menu_buttons.items()):
                    if rect.collidepoint(self.ui_mouse_position(event.pos)) and (name != "continue" or self.save_data):
                        self.menu_selection = index
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for name, rect in self.menu_buttons.items():
                    if rect.collidepoint(self.ui_mouse_position(event.pos)) and (name != "continue" or self.save_data):
                        self.choose_main_menu(name)
                        break
            return
        if self.mode in ("briefing", "intel", "intermission"):
            proceed = (event.type == pygame.KEYDOWN and event.key in
                       (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE))
            proceed = proceed or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                                   and self.continue_button.collidepoint(self.ui_mouse_position(event.pos)))
            if proceed:
                if self.mode == "intermission":
                    self.advance_level()
                else:
                    self.advance_briefing()
                return
        if self.mode == "upgrade":
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    self.skip_upgrade()
                    return
                if event.key == pygame.K_h and self.cheat_enabled:
                    self.open_cheats()
                    return
                numbers = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_KP1, pygame.K_KP2, pygame.K_KP3)
                if event.key in numbers:
                    index = numbers.index(event.key) % 3
                    if index < len(self.perk_choices):
                        self.select_upgrade(self.perk_choices[index])
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                position = self.ui_mouse_position(event.pos)
                if self.evolution_skip_button.collidepoint(position):
                    self.skip_upgrade()
                    return
                for index, name in enumerate(self.perk_choices):
                    if self.upgrade_card(index).collidepoint(position):
                        self.select_upgrade(name)
                        break
            return
        if event.type == pygame.KEYDOWN:
            if self.mode == "evolution" and event.key == pygame.K_SPACE:
                self.skip_evolution()
            elif event.key == pygame.K_h and self.cheat_enabled:
                self.open_cheats()
            elif event.key in (pygame.K_r, pygame.K_RETURN) and self.mode in ("over", "victory"):
                self.start_new_game()
            elif self.mode == "evolution":
                numbers = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)
                keypad = (pygame.K_KP1, pygame.K_KP2, pygame.K_KP3, pygame.K_KP4)
                keys = numbers if event.key in numbers else keypad
                if event.key in keys and keys.index(event.key) < len(self.upgrade_choices):
                    self.evolve(self.upgrade_choices[keys.index(event.key)])
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            position = self.ui_mouse_position(event.pos)
            if self.mode in ("over", "victory") and self.restart_button.collidepoint(position):
                self.reset()
            elif self.mode == "evolution":
                if self.evolution_skip_button.collidepoint(position):
                    self.skip_evolution()
                    return
                for index, ship_id in enumerate(self.upgrade_choices):
                    if self.evolution_card(index, len(self.upgrade_choices)).collidepoint(position):
                        self.evolve(ship_id)
                        return
            elif self.mode in ("playing", "rest") and self.settings_button.collidepoint(self.mouse_position(event.pos)):
                self.open_settings()

    def burst(self, pos, color, count=14, intensity=1.0):
        for _ in range(count):
            self.particles.append(Particle(pos, color, intensity))

    @staticmethod
    def xp_for_level(level):
        return round(80 + level * 28 + level * level * 1.5)

    def add_xp(self, amount, position):
        if self.level >= progression.MAX_LEVEL:
            self.xp = 0
            return
        bounty_rank = self.perks.get("bounty", 0)
        if amount > 0 and bounty_rank > 0:
            amount = max(amount + 1, round(amount * (1 + 0.15 * bounty_rank)))
        self.xp += amount
        if amount:
            self.floaters.append(FloatingText(position, f"+{amount} XP", GOLD))
        if self.mode != "playing" or self.xp < self.xp_needed:
            return
        self.xp -= self.xp_needed
        old_max = self.max_health
        old_armor_cap = self.armor_value()
        self.level += 1
        if self.level >= progression.MAX_LEVEL:
            self.xp = 0
            self.xp_gems.clear()
        self.xp_needed = self.xp_for_level(self.level)
        self.sync_health(heal=False)
        if self.max_health > old_max:
            self.health = min(self.max_health, self.health + (self.max_health - old_max))
        new_armor_cap = self.armor_value()
        if new_armor_cap > old_armor_cap:
            self.armor = min(new_armor_cap, self.armor + (new_armor_cap - old_armor_cap))
        self.level_banner = 1.8
        self.banner_title = f"LEVEL {self.level}"
        self.banner_subtitle = "CHOOSE A SYSTEM"
        self.burst(self.player, GOLD, 25, 1)
        self.audio.play("level")
        if self.level % 10 == 0 and SHIPS[self.ship_id]["tier"] < 2:
            self.upgrade_choices = tuple(self.evolution_options())
            self.change_mode("evolution")
        else:
            available = [key for key, perk in UPGRADES.items() if self.perks.get(key, 0) < perk["limit"]]
            if available:
                self.perk_choices = random.sample(available, min(3, len(available)))
                self.change_mode("upgrade")

    def evolve(self, ship_id):
        if self.mode != "evolution" or ship_id not in self.upgrade_choices or ship_id not in self.profile["crafted"]:
            return
        self.equip_ship(ship_id)
        self.upgrade_choices = ()
        self.change_mode("playing")
        self.audio.play("evolve")

    def equip_ship(self, ship_id, fully_heal=False):
        old_max = self.max_health
        self.ship_id = ship_id
        ship = SHIPS[ship_id]
        self.player_radius = ship["radius"]
        base = self.hull_stat("max_health") + 20 * self.perks.get("hull", 0)
        self.max_health = self.cheat_health if self.cheat_enabled and self.cheat_health else base
        self.health = min(self.max_health, self.health + max(0, self.max_health - old_max) + 20)
        self.armor = min(self.armor, self.armor_value())
        if fully_heal:
            self.health = self.max_health
            self.armor = self.armor_value()
        self.max_shield = int(self.stat_override("max_shield",ship.get("max_shield", 0) + self.perks.get("shield", 0)))
        self.shield = self.max_shield
        self.shield_charge = 0.0
        self.shot_timer = self.charge_time = 0.0
        self.dash_remaining = self.dash_cooldown = 0.0
        self.dash_hits.clear()
        self.dash_contact_frame = False
        self.audio.set_laser(False)
        self.audio.charge(self.ship_id,0,False)
        self.missile_timer = 0.0
        self.titan_missiles_left = 4
        self.reset_weapon_motion()
        clear_heavy_effects(self)
        self.heavy_cooldown = 0.0
        self.beam_end = None
        self.invincible = 1.2
        self.level_banner = 2.4
        self.banner_title = ship["name"]
        self.banner_subtitle = "HULL DEPLOYED" if fully_heal else "EVOLUTION COMPLETE"
        self.burst(self.player, ship["color"], 60, 1.7)
        self.introduce_ship(ship_id)

    def emit_volley(self, direction=None):
        ship = SHIPS[self.ship_id]
        direction = self.aim_direction() if direction is None else direction
        shots = ship["shots"]
        for index in range(shots):
            offset = (index - (shots - 1) / 2) * ship["spread"]
            shot_direction = direction.rotate(offset)
            side = direction.rotate(90) * (index - (shots - 1) / 2) * 20 if ship["parallel"] else Vec()
            bullet = Bullet(self.player + shot_direction * (self.player_radius + 8) + side, shot_direction, ship)
            bullet.damage = self.weapon_damage()
            bullet.pierce += self.perks.get("pierce", 0)
            bullet.source = self.ship_id
            bullet.frost = self.ship_id == "hydra"
            if len(self.bullets) < 500:
                self.bullets.append(bullet)
        self.audio.weapon(self.ship_id)
        self.emit_fleet_fx("muzzle",self.player+direction*(self.player_radius+10),direction)
        self.burst(self.player + direction * 21, ship["color"], 2 + shots, 0.3)

    def shoot(self):
        ship = SHIPS[self.ship_id]
        if ship["mode"] != "projectile":
            return
        direction = self.aim_direction()
        self.emit_volley(direction)
        self.shot_timer = self.weapon_delay()
        self.burst_remaining = ship.get("burst_count", 1) - 1
        self.burst_timer = ship.get("burst_interval", .09)
        self.burst_direction = direction.copy()
        self.burst_ship = self.ship_id

    def advance_projectile(self, bullet, dt, targets=()):
        if bullet.life <= 0:
            return
        previous = bullet.pos.copy()
        if bullet.homing and bullet.source in ("titan", "titan_salvo"):
            bullet.aim_target = cursor_world_pos(self)
        bullet.update(dt, targets)
        if bullet.source=="nova" and bullet.life<=0 and not self.at_station:
            self.nova_chain(None,bullet)
        if self.hit_station_projectile(bullet, previous):
            return
        if bullet.homing and bullet.arrived:
            self.burst(bullet.pos, bullet.color, 22, .8)
            self.combat_rings.append([bullet.pos.copy(), bullet.blast_radius, .4, bullet.color])
            if not self.at_station:
                self.area_damage(bullet.pos, bullet.damage*.65, bullet.blast_radius)
            bullet.life = 0
            return
        if bullet.kind == "charged":
            self.advance_nova(bullet, previous)
            return
        if bullet.life <= 0 or not self.arena.blocked(bullet.pos, bullet.radius):
            return
        if hasattr(self.arena, "damage_terrain") and self.arena.damage_terrain(bullet.pos, bullet.damage, bullet.radius):
            self.burst(bullet.pos, (255,185,104), 20, .8)
            self.add_world_loot(bullet.pos, "credits", random.randint(4,12))
        if bullet.bounces <= 0 or self.arena.blocked(previous, bullet.radius):
            if bullet.source=="nova" and not self.at_station:
                self.nova_chain(None,bullet)
            if self.at_station:
                self.burst(bullet.pos, bullet.color, 5, .35)
                if bullet.blast_radius:
                    self.combat_rings.append([bullet.pos.copy(), bullet.blast_radius, .4, bullet.color])
            bullet.life = 0
            return
        hit_x = self.arena.blocked(Vec(bullet.pos.x, previous.y), bullet.radius)
        hit_y = self.arena.blocked(Vec(previous.x, bullet.pos.y), bullet.radius)
        if hit_x or not hit_y:
            bullet.vel.x *= -1
        if hit_y or not hit_x:
            bullet.vel.y *= -1
        self.burst(bullet.pos, bullet.color, 4, .35)
        if bullet.source=="nova" and not self.at_station:self.nova_chain(None,bullet)
        bullet.pos = previous
        bullet.bounces -= 1

    def projectile_hit(self, target, bullet):
        if self.mode != "playing" or target.hp <= 0:
            return
        hostile = isinstance(target, (Enemy, Boss))
        pulse = False
        if hostile and bullet.source == "tempest":
            if self.tempest_shots >= 50:
                self.tempest_shots = 0
                self._tempest_half = False
                pulse = True
            else:
                # Require 2x hits (100 hits total) while keeping the 0..50 UI meter & save bounds unchanged.
                self._tempest_half = not getattr(self, "_tempest_half", False)
                if not self._tempest_half:
                    self.tempest_shots += 1
        self.damage_target(target, bullet.damage)
        self.emit_fleet_fx("impact",bullet.pos,bullet.vel,bullet.source)
        if hostile and bullet.source == "hydra_heavy":
            apply_frozen(self, target, 5.0)
        elif hostile and bullet.frost:
            self.apply_status(target,"slow",2.5)
        if hostile and bullet.source == "nova":
            self.nova_chain(target, bullet)
        if pulse:
            spec = SHIPS["tempest"]
            passive_stun = spec["stun_duration"] * 0.5
            victims = sorted((enemy for enemy in self.targets() if enemy is not target
                              and (enemy.pos-target.pos).length_squared() <= spec["shock_radius"]**2),
                             key=lambda enemy: (enemy.pos-target.pos).length_squared())[:4]
            if target.hp <= 0 and not victims:
                self.tempest_shots = 50  # Do not waste a stun pulse on an already dead lone target.
                return
            if target.hp > 0:
                self.apply_status(target,"stun",passive_stun)
            self.shock_arcs.append((self.player.copy(), target.pos.copy(), .3))
            self.combat_rings.append([target.pos.copy(), spec["shock_radius"], .4, GOLD])
            for victim in victims:
                self.shock_arcs.append((target.pos.copy(),victim.pos.copy(),.3))
                self.damage_target(victim,bullet.damage*.10)
                if victim.hp > 0:
                    self.apply_status(victim,"stun",passive_stun)
            self.passive_flash = .5
            self.audio.play("shield")

    def advance_nova(self, bullet, previous):
        """Sweep the shell against hulls AND terrain; the earliest contact wins."""
        delta = bullet.pos - previous
        length = delta.length()
        first, victim = 2.0, None
        # Probe along the path, then refine the very first solid contact.
        steps = max(1, math.ceil(length / 4))
        for index in range(steps + 1):
            fraction = index / steps
            if self.arena.blocked(previous + delta * fraction, bullet.radius):
                low, high = max(0, (index - 1) / steps), fraction
                for _ in range(7):
                    middle = (low + high) / 2
                    if self.arena.blocked(previous + delta * middle, bullet.radius):
                        high = middle
                    else:
                        low = middle
                first = high
                break
        actors = list(self.targets(include_props=True))
        actors += self.arena.crates_near(previous, length + bullet.radius + 100)
        if self.space_devices:
            actors += self.space_devices.nearby(previous, length + bullet.radius + 100, only_hittable=True)
        # Do NOT detonate on non-solid drops (XP gems, pickups, credits, parts) or bullets.
        a = delta.length_squared()
        for target in actors:
            if getattr(target,"hp",1) <= 0 or getattr(target,"life",1)<=0:
                continue
            offset = previous - target.pos
            c = offset.length_squared() - (bullet.radius + getattr(target,"radius",12)) ** 2
            fraction = 0.0 if c <= 0 else 2.0
            if c > 0 and a > .000001:
                b = 2 * offset.dot(delta)
                discriminant = b * b - 4 * a * c
                if discriminant >= 0:
                    root = (-b - math.sqrt(discriminant)) / (2 * a)
                    if 0 <= root <= 1:
                        fraction = root
            if fraction < first:
                first, victim = fraction, target
        if first <= 1:
            bullet.pos = previous + delta * first
            self.detonate_nova(bullet, victim)
        elif bullet.life <= 0:
            self.detonate_nova(bullet)  # Spent shells airburst instead of silently disappearing.

    def detonate_nova(self, bullet, victim=None):
        if bullet.kind != "charged":
            return
        bullet.kind, bullet.life = "nova_spent", 0
        self.nova_blasts.append(NovaExplosion(bullet.pos, bullet.blast_radius))
        self.nova_blasts = self.nova_blasts[-8:]
        self.burst(bullet.pos, (255, 187, 93), round(22 + bullet.blast_radius / 5), 1.5)
        self.audio.play("nova_blast")
        if (bullet.pos - self.player).length_squared() < 850 ** 2:
            self.shake_timer = max(self.shake_timer, .12 + bullet.blast_radius / 1200)
        if self.at_station:
            if victim is not None and isinstance(victim,StationJunk):
                self.damage_target(victim,bullet.damage)
            for junk in self.arena.junk:
                if junk is not victim and (junk.pos-bullet.pos).length_squared()<bullet.blast_radius**2:
                    self.damage_target(junk,bullet.damage*.65)
            return
        if self.mode != "playing":
            return
        if hasattr(self.arena, "damage_terrain") and self.arena.damage_terrain(bullet.pos, bullet.damage, bullet.blast_radius):
            self.burst(bullet.pos, (255,185,104), 20, .8)
            self.add_world_loot(bullet.pos, "credits", random.randint(4,12))
        if victim is not None and hasattr(victim,"hp"):
            self.damage_target(victim, bullet.damage)
        self.area_damage(bullet.pos, bullet.damage * .65, bullet.blast_radius, exclude=victim)

    def targets(self, include_props=False):
        targets = [enemy for enemy in self.enemies if enemy.hp > 0]
        if self.boss is not None and self.boss.hp > 0:
            targets.append(self.boss)
        if include_props:
            targets.extend(self.arena.crates_near(self.player, 1000))
            if self.at_station:
                targets.extend(junk for junk in self.arena.junk if junk.hp > 0)
            if self.rift_cache is not None and self.rift_cache.age >= 2:
                targets.append(self.rift_cache)
            if self.space_devices:
                targets.extend(self.space_devices.nearby(self.player, 1000, only_hittable=True))
            if getattr(self, "sector_mission", None):
                targets.extend(self.sector_mission.live_anchors())
            from game.systems.sector_features import live_landmark_vaults
            targets.extend(live_landmark_vaults(self.arena, self.player, 1100))
        return targets

    def damage_target(self, target, damage, allow_procs=True):
        if isinstance(target, StationJunk):
            if self.at_station and self.mode == "rest" and target.hp > 0:
                target.hp = max(0,target.hp-damage)
                if target.hp <= 0:
                    self.break_station_junk(target)
            return
        if target.hp <= 0 or self.mode != "playing":
            return
        if allow_procs and isinstance(target, (Enemy, Boss)):
            chance = self.crit_chance()
            if chance > 0 and random.random() < chance:
                damage *= self.crit_damage()
                self.combat_text(target.pos - Vec(0, target.radius + 8), "CRIT!", GOLD, 0.7)
                self.burst(target.pos, GOLD, 5, 0.45)
        if self.ship_id=="tempest" and isinstance(target,(Enemy,Boss)) and target.stun_time>0:
            damage*=2
        factor = .5 if getattr(target, "protected", False) else 1
        if isinstance(target, Enemy):
            attack = ENEMY_TYPES[target.kind]["attack"]
            if attack in ("shield", "custodian") and target.protected:
                incoming = self.player - target.pos
                factor = .2 if incoming.dot(target.facing) > incoming.length() * .4 else 1
            if target.armor_hp > 0:
                absorbed = min(target.armor_hp, damage)
                target.armor_hp -= absorbed
                damage -= absorbed
                if target.armor_hp <= 0:
                    self.combat_text(target.pos, "ARMOR BROKEN", GOLD)
                    self.burst(target.pos, target.color, 24, .8)
        elif isinstance(target, Boss):
            if (target.skill in ("directional_guard", "absorber_window", "orbital_reversal")
                    and .4 < target.skill_time < 1.9):
                incoming = self.player - target.pos
                factor = .25 if target.skill != "directional_guard" or incoming.dot(target.dash_direction)>0 else 1
        from game.systems.sector_features import RiftAnchor, LandmarkVault, crack_landmark_vault
        if isinstance(target, LandmarkVault):
            if damage > 0:
                target.hp = max(0.0, target.hp - damage)
            self.audio.play("hit")
            self.burst(target.pos, GOLD, 6, 0.55)
            if target.hp <= 0:
                crack_landmark_vault(self, target)
            return
        if isinstance(target, RiftAnchor):
            if target.armor_hp > 0:
                absorbed = min(target.armor_hp, damage)
                target.armor_hp -= absorbed
                damage -= absorbed
                if target.armor_hp <= 0:
                    self.combat_text(target.pos - Vec(0, 18), "ANCHOR SHIELD BROKEN", GOLD)
                    self.burst(target.pos, (118, 198, 255), 22, 0.8)
            if damage > 0:
                target.hp = max(0.0, target.hp - damage)
            self.audio.play("hit")
            self.burst(target.pos, target.color, 6, 0.5)
            if target.hp <= 0 and getattr(self, "sector_mission", None):
                self.sector_mission.on_anchor_destroyed(self, target)
            return
        target.hp = max(0, target.hp - damage * factor)
        self.audio.play("hit")
        if isinstance(target, SpaceDevice):
            self.space_devices.hit(self, target)
            return
        if isinstance(target, SupplyCrate):
            if getattr(target, "rift", False):
                if target.hp <= 0:
                    self.break_crate(target)
                return
            self.arena.record_damage(target)
            if target.hp <= 0:
                self.break_crate(target)
            return
        target.hit_flash = .13
        if allow_procs and isinstance(target, (Enemy, Boss)):
            chain_rank = self.perks.get("chain_lightning", 0)
            if chain_rank > 0 and random.random() < 0.10 + 0.05 * chain_rank:
                chain_targets = sorted(
                    (foe for foe in self.targets() if foe is not target and foe.hp > 0
                     and (foe.pos - target.pos).length_squared() <= (185 + chain_rank * 25) ** 2),
                    key=lambda foe: (foe.pos - target.pos).length_squared())[:1 + chain_rank]
                prev_pos = target.pos.copy()
                for victim in chain_targets:
                    self.shock_arcs.append((prev_pos, victim.pos.copy(), .24))
                    self.damage_target(victim, damage * 0.45, allow_procs=False)
                    prev_pos = victim.pos.copy()
        if target.hp <= 0:
            if target is self.boss:
                self.heal_on_kill()
                self.burst(target.pos, target.color, 75, 1.8)
                total = target.definition["xp"]
                for index in range(36):
                    self.drop_xp(max(1,total//36+int(index<total%36)), target.pos+Vec(30+index%5*13,0).rotate(index*137.5))
                for enemy in list(self.enemies):
                    if enemy.hp > 0:
                        enemy.hp = 0
                        enemy.fragment = True
                        self.destroy_enemy(enemy)
                self.hostile_bullets.clear()
                self.danger_zones.clear()
                self.audio.play("explosion")
                self.finish_level()
            else:
                self.destroy_enemy(target)

    def area_damage(self, position, damage, radius, exclude=None):
        self.combat_rings.append([Vec(position), radius, .3, SHIPS[self.ship_id]["color"]])
        targets = self.targets(include_props=True) + self.arena.crates_near(position, radius + 100)
        if self.space_devices:
            targets += self.space_devices.nearby(position, radius + 100, only_hittable=True)
        if getattr(self, "sector_mission", None):
            targets += self.sector_mission.live_anchors()
        from game.systems.sector_features import live_landmark_vaults
        targets += live_landmark_vaults(self.arena, position, radius + 140)
        seen=set()
        for target in targets:
            if id(target) in seen:continue
            seen.add(id(target))
            if target is not exclude and (target.pos - position).length_squared() < (radius + target.radius) ** 2:
                self.damage_target(target, damage)

    def laser_path(self, direction, origin=None, distance=None):
        origin = self.player if origin is None else Vec(origin)
        distance = SHIPS[self.ship_id]["range"] if distance is None else distance
        for length in range(24, int(distance) + 1, 12):
            if self.arena.blocked(origin + direction * length, 3):
                distance = length
                break
        return origin + direction * distance

    def prism_strength(self):
        return max(.10, 1 - .90 * self.prism_heat / 20)

    def prism_width(self):
        return max(4, round(SHIPS["prism"]["beam_width"] * (1 - self.prism_heat / 20) + 4 * self.prism_heat / 20))

    def update_prism(self, dt, pressed):
        if self.cheat_enabled and self.god_mode:
            self.prism_heat = self.prism_lock = self.prism_idle = self.prism_cool_delay = 0.0
            return bool(pressed)
        # Overheat recovery: 2.0s lock + 2.0 heat/s cooling (12.0s total = 2x normal recovery).
        if self.prism_lock > 0:
            wait = min(dt, self.prism_lock)
            self.prism_lock = max(0.0, self.prism_lock - dt)
            self.prism_heat = max(0.0, self.prism_heat - 2.0 * (dt - wait))
            return False
        # After a full overheat it cannot fire again until the reservoir is cool.
        if self.prism_heat >= 20 - .000001:
            self.prism_idle = 1.0
        if self.prism_idle > 0:
            self.prism_heat = max(0.0, self.prism_heat - 2.0 * dt)
            if self.prism_heat <= .000001:
                self.prism_heat = 0.0
                self.prism_idle = 0.0
                self.prism_cool_delay = 0.0
            return False
        if not pressed:
            # Must stop firing for at least 1.0s before normal cooling (4.0 heat/s) begins.
            delay = getattr(self, "prism_cool_delay", 0.0)
            if delay > 0.0:
                wait = min(dt, delay)
                self.prism_cool_delay = max(0.0, delay - dt)
                cool_dt = dt - wait
            else:
                cool_dt = dt
            if cool_dt > 0.0:
                self.prism_heat = max(0.0, self.prism_heat - 4.0 * cool_dt)
            return False
        self.prism_idle = 0.0
        self.prism_cool_delay = 1.0
        self.prism_heat = min(20.0, self.prism_heat + 2.0 * dt)
        if self.prism_heat >= 20 - .000001:
            self.prism_heat = 20.0
            self.prism_lock = 2.0
            self.prism_idle = 1.0
            self.prism_cool_delay = 0.0
            self.audio.play("error")
            return False
        return True

    def fire_charged(self):
        ship = SHIPS[self.ship_id]
        fraction = min(1, self.charge_time / ship["charge_max"])
        bullet = Bullet(self.player + self.aim_direction() * 35, self.aim_direction(), ship, "charged")
        bullet.damage = self.weapon_damage() * (1 + ship["charge_bonus"] / ship["damage"] * fraction ** 1.25)
        bullet.radius = 18 + round(36 * fraction)
        bullet.blast_radius = 100 + round(210 * fraction)
        bullet.vel *= 1.35
        bullet.pierce = 0
        bullet.source = self.ship_id
        self.bullets.append(bullet)
        self.shot_timer = self.weapon_delay()
        self.charge_time = 0.0
        self.audio.weapon(self.ship_id)
        self.emit_fleet_fx("muzzle",self.player+self.aim_direction()*35,self.aim_direction(),scale=1.8)
        self.burst(self.player, ship["color"], 15, .65)

    def update_weapons(self, dt, pressed=None):
        if getattr(self, "jam_time", 0) > 0 and not self.at_station:
            self.firing = False
            self.audio.set_laser(False)
            return
        ship = SHIPS[self.ship_id]
        if pressed is None:
            blocked = self.card_panels.blocks_fire()
            pressed = pygame.mouse.get_pressed()[0] and not blocked
            if blocked:
                # UI interaction cancels charge; it must never release a rail shot/dash.
                self.charge_time = 0
                self.burst_remaining = 0
        if self.at_station and self.docked:
            pressed = False
            self.charge_time = 0
            self.burst_remaining = 0
        laser_active = self.update_prism(dt, bool(pressed and ship["mode"] == "laser"))
        self.firing = bool(pressed or self.burst_remaining > 0)
        if ship["mode"] == "laser":
            self.firing = laser_active
        self.beam_end = None
        mode = ship["mode"]
        if self.burst_remaining:
            if self.burst_ship != self.ship_id:
                self.burst_remaining = 0
            else:
                self.burst_timer -= dt
                if self.burst_timer <= 0:
                    self.emit_volley(self.burst_direction)
                    self.burst_remaining -= 1
                    self.burst_timer += ship.get("burst_interval", .09)
        self.audio.set_laser(mode == "laser" and laser_active and self.mode in ("playing", "rest"))
        if mode == "dash" and (self.dash_cooldown > 0 or self.dash_remaining > 0):
            self.charge_time = 0
            if pressed:
                self.fire_thrust()
        elif mode in ("charge", "dash"):
            ready = self.dash_cooldown <= 0 if mode == "dash" else self.shot_timer <= 0
            if pressed and ready:
                rate = self.aegis_rate_scale() if mode == "dash" else 1
                self.charge_time = min(ship["charge_max"], self.charge_time + dt * ship.get("charge_rate",1) / rate)
            elif not pressed and self.charge_time > 0:
                if mode == "dash":
                    self.fire_dash()
                else:
                    self.fire_charged()
        elif mode == "laser" and laser_active:
            direction = self.aim_direction()
            self.beam_end = self.laser_path(direction)
            if self.shot_timer <= 0:
                length = (self.beam_end - self.player).length()
                for target in self.targets(include_props=True):
                    offset = target.pos - self.player
                    projected = offset.dot(direction)
                    if 0 < projected <= length and (offset - direction * projected).length_squared() < (target.radius + self.prism_width() / 2) ** 2:
                        self.damage_target(target, self.weapon_damage() * self.prism_strength())
                self.shot_timer = self.weapon_delay()
        elif mode == "fan":
            if pressed:
                self.fan_hold = min(ship["fan_charge"], self.fan_hold + dt)
                if self.shot_timer <= 0:
                    reach, half_angle = self.fan_geometry()
                    direction = self.aim_direction()
                    bank_hits = 0
                    for target in list(self.targets(include_props=True)):
                        offset = target.pos - self.player
                        if offset.length_squared() < (reach + target.radius) ** 2:
                            if not offset.length_squared() or offset.normalize().dot(direction) >= math.cos(half_angle):
                                bank_hits += int(isinstance(target,(Enemy,Boss)) and target.hp>0)
                                self.damage_target(target, self.weapon_damage())
                    if bank_hits:
                        total=self.extra["reaper_hits"]+bank_hits
                        hits_per_level=2 if getattr(self,"reaper_demon_time",0)>0 else ship["blood_hits_per_level"]
                        self.extra["reaper_hits"]=total%hits_per_level
                        self.extra["reaper_bank"]=min(ship["blood_levels"]*ship["blood_step"],
                            self.extra["reaper_bank"]+ship["blood_step"]*(total//hits_per_level))
                    self.fan_flash = .16
                    self.shot_timer = self.weapon_delay()
                    self.audio.weapon(self.ship_id,"blade")
                    self.emit_fleet_fx("slash",self.player,self.aim_direction(),scale=1+self.fan_hold)
            else:
                if self.extra["reaper_bank"] > 0:
                    bank=self.extra["reaper_bank"]
                    self.blood_recall=1.0
                    self.blood_recall_amount=bank
                    self.heal_feedback(self.reaper_heal_amount(bank))
                    self.extra["reaper_bank"] = 0.0
                    self.burst(self.player,(255,110,170),16,.6)
                    self.audio.play("heal")
                self.fan_hold = self.fan_flash = 0.0
        elif mode == "melee":
            if pressed and self.shot_timer <= 0:
                targets = [target for target in self.targets(include_props=True)
                           if (target.pos - self.player).length_squared() < (ship["melee_range"] + target.radius) ** 2]
                if targets:
                    self.combat_rings.append([self.player.copy(), ship["melee_range"], .22, ship["color"]])
                    for target in targets:
                        self.damage_target(target, self.weapon_damage())
                    self.shot_timer = self.weapon_delay()
                    self.audio.weapon(self.ship_id)
                    self.emit_fleet_fx("ring",self.player,self.player_facing(),scale=1.4)
        elif mode == "pulse_laser" and pressed and self.shot_timer<=0:
            self.fire_titan_beam()
        elif mode == "projectile" and pressed and self.shot_timer <= 0 and not self.burst_remaining:
            self.shoot()
        self.missile_timer = max(0.0, self.missile_timer - dt)
        if ship["missiles"] and getattr(self, "titan_missiles_left", 4) <= 0 and self.missile_timer <= 0.0:
            self.titan_missiles_left = 4

        self.audio.charge(self.ship_id,self.charge_time/max(.01,ship.get("charge_max",1)),
                          mode in ("charge","dash") and self.charge_time>0 and pressed)

    def offer_evolution(self):
        # Evolution is offered once at a ten-level milestone, never on every frame.
        return

    def update(self, dt):
        self.audio.update()
        if self.update_frozen_scene(dt):
            return
        if self.mode == "retreat":
            if self.retreat_sequence.update(max(0, dt), self):
                self.complete_retreat()
            return
        self.menu_time += min(dt, .1)
        self.save_toast_timer = max(0, self.save_toast_timer - min(dt, .1))
        if self.mode not in ("playing", "rest"):
            return
        self.introduce_ship(self.ship_id)
        if not self.in_trial:
            self.present_intro()
        if self.mode == "introduction":
            return
        self.phase_notice = max(0, self.phase_notice - min(dt, .1))
        self.intel_timer = max(0, self.intel_timer - min(dt, .1))
        if self.mode == "playing" and self.level < progression.MAX_LEVEL and self.xp >= self.xp_needed:
            self.add_xp(0, self.player)
            if self.mode != "playing":
                return
        remaining = min(dt, .1) * self.settings["game_speed"]
        while remaining > 0 and self.mode in ("playing", "rest"):
            step = min(remaining, 1 / 120)
            self.update_scene_fade(step)
            if self.mode == "rest":
                self.update_rest(step)
            else:
                self.update_step(step)
            self.update_expansion(step)
            self.update_visual_heading(step)
            remaining -= step
        if not self.in_trial:
            self.present_intro()

    def update_step(self, dt):
        self.combat_dt = dt
        for kind in self.buffs:
            self.buffs[kind] = max(0.0, self.buffs[kind] - dt)
            if self.buffs[kind] <= 0.0:
                self.buff_tiers[kind] = 0
        self.dash_contact_frame = False
        self.shake_timer = max(0, self.shake_timer - dt)
        self.fan_flash = max(0, self.fan_flash - dt)
        self.thrust_flash = max(0, self.thrust_flash - dt)
        self.tick_dash_cooldown(dt)
        if self.cheat_enabled and self.god_mode:
            self.health = self.max_health
            self.armor = float(self.armor_value())
            self.energy = float(self.energy_capacity())
            self.energy_lock = False
            self.heavy_cooldown = 0.0
            self.boost_cd = 0.0
            if self.dash_remaining <= 0:
                self.dash_cooldown = 0.0
        else:
            regen = self.hp_regen()
            self.health = min(self.max_health, self.health + regen * dt)

        self.elapsed += dt
        self.stage_timer += dt
        self.level_banner = max(0, self.level_banner - dt)
        self.shot_timer = max(0, self.shot_timer - dt)
        update_heavy_fx(self, dt)
        self.invincible = max(0, self.invincible - dt)
        self.arena.update(self.elapsed, self.player, motion_age=self.stage_timer)
        self.arena.ensure(self.player, self.world_view_size())

        if self.max_shield and self.shield < self.max_shield:
            self.shield_charge += dt
            recharge = self.stat_override("shield_recharge",SHIPS[self.ship_id].get("shield_recharge", 9.0))
            if self.shield_charge >= recharge:
                self.shield += 1
                self.shield_charge = 0.0
                self.burst(self.player, BLUE, 22, 0.8)
                self.audio.play("shield")

        keys = pygame.key.get_pressed()
        movement = self.read_movement_input(keys)
        self.move_expedition_player(dt, movement, self.is_nitro_held(keys))

        self.arena.ensure(self.player, self.world_view_size())
        self.update_pickups(dt)
        self.update_xp_gems(dt)
        if self.mode != "playing":
            return
        if self.stage_cleared:
            self.clear_banner = max(0, self.clear_banner - dt)
            # The live clear banner stays visible, then the old scene fades out.
            self.scene_fading_in = False
            self.scene_fade = 255 * max(0, 1 - self.clear_banner / .35)
            self.update_clear_flight(dt)
            if self.clear_banner <= 0:
                if self.stage_index == len(LEVELS) - 1:
                    if not self.settle_run(keep=True):
                        self.clear_banner = 1.0
                        self.save_toast = "CARGO SAVE FAILED: RETRYING"
                        self.save_toast_timer = 3
                        return
                    self.change_mode("victory")
                    self.terminal_save("victory")
                elif self.completed_levels % 5 == 0:
                    self.enter_rest()
                else:
                    self.advance_level()
            return
        if self.space_devices:
            self.space_devices.update(dt, self)
            if self.mode != "playing":
                return
        if not self.in_trial:
            self.environment.update(dt, self)
            from game.systems.sector_features import update_landmarks
            update_landmarks(self, dt)
            if getattr(self, "sector_mission", None):
                self.sector_mission.update(self, dt)
                if self.mode != "playing" or self.stage_cleared:
                    return
        self.update_support(dt)
        self.update_weapons(dt)
        if self.mode != "playing":
            return

        self.update_encounter(dt)
        if self.mode != "playing":
            return

        if self.boss is not None and self.boss.hp > 0:
            self.boss.update(dt, self)

        for bullet in self.bullets:
            self.advance_projectile(bullet, dt, self.targets() if bullet.homing else ())
        self.bullets = [bullet for bullet in self.bullets if bullet.life > 0]

        for enemy in self.enemies:
            if enemy.hp > 0 or getattr(enemy, "dummy", False):
                enemy.update(dt, self.player, self)
        self.enemies = [enemy for enemy in self.enemies if enemy.hp > 0 or getattr(enemy, "dummy", False)]
        if not self.in_trial:
            self.recall_distant_enemies()

        for hostile in self.hostile_bullets:
            hostile.update(dt, self.arena)
            if hostile.life > 0 and self.space_devices:
                for tur in self.space_devices.active_turrets(hostile.pos, hostile.radius + 26):
                    if (tur.pos - hostile.pos).length_squared() < (tur.radius + hostile.radius) ** 2:
                        self.space_devices.damage_turret(self, tur, hostile.damage)
                        hostile.life = 0
                        break
            if hostile.life > 0:
                for crate in self.arena.crates_near(hostile.pos, hostile.radius + 35):
                    if (crate.pos - hostile.pos).length_squared() < (crate.radius + hostile.radius) ** 2:
                        self.damage_target(crate, hostile.damage)
                        hostile.life = 0
                        break
        self.hostile_bullets = [hostile for hostile in self.hostile_bullets if hostile.life > 0
                                and (hostile.pos - self.player).length_squared() < 1600 ** 2]
        for zone in self.danger_zones:
            zone.age += dt
        self.danger_zones = [zone for zone in self.danger_zones if zone.alive]

        collision_targets = list(self.enemies) + ([self.rift_cache] if self.rift_cache is not None and self.rift_cache.age >= 2 else []) + self.arena.crates_near(self.player, max(1100, Vec(self.world_view_size()).length() / 2 + 100))
        if self.space_devices:
            collision_targets += self.space_devices.nearby(self.player, 1100, only_hittable=True)
        from game.systems.sector_features import RiftAnchor, LandmarkVault, live_landmark_vaults
        if getattr(self, "sector_mission", None):
            collision_targets += self.sector_mission.live_anchors()
        collision_targets += live_landmark_vaults(self.arena, self.player, 1100)
        for bullet in self.bullets:
            if bullet.life <= 0:
                continue
            if (self.boss is not None and self.boss.hp > 0
                    and (bullet.pos - self.boss.pos).length_squared() <= (bullet.radius + self.boss.radius) ** 2):
                bullet.life = 0
                self.burst(bullet.pos, self.boss.color, 3, 0.6)
                self.projectile_hit(self.boss, bullet)
                if self.mode != "playing":
                    return
                if bullet.blast_radius and bullet.source!="nova":
                    self.area_damage(bullet.pos, bullet.damage * .65, bullet.blast_radius, exclude=self.boss)
                continue
            for enemy in collision_targets:
                enemy_id = id(enemy)
                is_prop = isinstance(enemy, (SupplyCrate, SpaceDevice, RiftAnchor, LandmarkVault))
                if enemy.hp <= 0 or (enemy.key in bullet.prop_hits if is_prop else enemy_id in bullet.hit_ids):
                    continue
                if (bullet.pos - enemy.pos).length_squared() <= (bullet.radius + enemy.radius) ** 2:
                    if is_prop:
                        bullet.prop_hits.add(enemy.key)
                    else:
                        bullet.hit_ids.add(enemy_id)
                    self.burst(bullet.pos, enemy.color, 5, 0.55)
                    self.projectile_hit(enemy, bullet)
                    if bullet.blast_radius and bullet.source!="nova":
                        self.area_damage(bullet.pos, bullet.damage * .65, bullet.blast_radius, exclude=enemy)
                    if bullet.pierce > 0:
                        bullet.pierce -= 1
                    else:
                        bullet.life = 0
                        break

        self.bullets = [bullet for bullet in self.bullets if bullet.life > 0]
        self.enemies = [enemy for enemy in self.enemies if enemy.hp > 0]

        # A level-up selection pauses before enemies can inflict damage.
        if self.mode != "playing":
            return

        if self.invincible <= 0 and not self.is_invulnerable:
            for enemy in self.enemies:
                if (self.player - enemy.pos).length_squared() < (self.player_radius + enemy.radius - 3) ** 2:
                    self.hurt_player(ENEMY_TYPES[enemy.kind]["damage"] * (1 + self.stage_index * .013) * (1.5 if enemy.elite else 1), contact=True)
                    away = enemy.pos - self.player
                    if away.length_squared() > 0:
                        enemy.pos += away.normalize() * 45
                    break

        for hostile in self.hostile_bullets:
            if (hostile.pos - self.player).length_squared() < (hostile.radius + self.player_radius) ** 2:
                if self.hurt_player(hostile.damage) and hostile.status == "radiation":
                    self.environment.radiate(self)
                hostile.life = 0
        if (self.boss is not None and self.boss.hp > 0
                and (self.boss.pos - self.player).length_squared() < (self.boss.radius + self.player_radius) ** 2):
            self.hurt_player(35 * (1 + self.stage_index * .025), contact=True)
        self.player_fire_contact_cd = max(0.0, getattr(self, "player_fire_contact_cd", 0.0) - dt)
        in_fire_hazard = False
        if self.arena.dangerous(self.player, self.player_radius, self.stage_timer):
            self.hurt_player()
            if self.stage.chapter in (1, 3):
                in_fire_hazard = True
        hit_zones = [zone for zone in self.danger_zones if zone.hits(self.player, self.player_radius)]
        if hit_zones:
            self.hurt_player(max(z.damage for z in hit_zones) * (1 + self.stage_index * .008))
            if any(z.kind == "heat" or (self.stage.chapter == 3 and z.kind in ("blast", "shockwave")) for z in hit_zones):
                in_fire_hazard = True
        if in_fire_hazard:
            if self.player_fire_contact_cd <= 0.0:
                from game.systems.status_effects import apply_player_burn
                if apply_player_burn(self, 2.0):
                    self.player_fire_contact_cd = 0.65
            elif getattr(self, "player_burn_time", 0.0) > 0.0:
                # Keep at least 2.0s of burn ready while standing inside fire so leaving always burns outside.
                self.player_burn_time = max(self.player_burn_time, 2.0)
        from game.systems.status_effects import update_player_burn
        update_player_burn(self, dt)
        if self.mode != "playing":
            return

        pickup_r = self.pickup_radius()
        for medkit in self.medkits:
            medkit.update(dt, self.player, pickup_r)
            if (medkit.pos - self.player).length_squared() < 28 ** 2:
                self.health = min(self.max_health, self.health + 25)
                self.burst(medkit.pos, GREEN, 20)
                self.audio.play("heal")
                medkit.life = 0
        self.medkits = [medkit for medkit in self.medkits if medkit.life > 0
                        and (medkit.pos - self.player).length_squared() < 1500 ** 2]

        self.shock_arcs = [(a, b, life - dt) for a, b, life in self.shock_arcs[-48:] if life > dt]
        for blast in self.nova_blasts:
            blast.update(dt)
        self.nova_blasts = [blast for blast in self.nova_blasts if blast.life > 0]
        for particle in self.particles:
            particle.update(dt)
        self.particles = [particle for particle in self.particles if particle.life > 0]
        for floater in self.floaters:
            floater.update(dt)
        self.floaters = [floater for floater in self.floaters if floater.life > 0]
        for ring in self.combat_rings:
            ring[2] -= dt
        self.combat_rings = [ring for ring in self.combat_rings[-60:] if ring[2] > 0]
        if len(self.hostile_bullets) > 450:
            self.hostile_bullets = self.hostile_bullets[-450:]
        if len(self.bullets) > 950:
            self.bullets = self.bullets[-950:]
        if len(self.particles) > 550:
            self.particles = self.particles[-550:]

    def background(self, surface):
        self.arena.draw(surface, self.elapsed, self.camera, self.stage_timer)

    def draw_ship(self, surface, center, ship_id, angle, scale=1.0, show_glow=True):
        render_ship(surface, center, ship_id, angle, scale, self.elapsed + self.menu_time, show_glow)

    def player_facing(self):
        if self.boost_left > 0:
            return self.boost_direction
        if self.dash_remaining > 0:
            return self.dash_direction
        if self.firing and self.mode in ("playing", "rest") and not self.card_panels.blocks_fire():
            return self.aim_direction()
        return self.visual_heading

    def begin_scene_fade(self):
        # The new world is built under black, then revealed without pausing flight.
        self.scene_fade = 255.0
        self.scene_fade_hold = .10
        self.scene_fading_in = True

    def update_scene_fade(self, dt):
        if not self.scene_fading_in:
            return
        held = min(dt, self.scene_fade_hold)
        self.scene_fade_hold -= held
        self.scene_fade = max(0.0, self.scene_fade - (dt - held) * (255 / .42))
        if self.scene_fade <= 0:
            self.scene_fading_in = False

    def draw_player(self, surface):
        ship = SHIPS[self.ship_id]
        center = self.player - self.camera
        forward = self.player_facing()
        angle = math.atan2(forward.y, forward.x)
        if self.at_station and self.docked:
            if self.dock_anim > 0:
                self.draw_ship(surface, center, self.ship_id, -math.pi / 2,
                               scale=.18 + .82 * self.dock_anim / .7, show_glow=False)
            return
        if self.beam_end is not None:
            end = self.beam_end - self.camera
            beam_width = self.prism_width()
            pygame.draw.line(surface, tuple(c // 3 for c in ship["color"]), center, end, beam_width + 12)
            pygame.draw.line(surface, ship["color"], center, end, beam_width)
            pygame.draw.line(surface, WHITE, center, end, max(3, beam_width // 3))
        if ship["mode"] == "melee":
            pygame.draw.circle(surface, tuple(c // 3 for c in ship["color"]), center, ship["melee_range"], 1)
        if ship["mode"] == "fan" and self.fan_hold > 0:
            reach, half_angle = self.fan_geometry()
            if half_angle >= math.pi - 0.01:
                fan = pygame.Surface((math.ceil(reach * 2 + 6), math.ceil(reach * 2 + 6)), pygame.SRCALPHA)
                fc = (round(reach + 3), round(reach + 3))
                pygame.draw.circle(fan, (255, 58, 96, 54 if self.fan_flash else 28), fc, round(reach))
                pygame.draw.circle(fan, (255, 92, 128, 220), fc, round(reach), 4 if self.fan_flash else 2)
                surface.blit(fan, center - Vec(reach + 3, reach + 3))
            else:
                attack_angle = math.atan2(self.aim_direction().y, self.aim_direction().x)
                rect = pygame.Rect(center.x - reach, center.y - reach, reach * 2, reach * 2)
                pygame.draw.arc(surface, ship["color"], rect, -attack_angle - half_angle,
                                -attack_angle + half_angle, 4 if self.fan_flash else 2)
                extent = math.degrees(half_angle)
                points = [Vec(reach + 2, reach + 2)]
                points += [points[0] + Vec(reach, 0).rotate(math.degrees(attack_angle) - extent + index * extent * 2 / 32)
                           for index in range(33)]
                fan = pygame.Surface((math.ceil(reach * 2 + 4), math.ceil(reach * 2 + 4)), pygame.SRCALPHA)
                pygame.draw.polygon(fan, (*ship["color"], 45 if self.fan_flash else 22), points)
                surface.blit(fan, center - Vec(reach + 2, reach + 2))
        if self.cloak_time > 0 or getattr(self, "in_stealth_nebula", False):
            pygame.draw.circle(surface, GREEN if getattr(self, "in_stealth_nebula", False) else PURPLE, center, self.player_radius + 21, 2)
        if getattr(self, "slipstream_time", 0) > 0:
            draw_exhaust(surface, center, forward, (78, 245, 255), rear=20, lateral=12, length=72, width=5)
            pygame.draw.circle(surface, (78, 245, 255), center, self.player_radius + 14, 2)
        if self.nitro or self.boost_left > 0:
            length = 75 if self.boost_left > 0 else 48
            draw_exhaust(surface, center, forward, (80, 191, 255),
                         rear=20, lateral=10, length=length, width=5)
        if self.charge_time:
            fraction = self.charge_time / ship["charge_max"]
            if ship["mode"] == "charge":
                orb = center + self.aim_direction() * 39
                radius = 18 + round(fraction * 36)
                glow(surface, orb, ship["color"], radius + 8, 55 + round(fraction * 45))
                pygame.draw.circle(surface, ship["color"], orb, radius)
                pygame.draw.circle(surface, (255, 216, 112), orb, round(radius * .8))
                pygame.draw.circle(surface, WHITE, orb, round(radius * .53))
                pygame.draw.circle(surface, GOLD, orb, radius + 5 + round(2 * math.sin(self.elapsed * 17)), 2)
            elif ship["mode"] == "dash":
                end = center + self.aim_direction() * (120 + 420 * fraction)
                pygame.draw.line(surface, BLUE, center, end, 2)
                pygame.draw.circle(surface, WHITE, end, 6, 1)
            pygame.draw.arc(surface, GOLD, (center.x - 42, center.y - 42, 84, 84),
                            -math.pi / 2, -math.pi / 2 + max(.01, fraction * math.tau), 4)
            text(surface, f"CHARGE {fraction:.0%}", FONT_TINY, GOLD, center=(center.x, center.y + 62))
        if ship["mode"] == "dash":
            radius = self.player_radius + 25
            ring = pygame.Rect(center.x - radius, center.y - radius, radius * 2, radius * 2)
            pygame.draw.circle(surface, (35, 53, 77), center, radius, 2)
            remaining = max(0, self.dash_cooldown - self.dash_remaining)
            progress = max(0, min(1, 1 - remaining / 2))
            if progress > 0:
                pygame.draw.arc(surface, BLUE if remaining > 0 else CYAN, ring,
                                -math.pi / 2, -math.pi / 2 + max(.01, progress * math.tau), 4)
            if self.thrust_flash > 0:
                direction = self.thrust_direction
                side = direction.rotate(90)
                tip = center + direction * ship["thrust_range"]
                base = center + direction * 23
                pygame.draw.polygon(surface, ship["color"], [base + side * 10, tip, base - side * 10], 2)
                pygame.draw.line(surface, WHITE, base, tip, 3)
        self.fleet_visuals.hull(surface,center,forward)
        draw_reaper_demon_aura(self, surface, center, angle)
        if self.invincible <= 0 or int(self.elapsed * 12) % 2 == 0:
            hull_scale = 1.18 if self.ship_id == "reaper" and getattr(self, "reaper_demon_time", 0) > 0 else 1.0
            self.draw_ship(surface, center, self.ship_id, angle, scale=hull_scale)
        self.draw_passive(surface, center)
        if self.invincible > 0 and int(self.elapsed * 13) % 2:
            pygame.draw.circle(surface, WHITE, center, self.player_radius + 6, 1)
        if self.is_invulnerable:
            pygame.draw.circle(surface, GOLD, center, self.player_radius + 8, 2)
        if self.buffs["invulnerable"] > 0:
            radius = self.player_radius + 19
            pygame.draw.arc(surface, WHITE, (center.x - radius, center.y - radius, radius * 2, radius * 2),
                            self.elapsed * 5, self.elapsed * 5 + 2.5, 3)
        if self.shield:
            pygame.draw.circle(surface, BLUE, center, self.player_radius + 11, 2)
        if self.invincible > 0:
            pygame.draw.circle(surface, BLUE, center, self.player_radius + 13, 1)
        if getattr(self, "player_burn_time", 0.0) > 0:
            from game.rendering.effects import draw_burn
            draw_burn(surface, center, self.player_radius, self.player_burn_time, getattr(self, "player_burn_stacks", 0), self.elapsed)
        if self.perks.get("magnet", 0) > 0 and not self.at_station:
            pulling_any = (any(getattr(g, "pulling", False) for g in self.xp_gems)
                           or any(getattr(p, "pulling", False) for p in self.pickups)
                           or any(getattr(l, "pulling", False) for l in self.world_loot))
            if pulling_any:
                pulse_r = round(self.player_radius + 22 + 12 * (1.0 - (self.elapsed * 2.2) % 1.0))
                pygame.draw.circle(surface, (115, 225, 255), center, pulse_r, 1)

    def draw_edge_warnings(self, surface, camera):
        if self.in_trial or self.mode not in ("playing", "rest"):
            return
        width, height = surface.get_size()
        view_w, view_h = self.world_view_size()
        screen_rect = pygame.Rect(0, 0, view_w, view_h)
        center = Vec(width / 2, height / 2)
        pulse = 0.65 + 0.35 * math.sin(self.elapsed * 10)

        def draw_edge_marker(world_pos, size=7, label_text=None, urgent=False):
            rel_view = Vec(world_pos) - camera
            if screen_rect.collidepoint(rel_view):
                return
            delta = rel_view - Vec(view_w / 2, view_h / 2)
            dist = delta.length()
            if dist < 1e-6:
                return
            margin = 24 if label_text else 15
            half_w = max(16, width / 2 - margin)
            half_h = max(16, height / 2 - margin)
            t = min(
                (half_w / abs(delta.x)) if abs(delta.x) > 1e-6 else 1e9,
                (half_h / abs(delta.y)) if abs(delta.y) > 1e-6 else 1e9,
            )
            edge = center + delta * t
            direction = delta / dist
            blink = urgent and int(self.elapsed * 9) % 2 == 1
            color = (255, 130, 140) if blink else (255, 58, 76)
            proximity = max(0.55, min(1.0, 1.25 - dist / 1800))
            glow_radius = round((size + 6) * (0.85 + 0.3 * pulse))
            glow(surface, edge, (255, 45, 65), glow_radius, round((120 if urgent else 85) * proximity))
            tip = edge + direction * size
            back = edge - direction * (size * 0.72)
            side = direction.rotate(90) * (size * 0.75)
            pygame.draw.polygon(surface, color, [tip, back + side, back - side])
            pygame.draw.polygon(surface, (255, 225, 230), [tip, back + side, back - side], 1)
            if label_text:
                text_pos = edge - direction * (size + 18)
                text_pos.x = max(36, min(width - 36, text_pos.x))
                text_pos.y = max(18, min(height - 18, text_pos.y))
                text(surface, label_text, FONT_TINY, color, center=text_pos)

        if self.at_station:
            if getattr(self, "police_active", False):
                draw_edge_marker(self.police_pos, size=11, label_text="POLICE", urgent=True)
            return

        for enemy in self.enemies:
            if enemy.hp <= 0:
                continue
            is_mini = getattr(enemy, "miniboss", False)
            marker_size = 9 if (is_mini or getattr(enemy, "elite", False)) else 6
            draw_edge_marker(enemy.pos, size=marker_size, urgent=is_mini)
        if self.boss is not None and self.boss.hp > 0:
            draw_edge_marker(self.boss.pos, size=12, label_text="BOSS", urgent=True)

    def draw_hud(self, surface):
        width, height = surface.get_size()
        s = self.hud_scale_factor()
        f_tiny = hud_font(14, s)
        f_small = hud_font(17, s)
        f_med = hud_font(23, s)
        f_timer = hud_font(40, s)
        glitched = (not self.at_station and not self.in_trial
                    and getattr(getattr(self, "environment", None), "hud_glitched", False))
        g_rng = random.Random(int(self.elapsed * 22)) if glitched else None

        def scramble(raw):
            if not glitched:
                return raw
            glyphs = "0123456789#?@%$!&X"
            out = []
            for ch in str(raw):
                if ch.isdigit() and g_rng.random() < 0.72:
                    out.append(g_rng.choice(glyphs))
                elif ch.isalpha() and g_rng.random() < 0.28:
                    out.append(g_rng.choice("#?%X!"))
                else:
                    out.append(ch)
            return "".join(out)

        bar_x = round(20 * s)
        bar_w = round(300 * s)
        bar_h = max(14, round(18 * s))
        bar_step = round(24 * s)
        bar_rad = max(3, round(5 * s))

        def meter(y, value, maximum, color, label_txt):
            rect = pygame.Rect(bar_x, y, bar_w, bar_h)
            pygame.draw.rect(surface, (28, 41, 62), rect, border_radius=bar_rad)
            fill = rect.copy()
            ratio = max(0, min(1, value / max(1, maximum)))
            if glitched:
                ratio = max(0.05, min(1.0, ratio + g_rng.uniform(-0.35, 0.35)))
            fill.width = round(rect.width * ratio)
            if fill.width:
                pygame.draw.rect(surface, (55, 195, 118) if (glitched and g_rng.random() < 0.35) else color, fill, border_radius=bar_rad)
            pygame.draw.rect(surface, (110, 255, 170) if glitched else (75, 104, 131), rect, 1, border_radius=bar_rad)
            text(surface, scramble(label_txt), f_tiny, (175, 255, 200) if glitched else WHITE, center=rect.center)

        y0 = round(12 * s)
        meter(y0, self.health, self.max_health, (44, 139, 91) if self.health > self.max_health * .3 else (176, 38, 61),
              f"HP {math.ceil(self.health)}/{math.ceil(self.max_health)}")
        meter(y0 + bar_step, self.armor, self.armor_value(), (42, 94, 161),
              f"ARMOR {math.ceil(self.armor)}/{self.armor_value()} ({min(100, math.floor(self.armor))}% BLOCK)")
        meter(y0 + bar_step * 2, self.energy, self.energy_capacity(), (33, 118, 151),
              f"ENERGY {self.energy:.0f}/{self.energy_capacity():g}" + (" (RECHARGING)" if self.energy_lock else ""))

        if self.in_trial:
            ship = SHIPS[self.ship_id]
            dps = sum(d for t, d in self.trial_hits if self.elapsed - t <= 3.0) / 3.0
            badge = pygame.Rect(0, round(12 * s), round(300 * s), round(68 * s))
            badge.centerx = width // 2
            back = pygame.Surface(badge.size, pygame.SRCALPHA)
            back.fill((10, 24, 42, 200))
            surface.blit(back, badge.topleft)
            pygame.draw.rect(surface, CYAN, badge, 2, border_radius=8)
            text(surface, f"TRAINING RANGE: {ship['name']}", f_tiny, ship["color"], center=(badge.centerx, badge.y + round(18 * s)))
            text(surface, f"DPS: {dps:,.1f}", f_med, GOLD, center=(badge.centerx, badge.y + round(46 * s)))
            self.arena.draw_radar(surface, self.player, self, ui_scale=s)
            self.button(surface, self.settings_button, "ESC: SETTINGS", CYAN, small=True, screen_space=True, font=f_tiny)
            return
        ship = SHIPS[self.ship_id]
        right = width - round(22 * s)
        level_label = f"LEVEL: {self.level} (MAX)" if self.level >= progression.MAX_LEVEL else f"LEVEL: {self.level}"
        row_step = round(20 * s)
        top_r = round(10 * s)
        for idx, (lbl, color) in enumerate((
                (ship["name"], ship["color"]),
                (level_label, GOLD if self.level >= progression.MAX_LEVEL else CYAN),
                (f"SCORE: {self.score:,}", WHITE),
                (f"LIVES: {self.lives}/3", WHITE),
                (f"CREDITS: {self.wallet():,}", GOLD),
                (f"RUN: +{self.currency:,}", GOLD))):
            y = top_r + idx * row_step
            shown = scramble(lbl)
            col = (140, 255, 185) if (glitched and g_rng.random() < 0.45) else color
            jx = g_rng.randint(-4, 4) if glitched else 0
            image = f_small.render(shown, True, col)
            shadow = f_small.render(shown, True, (2, 7, 16))
            surface.blit(shadow, (right - image.get_width() + 1 + jx, y + 2))
            surface.blit(image, (right - image.get_width() + jx, y))
        if self.at_station:
            sec_y = top_r + 6 * row_step + round(5 * s)
            sec_lbl = scramble(f"REST STATION {self.completed_levels // 5}")
            image = f_tiny.render(sec_lbl, True, (150, 255, 188) if glitched else CYAN)
            surface.blit(f_tiny.render(sec_lbl, True, (2, 7, 16)), (right - image.get_width() + 1, sec_y + 2))
            surface.blit(image, (right - image.get_width(), sec_y))
            text(surface, "E: HANGAR, TRADE OR DEPART SOUTH", f_tiny, GOLD,
                 center=(width // 2, height - round(112 * s)))
        self.arena.draw_radar(surface, self.player, self, ui_scale=s)
        # Thin full-width horizontal XP progress bar flush along the bottom edge (no text).
        xp_h = max(5, round(7 * s))
        xp_bar = pygame.Rect(0, height - xp_h, width, xp_h)
        pygame.draw.rect(surface, (18, 26, 40), xp_bar)
        xp_ratio = 1.0 if self.level >= progression.MAX_LEVEL else max(0.0, min(1.0, self.xp / max(1, self.xp_needed)))
        if glitched:
            xp_ratio = g_rng.uniform(0.1, 0.95)
        xp_fill_w = round(width * xp_ratio)
        if xp_fill_w > 0:
            pygame.draw.rect(surface, (120, 255, 175) if glitched else (232, 182, 54), (0, height - xp_h, xp_fill_w, xp_h))
            pygame.draw.line(surface, (255, 232, 132), (0, height - xp_h), (xp_fill_w - 1, height - xp_h), 1)
        if self.stage.bonus and not self.at_station and not self.stage_cleared:
            remaining_time = max(0.0, self.stage.duration - self.stage_timer)
            seconds = max(0, math.ceil(remaining_time))
            urgent = seconds <= 10
            accent = RED if (urgent and int(self.elapsed * 6) % 2 == 0) else GOLD
            panel = pygame.Rect(0, round(12 * s), round(184 * s), round(78 * s))
            panel.centerx = width // 2
            backdrop = pygame.Surface(panel.size, pygame.SRCALPHA)
            backdrop.fill((28, 20, 8, 195))
            surface.blit(backdrop, panel.topleft)
            pygame.draw.rect(surface, accent, panel, 2, border_radius=8)
            text(surface, "GOLDEN SALVAGE", f_tiny, GOLD, center=(panel.centerx, panel.y + round(15 * s)))
            text(surface, f"{seconds:02d}s", f_timer, accent, center=(panel.centerx, panel.y + round(45 * s)))
            bar = pygame.Rect(panel.x + round(14 * s), panel.bottom - round(12 * s), panel.width - round(28 * s), max(3, round(5 * s)))
            pygame.draw.rect(surface, (62, 48, 22), bar, border_radius=3)
            fill = bar.copy()
            fill.width = max(0, round(bar.width * min(1.0, remaining_time / max(1.0, self.stage.duration))))
            if fill.width:
                pygame.draw.rect(surface, accent, fill, border_radius=3)
        shield_x = bar_x + bar_w + round(25 * s)
        shield_step = round(19 * s)
        shield_r = max(4, round(6 * s))
        for index in range(self.max_shield):
            pygame.draw.circle(surface, BLUE if index < self.shield else (43, 55, 75),
                               (shield_x + index * shield_step, y0 + bar_h // 2), shield_r, 2)
        if self.cheat_unlocked:
            cw = round(178 * s)
            ch = max(21, round(25 * s))
            sb = self.settings_button
            cr = pygame.Rect(sb.x - cw - round(12 * s), sb.y, cw, ch)
            pygame.draw.rect(surface, (92, 76, 30), cr, 1, border_radius=5)
            text(surface, "H: CHEAT CONTROL", f_tiny, GOLD, center=cr.center)
        self.button(surface, self.settings_button, "ESC: SETTINGS", CYAN, small=True, screen_space=True, font=f_tiny)
        if self.boss is not None and self.boss.hp > 0 and not self.at_station:
            boss = self.boss
            rect = pygame.Rect(0, round(151 * s), min(width - 64, round(760 * s)), max(18, round(26 * s)))
            rect.centerx = width // 2
            text(surface, scramble(boss.name), f_small, RED if boss.phase2 else boss.color, center=(width // 2, rect.y - round(15 * s)))
            pygame.draw.rect(surface, (52, 26, 42), rect, border_radius=5)
            fill = rect.copy()
            fill.width = max(0, round(rect.width * boss.hp / boss.max_hp))
            if fill.width:
                pygame.draw.rect(surface, boss.color, fill, border_radius=5)
            pygame.draw.rect(surface, boss.color, rect, 2, border_radius=5)
            text(surface, scramble(SKILL_NAMES.get(boss.skill, "INCOMING")), f_tiny, GOLD, center=(width // 2, rect.bottom + round(15 * s)))
        if glitched:
            # Extra HUD static strips over top-left & top-right readouts for strong sensor interference.
            for _ in range(5):
                gx = g_rng.choice((bar_x, width - round(220 * s)))
                gy = g_rng.randint(8, round(165 * s))
                pygame.draw.rect(surface, (110, 255, 168), (gx, gy, g_rng.randint(40, round(180 * s)), 2))

    def draw_info_panel(self, surface):
        if self.info_panel == "inventory":
            self.draw_inventory(surface)
        else:
            if self.info_panel in ("help","character"):
                self.pilot_panels.draw_live(surface)
            else:
                self.card_panels.draw(surface)

    def draw_station_labels(self, surface):
        camera = self.camera
        if self.docked:
            full = self.health >= self.max_health and self.armor >= self.armor_value() and self.energy >= self.energy_capacity()
            status = ("ENTERING HANGAR..." if self.dock_anim else "FULLY CHARGED: READY TO UNDOCK" if full
                      else "IN HANGAR: RECHARGING")
            placard = pygame.Surface((580, 76), pygame.SRCALPHA)
            pygame.draw.rect(placard, (5, 16, 29, 222), placard.get_rect(), border_radius=10)
            pygame.draw.rect(placard, (60, 126, 123, 200), placard.get_rect(), 1, border_radius=10)
            surface.blit(placard, -camera + Vec(-290, 42))
            text(surface, status, FONT_MED, GREEN, center=-camera + Vec(0, 65))
            text(surface, "E: UNDOCK (HP +8, ARMOR +12, ENERGY +8 PER SEC)", FONT_TINY, WHITE,
                 center=-camera + Vec(0, 96))
        else:
            text(surface, "E: ENTER SERVICE HANGAR", FONT_TINY, GREEN,
                 center=RestWorld.ENTRANCE - camera + Vec(0, 75))
            if (self.player - RestWorld.ENTRANCE).length_squared() < 120 ** 2:
                text(surface, "E: DOCK AND RECHARGE", FONT_SMALL, WHITE,
                     center=RestWorld.ENTRANCE - camera + Vec(0, 99))
        for vendor in getattr(self.arena, "vendors", ()):
            pos = vendor["pos"]
            is_parts = vendor["kind"] == "parts"
            y_off = 83 if is_parts else 163
            text(surface, vendor["name"], FONT_SMALL, GOLD, center=pos - camera + Vec(0, y_off))
            if not self.docked and (self.player - pos).length_squared() < vendor["interact_r"] ** 2:
                prompt = "E: TRADE SHIP PARTS" if is_parts else "E: SERUMS & TRAPS"
                text(surface, prompt, FONT_TINY, WHITE, center=pos - camera + Vec(0, y_off + 21))
        text(surface, "FLY THROUGH OR E: NEXT SECTION", FONT_TINY, CYAN, center=RestWorld.GATE - camera + Vec(0, -54))

    def draw_station_shop(self, surface):
        self.draw_expanded_shop(surface)

    def button(self, surface, rect, label, color=CYAN, small=False, enabled=True, screen_space=False, font=None):
        hovered = enabled and rect.collidepoint(self.mouse_position() if screen_space else self.ui_mouse_position())
        pygame.draw.rect(surface, (30, 53, 76) if hovered else (19, 32, 53), rect, border_radius=7)
        pygame.draw.rect(surface, WHITE if hovered else color if enabled else (49, 62, 79),
                         rect, 2 if hovered else 1, border_radius=7)
        use_font = font if font is not None else (FONT_TINY if small else FONT_SMALL)
        text(surface, label, use_font,
             WHITE if hovered else color if enabled else (80, 96, 117), center=rect.center)

    def draw_buffs(self, surface):
        s = self.hud_scale_factor()
        f_tiny = hud_font(14, s)
        row = 0
        bw = round(186 * s)
        bh = max(22, round(29 * s))
        for kind, remaining in self.buffs.items():
            if remaining <= 0:
                continue
            tier = max(1, min(3, int(self.buff_tiers.get(kind, 1) or 1)))
            roman = TIER_ROMAN[tier]
            val, tier_dur = pickup_tier_stats(kind, tier)
            tag_map = {
                "damage": f"DMG {roman} x{val:.2f}",
                "invulnerable": f"SHIELD {roman}",
                "speed": f"SPD {roman} x{val:.2f}",
                "rapid": f"RATE {roman} x{val:.2f}",
                "crit_chance": f"CRIT {roman} +{int(val)}%",
                "crit_damage": f"CDMG {roman} +{int(val)}%",
            }
            rect = pygame.Rect(surface.get_width() - bw - round(18 * s), round(176 * s) + row * round(35 * s), bw, bh)
            color = PICKUPS[kind]["color"]
            pygame.draw.rect(surface, (7, 19, 33), rect, border_radius=5)
            pygame.draw.rect(surface, tuple(channel // 2 for channel in color), rect, 1, border_radius=5)
            text(surface, tag_map.get(kind, f"{kind.upper()} {roman}"), f_tiny, color, topleft=(rect.x + round(8 * s), rect.y + round(4 * s)))
            text(surface, f"{remaining:.1f}s", f_tiny, WHITE, topleft=(rect.right - round(43 * s), rect.y + round(4 * s)))
            bar_max = max(tier_dur, remaining) if remaining > tier_dur else max(1.0, tier_dur)
            pygame.draw.rect(surface, color, (rect.x + round(7 * s), rect.bottom - round(5 * s),
                                            (rect.width - round(14 * s)) * min(1.0, remaining / bar_max), 2))
            row += 1
        if getattr(self, "player_burn_time", 0.0) > 0:
            from game.systems.status_effects import effective_burn_tier, BURN_TIER_COLORS
            btier, _ = effective_burn_tier(self.player_burn_time, getattr(self, "player_burn_stacks", 0))
            if btier > 0:
                rect = pygame.Rect(surface.get_width() - bw - round(18 * s), round(176 * s) + row * round(35 * s), bw, bh)
                bcol = BURN_TIER_COLORS[btier]
                roman = {1: "I", 2: "II", 3: "III"}[btier]
                pygame.draw.rect(surface, (28, 12, 10), rect, border_radius=5)
                pygame.draw.rect(surface, bcol, rect, 1, border_radius=5)
                text(surface, f"BURN {roman}", f_tiny, bcol, topleft=(rect.x + round(8 * s), rect.y + round(4 * s)))
                text(surface, f"{self.player_burn_time:.1f}s", f_tiny, WHITE, topleft=(rect.right - round(43 * s), rect.y + round(4 * s)))
                pygame.draw.rect(surface, bcol, (rect.x + round(7 * s), rect.bottom - round(5 * s),
                                                 (rect.width - round(14 * s)) * min(1.0, self.player_burn_time / 6.0), 2))
                row += 1

    def draw_main_menu(self, surface):
        surface.fill((6, 12, 26))
        width, height = surface.get_size()
        offset = int(self.menu_time * 10) % 48
        for x in range(-48 + offset, width, 48):
            pygame.draw.line(surface, (13, 29, 45), (x, 0), (x, height))
        for y in range(-48 + offset, height, 48):
            pygame.draw.line(surface, (13, 29, 45), (0, y), (width, y))
        for sx, sy, radius, phase in self.stars:
            brightness = 60 + int(30 * (1 + math.sin(self.menu_time + phase)))
            pygame.draw.circle(surface, (brightness, brightness + 15, brightness + 32),
                               (sx * width / WIDTH, sy * height / HEIGHT), radius)
        surface = surface.subsurface(self.display.ui_rect())
        pygame.draw.circle(surface, (22, 50, 68), (672, 334), 213, 1)
        pygame.draw.circle(surface, (16, 37, 54), (672, 334), 268, 1)
        text(surface, "NEON", FONT_TITLE, CYAN, topleft=(108, 108))
        text(surface, "SIEGE", FONT_TITLE, WHITE, topleft=(300, 108))
        labels = {"new_game": "NEW GAME", "continue": "CONTINUE", "workshop": "WORKSHOP", "codex": "ENCOUNTER ARCHIVE", "upgrade_index": "UPGRADE INDEX", "settings": "SETTINGS", "quit": "QUIT"}
        for index, (name, rect) in enumerate(self.menu_buttons.items()):
            enabled = name != "continue" or self.save_data is not None
            selected = index == self.menu_selection and enabled
            self.button(surface, rect, labels[name], GOLD if name == "continue" else PINK if name == "quit" else CYAN,
                        enabled=enabled)
            if selected:
                pygame.draw.rect(surface, WHITE, rect, 2, border_radius=7)
                pygame.draw.polygon(surface, GOLD, [(rect.x - 19, rect.centery - 6),
                                                   (rect.x - 19, rect.centery + 6), (rect.x - 9, rect.centery)])
        panel = pygame.Rect(488, 247, 368, 255)
        pygame.draw.rect(surface, (10, 23, 40), panel, border_radius=15)
        pygame.draw.rect(surface, (44, 88, 113), panel, 1, border_radius=15)
        text(surface, ("CHAPTER REDEPLOYMENT" if self.save_data.get("chapter_restart") else "STATION CHECKPOINT") if self.save_data else "AWAITING DEPLOYMENT", FONT_TINY,
             GOLD if self.save_data else MUTED, center=(672, 271))
        run = self.save_data["run"] if self.save_data else None
        ship_id = run["ship_id"] if run else "falcon"
        self.draw_ship(surface, (672, 330), ship_id, -math.pi / 2 + math.sin(self.menu_time * 0.7) * 0.12, 1.3)
        if run:
            stage = LEVELS[run["stage_index"]]
            text(surface, SHIPS[ship_id]["name"], FONT_MED, SHIPS[ship_id]["color"], center=(672, 383))
            text(surface, f"CH {stage.chapter + 1}: LEVEL {stage.number:02d} (SHIP LV {run['level']})",
                 FONT_TINY, WHITE, center=(672, 414))
            text(surface, f"SCORE: {run['score']:,}   XP LV {run['level']}/25", FONT_TINY, MUTED, center=(672, 439))
            stamp = self.save_data["saved_at"].replace("T", " ")[:16]
            text(surface, "SAVED " + stamp + " (UTC+7)", FONT_TINY, MUTED, center=(672, 473))
        else:
            text(surface, "NO SAVED CAMPAIGN", FONT_SMALL, MUTED, center=(672, 397))
            text(surface, "Start New Game to create your first save.", FONT_TINY, MUTED, center=(672, 435))
            text(surface, "Rest stations or Retreat create checkpoints.", FONT_TINY, MUTED, center=(672, 472))
        if self.menu_status:
            text(surface, self.menu_status, FONT_TINY, ORANGE, center=(480, 588))

    def draw_settings(self, surface):
        panel = pygame.Rect(120, 24, 720, 592)
        pygame.draw.rect(surface, (13, 23, 44), panel, border_radius=18)
        pygame.draw.rect(surface, (48, 107, 138), panel, 2, border_radius=18)
        if self.keybinds_open:
            text(surface, "KEY BINDINGS", FONT_BIG, CYAN, center=(480, 62))
            text(surface, "CLICK AN ACTION TO REBIND  -  QUICK SLOTS 1-9 ARE FIXED", FONT_TINY, MUTED, center=(480, 102))
            for idx, (action, title) in enumerate(KEYBINDING_ITEMS):
                col, row = divmod(idx, 6)
                bx = 148 + col * 344
                by = 132 + row * 56
                row_rect = pygame.Rect(bx, by, 326, 44)
                active = self.rebinding_action == action
                pygame.draw.rect(surface, (18, 36, 58) if active else (15, 29, 49), row_rect, border_radius=8)
                pygame.draw.rect(surface, GOLD if active else (46, 82, 108), row_rect, 2 if active else 1, border_radius=8)
                text(surface, title, FONT_TINY, WHITE, topleft=(bx + 12, by + 14))
                btn = self.keybinding_button_rect(idx)
                lbl = "PRESS KEY..." if active else self.key_label(action)
                self.button(surface, btn, lbl, GOLD if active else CYAN, small=True)
            text(surface, self.settings_status, FONT_TINY, GOLD if self.rebinding_action else MUTED, center=(480, 498))
            self.button(surface, self.controls["back"], "RESET DEFAULTS", (255, 131, 170), small=True)
            self.button(surface, self.controls["main_menu"], "BACK TO SETTINGS", CYAN, small=True)
            return
        text(surface, "SETTINGS", FONT_BIG, CYAN, center=(480, 65))
        paused = self.settings_return_mode not in ("main_menu", "confirm_new", "workshop", "over", "victory")
        text(surface, ("BATTLE PAUSED" if paused else "OPTIONS") + " - ESC: RETURN",
             FONT_TINY, MUTED, center=(480, 108))
        for key, label in (("volume", "MASTER VOLUME"), ("game_volume", "GAME VOLUME"), ("music_volume", "MUSIC VOLUME")):
            slider = self.controls[key]
            value = self.settings[key]
            text(surface, label, FONT_SMALL, WHITE, topleft=(148, slider.y - 4))
            pygame.draw.rect(surface, (41, 57, 80), slider, border_radius=5)
            filled = slider.copy()
            filled.width = round(slider.width * value)
            if filled.width:
                pygame.draw.rect(surface, CYAN, filled, border_radius=5)
            pygame.draw.circle(surface, WHITE, (slider.x + filled.width, slider.centery), 8)
            text(surface, f"{value:.0%}", FONT_SMALL, CYAN, center=(753, slider.centery))
        for label, key in (("RESOLUTION", "resolution"), ("FULLSCREEN", "fullscreen"),
                           ("BORDERLESS", "borderless"), ("HUD & ZOOM", "hud_small"),
                           ("GAME SPEED", "speed_down"), ("ACCESS CODE", "code"),
                           ("KEY BINDINGS", "keybindings")):
            text(surface, label, FONT_SMALL, WHITE, topleft=(148, self.controls[key].y + 5))
        for key, label in (("speed_down", "-"), ("speed_up", "+")):
            self.button(surface, self.controls[key], label)
        resolution = self.settings["resolution"]
        self.button(surface,self.controls["resolution"],f"{resolution[0]} x {resolution[1]}" + (" (WINDOW)" if self.settings["fullscreen"] else "") + "    v",CYAN,small=True)
        self.button(surface, self.controls["fullscreen"], "ON" if self.settings["fullscreen"] else "OFF", small=True)
        self.button(surface, self.controls["borderless"],
                    "ON (WINDOWED)" if self.settings["borderless"] else "OFF (EXCLUSIVE)", small=True)
        current_hud = self.settings.get("hud_scale", "medium")
        for preset, ctrl_key in (("small", "hud_small"), ("medium", "hud_medium"), ("large", "hud_large")):
            active = current_hud == preset
            self.button(surface, self.controls[ctrl_key], preset.upper(), GOLD if active else MUTED, small=True)
            if active:
                pygame.draw.rect(surface, GOLD, self.controls[ctrl_key], 2, border_radius=7)
        text(surface, f"{self.settings['game_speed']:g} x", FONT_MED, GOLD, center=(570, self.controls["speed_down"].centery))
        rect = self.controls["code"]
        pygame.draw.rect(surface, (6, 15, 31), rect, border_radius=7)
        pygame.draw.rect(surface, CYAN if self.code_focused else MUTED, rect, 2, border_radius=7)
        text(surface, self.code_input.upper() or "CLICK TO TYPE...", FONT_SMALL, WHITE,
             topleft=(rect.x + 10, rect.y + 5))
        self.button(surface, self.controls["activate"], "UNLOCK", GOLD, small=True)
        self.button(surface, self.controls["keybindings"], "CONFIGURE KEYS", CYAN, small=True)
        text(surface,"NOW PLAYING: "+getattr(self.audio,"track_title","AUDIO UNAVAILABLE"),FONT_TINY,MUTED,center=(480,486))
        status = self.settings_status if self.audio.available else "Audio device unavailable. Other settings still work."
        text(surface, status, FONT_TINY, MUTED, center=(480, 510))
        self.button(surface, self.controls["back"], "BACK", small=True)
        exit_lbl = ("EXIT TRIAL" if self.in_trial else
                    "EXIT TO MAIN MENU" if self.at_station else
                    "RETREAT" if self.has_run and self.settings_return_mode in savegame.RUN_MODES else
                    "MAIN MENU")
        self.button(surface, self.controls["main_menu"], exit_lbl, GOLD, small=True)
        if self.resolution_open:
            self.draw_resolution_dropdown(surface)

    def draw_cheats(self, surface):
        panel = pygame.Rect(40, 37, 880, 577)
        pygame.draw.rect(surface, (12, 22, 42), panel, border_radius=18)
        pygame.draw.rect(surface, GOLD, panel, 2, border_radius=18)
        text(surface, "CHEAT CONTROL", FONT_BIG, GOLD, center=(480, 78))
        text(surface, "ACCESS CODE ACCEPTED: LIVE STAT OVERRIDES",
             FONT_TINY, MUTED, center=(480, 114))
        tab_labels = {"stats": "COMBAT STATS", "upgrades": "UPGRADES", "ships": "ALL 13 WARSHIPS", "levels": "LEVEL SELECT"}
        for name, rect in self.cheat_tabs.items():
            self.button(surface, rect, tab_labels[name],
                        GOLD if name == self.cheat_tab else MUTED, small=True)
        if self.cheat_tab == "stats":
            self.pilot_panels.draw_stats(surface)
        elif self.cheat_tab == "upgrades":
            self.pilot_panels.draw_upgrades_cheat(surface)
        elif self.cheat_tab == "ships":
            for index, (ship_id, ship) in enumerate(SHIPS.items()):
                card = self.hangar_card(index)
                hovered = card.collidepoint(self.ui_mouse_position())
                pygame.draw.rect(surface, (22, 40, 62), card, border_radius=8)
                pygame.draw.rect(surface, WHITE if hovered else GOLD if ship_id == self.ship_id else ship["color"],
                                 card, 2, border_radius=8)
                text(surface, f"TIER {ship['tier']}" + (" (ACTIVE)" if ship_id == self.ship_id else ""),
                     FONT_TINY, GOLD if ship_id == self.ship_id else MUTED, center=(card.centerx, card.y + 12))
                self.draw_ship(surface, (card.centerx, card.y + 46), ship_id, -math.pi / 2, .7)
                text(surface, ship["name"], FONT_TINY, ship["color"], center=(card.centerx, card.y + 83))
                text(surface, f"HP {ship['max_health']} - {ship['mode'].upper()}", FONT_TINY, WHITE,
                     center=(card.centerx, card.y + 101))
        else:
            for chapter in range(5):
                text(surface, f"CH {chapter + 1}", FONT_SMALL, CHAPTERS[chapter]["color"], topleft=(69, 214 + chapter * 50))
                for level in range(20):
                    index = chapter * 20 + level
                    rect = self.cheat_level_rect(index)
                    self.button(surface, rect, "B1" if level == 9 else "B2" if level == 19 else f"{level + 1:02d}",
                                GOLD if index == self.stage_index else CHAPTERS[chapter]["color"], small=True)
            text(surface, "REST STATIONS (AFTER SECTION)", FONT_TINY, CYAN, topleft=(153, 458))
            for slot, completed in enumerate(range(5, len(LEVELS), 5)):
                self.button(surface, self.cheat_station_rect(slot), f"{completed:02d}", CYAN, small=True)
            self.button(surface, pygame.Rect(325, 522, 310, 34), "SKIP CURRENT LEVEL", GOLD)
        if self.cheat_tab != "ships":
            text(surface, self.cheat_status, FONT_TINY, MUTED, center=(480, 544 if self.cheat_tab in ("stats", "upgrades") else 185))
        self.button(surface, self.hangar_back_button, "BACK", GOLD)
        if self.cheat_reset_confirm:
            self.pilot_panels.draw_reset_confirm(surface)

    def draw_campaign_overlay(self, surface):
        theme = CHAPTERS[self.stage.chapter]
        color = theme["color"]
        panel = pygame.Rect(100, 111, 760, 465)
        pygame.draw.rect(surface, (12, 22, 42), panel, border_radius=20)
        pygame.draw.rect(surface, color, panel, 2, border_radius=20)
        text(surface, f"CHAPTER {self.stage.chapter + 1}/5 - LEVEL {self.stage.number:02d}/20",
             FONT_SMALL, color, center=(480, 80))
        if self.mode == "intel":
            kind = self.pending_intel[0]
            data = ENEMY_TYPES[kind]
            text(surface, "NEW HOSTILE DETECTED", FONT_MED, GOLD, center=(480, 153))
            text(surface, data["name"], FONT_BIG, data["color"], center=(480, 206))
            preview = Enemy(kind=kind, position=(480, 285))
            preview.radius *= 2
            preview.draw(surface)
            for index, line in enumerate(data["intel"]):
                wrapped_text(surface, line, FONT_SMALL, WHITE, (480, 365 + index * 39), 660, 20)
            self.button(surface, self.continue_button, "UNDERSTOOD", data["color"])
        elif self.mode == "briefing":
            title = self.boss.name if self.stage.boss else theme["name"]
            text(surface, title, FONT_BIG, color, center=(480, 162))
            text(surface, "BOSS ENCOUNTER" if self.stage.boss else self.stage.map_name,
                 FONT_SMALL, GOLD, center=(480, 212))
            if self.stage.boss:
                preview = Boss(self.stage.chapter, self.stage.boss_rank)
                preview.pos = Vec(262, 329)
                preview.draw(surface)
                text(surface, "REPEATING ATTACK SEQUENCE", FONT_TINY, MUTED, topleft=(405, 250))
                for index, skill in enumerate(preview.definition["skills"]):
                    text(surface, f"{index + 1}. {SKILL_NAMES[skill]}", FONT_SMALL, WHITE,
                         topleft=(405, 279 + index * 29))
                text(surface, "WARNING MARKERS APPEAR BEFORE MAJOR ATTACKS", FONT_TINY, GOLD, center=(480, 460))
                text(surface, "Defeat the boss to clear the sector. " + ("One phase, 3 skills." if self.stage.boss_rank==1 else "Phase 2 below 50%, 5 skills."), FONT_TINY,
                     MUTED, center=(480, 483))
            else:
                wrapped_text(surface, theme["rule"], FONT_SMALL, WHITE, (480, 267), 640)
                text(surface, "20 SECTORS - 2 BOSSES - 2 BONUS LEVELS", FONT_MED, color, center=(480, 349))
                text(surface, "Clear finite combat waves. Bonus salvage lasts 60 seconds.", FONT_SMALL,
                     MUTED, center=(480, 392))
                text(surface, "3 lives per chapter. Rest and checkpoint every 5 sectors.", FONT_SMALL,
                     MUTED, center=(480, 426))
                text(surface, "A NEW ENEMY TYPE JOINS EACH CHAPTER", FONT_TINY, GOLD, center=(480, 466))
            self.button(surface, self.continue_button, "ENGAGE", color)
        else:
            text(surface, "CHAPTER SECURED" if self.stage.boss else "SECTOR CLEAR", FONT_BIG,
                 GOLD if self.stage.boss else color, center=(480, 185))
            text(surface, theme["boss"] + " DESTROYED" if self.stage.boss else self.stage.map_name,
                 FONT_SMALL, WHITE, center=(480, 247))
            text(surface, f"{self.completed_levels:03d}/100 LEVELS COMPLETE", FONT_MED, color, center=(480, 313))
            text(surface, "FULL REPAIR + SHIELD RESTORED" if self.stage.boss else "+10% HP & SHIELD RESTORED",
                 FONT_SMALL, GREEN, center=(480, 361))
            next_stage = LEVELS[min(len(LEVELS) - 1, self.stage_index + 1)]
            text(surface, f"NEXT: CH {next_stage.chapter + 1} - LEVEL {next_stage.number:02d}", FONT_SMALL,
                 WHITE, center=(480, 412))
            text(surface, f"Jumping in {max(1, math.ceil(self.intermission_timer))}...", FONT_SMALL,
                 MUTED, center=(480, 457))
            self.button(surface, self.continue_button, "CONTINUE", color)

    def overlay(self, surface):
        darkness = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        darkness.fill((5, 8, 24, 195))
        surface.blit(darkness, (0, 0))
        surface = surface.subsurface(self.display.ui_rect())

        if self.mode == "introduction":
            self.catalog.draw_intro(surface)
            return
        if self.mode == "confirm_new":
            panel = pygame.Rect(180, 196, 600, 270)
            pygame.draw.rect(surface, (14, 25, 45), panel, border_radius=18)
            pygame.draw.rect(surface, GOLD, panel, 2, border_radius=18)
            text(surface, "START NEW CAMPAIGN?", FONT_MED, GOLD, center=(480, 241))
            text(surface, "Unsecured run cargo will be lost.", FONT_SMALL, WHITE, center=(480, 296))
            text(surface, "Start from Chapter 1 with FALCON MK-I.", FONT_SMALL, MUTED, center=(480, 327))
            self.button(surface, self.new_confirm_button, "START NEW", PINK)
            self.button(surface, self.new_cancel_button, "CANCEL", CYAN)
            return

        if self.mode == "workshop":
            self.draw_workshop(surface)
            return
        if self.mode == "upgrade":
            self.draw_upgrade(surface)
            return
        if self.mode == "settings":
            self.draw_settings(surface)
            return
        if self.mode == "station_shop":
            self.draw_station_shop(surface)
            return
        if self.mode == "cheats":
            self.draw_cheats(surface)
            return
        if self.mode in ("briefing", "intel", "intermission"):
            self.draw_campaign_overlay(surface)
            return

        if self.mode == "evolution":
            text(surface, "SHIP EVOLUTION", FONT_BIG, GOLD, center=(480, 91))
            text(surface, f"SHIP LEVEL {self.level} - CHOOSE YOUR NEXT HULL", FONT_SMALL, WHITE, center=(480, 145))
            count = len(self.upgrade_choices)
            for index, ship_id in enumerate(self.upgrade_choices):
                ship = SHIPS[ship_id]
                card = self.evolution_card(index, count)
                hovered = card.collidepoint(self.ui_mouse_position())
                pygame.draw.rect(surface, (24, 41, 65) if hovered else (15, 27, 48), card, border_radius=14)
                pygame.draw.rect(surface, WHITE if hovered else ship["color"], card, 3 if hovered else 2, border_radius=14)
                text(surface, f"[{index + 1}]  TIER {ship['tier']}", FONT_SMALL, GOLD, center=(card.centerx, card.y + 23))
                self.draw_ship(surface, (card.centerx, card.y + 77), ship_id, -math.pi / 2, 1.3)
                text(surface, ship["name"], FONT_SMALL, ship["color"], center=(card.centerx, card.y + 128))
                text(surface, ship["mode"].upper(), FONT_TINY, MUTED, center=(card.centerx, card.y + 153))
                stats = (f"DAMAGE {ship['damage']:g} x {max(1, ship['shots'])}",
                         f"RATE {1 / ship['fire_delay']:.1f}/s",
                         f"HP: {ship['max_health']}  ARMOR: {ship['armor']}",
                         f"REACH {ship['melee_range']}" if ship["mode"] in ("melee", "fan") else
                         "CHARGE DASH (2s)" if ship["mode"] == "dash" else
                         "AUTO HOMING MISSILES" if ship["missiles"] else
                         "HOLD & RELEASE" if ship["mode"] == "charge" else f"PIERCE {ship['pierce']}")
                for row, line in enumerate(stats):
                    text(surface, line, FONT_TINY, WHITE, center=(card.centerx, card.y + 188 + row * 24))
                wrapped_text(surface, ship["title"], FONT_TINY, ship["color"],
                             (card.centerx, card.y + 292), card.width - 20, 18)
            if not count:
                text(surface, "NO UNLOCKED HULL IN THIS BRANCH", FONT_MED, ORANGE, center=(480, 300))
                wrapped_text(surface, "Unlock hulls with secured NPC parts in Workshop. Skip now; try at the next ten-level milestone.",
                             FONT_SMALL, WHITE, (480, 351), 610, 25)
            else:
                text(surface, "ONLY CRAFTED HULLS: CLICK OR USE NUMBER KEYS", FONT_TINY, MUTED, center=(480, 542))
            self.button(surface, self.evolution_skip_button, "SKIP", CYAN, small=True)
            return

        panel = pygame.Rect(WIDTH // 2 - 252, HEIGHT // 2 - 179, 504, 365)
        pygame.draw.rect(surface, (14, 23, 47), panel, border_radius=20)
        pygame.draw.rect(surface, (63, 105, 139), panel, 2, border_radius=20)
        pygame.draw.line(surface, PINK, (panel.x + 55, panel.y + 4),
                         (panel.right - 55, panel.y + 4), 3)

        won = self.mode == "victory"
        text(surface, "VICTORY" if won else "GAME OVER", FONT_BIG, GOLD if won else PINK,
             center=(WIDTH // 2, HEIGHT // 2 - 109))
        text(surface, "YOUR SCORE", FONT_SMALL, MUTED,
             center=(WIDTH // 2, HEIGHT // 2 - 46))
        text(surface, f"{self.score:,}", FONT_BIG, WHITE,
             center=(WIDTH // 2, HEIGHT // 2 - 4))
        text(surface, "100 LEVELS - 10 BOSSES DEFEATED" if won else
             f"CH {self.stage.chapter + 1}: LEVEL {self.stage.number:02d}  -  BEST: {self.best:,}", FONT_SMALL, CYAN,
             center=(WIDTH // 2, HEIGHT // 2 + 48))

        hovered = self.restart_button.collidepoint(self.ui_mouse_position())
        pygame.draw.rect(surface, WHITE if hovered else CYAN,
                         self.restart_button, border_radius=13)
        text(surface, "PLAY AGAIN", FONT_MED, (10, 23, 41),
             center=self.restart_button.center)
        self.button(surface, self.end_menu_button, "MAIN MENU", GOLD)
        text(surface, "R: PLAY AGAIN   M: MENU", FONT_TINY, MUTED,
             center=(WIDTH // 2, HEIGHT // 2 + 165))

    def draw_cursor(self, surface):
        if self.info_panel:
            return
        x, y = self.mouse_position()
        pygame.draw.circle(surface, CYAN, (x, y), 12, 1)
        pygame.draw.line(surface, CYAN, (x - 19, y), (x - 7, y), 2)
        pygame.draw.line(surface, CYAN, (x + 7, y), (x + 19, y), 2)
        pygame.draw.line(surface, CYAN, (x, y - 19), (x, y - 7), 2)
        pygame.draw.line(surface, CYAN, (x, y + 7), (x, y + 19), 2)
        pygame.draw.circle(surface, WHITE, (x, y), 2)

    def capture_retreat_frame(self):
        """Capture only the frozen world, without a duplicate player or menu/HUD."""
        previous_mode = self.mode
        self.capturing_retreat = True
        self.mode = "rest" if self.at_station else "playing"
        frame = pygame.Surface(screen.get_size())
        try:
            self.draw(frame)
        finally:
            self.mode = previous_mode
            self.capturing_retreat = False
        return frame

    def draw(self, surface):
        want_cursor = self.mode not in ("playing", "retreat", "respawn", "death_scene", "police_scene", "station_jump") or bool(self.info_panel)
        if pygame.mouse.get_visible() != want_cursor:
            pygame.mouse.set_visible(want_cursor)
        if self.draw_frozen_scene(surface):
            return
        if self.mode in ("codex", "upgrade_index"):
            surface.fill(BG)
            self.catalog.draw(surface.subsurface(self.display.ui_rect()))
            return
        if self.mode == "retreat":
            self.retreat_sequence.draw(surface, self)
            return
        # Resizing while paused/in a menu must also prepare the newly exposed world.
        self.arena.ensure(self.player, self.world_view_size())
        if (self.mode in ("main_menu", "confirm_new", "workshop") or self.mode == "settings"
                and self.settings_return_mode in ("main_menu", "confirm_new", "workshop")):
            self.draw_main_menu(surface)
            if self.mode != "main_menu":
                self.overlay(surface)
            return
        output = surface
        if abs(self.zoom - 1) > .002:
            size = self.world_view_size()
            if self.world_layer is None or self.world_layer.get_size() != size:
                self.world_layer = pygame.Surface(size)
            surface = self.world_layer
        self.background(surface)
        camera = self.camera
        visible = surface.get_rect().inflate(200, 200)
        def in_view(actor):
            return visible.collidepoint(actor.pos - camera)
        for crate in self.arena.crates_near(self.player, Vec(self.world_view_size()).length() / 2 + 100):
            if in_view(crate):
                crate.draw(surface, camera)
        if self.space_devices:
            for device in self.space_devices.nearby(self.player, Vec(self.world_view_size()).length() / 2 + 150):
                if in_view(device):
                    device.draw(surface, camera, player_pos=self.player)
                    if device.kind not in ("cryo_barrel", "emp_barrel", "boost_gate", "turret", "relay") and (device.pos - self.player).length_squared() < 165 ** 2:
                        text(surface, device.kind.upper(), FONT_TINY, device.color, center=device.pos - camera + Vec(0, 36))
        if not self.at_station and not self.in_trial:
            self.environment.draw(surface, camera, self.stage_timer)
            if getattr(self, "sector_mission", None):
                self.sector_mission.draw_world(surface, self, camera)
        self.draw_expansion_world(surface, camera)
        for medkit in self.medkits:
            if in_view(medkit):
                medkit.draw(surface, camera)
        for pickup in self.pickups:
            if in_view(pickup):
                pickup.draw(surface, camera)
        for gem in self.xp_gems:
            if in_view(gem):
                gem.draw(surface, camera)
        for zone in self.danger_zones:
            zone.draw(surface, camera)
        for bullet in self.bullets:
            if in_view(bullet):
                bullet.draw(surface, camera)
        for hostile in self.hostile_bullets:
            if in_view(hostile):
                hostile.draw(surface, camera)
        for warden in self.enemies:
            if warden.kind == "warden" and in_view(warden):
                for enemy in self.enemies:
                    if enemy.protected and (warden.pos - enemy.pos).length_squared() < 145 ** 2:
                        pygame.draw.line(surface, (36, 76, 117), warden.pos - camera, enemy.pos - camera)
        for enemy in self.enemies:
            if in_view(enemy):
                enemy.draw(surface, camera)
        if self.boss is not None and self.boss.hp > 0 and in_view(self.boss):
            self.boss.draw(surface, camera)
        for position, radius, life, color in self.combat_rings:
            point = position - camera
            if visible.collidepoint(point):
                pygame.draw.circle(surface, color, point, max(1, int(radius * (1 - life / .4))), 3)
        for a, b, life in self.shock_arcs:
            middle = (a + b) / 2 + Vec(7, -9)
            pygame.draw.lines(surface, GOLD, False, [a - camera, middle - camera, b - camera], 3)
            pygame.draw.lines(surface, (255, 250, 180), False, [a - camera, middle - camera, b - camera], 1)
        for blast in self.nova_blasts:
            blast.draw(surface, camera)
        if not self.capturing_retreat:
            draw_heavy_fx(self, surface, camera)
            self.draw_support(surface)
            self.draw_player(surface)
        for particle in self.particles:
            if in_view(particle):
                particle.draw(surface, camera)
        for floater in self.floaters:
            if in_view(floater):
                floater.draw(surface, camera)
        if self.at_station and not self.capturing_retreat:
            self.draw_station_labels(surface)
        if surface is not output:
            pygame.transform.smoothscale(surface, output.get_size(), output)
            surface = output
        if self.capturing_retreat:
            return
        if not self.at_station and not self.in_trial:
            self.environment.draw_screen_overlay(surface, self.stage_timer)
            if getattr(self, "sector_mission", None):
                self.sector_mission.draw_hud(surface, self)
        if self.health / self.max_health <= .3:
            warning = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            alpha = 18 + round(16 * (1 + math.sin(self.menu_time * 6)))
            warning.fill((160, 0, 12, alpha))
            surface.blit(warning, (0, 0))
            pygame.draw.rect(surface, (215, 35, 48), surface.get_rect(), 4)
        self.draw_hud(surface)
        self.draw_edge_warnings(surface, camera)
        self.draw_buffs(surface)
        self.draw_hotbar(surface)
        if self.space_devices and self.mode == "playing":
            from game.entities.devices import TURRET_SPECS, TURRET_ACTIVATE_TIME, TURRET_REPAIR_TIME
            chan = getattr(self, "active_turret_channel", None)
            if chan is not None and chan.turret_state in ("idle", "destroyed") and chan.hold_progress > 0.01:
                req = TURRET_REPAIR_TIME if chan.turret_state == "destroyed" else TURRET_ACTIVATE_TIME
                verb = "REPAIRING" if chan.turret_state == "destroyed" else "ACTIVATING"
                col = GREEN if chan.turret_state == "destroyed" else GOLD
                bar_rect = pygame.Rect(0, 0, 260, 24)
                bar_rect.center = (SCREEN_CENTER.x, screen.get_height() - 122)
                pygame.draw.rect(surface, (8, 18, 34), bar_rect, border_radius=6)
                fill = bar_rect.inflate(-4, -4)
                fill.width = max(0, round(fill.width * min(1.0, chan.hold_progress / req)))
                pygame.draw.rect(surface, tuple(c // 2 for c in col), fill, border_radius=4)
                pygame.draw.rect(surface, col, bar_rect, 2, border_radius=6)
                text(surface, f"{verb} {TURRET_SPECS[chan.turret_kind]['name']} ({chan.hold_progress:.1f}/{req:g}s)",
                     FONT_TINY, WHITE, center=bar_rect.center)
            else:
                turret = next((d for d in self.space_devices.nearby(self.player, 115) if d.kind == "turret" and d.turret_state in ("idle", "destroyed")), None)
                relay = next((d for d in self.space_devices.nearby(self.player, 90) if d.kind == "relay" and not d.used), None)
                if turret:
                    if turret.turret_state == "destroyed":
                        text(surface, f"HOLD E (5s): REPAIR {TURRET_SPECS[turret.turret_kind]['name']}", FONT_SMALL, RED, center=(SCREEN_CENTER.x, screen.get_height() - 115))
                    else:
                        text(surface, f"HOLD E (3s): ACTIVATE {TURRET_SPECS[turret.turret_kind]['name']}", FONT_SMALL, GOLD, center=(SCREEN_CENTER.x, screen.get_height() - 115))
                elif relay:
                    text(surface, "E: RECHARGE 35 ENERGY", FONT_SMALL, CYAN, center=(SCREEN_CENTER.x, screen.get_height() - 115))
        if self.stage_cleared and not self.at_station and self.mode in ("playing", "upgrade", "evolution"):
            text(surface, "SECTION CLEAR", FONT_BIG, GOLD, center=(SCREEN_CENTER.x, 235))
            if self.stage.boss:
                countdown = max(1, math.ceil(self.clear_banner))
                dest = "VICTORY" if self.stage_index == len(LEVELS) - 1 else "REST STATION"
                text(surface, f"{dest} IN {countdown}s", FONT_MED, WHITE, center=(SCREEN_CENTER.x, 282))
            else:
                text(surface, "REST STATION AHEAD" if self.completed_levels % 5 == 0 else "NEXT SECTION INCOMING",
                     FONT_SMALL, WHITE, center=(SCREEN_CENTER.x, 279))
        if self.phase_notice > 0 and self.mode == "playing":
            text(surface, "PHASE 2: OVERDRIVE", FONT_BIG, RED, center=(SCREEN_CENTER.x, 225))
        if self.intel_timer > 0 and self.mode == "playing" and not self.stage_cleared:
            wrapped_text(surface, self.intel_notice, FONT_TINY, GOLD, (SCREEN_CENTER.x, 205), 630, 18)
        if self.level_banner > 0 and self.mode == "playing" and not self.stage_cleared:
            ship = SHIPS[self.ship_id]
            banner_y = screen.get_height() - 140
            text(surface, self.banner_title, FONT_BIG, ship["color"], center=(SCREEN_CENTER.x, banner_y))
            text(surface, self.banner_subtitle, FONT_TINY, WHITE, center=(SCREEN_CENTER.x, banner_y + 37))
        if self.save_toast_timer > 0 and self.mode in ("playing", "rest"):
            text(surface, self.save_toast, FONT_TINY, GREEN, center=(SCREEN_CENTER.x, surface.get_height() - 169))
        if self.mode in ("playing", "rest"):
            self.draw_info_panel(surface)
            self.draw_cursor(surface)
            if self.drag_item:
                from game.entities.content import draw_item
                draw_item(surface,self.drag_item,self.mouse_position(),46,self.elapsed)
        else:
            self.overlay(surface)
        if self.scene_fade > 0 and self.mode in ("playing", "rest"):
            curtain = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            curtain.fill((0, 0, 0, round(self.scene_fade)))
            surface.blit(curtain, (0, 0))

def main():
    game = Game()
    try:
        while game.running:
            # Gameplay clamps its own simulation step; cinematics need real elapsed time.
            dt = clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                game.handle_event(event)
            if not game.running:
                break
            if not game.sync_display():
                game.audio.update()
                continue
            game.update(dt)
            game.draw(screen)
            game.display.present(screen)
    finally:
        game.audio.close()
    game.save_settings()


if __name__ == "__main__":
    try:
        main()
    finally:
        pygame.quit()
