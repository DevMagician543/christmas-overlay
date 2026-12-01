# Contributing

Describe your Hyprland and Quickshell versions, logical output geometry, and the steps to reproduce the issue. Share only settings and logs you have reviewed for private information. For visual or performance reports, include the configured density, frame rate, and the effects that were active.

Run the model tests from the checkout with Node.js:

```bash
for test in tests/*.test.cjs; do node "$test" || exit; done
```

The private runtime tests also need Python, Quickshell, and Sway:

```bash
python3 tests/phase1-isolated.py
python3 tests/phase2-isolated.py
python3 tests/phase3-isolated.py
python3 tests/release-smoke.py
```

With a compatible installed Caelestia tree, a color scheme, a C compiler, Wayland client headers, and Grim, run:

```bash
python3 tests/phase4-nexus.py --artifacts "$(mktemp -d)"
```

These tests create private Wayland sessions. Keep rendering and physics changes focused, and include a reproduction or a regression check when changing saved-state formats, settings, or geometry. Clearly mark any test that uses a mock compositor API.

The release smoke test also needs Lua, the Hyprland binary and systemd-analyze. Add `--nexus-fixture PATH/TO/modules/nexus` to check optional registration against a compatible read-only copy of your Nexus sources.

By submitting a contribution, you agree to license it under the project's MIT license.
