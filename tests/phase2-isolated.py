#!/usr/bin/env python3
"""Verify C06–C10 in a private software Wayland session with copied state."""
import argparse
import json
import math
import os
from pathlib import Path
import runpy
import shutil
import statistics
import subprocess
import tempfile
import time


project_root = Path(__file__).resolve().parents[1]
fixture_api = runpy.run_path(str(project_root / "tests/phase1-isolated.py"))
Fixture = fixture_api["Fixture"]
wait_for = fixture_api["wait_for"]
stop = fixture_api["stop"]
replace = fixture_api["replace"]
sample_process = fixture_api["process_sample"]
OUTPUTS = fixture_api["OUTPUTS"]
WIDTHS = dict(zip(OUTPUTS, (1920, 1080)))
HEIGHTS = dict(zip(OUTPUTS, (1080, 1920)))


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def add_probe(project):
    path = project / "src/Overlay.qml"
    text = path.read_text()
    marker = "        function flakeDebug(): string {"
    check(text.count(marker) == 1, "Unexpected IPC layout")
    text = text.replace(marker, """        function phase2Prime(data: string): string {
            const bank = JSON.parse(data);
            const next = Engine.create(win.modelData.width, win.modelData.height, 7331+win.modelData.width);
            Engine.initialize(next, win.settings, bank);
            win.sim = next;
            win.particleCount = next.flakes.length;
            win.previousTime = Date.now();
            win.lastBottomRevision = -1;
            win.updateVisuals();
            return JSON.stringify({grid:[next.w,next.h],cells:next.cells,flakes:next.flakes});
        }
        function phase2Land(): void {
            const index = 25;
            const x = (index+.5)*Engine.CELL;
            win.sim.cells.fill(win.settings.maxSnowHeight);
            win.sim.cells[index] = 0;
            win.sim.ballFragments = [{x:x,y:win.sim.h,r:1,mass:25,vx:0,vy:0}];
            Engine.stepBallPhysics(win.sim,1/30,win.settings);
            win.sim.windowChunks = [{x:x,y:win.sim.h,r:1,mass:25,vx:0,vy:20,gravity:510,
                drag:.0014,phase:0,delay:0,settle:0,alpha:1,aspect:1}];
            Engine.stepWindowChunks(win.sim,1/30,win.settings);
        }
        function flakeDebug(): string {""",1)
    path.write_text(text)


def run_runtime(fixture):
    project = fixture.copy("phase2")
    add_probe(project)
    directory = project / "config"
    config = directory / "settings.json"
    defaults = directory / "defaults.json"
    settings = json.loads(config.read_text()) | {
        "snowfall": False, "windowSnow": False, "snowplow": False,
        "plowThreshold": 18, "plowResidualHeight": 0, "plowCooldownSeconds": 0,
        "plowSpeed": 300, "devTestMode": True,
    }
    replace(config, settings)
    for output, width in WIDTHS.items():
        replace(directory / f"snow-{output}.json",
                {"version": 2, "w": width, "cells": [30]*(width//8), "lastPlowAt": 0})

    def cli(*args):
        return subprocess.run(["python3", str(project / "bin/update-settings.py"), str(config), *args],
                              env=fixture.env, capture_output=True, text=True, timeout=3)

    def edit(*args):
        result = cli(*args)
        check(result.returncode == 0, result.stderr)

    def both(predicate, timeout=5):
        return wait_for(lambda: all(predicate(fixture.stats(project, output), output) for output in OUTPUTS), timeout)

    original = config.read_bytes()
    for args in (("maxSnowHeight", "10"), ("plowThreshold", "5", "plowResidualHeight", "5"),
                 ("initialBallMass", "1", "minimumBallMass", "10")):
        check(cli(*args).returncode != 0 and config.read_bytes() == original, str(args))
    factory = json.loads(defaults.read_text())
    replace(defaults, factory | {"plowThreshold": 40})
    check(cli("--defaults").returncode != 0 and config.read_bytes() == original, "Invalid factory reset")
    replace(defaults, factory)

    process = fixture.launch(project, "initial")
    try:
        edit("maxSnowHeight", "10", "plowThreshold", "9")
        both(lambda row, output: row["maxHeight"] == 10 and row["bankReserve"] == 20 * (WIDTHS[output]//8))
        for output in OUTPUTS:
            bank = directory / f"snow-{output}.json"
            wait_for(lambda: json.loads(bank.read_text()).get("bankHeightLimit") == 10, 6)
        stop(process)
        process = fixture.launch(project, "low-restart")
        both(lambda row, output: row["maxHeight"] == 10 and row["bankReserve"] == 20 * (WIDTHS[output]//8))

        edit("accumulation", "false", "snowplow", "true", "maxSnowHeight", "6", "plowThreshold", "5")
        time.sleep(.45)
        fixture.ipc(project, "christmas", "plow")
        time.sleep(.8)
        both(lambda row, output: not row["plow"] and row["plowRuns"] == 0 and row["maxHeight"] == 10
             and row["bankReserve"] == 20*(WIDTHS[output]//8))
        edit("snowplow", "false", "maxSnowHeight", "34", "plowThreshold", "18")
        edit("accumulation", "true")
        both(lambda row, output: abs(row["meanHeight"]-30)<1e-8 and row["bankReserve"] == 0)

        # Emulate valid older files with conflicting combinations. They must load as
        # written, keep manual plowing available, and remain editable.
        legacy = json.loads(config.read_text()) | {
            "plowThreshold": 1, "plowResidualHeight": 8, "snowplow": True,
            "initialBallMass": 1, "minimumBallMass": 10,
        }
        replace(config, legacy)
        legacy_bytes = config.read_bytes()
        both(lambda row, output: row["plowConflict"] == "trail")
        reported = cli("--read")
        check(reported.returncode == 0 and "manual-only" in reported.stderr and "minimum" in reported.stderr,
              reported.stderr)
        check(config.read_bytes() == legacy_bytes and json.loads(reported.stdout) == legacy, "Legacy settings rewritten")
        edit("fps", "29")
        edit("plowThreshold", "2")  # Partial repair is allowed.
        check(cli("plowThreshold", "1").returncode != 0, "Worsened a legacy conflict")
        time.sleep(1.2)
        both(lambda row, output: row["plowRuns"] == 0)
        for output in OUTPUTS:
            height = HEIGHTS[output]
            fixture.hyprland.pointer(output, "down", 175, height - 5)
            wait_for(lambda: fixture.stats(project, output)["dragging"])
            fixture.hyprland.pointer(output, "move", 240, height - 5)
            wait_for(lambda: fixture.stats(project, output)["balls"] == 1)
            fixture.hyprland.pointer(output, "up", 240, height - 5)
            wait_for(lambda: not fixture.stats(project, output)["dragging"])
            check(fixture.stats(project, output)["ballMass"][0] >= 10 - 1e-8, "Legacy gathering minimum")
        fixture.ipc(project, "christmas", "plow")
        both(lambda row, output: row["plow"] and row["plowPosition"] > 10)
        edit("accumulation", "false")
        both(lambda row, output: not row["plow"] and row["plowRuns"] == 1)

        # Start a normal automatic zero-residual pass on each output, and verify
        # both completion and a quiet interval with a real zero cooldown.
        edit("snowplow", "false", "plowThreshold", "18", "plowResidualHeight", "0",
             "initialBallMass", "5.5", "minimumBallMass", "2.2", "accumulation", "true")
        for output in OUTPUTS:
            check(fixture.on_output(project, output, "devFill", "26") == "filled", "Development fill failed")
        edit("snowplow", "true")
        both(lambda row, output: row["plowRuns"] == 2 and row["plowPosition"] > 20, 7)
        both(lambda row, output: not row["plow"] and row["maxHeight"] == 0, 12)
        time.sleep(1.3)
        both(lambda row, output: row["plowRuns"] == 2 and row["lastPlowRemoved"] > 25 * (WIDTHS[output]//8))
        edit("snowplow", "false")

        for output in OUTPUTS:
            fixture.on_output(project, output, "phase2Land")
            state = fixture.stats(project, output)
            check(abs(state["ballFragmentLanded"]-25) < 1e-7 and abs(state["windowSnowLanded"]-9) < 1e-7
                  and abs(state["fragmentOverflow"]-16) < 1e-7, (output, state))
        print("PASS C06–C10 through live isolated IPC on landscape and portrait, including writer and restart", flush=True)
    finally:
        stop(process)


def benchmark(fixture, before):
    projects = {"A": fixture.copy("baseline"), "B": fixture.copy("updated")}
    for name in ("Engine.js", "Overlay.qml", "OverlaySettings.qml", "ChristmasPage.qml"):
        path = projects["A"] / "src" / name
        shutil.copy2(before / "src" / name, path)
    for path in projects.values():
        add_probe(path)
    inputs = {
        output: {"version": 2, "w": width, "cells": [round(8.6+.65*math.sin(i/17.1),6) for i in range(width//8)],
                 "lastPlowAt":0}
        for output,width in WIDTHS.items()
    }
    cfg = json.loads((before/"config/settings.json").read_text()) | {"snowplow": False, "barMonitors": list(OUTPUTS)}
    expected = None
    for index, order in enumerate(("AB","BA","BA","AB")):
        for label in order:
            path = projects[label]
            replace(path/"config/settings.json",cfg)
            (path/"config/settings.json.last-good").write_bytes((path/"config/settings.json").read_bytes())
            for output in OUTPUTS:
                replace(path/"config"/f"snow-{output}.json",inputs[output])
                replace(path/"config"/f"snowmen-{output}.json",[])
            process = fixture.launch(path, f"profile-{index}-{label}")
            try:
                loaded = {output: json.loads(fixture.on_output(path,output,"phase2Prime",json.dumps(inputs[output])))
                          for output in OUTPUTS}
                if expected is None:
                    expected = loaded
                check(loaded == expected, "Benchmark did not normalize the loaded simulation")
                time.sleep(4)
                for output in OUTPUTS:
                    fixture.on_output(path, output, "resetMetrics")
                start_cpu, rss = sample_process(process.pid)
                t0=time.monotonic()
                memory=[rss]
                for interval in range(1,5):
                    time.sleep(max(0,t0+3*interval-time.monotonic()))
                    end_cpu,rss=sample_process(process.pid)
                    memory.append(rss)
                elapsed=time.monotonic()-t0
                outputs={out: fixture.stats(path,out) for out in OUTPUTS}
                print(json.dumps({"profile":label,"pair":index+1,"seconds":elapsed,
                                  "cpu":(end_cpu-start_cpu)/elapsed*100,"rss":statistics.mean(memory),
                                  "outputs":{out:{k:row[k] for k in ("flakes","crystals","metrics")}
                                             for out,row in outputs.items()}}),flush=True)
            finally:
                stop(process)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before",type=Path,help="Phase 2 backup for optional normalized A/B")
    args=parser.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="xmas-phase2-tests-") as temporary:
        fixture=Fixture(Path(temporary))
        try:
            run_runtime(fixture)
            if args.before:
                benchmark(fixture,args.before.resolve())
        except BaseException:
            for log in sorted(fixture.root.glob("*.log")):
                print(log.name, "\n"+log.read_text()[-1600:], flush=True)
            raise
        finally:
            stop(fixture.compositor)


if __name__ == "__main__":
    main()
