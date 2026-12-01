#!/usr/bin/env python3
"""Run Phase 1 against two private software-rendered Wayland outputs."""
import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import statistics
import subprocess
import tempfile
import threading
import time


PROJECT = Path(__file__).resolve().parents[1]
OUTPUTS = ("HEADLESS-1", "HEADLESS-2")
PLACEMENT = {OUTPUTS[0]: (1080, 420), OUTPUTS[1]: (0, 0)}


def wait_for(condition, timeout=4):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            if value := condition():
                return value
        except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError):
            pass
        time.sleep(.06)
    raise AssertionError("Timed out waiting for " + repr(condition))


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def replace(path, value):
    temporary = path.with_suffix(".new")
    temporary.write_text(json.dumps(value) + "\n")
    temporary.replace(path)


class HyprlandFixture:
    def __init__(self, directory):
        directory.mkdir(parents=True)
        self.clients = []
        self.event_clients = []
        self.monitors = [
            {"id": index, "name": name, "description": name, "width": 1920, "height": 1080,
             "refreshRate": 60, "x": PLACEMENT[name][0], "y": PLACEMENT[name][1], "scale": 1,
             "transform": 3 if index else 0, "focused": not index, "dpmsStatus": True,
             "activeWorkspace": {"id": index + 1, "name": str(index + 1)},
             "specialWorkspace": {"id": 0, "name": ""}, "reserved": [0, 0, 0, 0]}
            for index, name in enumerate(OUTPUTS)
        ]
        for name, handler in ((".socket.sock", self.reply), (".socket2.sock", self.subscribe)):
            server = socket.socket(socket.AF_UNIX)
            server.bind(str(directory / name))
            server.listen(16)
            threading.Thread(target=handler, args=(server,), daemon=True).start()

    def reply(self, server):
        while True:
            connection, _ = server.accept()
            with connection:
                command = connection.recv(4096).decode().strip()
                if "monitors" in command:
                    payload = self.monitors
                elif "clients" in command:
                    payload = self.clients
                elif "workspaces" in command:
                    payload = [{"id": monitor["id"] + 1, "name": str(monitor["id"] + 1),
                                "monitor": monitor["name"], "monitorID": monitor["id"],
                                "windows": 1, "hasfullscreen": False} for monitor in self.monitors]
                elif "getoption" in command:
                    payload = {"int": 16}
                else:
                    payload = []
                try:
                    connection.sendall(json.dumps(payload).encode())
                except BrokenPipeError:
                    pass

    def subscribe(self, server):
        while True:
            connection, _ = server.accept()
            self.event_clients.append(connection)

    def event(self, name, data):
        for connection in self.event_clients[:]:
            try:
                connection.sendall(f"{name}>>{data}\n".encode())
            except (BrokenPipeError, ConnectionResetError):
                self.event_clients.remove(connection)
                connection.close()

    def fullscreen(self, state):
        self.clients = [{"address": "0x1234", "monitor": 0, "workspace": {"id": 1, "name": "1"},
                         "at": [1100, 445], "size": [1780, 980], "floating": False,
                         "mapped": True, "visible": True, "hidden": False, "pinned": False,
                         "fullscreen": state, "fullscreenClient": 0, "focusHistoryID": 0,
                         "class": "phase1-fixture", "title": "Phase 1 fixture", "pid": os.getpid()}]
        self.event("fullscreen", str(int(state > 0)))

    def pointer(self, output, action, x, y):
        offset_x, offset_y = PLACEMENT[output]
        self.event("custom", f"christmas-pointer|{action}|{offset_x+x}|{offset_y+y}")


class Fixture:
    def __init__(self, root):
        self.root = root
        self.runtime = root / "runtime"
        self.runtime.mkdir(mode=0o700)
        self.env = {key: os.environ[key] for key in ("PATH", "LANG") if key in os.environ}
        for name in ("home", "config", "cache", "data", "state"):
            (root / name).mkdir()
        self.env.update(HOME=str(root / "home"), XDG_RUNTIME_DIR=str(self.runtime),
                        XDG_CONFIG_HOME=str(root / "config"), XDG_CACHE_HOME=str(root / "cache"),
                        XDG_DATA_HOME=str(root / "data"), XDG_STATE_HOME=str(root / "state"),
                        QT_QPA_PLATFORM="wayland", QT_QUICK_BACKEND="software", LIBGL_ALWAYS_SOFTWARE="1",
                        HYPRLAND_INSTANCE_SIGNATURE="phase1-fixture")
        self.hyprland = HyprlandFixture(self.runtime / "hypr/phase1-fixture")
        config = root / "sway.conf"
        config.write_text(
            "default_border none\n"
            "output HEADLESS-1 mode 1920x1080 position 1080 420 bg #131821 solid_color\n"
            "output HEADLESS-2 mode 1920x1080 transform 270 position 0 0 bg #131821 solid_color\n"
        )
        self.compositor = self.start(
            "sway", ["sway", "-c", str(config)],
            WLR_BACKENDS="headless", WLR_RENDERER="pixman", WLR_HEADLESS_OUTPUTS="2",
        )
        try:
            display = wait_for(lambda: next(iter(self.runtime.glob("wayland-*.lock")), None))
            self.env["WAYLAND_DISPLAY"] = display.name.removesuffix(".lock")
            wait_for(lambda: (self.runtime / self.env["WAYLAND_DISPLAY"]).is_socket())
            control = wait_for(lambda: next(iter(self.runtime.glob("sway-ipc.*.sock")), None))
            outputs = self.capture(["swaymsg", "-s", str(control), "-t", "get_outputs"])
            geometry = {output["name"]: (output["rect"]["width"], output["rect"]["height"])
                        for output in json.loads(outputs) if output["active"]}
            assert geometry == {OUTPUTS[0]: (1920, 1080), OUTPUTS[1]: (1080, 1920)}, geometry
        except BaseException:
            stop(self.compositor)
            raise

    def start(self, log, command, **extra_env):
        with (self.root / (log + ".log")).open("w") as output:
            return subprocess.Popen(command, env=self.env | extra_env, stdout=output, stderr=output)

    def capture(self, command):
        return subprocess.check_output(command, env=self.env, stderr=subprocess.DEVNULL, text=True, timeout=2)

    def copy(self, name, before=None):
        project = self.root / name
        shutil.copytree(PROJECT / "src", project / "src")
        shutil.copytree(PROJECT / "bin", project / "bin")
        (project / "config").mkdir()
        config = before / "config" if before else PROJECT / "config"
        shutil.copy2(config / "defaults.json", project / "config/defaults.json")
        settings = config / "settings.json"
        shutil.copy2(settings if settings.is_file() else config / "defaults.json", project / "config/settings.json")
        if before:
            for name in ("Overlay.qml", "shell.qml"):
                shutil.copy2(before / "src" / name, project / "src" / name)
        return project

    def launch(self, project, log):
        process = self.start(log, ["quickshell", "-p", str(project / "src/shell.qml"), "--no-color"],
                             CHRISTMAS_OVERLAY_CONFIG_DIR=str(project / "config"),
                             CHRISTMAS_OVERLAY_STATE_DIR=str(project / "config"))
        try:
            for output in OUTPUTS:
                wait_for(lambda: self.stats(project, output)["flakes"] > 0)
            return process
        except BaseException:
            stop(process)
            raise AssertionError((self.root / (log + ".log")).read_text())

    def ipc(self, project, target, method, *arguments):
        return self.capture(["quickshell", "ipc", "-p", str(project / "src/shell.qml"),
                             "call", target, method, *arguments]).strip()

    def stats(self, project, output):
        return json.loads(self.on_output(project, output, "stats"))

    def on_output(self, project, output, method, *arguments):
        return self.ipc(project, "overlay_" + output.replace("-", "_"), method, *arguments)


def check_settings(fixture):
    project = fixture.copy("settings")
    settings_path = project / "config/settings.json"
    defaults_path = project / "config/defaults.json"
    last_good = settings_path.with_suffix(".json.last-good")
    settings = json.loads(settings_path.read_text())
    defaults_bytes = defaults_path.read_bytes()
    writer = ["python3", str(project / "bin/update-settings.py"), str(settings_path)]

    def cli(*args):
        return subprocess.run([*writer, *args], env=fixture.env, capture_output=True, text=True, timeout=3)

    process = fixture.launch(project, "settings")
    try:
        for output in OUTPUTS:
            baseline = json.loads(fixture.on_output(project, output, "flakeDebug"))
            assert baseline["windowVisible"] and baseline["repeaterCount"] == baseline["configured"]
            assert not fixture.stats(project, output)["usingRecoveryBank"]
        flakes = [fixture.stats(project, output)["flakes"] for output in OUTPUTS]
        wait_for(lambda: json.loads(last_good.read_text()) == settings)
        for invalid in (None, [], {}, settings | {"maxParticles": 301}, settings | {"opacity": "0.6"},
                        settings | {"barMonitors": ["HEADLESS-1\n"]}):
            replace(settings_path, invalid)
            wait_for(lambda: "Could not load Christmas Overlay settings" in fixture.ipc(project, "christmas", "status"))
            assert [fixture.stats(project, output)["flakes"] for output in OUTPUTS] == flakes
            bad_bytes = settings_path.read_bytes()
            result = cli("density", "47")
            assert result.returncode and "Traceback" not in result.stderr
            assert cli("--read").returncode and settings_path.read_bytes() == bad_bytes
            replace(settings_path, settings)
            wait_for(lambda: fixture.ipc(project, "christmas", "status") == "running")

        replace(defaults_path, json.loads(defaults_bytes) | {"fps": "bogus"})
        wait_for(lambda: "Invalid setting: fps" in fixture.ipc(project, "christmas", "status"))
        before = settings_path.read_bytes()
        assert cli("--defaults").returncode and settings_path.read_bytes() == before
        replace(defaults_path, {"fps": 24})
        assert cli("--defaults").returncode and settings_path.read_bytes() == before
        replace(defaults_path, json.loads(defaults_bytes))
        wait_for(lambda: fixture.ipc(project, "christmas", "status") == "running")
        assert cli("--defaults").returncode == 0 and json.loads(settings_path.read_text()) == json.loads(defaults_bytes)
        wait_for(lambda: last_good.read_bytes() == settings_path.read_bytes())

        assert cli("density", "50").returncode == 0
        wait_for(lambda: all(fixture.stats(project, o)["flakes"] == 103 for o in OUTPUTS))
        wait_for(lambda: last_good.read_bytes() == settings_path.read_bytes())
        stop(process)
        replace(settings_path, None)
        process = fixture.launch(project, "settings-restart")
        assert all(fixture.stats(project, o)["flakes"] == 103 for o in OUTPUTS)
        assert settings_path.read_text().strip() == "null"
        assert "Could not load" in fixture.ipc(project, "christmas", "status")
        stop(process)
        last_good.unlink()
        process = fixture.launch(project, "settings-factory-fallback")
        assert all(fixture.stats(project, o)["flakes"] == 87 for o in OUTPUTS)
        assert settings_path.read_text().strip() == "null" and not last_good.exists()
    finally:
        stop(process)
    print("PASS C01 rejected malformed live settings/defaults; valid reset and edits reached both outputs; restart used last-good",
          flush=True)


def check_persistence(fixture):
    project = fixture.copy("persistence")
    folder = project / "config"
    settings = json.loads((folder / "settings.json").read_text())
    replace(folder / "settings.json", settings | {"snowfall": False, "snowplow": False,
                                                  "devTestMode": True, "windowSnow": False})
    first, second = OUTPUTS
    bank = folder / f"snow-{first}.json"
    good_bank = folder / f"snow-{second}.json"
    recovery = bank.with_suffix(".json.recovery")
    replace(bank, {"version": 2, "w": 1920, "cells": [6, "bad", None, 8] + [8] * 236, "lastPlowAt": -3})
    damaged_bytes = bank.read_bytes()
    healthy_cells = [2 + cell / 14 for cell in range(135)]
    healthy_mean = statistics.mean(healthy_cells)
    replace(good_bank, {"version": 2, "w": 1080, "cells": healthy_cells, "lastPlowAt": 0})
    original_good_bank = good_bank.read_bytes()
    first_men = folder / f"snowmen-{first}.json"
    second_men = folder / f"snowmen-{second}.json"
    keep = {"x": 175, "r": [27, 19, 12]}
    move = {"x": 385, "r": [25, 17, 9]}
    replace(first_men, [None, keep, {"x": 315, "r": [9, 17, 25]}, move])
    replace(second_men, [keep])
    unrelated_bytes = second_men.read_bytes()

    process = fixture.launch(project, "persistence")
    try:
        status = fixture.stats(project, first)
        assert status["usingRecoveryBank"] and 7.9 < status["meanHeight"] < 8
        assert status["snowmen"] == 2 and [man["x"] for man in status["snowmanState"]] == [175, 385]
        other = fixture.stats(project, second)
        assert not other["usingRecoveryBank"] and abs(other["meanHeight"] - healthy_mean) < 1e-9
        assert other["snowmen"] == 1
        assert fixture.on_output(project, first, "devFill", "14") == "filled"
        wait_for(lambda: len(json.loads(recovery.read_text())["cells"]) == 240, 5)
        assert bank.read_bytes() == damaged_bytes
        stop(process)

        process = fixture.launch(project, "persistence-restart")
        assert fixture.stats(project, first)["meanHeight"] == 14
        assert fixture.stats(project, first)["snowmen"] == 2
        assert abs(fixture.stats(project, second)["meanHeight"] - healthy_mean) < 1e-9
        assert good_bank.read_bytes() == original_good_bank
        first_men.unlink()
        first_men.mkdir()
        status = fixture.stats(project, first)
        first_y = status["snowmanState"][1]["foot"] - move["r"][0]
        fixture.hyprland.pointer(first, "down", move["x"], first_y)
        wait_for(lambda: fixture.stats(project, first)["dragging"])
        fixture.hyprland.pointer(first, "move", 525, first_y)
        time.sleep(.18)
        fixture.hyprland.pointer(first, "up", 525, first_y)
        waiting = wait_for(lambda: (status if (status := fixture.stats(project, first))["snowmanSaveError"] else None))
        assert waiting["snowmanSavePending"] and waiting["snowmanState"][1]["x"] == 525
        assert str(first_men) in fixture.ipc(project, "christmas", "status")

        original_y = waiting["snowmanState"][0]["foot"] - keep["r"][0]
        fixture.hyprland.pointer(first, "down", keep["x"], original_y)
        wait_for(lambda: fixture.stats(project, first)["dragging"])
        fixture.hyprland.pointer(first, "up", keep["x"], original_y)
        wait_for(lambda: not fixture.stats(project, first)["dragging"])
        fixture.hyprland.pointer(first, "down", keep["x"], original_y)
        wait_for(lambda: fixture.stats(project, first)["snowmen"] == 1)
        # Leave the obstruction through at least one retry, then make it writable.
        time.sleep(1.1)
        assert fixture.stats(project, first)["snowmanSavePending"] and first_men.is_dir()
        first_men.rmdir()
        latest = [{"x": 525, "r": move["r"]}]
        wait_for(lambda: json.loads(first_men.read_text()) == latest, 7)
        wait_for(lambda: not fixture.stats(project, first)["snowmanSavePending"])
        assert not fixture.stats(project, first)["snowmanSaveError"]
        assert second_men.read_bytes() == unrelated_bytes and bank.read_bytes() == damaged_bytes
        stop(process)

        process = fixture.launch(project, "persistence-saved")
        assert [man["x"] for man in fixture.stats(project, first)["snowmanState"]] == [525]
        assert [man["x"] for man in fixture.stats(project, second)["snowmanState"]] == [175]
        if os.geteuid() != 0:
            # Keep the old file readable while making an atomic replacement fail at the writer.
            saved_bytes = first_men.read_bytes()
            folder.chmod(0o500)
            try:
                y = fixture.stats(project, first)["snowmanState"][0]["foot"] - move["r"][0]
                fixture.hyprland.pointer(first, "down", 525, y)
                wait_for(lambda: fixture.stats(project, first)["dragging"])
                fixture.hyprland.pointer(first, "move", 655, y)
                time.sleep(.18)
                fixture.hyprland.pointer(first, "up", 655, y)
                wait_for(lambda: fixture.stats(project, first)["snowmanSaveError"])
                time.sleep(1.1)
                assert fixture.stats(project, first)["snowmanSavePending"]
                assert first_men.read_bytes() == saved_bytes
            finally:
                folder.chmod(0o700)
            wait_for(lambda: json.loads(first_men.read_text()) == [{"x": 655, "r": move["r"]}], 7)
            wait_for(lambda: not fixture.stats(project, first)["snowmanSavePending"])
            assert not fixture.stats(project, first)["snowmanSaveError"]
            print("PASS C04 real atomic write failure kept the previous bytes; unchanged pending payload retried", flush=True)
    finally:
        stop(process)
    print("PASS C02 repaired and resumed the bank without replacing original; C03 retained valid snowmen; "
          "C04 retained, retried and restored the latest edit", flush=True)


def check_fullscreen(fixture):
    project = fixture.copy("fullscreen")
    process = fixture.launch(project, "fullscreen")
    try:
        for state in (0, 1, 2, 3, 1, 0):
            fixture.hyprland.fullscreen(state)
            paused = bool(state & 2)
            wait_for(lambda: fixture.stats(project, OUTPUTS[0])["fullscreenPaused"] == paused)
            # Include the compositor-event debounce even if two adjacent states should map the same way.
            time.sleep(.45)
            first, second = [fixture.stats(project, output) for output in OUTPUTS]
            visible = [json.loads(fixture.on_output(project, output, "flakeDebug"))["windowVisible"] for output in OUTPUTS]
            assert visible == [not paused, True], (state, visible)
            time.sleep(.16)
            after = [fixture.stats(project, output)["windTime"] for output in OUTPUTS]
            assert (after[0] == first["windTime"] if paused else after[0] > first["windTime"]), (state, after)
            assert after[1] > second["windTime"]
    finally:
        fixture.hyprland.fullscreen(0)
        stop(process)
    print("PASS C05 fullscreen 0/1 stayed visible; 2/3 paused only the affected output; resumed", flush=True)


def process_sample(pid):
    proc = Path(f"/proc/{pid}")
    fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
    cpu = (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    rss = next(line for line in (proc / "status").read_text().splitlines() if line.startswith("VmRSS:"))
    return cpu, int(rss.split()[1]) / 1024


def benchmark(fixture, before, duration):
    old = fixture.copy("baseline", before)
    new = fixture.copy("updated")
    for name in ("Engine.js", "WindowSnow.js"):
        shutil.copy2(before / "src" / name, old / "src" / name)
    settings = json.loads((old / "config/settings.json").read_text())
    settings.update(snowplow=False, barMonitors=list(OUTPUTS))
    for project in (old, new):
        replace(project / "config/settings.json", settings)

    for index, (label, project) in enumerate((("before", old), ("after", new), ("before", old), ("after", new))):
        process = fixture.launch(project, f"benchmark-{index}-{label}")
        try:
            time.sleep(.7)
            for output in OUTPUTS:
                fixture.on_output(project, output, "resetMetrics")
            t0 = time.monotonic()
            start, rss = process_sample(process.pid)
            memory = [rss]
            for interval in range(1, 6):
                time.sleep(max(0, t0 + duration * interval / 5 - time.monotonic()))
                end, rss = process_sample(process.pid)
                memory.append(rss)
            elapsed = time.monotonic() - t0
            stats = {output: fixture.stats(project, output) for output in OUTPUTS}
            print(json.dumps({"scenario": label, "seconds": elapsed,
                              "cpuPercentOneCore": 100 * (end - start) / elapsed,
                              "rssMeanMiB": statistics.mean(memory),
                              "outputs": {output: {"flakes": status["flakes"], "crystals": status["crystals"],
                                                  "metrics": status["metrics"]} for output, status in stats.items()}}),
                  flush=True)
        finally:
            stop(process)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, help="Optional pre-Phase-1 backup for matched profiles")
    parser.add_argument("--seconds", type=float, default=15, help="Seconds per benchmark sample")
    args = parser.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="christmas-phase1-test-") as temporary:
        fixture = Fixture(Path(temporary))
        try:
            check_settings(fixture)
            check_persistence(fixture)
            check_fullscreen(fixture)
            if args.before:
                benchmark(fixture, args.before.resolve(), args.seconds)
        except BaseException:
            for log in sorted(fixture.root.glob("*.log")):
                print(log.name, "\n" + log.read_text()[-1500:], flush=True)
            raise
        finally:
            stop(fixture.compositor)


if __name__ == "__main__":
    main()
