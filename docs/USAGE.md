# Everyday use

[Back to the README](../README.md)

## Session commands

Use the installed `christmas-mode` controller. If it is outside your `PATH`, run `~/.local/bin/christmas-mode` with the same arguments.

| Command | What it does |
| --- | --- |
| `christmas-mode on` | Start the overlay in the current Hyprland session |
| `christmas-mode off` | Release the overlay surfaces and stop its user service |
| `christmas-mode toggle` | Switch between on and off |
| `christmas-mode status` | Show the service state, enabled features and snowfall styles |
| `christmas-mode plow` | Request a plow pass on running outputs with an enabled snowbank |
| `christmas-mode interact` | Show a brief mouse-control hint |

The bottom bank can trigger the plow automatically. It waits until enough cells reach the configured height and the cooldown has elapsed. A manual request skips the automatic height and cooldown checks and requires both Snowplow and Bottom snow to be enabled.

## Snowballs and snowmen

Enable the [middle-button bridge](INSTALLATION.md#middle-button-input), then use a clear part of the snowbank. The application underneath may also receive the middle click.

1. Hold the middle button near the bottom snowbank and drag sideways. The ball gathers material as it rolls through snow.
2. Middle-drag a ball upward to carry it. Release to place it, or release while moving to throw it. A hard impact can break the ball.
3. Build a snowman by placing a medium ball on a larger one, then a smaller ball on top. The placement guide appears when the sizes and positions are close enough.
4. Middle-drag the finished snowman to lift it. A gentle landing keeps it intact, while a hard landing can break it. Double middle-click it in place to remove it.

Snowbanks and assembled snowmen persist across sessions. Loose balls last for the current overlay session. When making snowballs, leave Bottom snow and Snowballs enabled.

## Multiple displays and fullscreen

Each output has its own overlay and snowbank. Use `hyprctl monitors` to find output names for the garland. With the default `pauseOnFullscreen` setting, a true fullscreen window pauses its output. Maximizing a window leaves the overlay active. Sleeping displays also pause.

[Configure visual effects](CONFIGURATION.md) · [Diagnose problems](TROUBLESHOOTING.md)
