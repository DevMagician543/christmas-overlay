# Contributing to Christmas Overlay

[Back to the README](README.md)

Bug reports, documentation fixes and small, focused patches are welcome.

- [Open an issue](https://github.com/Nazar1Kazakov/christmas-overlay/issues/new/choose) for a reproducible bug or an idea. Include your Hyprland and Quickshell versions, logical output geometry, reproduction steps and relevant settings. For visual or performance reports, include the configured density, frame rate and which effects were active.
- Use the [security reporting guide](SECURITY.md) for vulnerabilities. Check logs, screenshots and settings for sensitive details before sharing them.
- Give pull requests a short explanation of the expected behavior and what you checked. For changes to settings formats, persistence or geometry, include a reproduction or a regression check.

## Run the checks

The model tests need Node.js. Run them from the checkout.

```bash
for test in tests/*.test.cjs; do node "$test" || exit; done
```

The isolated runtime tests need Python, Quickshell and Sway. The release smoke test also uses Lua, the Hyprland binary and `systemd-analyze`.

```bash
python3 tests/phase1-isolated.py
python3 tests/phase2-isolated.py
python3 tests/phase3-isolated.py
python3 tests/release-smoke.py
```

For Nexus testing, use a compatible installed Caelestia tree, a color scheme, a C compiler, Wayland client headers and Grim.

```bash
python3 tests/phase4-nexus.py --artifacts "$(mktemp -d)"
```

These tests create private Wayland sessions. To check optional registration, pass `--nexus-fixture PATH/TO/modules/nexus` to the release smoke test. Use a compatible read-only copy of your Nexus sources, and identify any mock compositor API when reporting results.

Contributions are licensed under the project's [MIT license](LICENSE).
