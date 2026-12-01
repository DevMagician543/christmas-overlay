# Christmas Overlay

A click-through winter layer for Hyprland. Snow falls across your desktop, builds up along the bottom, and feeds the same simulation that a miniature plow clears and that you can use to roll snowballs.

**Preview** · Screenshots and a short demo will be added after the initial beta.

## What it does

- Layered classic flakes and rotating crystals with smooth wind and gusts.
- Persistent snowbanks, optional snow on floating windows, and a working snowplow.
- Middle-drag snowballs, stack three to build a snowman, or lift and throw a finished one.
- Optional sidebar garland and Caelestia Nexus settings.
- Per-output overlays that can pause over genuine fullscreen windows.

## Requirements

The beta targets Arch-based Linux with Hyprland **0.57.x** and its Lua configuration API, Quickshell **0.3.1 or later** with Hyprland support and Qt 6 Wayland, a user systemd instance, Bash, Python 3, and the standard coreutils and util-linux tools. Git is needed to clone and update.

The original desktop implementation was exercised on CachyOS with Hyprland 0.57.2 and Quickshell 0.3.1. The portable installer and release renderer were checked on a private software Wayland compositor with a simulated Hyprland event stream. A native fresh-install run and native GPU presentation measurements remain open for the beta.

Use your distribution's packages or build Quickshell following its upstream instructions. The installer uses your existing dependencies and your logged-in user account. Run it from a terminal in your Hyprland session. Other Hyprland versions, distributions, and compositors are outside the tested target.

## Install, start, and stop

```bash
git clone https://github.com/Nazar1Kazakov/christmas-overlay.git
cd christmas-overlay
./bin/install.sh

~/.local/bin/christmas-mode on
~/.local/bin/christmas-mode status
~/.local/bin/christmas-mode off
```

Add `~/.local/bin` to your shell's `PATH` to use `christmas-mode` directly. Installation adds a controller link and a user service. It leaves the overlay stopped. `on` and `off` operate on the current session. They leave login startup settings alone.

The installed app lives under `${XDG_DATA_HOME:-$HOME/.local/share}/christmas-overlay`. Preferences are in `${XDG_CONFIG_HOME:-$HOME/.config}/christmas-overlay/settings.json`. Snowbanks and snowmen live in `${XDG_STATE_HOME:-$HOME/.local/state}/christmas-overlay`. The user unit is under `${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user`.

### Optional middle-button interaction

```bash
./bin/install.sh --with-input
hyprctl reload
```

This adds one marked `dofile` block to a regular Hyprland `hyprland.lua`. For a custom or symlinked Lua configuration, add this to the Lua file you manage:

```lua
local data = os.getenv("XDG_DATA_HOME")
if not data or data:sub(1, 1) ~= "/" then
    data = os.getenv("HOME") .. "/.local/share"
end
dofile(data .. "/christmas-overlay/current/hyprland/christmas-pointer.lua")
```

Hold the middle button near the bottom snowbank and roll sideways to gather snow. Middle-drag a ball to roll or lift it, then release to drop it. Stack three balls from largest to smallest to assemble a snowman. It persists across restarts. A gentle drop leaves it in one piece, and a hard throw can break it. Double middle-click a snowman to remove it. Loose balls last for the current overlay session.

**The underlying application can also receive the middle-click.** The bridge uses a non-consuming Hyprland binding. Choose a clear edge if the application under the pointer has an action such as middle-click paste or autoscroll.

### Optional Caelestia Nexus settings

```bash
./bin/install.sh --with-nexus
```

On the tested Nexus layout, the installer registers one Christmas page in **Nexus → Background elements → Christmas**. It checks the existing page stack and refuses layouts it cannot safely patch. The page becomes available when the Caelestia shell next loads Nexus. If this option fails, install the core overlay and use the CLI below. Flags can be combined.

## Configure

Use `christmas-mode status` to see which effects are enabled. The installed writer validates changes and applies them live when the overlay is running.

```bash
christmas-mode configure snowflakeStyle mixed crystalRatio 0.30 crystalRotation true
christmas-mode configure depthIntensity 50 windStrength 25 windGusts true
christmas-mode set windowSnow on
christmas-mode snow-style powder
christmas-mode plow
christmas-mode reset-settings
```

`plow` calls the actual truck on the running outputs. `reset-settings` restores factory preferences and keeps snowbanks and snowmen. `reset-snow --yes` explicitly clears saved snow after stopping the overlay. See [shipped defaults](config/defaults.json) and the [settings schema](src/settings-schema.json) for all settings and accepted ranges.

A fresh install selects the focused output for the garland. To select a different output or several outputs, find their names with `hyprctl monitors` and pass a JSON list, for example `christmas-mode configure barMonitors '["eDP-1","HDMI-A-1"]'`. Factory reset clears this screen selection.

## Update or uninstall

```bash
christmas-mode off
git pull --ff-only
./bin/install.sh
# Start when wanted
christmas-mode on
```

Keep the Git clone for updates. Installed files are copied to a versioned payload. The installer switches versions only while the overlay is stopped, leaves your settings in place, and reuses the already installed optional integrations.

```bash
./bin/uninstall.sh
```

The uninstaller stops the managed service and removes its files, links, and marked integration blocks. Preferences and saved snow remain available for a later reinstall. To also remove saved settings, snowbanks, and snowmen, explicitly use `./bin/uninstall.sh --remove-data`. Remove any hand-written Lua hook yourself and run `hyprctl reload` if you enabled middle-button input.

## Troubleshooting

- For startup errors, check `journalctl --user -u christmas-overlay.service -b`. Run the controller from a Hyprland terminal so it can find the correct compositor socket.
- If an installer reports an existing path, inspect it and retain anything from another installation. The public installer cannot adopt the older developer layout automatically.
- If a preference file is damaged, preserve it for inspection. The overlay can use its last validated settings or factory defaults. `christmas-mode reset-settings` replaces preferences on request.
- Snow on windows is conservative. It targets visible floating windows with suitable straight top edges and uses Hyprland’s exposed geometry to approximate occlusion.
- The beta caps snowfall rendering at 24 FPS by default and uses small cached crystal textures. Reduce `density`, `maxParticles`, or `fps` if your desktop needs less work. App callback timing and compositor presentation timing are different measurements.
- The garland is drawn along the left edge of the selected output. Other sidebar positions and custom shell geometry may need manual screen selection or disabling the garland.

## Contributing

Use [Issues](https://github.com/Nazar1Kazakov/christmas-overlay/issues) for bugs and ideas. See [CONTRIBUTING.md](CONTRIBUTING.md) for private test commands and [SECURITY.md](SECURITY.md) for reporting security issues.

Christmas Overlay is licensed under [MIT](LICENSE). Quickshell, Hyprland, Caelestia, and Qt remain separate dependencies under their own licenses. The four crystal textures are original project artwork.
