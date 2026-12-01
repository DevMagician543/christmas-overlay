.pragma library

function directory(override, xdg, home, fallback) {
    if (override?.startsWith("/")) return override;
    const base = xdg?.startsWith("/") ? xdg : home + "/" + fallback;
    return base + "/christmas-overlay";
}
