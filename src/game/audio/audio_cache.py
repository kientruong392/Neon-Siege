"""Versioned PCM music assets; synthesis never shares the game's Python GIL.

Release builds bake the scores once. Source runs reuse a per-user cache and
render missing songs in one low-priority, windowless helper process.
"""
import argparse
import hashlib
from functools import lru_cache
import os
from pathlib import Path
from game import PROJECT_ROOT, RESOURCE_ROOT
import subprocess
import sys
import tempfile
import time
from types import CodeType
import wave


@lru_cache(maxsize=64)
def score_filename(rate, channels, theme, index):
    from game.audio.soundtrack import SCORES, _instrument, _midi, _phrase, compose_score

    def signature(code):
        return (code.co_code, code.co_names, tuple(
            signature(value) if isinstance(value, CodeType) else value
            for value in code.co_consts))

    # Fingerprint the actual composition AND renderer, independent of source
    # paths / PyInstaller filenames. Editing music cannot reuse stale audio.
    data = (2, sys.byteorder, rate, channels, SCORES[theme][index], tuple(
        signature(function.__code__) for function in
        (_instrument.__wrapped__, _midi, _phrase, compose_score)))
    digest = hashlib.sha256(repr(data).encode("utf-8")).hexdigest()[:20]
    return f"{theme}-{index}-{rate}-{channels}-{digest}.wav"


def read_score(path, rate, channels, theme, index):
    from game.audio.soundtrack import SCORES
    score = SCORES[theme][index]
    frames = round(16 * score.meter * 60 / score.bpm * rate)
    try:
        with wave.open(str(path), "rb") as source:
            if (source.getframerate(), source.getnchannels(), source.getsampwidth(),
                    source.getnframes(), source.getcomptype()) != (rate, channels, 2, frames, "NONE"):
                return None
            pcm = source.readframes(frames)
        return pcm if len(pcm) == frames * channels * 2 else None
    except (OSError, EOFError, wave.Error):
        return None


def render_score(path, rate, channels, theme, index):
    from game.audio.soundtrack import compose_score
    path = Path(path)
    if read_score(path, rate, channels, theme, index) is not None:
        return
    pcm = compose_score(rate, channels, theme, index)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".score-", suffix=".tmp", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            with wave.open(handle, "wb") as target:
                target.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
                target.writeframes(pcm)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class ScoreCache:
    def __init__(self, rate, channels, errors):
        self.rate, self.channels, self.errors = rate, channels, errors
        self.bundled = RESOURCE_ROOT / "assets" / "audio" / "music"
        default = Path(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
        self.directory = Path(os.environ.get("NEON_SIEGE_CACHE") or default / "Neon-Siege" / "cache" / "audio")
        self.queue = []
        self.loaded = set()
        self.process = None
        self.active = None
        self.closed = False
        self.temporary = None

    def request(self, key):
        if self.closed or key in self.loaded or key in self.errors:
            return
        if key in self.queue:
            self.queue.remove(key)
        self.queue.insert(0, key)

    def poll(self):
        if self.closed:
            return None
        if self.process is not None:
            code = self.process.poll()
            if code is None and time.monotonic() - self.started < 120:
                return None
            if code is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=3)
            key, path = self.active
            self.process = self.active = None
            pcm = read_score(path, self.rate, self.channels, *key)
            if pcm is not None:
                self.loaded.add(key)
                return key, pcm
            self.errors[key] = f"Music helper failed (exit {code})."
        while self.queue:
            key = self.queue.pop(0)
            if key in self.loaded or key in self.errors:
                continue
            filename = score_filename(self.rate, self.channels, *key)
            for directory in (self.bundled, self.directory):
                pcm = read_score(directory / filename, self.rate, self.channels, *key)
                if pcm is not None:
                    self.loaded.add(key)
                    return key, pcm
            try:
                try:
                    self.directory.mkdir(parents=True, exist_ok=True)
                    with tempfile.TemporaryFile(dir=self.directory):
                        pass
                except OSError:
                    if self.temporary is None:
                        self.temporary = tempfile.TemporaryDirectory(prefix="neon-music-")
                    self.directory = Path(self.temporary.name)
                path = self.directory / filename
                if getattr(sys, "frozen", False):
                    command = [sys.executable, "--render-score"]
                else:
                    command = [sys.executable, "-B", str(PROJECT_ROOT / "game.py"), "--render-score"]
                command += [str(self.rate), str(self.channels), key[0], str(key[1]), str(path)]
                flags = (subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS) if os.name == "nt" else 0
                self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                stderr=subprocess.DEVNULL, creationflags=flags,
                                                env=dict(os.environ, PYGAME_HIDE_SUPPORT_PROMPT="1"))
                self.active = key, path
                self.started = time.monotonic()
            except OSError as error:
                self.errors[key] = str(error)
            break
        return None

    def close(self):
        self.closed = True
        self.queue.clear()
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
            self.process = None
        if self.temporary is not None:
            self.temporary.cleanup()


def worker_main(arguments):
    from game.audio.soundtrack import SCORES
    rate, channels, theme, index, output = arguments
    rate, channels, index = int(rate), int(channels), int(index)
    if (rate not in range(8000, 192001) or channels not in (1, 2)
            or theme not in ("battle", "boss", "salvage") or not 0 <= index < len(SCORES[theme])):
        raise ValueError("Invalid score request")
    render_score(output, rate, channels, theme, index)
    return 0


def prepare_music(directory, rate=22050, channels=1):
    """Build-time baking; packaged first launch needs no music synthesis."""
    from game.audio.soundtrack import SCORES
    directory = Path(directory)
    paths = []
    for index in range(5):
        for theme in ("battle", "boss"):
            path = directory / score_filename(rate, channels, theme, index)
            print(f"Preparing music: {theme} / chapter {index + 1}", flush=True)
            render_score(path, rate, channels, theme, index)
            paths.append(path)
    for index in range(len(SCORES["salvage"])):
        path = directory / score_filename(rate, channels, "salvage", index)
        print("Preparing music: golden salvage", flush=True)
        render_score(path, rate, channels, "salvage", index)
        paths.append(path)
    return paths


if __name__ == "__main__":
    if sys.argv[1:2] == ["--render-score"]:
        raise SystemExit(worker_main(sys.argv[2:]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    prepare_music(parser.parse_args().output)
