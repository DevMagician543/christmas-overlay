.pragma library

function isFullscreen(state) {
    // Hyprland's internal state uses bit 0 for maximized and bit 1 for fullscreen.
    return Number.isInteger(state) && state >= 0 && (state & 2) !== 0;
}

function workspaceKey(workspace) {
    if (!workspace) return "";
    // Hyprland 0.57 uses addresses for special workspaces, without a numeric ID.
    if (typeof workspace.address === "string") return workspace.address;
    if (workspace.id != null && workspace.id !== 0) return String(workspace.id);
    return workspace.name || "";
}

function monitorWindows(toplevels, monitor) {
    const active = workspaceKey(monitor.activeWorkspace);
    const special = workspaceKey(monitor.specialWorkspace);
    const windows = [];
    for (const toplevel of toplevels) {
        const client = toplevel.lastIpcObject;
        if (!client || client.monitor !== monitor.id || client.hidden ||
            client.mapped === false || client.visible === false)
            continue;
        const workspace = workspaceKey(client.workspace);
        const onSpecial = special !== "" && workspace === special;
        if (!onSpecial && !client.pinned && (!active || workspace !== active))
            continue;
        windows.push({ client, onSpecial });
    }
    return windows;
}

function covered(window, windows, left, right) {
    const client = window.client;
    const top = client.at[1];
    const middleLeft = left + (right - left) / 4;
    const middleRight = right - (right - left) / 4;
    return windows.some(other => {
        if (other === window || (!other.onSpecial && window.onSpecial)) return false;
        const above = (other.onSpecial && !window.onSpecial) || other.client.fullscreen > 0 ||
            (other.client.floating && other.client.focusHistoryID >= 0 &&
             other.client.focusHistoryID < client.focusHistoryID);
        const { at, size } = other.client;
        return above && at && size && at[0] < middleRight && at[0] + size[0] > middleLeft &&
            at[1] <= top + 1 && at[1] + size[1] > top;
    });
}

function reconcileCaps(previous, windows, monitor, width, height, cellSize, maxDepth, rounding, withdrawn) {
    const next = [];
    for (const window of windows) {
        const client = window.client;
        if (!client.floating || client.fullscreen > 0 || !client.address || !client.at || !client.size)
            continue;
        const [windowWidth, windowHeight] = client.size;
        if (windowWidth >= width * 0.85 && windowHeight >= height * 0.8) continue;

        // Snow sits on the straight top segment. Leave the curved corners clear.
        const corner = Math.ceil(Math.min(rounding, windowWidth / 2, windowHeight / 2)) + 2;
        const left = Math.max(monitor.x, client.at[0] + corner);
        const right = Math.min(monitor.x + width, client.at[0] + windowWidth - corner);
        const y = client.at[1] - monitor.y;
        const w = right - left;
        if (y < maxDepth || y >= height - maxDepth || covered(window, windows, left, right))
            continue;

        const prior = previous.find(cap => cap.key === client.address);
        if (w < 64) {
            if (prior && withdrawn) withdrawn.push(prior);
            continue;
        }
        const x = left - monitor.x;
        if (prior && prior.x === x && prior.y === y && prior.w === w) {
            next.push(prior);
            continue;
        }
        const count = Math.ceil(w / cellSize);
        const cells = prior ? prior.cells.slice(0, count) : [];
        while (cells.length < count) cells.push(0);
        next.push({ key: client.address, x, y, w, cells, revision: 0 });
    }
    // A flake crossing several edges lands on the highest one first.
    next.sort((a, b) => a.y - b.y || a.x - b.x);
    return next.length === previous.length && next.every((cap, i) => cap === previous[i]) ? previous : next;
}
