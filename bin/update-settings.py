import fcntl
import json
import os
from pathlib import Path
import stat
import sys
import tempfile


with (Path(__file__).resolve().parents[1] / "src/settings-schema.json").open() as source:
    SCHEMA = json.load(source)
SWITCHES = set(SCHEMA["booleans"])
LIMITS = SCHEMA["numbers"]
INTEGER_SETTINGS = set(SCHEMA["integers"])
CHOICES = SCHEMA["choices"]
FACTORY_KEYS = SWITCHES | LIMITS.keys() | CHOICES.keys() | {"barMonitors"}


def valid_monitor(name):
    return isinstance(name, str) and bool(name) and name.isascii() and all(
        c.isalnum() or c in "-_." for c in name
    )


def valid_value(key, value):
    if key in SWITCHES:
        return type(value) is bool
    if key in CHOICES:
        return value in CHOICES[key]
    if key == "barMonitor":
        return valid_monitor(value)
    if key == "barMonitors":
        return isinstance(value, list) and all(valid_monitor(name) for name in value)
    if key in LIMITS and type(value) in (int, float):
        low, high = LIMITS[key]
        return low <= value <= high and (
            key not in INTEGER_SETTINGS or type(value) is int or value.is_integer()
        )
    return False


def read_settings(source, *, complete=False):
    def reject_constant(constant):
        raise ValueError(f"Invalid JSON number: {constant}")

    data = json.load(source, parse_constant=reject_constant)
    if not isinstance(data, dict):
        raise ValueError("Expected a Christmas Overlay settings object.")
    required = FACTORY_KEYS if complete else SCHEMA["required"]
    for key in sorted(required):
        if key not in data:
            raise ValueError(f"Missing setting: {key}")
    for key, value in data.items():
        if (key in FACTORY_KEYS or key == "barMonitor") and not valid_value(key, value):
            raise ValueError(f"Invalid setting: {key}")
    return data


def parse(key, text):
    value = text
    if key in SWITCHES and text in ("true", "false"):
        value = text == "true"
    elif key in LIMITS:
        value = float(text)
        if value.is_integer():
            value = int(value)
    elif key == "barMonitors":
        value = json.loads(text)
    if key != "barEdge" and valid_value(key, value):
        return list(dict.fromkeys(value)) if key == "barMonitors" else value
    raise ValueError(f"Invalid value for {key}: {text}")


def physics_conflicts(settings):
    problems = {}
    threshold = settings.get("plowThreshold", 29)
    maximum = settings.get("maxSnowHeight", 34)
    residual = settings.get("plowResidualHeight", 4.5)
    initial = settings.get("initialBallMass", 5.5)
    minimum = settings.get("minimumBallMass", 2.2)
    if threshold > maximum:
        problems["plow-cap"] = (threshold - maximum,
            "Automatic plow threshold must be at or below Maximum snow height.")
    if residual > 0 and threshold <= residual + 1:
        problems["plow-trail"] = (residual + 1 - threshold,
            "Automatic plow threshold must be more than 1 px above a nonzero plow residual.")
    if initial < minimum:
        problems["gathering"] = (minimum - initial,
            "Starting snowball mass must be at least Minimum snowball mass.")
    return problems


def update(path, changes, *, replace=False):
    directory = os.open(path.parent, os.O_DIRECTORY)
    try:
        # Read inside the lock so simultaneous Nexus and CLI updates are merged.
        fcntl.flock(directory, fcntl.LOCK_EX)
        try:
            with path.open() as source:
                mode = stat.S_IMODE(os.fstat(source.fileno()).st_mode)
                settings = {} if replace else read_settings(source)
        except FileNotFoundError:
            if not replace:
                raise
            mode = 0o600
            settings = {}
        migrate_monitor = "barMonitors" in changes and "barMonitor" in settings
        if not replace and not migrate_monitor and all(
            key in settings and settings[key] == value for key, value in changes.items()
        ):
            return
        if migrate_monitor:
            settings.pop("barMonitor")
        candidate = settings | changes
        existing_problems = {} if replace else physics_conflicts(settings)
        for problem, (amount, message) in physics_conflicts(candidate).items():
            # Keep legacy preferences intact. Permit unrelated edits and gradual repair.
            if problem not in existing_problems or amount > existing_problems[problem][0] + 1e-9:
                raise ValueError(message)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".settings-")
        try:
            with os.fdopen(fd, "w") as output:
                os.fchmod(output.fileno(), mode)
                json.dump(candidate, output, indent=2, allow_nan=False)
                output.write("\n")
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
    finally:
        os.close(directory)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("Expected a settings path followed by --defaults or key and value pairs.")
    path = Path(sys.argv[1])
    args = sys.argv[2:]
    try:
        if args == ["--defaults"]:
            with path.with_name("defaults.json").open() as source:
                defaults = read_settings(source, complete=True)
            update(path, defaults, replace=True)
        elif args == ["--read"]:
            with path.open() as source:
                settings = read_settings(source)
            for problem, (_, message) in physics_conflicts(settings).items():
                fallback = ("Snowball creation uses the minimum as its target." if problem == "gathering"
                            else "Snowplow is manual-only until this is adjusted.")
                print(f"{message} {fallback}", file=sys.stderr)
            print(json.dumps(settings, allow_nan=False))
        else:
            if len(args) % 2:
                raise ValueError("Expected key and value pairs.")
            changes = {key: parse(key, value) for key, value in zip(args[::2], args[1::2])}
            if "barMonitor" in changes:
                legacy = changes.pop("barMonitor")
                changes.setdefault("barMonitors", [legacy])
            update(path, changes)
    except (OSError, ValueError) as error:
        sys.exit(str(error))
