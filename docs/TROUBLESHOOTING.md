# Troubleshooting

[Back to the README](../README.md)

## Overlay does not start

Run these commands in a terminal belonging to the current Hyprland Wayland session.

```bash
hyprctl version
quickshell --version
hyprctl monitors
~/.local/bin/christmas-mode status
journalctl --user -u christmas-overlay.service -b -n 100 --no-pager
```

Check the [requirements](INSTALLATION.md#requirements) if the installer reports a missing dependency or unsupported version. If the controller link is missing, verify that installation completed. If the installer says an existing file or user service is unmanaged, identify the previous installation and use its own removal procedure before trying again.

## Mouse interaction unavailable

The core overlay leaves pointer clicks to the application underneath. Install the [optional middle-button bridge](INSTALLATION.md#middle-button-input), check that your Lua configuration loads exactly one bridge, and run `hyprctl reload`. To gather snow, enable Snowballs and Bottom snow and drag along a visible snowbank.

If an application responds to the middle click, choose an uncovered part of the snowbank. This is expected with the non-consuming binding.

## Nexus page missing

Check **Nexus → Background elements → Christmas** after Caelestia next loads Nexus. The installer checks the supported background-page stack before registering the page. A conflict or modified layout can prevent registration. Use [the CLI](CONFIGURATION.md) with a core installation when your Nexus tree is incompatible.

## Output or fullscreen behavior

- Run `hyprctl monitors` to see output names. The left-edge garland appears on the names in `barMonitors`. Check this setting after factory reset or switching outputs.
- True fullscreen windows pause the overlay on their output by default. A maximized window does not. Use `christmas-mode configure pauseOnFullscreen false` to turn off fullscreen pausing, or set it back to `true` to restore the default.
- Sleeping outputs also pause. Window snow targets eligible floating windows and uses Hyprland's exposed geometry to approximate occlusion, so small, covered or nearly full-output windows can be skipped.

## Settings and performance

If the overlay reports damaged settings, preserve a copy of the file before running `christmas-mode reset-settings`. For a lighter snowfall, lower `density`, `maxParticles` or `fps` using [the settings guide](CONFIGURATION.md). The defaults cap snowfall rendering at 24 FPS and use small cached crystal textures.

If you open an [issue](https://github.com/Nazar1Kazakov/christmas-overlay/issues/new/choose), share the app and compositor versions, output layout, settings relevant to the problem and a small log excerpt. Review the excerpt for private paths and unrelated application details first.
