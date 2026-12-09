"""Carries the wishes of the game to the Klankwerk sound engine.

Klankwerk is written for web browsers. It runs here as a separate program
beside the game, the *sound host* (``sound/host/host.mjs``, run by Node).
The game starts the host, writes it one command per line, and reads back
what it reports. See ``sound/README.md`` for the whole picture.

Sound must never stop the game. If the host cannot be found or started, or
dies along the way, the game simply goes on in silence.
"""

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from pyreheart.sound.soundscape import SilentSoundscape, Soundscape

READY_TIMEOUT_SECONDS = 20.0
QUIT_TIMEOUT_SECONDS = 2.0
CHATTER_KEPT = 40  # lines of the host's grumbling that are remembered


@dataclass(frozen=True)
class HostFiles:
    """Where the three things are that playing Klankwerk needs."""

    node: Path  # the program that runs the host
    host: Path  # the host itself, host.mjs
    klankwerk: Path  # the folder with the Klankwerk engine


def sound_folder() -> Path:
    """Return the folder that holds the host and Klankwerk.

    In a packaged game the files are unpacked next to the program
    (PyInstaller tells where in ``sys._MEIPASS``); otherwise they are in the
    ``sound`` folder of the repository.
    """
    packaged = getattr(sys, "_MEIPASS", None)
    root = Path(packaged) if packaged else Path(__file__).resolve().parent.parent.parent
    return root / "sound"


def look_for_host(folder: Path | None = None) -> tuple[HostFiles | None, list[str]]:
    """Look for everything the sound needs.

    Returns the files, or None when something is missing, and a list that
    says for every part whether it was found and where.
    """
    folder = folder or sound_folder()
    host = folder / "host" / "host.mjs"
    packages = folder / "host" / "node_modules"
    klankwerk = folder / "klankwerk"
    # A packaged game brings its own Node; otherwise the one installed on this computer.
    own_node = folder / "node" / ("node.exe" if sys.platform == "win32" else "node")
    installed = shutil.which("node")
    node = own_node if own_node.exists() else Path(installed) if installed else None
    parts = [
        ("Node", node, node is not None),
        ("the sound host", host, host.exists()),
        ("the host's packages", packages, packages.exists()),
        ("Klankwerk", klankwerk, (klankwerk / "load-order.json").exists()),
    ]
    found = [f"{name}: {'found' if there else 'MISSING'} ({path})" for name, path, there in parts]
    if not all(there for _, _, there in parts):
        return None, found
    return HostFiles(node, host, klankwerk), found


def host_surroundings(surroundings: dict[str, str] | None = None, packaged: bool | None = None) -> dict[str, str]:
    """Return the environment variables the host must be started with.

    A packaged game tells every program it starts to look for libraries in
    the game's own folder first (PyInstaller sets ``LD_LIBRARY_PATH``). That
    is right for the game, but the host must use the sound libraries of the
    computer it runs on: the packaged copies come from another computer and
    cannot find the sound devices here. So the host gets the search path
    back that was there before the game started.
    """
    surroundings = dict(os.environ if surroundings is None else surroundings)
    if packaged is None:
        packaged = hasattr(sys, "_MEIPASS")
    if packaged:
        before_the_game = surroundings.pop("LD_LIBRARY_PATH_ORIG", None)
        if before_the_game is None:
            surroundings.pop("LD_LIBRARY_PATH", None)
        else:
            surroundings["LD_LIBRARY_PATH"] = before_the_game
    return surroundings


def find_host(folder: Path | None = None) -> HostFiles | None:
    """Look for everything the sound needs; None when something is missing."""
    return look_for_host(folder)[0]


class KlankwerkSoundscape(Soundscape):
    """A soundscape played by the Klankwerk engine in the sound host."""

    def __init__(self, files: HostFiles, silent: bool = False) -> None:
        """Start the host. ``silent`` runs it without a sound device, for tests."""
        command = [str(files.node), str(files.host), str(files.klankwerk)]
        if silent:
            command.append("--silent")
        self.reports: list[dict] = []  # everything the host has told us, oldest first
        self.chatter: list[str] = []  # what the host and the sound system grumbled, newest last
        self._closed = False
        self._ready = threading.Event()
        self._new_report = threading.Condition()
        self._process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,  # the sound system's own chatter, kept for sound_check
            text=True,
            encoding="utf-8",
            env=host_surroundings(),
        )
        # The host talks back whenever it likes; a helper thread keeps listening.
        threading.Thread(target=self._listen, daemon=True).start()
        threading.Thread(target=self._keep_chatter, daemon=True).start()

    @property
    def alive(self) -> bool:
        """True while the host is running."""
        return self._process.poll() is None

    @property
    def problem(self) -> str | None:
        if not self.alive and not self._closed:
            return "engine stopped"
        ready = next((r for r in self.reports if r.get("event") == "ready"), None)
        if ready is not None and not ready.get("device"):
            return "no sound device found"
        return None

    def _keep_chatter(self) -> None:
        for line in self._process.stderr:
            self.chatter.append(line.rstrip())
            del self.chatter[:-CHATTER_KEPT]

    def _listen(self) -> None:
        for line in self._process.stdout:
            try:
                report = json.loads(line)
            except ValueError:
                continue  # not a report; ignore it
            with self._new_report:
                self.reports.append(report)
                self._new_report.notify_all()
            if report.get("event") == "ready":
                self._ready.set()

    def wait_until_ready(self, timeout: float = READY_TIMEOUT_SECONDS) -> dict | None:
        """Wait for the host to finish loading; return its "ready" report, or None."""
        if not self._ready.wait(timeout):
            return None
        return next(report for report in self.reports if report.get("event") == "ready")

    def ask_state(self, timeout: float = 5.0) -> dict | None:
        """Ask the host what plays now and wait for the answer (for tests and checks)."""
        with self._new_report:
            seen = len(self.reports)
            self.send({"do": "state"})
            found = self._new_report.wait_for(
                lambda: any(r.get("event") == "state" for r in self.reports[seen:]), timeout
            )
            if not found:
                return None
            return next(r for r in self.reports[seen:] if r.get("event") == "state")

    def send(self, command: dict) -> None:
        if not self.alive:
            return  # the host is gone: go on in silence
        try:
            self._process.stdin.write(json.dumps(command) + "\n")
            self._process.stdin.flush()
        except (OSError, ValueError):
            pass  # the host went away just now

    def close(self) -> None:
        self._closed = True
        if self.alive:
            self.send({"do": "quit"})
            try:
                self._process.wait(QUIT_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                self._process.kill()
        for stream in (self._process.stdin, self._process.stdout, self._process.stderr):
            try:
                stream.close()
            except OSError:
                pass


def open_soundscape(enabled: bool = True) -> Soundscape:
    """Return the best soundscape there is: Klankwerk if it can run, else silence."""
    if not enabled:
        return SilentSoundscape()
    files = find_host()
    if files is None:
        return SilentSoundscape(because="engine not found")
    try:
        return KlankwerkSoundscape(files)
    except OSError:
        return SilentSoundscape(because="engine did not start")


def sound_check(listen_seconds: float = 8.0) -> Iterator[str]:
    """Try the sound from start to finish and tell how it goes, line by line.

    For finding out why a computer stays silent: it looks for every part,
    starts the host, plays a mood for a few seconds and passes on what the
    host said along the way. The lines come one at a time, so whoever prints
    them shows "Listen..." before the wait and not after it.
    """
    files, parts = look_for_host()
    yield from parts
    if files is None:
        yield "Result: no sound, a part is missing."
        return
    try:
        soundscape = KlankwerkSoundscape(files)
    except OSError as error:
        yield f"Result: no sound, the host did not start: {error}"
        return
    try:
        ready = soundscape.wait_until_ready()
        if ready is None:
            yield "The host did not get ready."
        else:
            device = "yes" if ready["device"] else "NO"
            yield (
                f"The host is ready: Klankwerk {ready['version']}, {len(ready['moods'])} moods, "
                f"sound device: {device}, {ready['sampleRate']} samples per second."
            )
            soundscape.play("dark-forest")
            yield f"Playing the mood dark-forest for {listen_seconds:.0f} seconds. Listen..."
            time.sleep(listen_seconds)
            state = soundscape.ask_state()
            if state is not None:
                yield (
                    f"The engine says it plays {state['mood']} with {len(state['voiced'])} sounds, "
                    f"{state['time']:.1f} seconds on its clock."
                )
        for said in soundscape.reports:
            if said.get("event") == "error":
                yield f"The host reported: {said['message']}"
        if soundscape.problem:
            yield f"Result: no sound, {soundscape.problem}."
        elif ready is None:
            yield "Result: no sound, the host did not get ready."
        else:
            yield "Result: the engine is playing. If you heard nothing, the sound went"
            yield "to another output than the one you listen to, or its volume is down."
        if soundscape.chatter:
            yield "What the sound system said:"
            yield from (f"  {line}" for line in soundscape.chatter[-12:])
    finally:
        soundscape.close()
