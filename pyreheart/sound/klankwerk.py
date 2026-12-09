"""Carries the wishes of the game to the Klankwerk sound engine.

Klankwerk is written for web browsers. It runs here as a separate program
beside the game, the *sound host* (``sound/host/host.mjs``, run by Node).
The game starts the host, writes it one command per line, and reads back
what it reports. See ``sound/README.md`` for the whole picture.

Sound must never stop the game. If the host cannot be found or started, or
dies along the way, the game simply goes on in silence.
"""

import json
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

from pyreheart.sound.soundscape import SilentSoundscape, Soundscape

READY_TIMEOUT_SECONDS = 20.0
QUIT_TIMEOUT_SECONDS = 2.0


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


def find_host(folder: Path | None = None) -> HostFiles | None:
    """Look for everything the sound needs; None when something is missing."""
    folder = folder or sound_folder()
    host = folder / "host" / "host.mjs"
    klankwerk = folder / "klankwerk"
    # A packaged game brings its own Node; otherwise the one installed on this computer.
    own_node = folder / "node" / ("node.exe" if sys.platform == "win32" else "node")
    installed = shutil.which("node")
    node = own_node if own_node.exists() else Path(installed) if installed else None
    packages = folder / "host" / "node_modules"
    if node is None or not host.exists() or not packages.exists():
        return None
    if not (klankwerk / "load-order.json").exists():
        return None
    return HostFiles(node, host, klankwerk)


class KlankwerkSoundscape(Soundscape):
    """A soundscape played by the Klankwerk engine in the sound host."""

    def __init__(self, files: HostFiles, silent: bool = False) -> None:
        """Start the host. ``silent`` runs it without a sound device, for tests."""
        command = [str(files.node), str(files.host), str(files.klankwerk)]
        if silent:
            command.append("--silent")
        self.reports: list[dict] = []  # everything the host has told us, oldest first
        self._ready = threading.Event()
        self._new_report = threading.Condition()
        self._process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,  # the sound system's own chatter
            text=True,
            encoding="utf-8",
        )
        # The host talks back whenever it likes; a helper thread keeps listening.
        threading.Thread(target=self._listen, daemon=True).start()

    @property
    def alive(self) -> bool:
        """True while the host is running."""
        return self._process.poll() is None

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
        if self.alive:
            self.send({"do": "quit"})
            try:
                self._process.wait(QUIT_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                self._process.kill()
        for stream in (self._process.stdin, self._process.stdout):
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
        return SilentSoundscape()
    try:
        return KlankwerkSoundscape(files)
    except OSError:
        return SilentSoundscape()
