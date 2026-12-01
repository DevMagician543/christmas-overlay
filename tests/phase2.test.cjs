const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const E = vm.createContext({});
vm.runInContext(fs.readFileSync(__dirname + '/../src/Engine.js', 'utf8').replace(/^\.pragma library\n/, ''), E);
const defaults = JSON.parse(fs.readFileSync(__dirname + '/../config/defaults.json', 'utf8'));
const base = {...defaults, density: 0, snowfall: false, snowplow: false, windowSnow: false};

function scene(width, height, settings = base, cells) {
    const s = E.create(width, height, 3841 + width);
    E.initialize(s, settings);
    if (cells !== undefined) s.cells.fill(cells);
    return s;
}

function near(actual, expected, epsilon = 1e-7) {
    assert(Math.abs(actual - expected) <= epsilon, `${actual} != ${expected}`);
}

function bounded(s, max) {
    assert(s.cells.every(cell => Number.isFinite(cell) && cell >= 0 && cell <= max), 'invalid snow cell');
}

function chunk(x, y, mass) {
    return {x, y, mass, r: 1, vx: 0, vy: 20, gravity: 510, drag: .0014,
        phase: 0, delay: 0, settle: 0, alpha: 1, aspect: 1};
}

for (const [w, h] of [[1920, 1080], [1080, 1920]]) {
    // C06. A true zero residual and a fractional residual stay nonnegative at all positions.
    for (const residual of [0, .1, 4.5]) {
        const cfg = {...base, snowplow: true, plowResidualHeight: residual, plowSpeed: 300};
        const s = scene(w, h, cfg, 19);
        const initial = E.mass(s);
        assert(E.callPlow(s, cfg, true));
        assert.equal(s.plow.scale, 1.18);
        let callbacks = 0;
        while (s.plow && callbacks < 1500) {
            E.advancePlow(s, callbacks++ % 7 === 0 ? .11 : .016, cfg);
            bounded(s, cfg.maxSnowHeight);
            const inFlight = s.plow ? s.plow.carried + s.plow.exported : 0;
            near(E.mass(s) + s.exportedSnow + inFlight, initial);
        }
        assert(!s.plow && s.lastPlowRemoved > initial / 2);
        if (!residual) assert.equal(E.maxHeight(s), 0);
        else assert(E.maxHeight(s) <= residual + 1);
        near(E.mass(s) + s.exportedSnow, initial);
    }

    // C07. Clip once, redistribute into actual spare capacity, preserve genuine excess.
    const shaped = scene(w, h, base);
    for (let i = 0; i < shaped.cells.length; i++) shaped.cells[i] = i % 3 ? 5 : 25;
    const shapedMass = E.mass(shaped);
    const cfg = {...base, maxSnowHeight: 12};
    E.reconfigure(shaped, cfg);
    bounded(shaped, 12);
    near(E.mass(shaped), shapedMass);
    assert.equal(shaped.bankReserve, 0);
    const read = E.recoverSnowbank(JSON.parse(JSON.stringify(E.snapshot(shaped))));
    assert(!read.damaged);
    const again = E.create(w, h, 1234);
    E.initialize(again, cfg, read.bank);
    for (let i = 0; i < again.cells.length; i++) near(again.cells[i], shaped.cells[i]);

    const full = scene(w, h, base, 30);
    const total = E.mass(full);
    E.reconfigure(full, cfg);
    bounded(full, 12);
    near(full.bankReserve, 18 * full.cells.length);
    near(E.mass(full) + full.bankReserve, total);
    assert(full.snowDirty);
    const snapshot = JSON.parse(JSON.stringify(E.snapshot(full)));
    const recovered = E.recoverSnowbank(snapshot);
    assert(!recovered.damaged);
    assert(E.recoverSnowbank({...snapshot, bankReserve: -1}).damaged);
    const coldLower = E.create(w, h, 777);
    E.initialize(coldLower, cfg, {...snapshot, cells: full.cells.map(_ => 30), bankReserve: 0});
    near(E.mass(coldLower), E.mass(full));
    near(coldLower.bankReserve, full.bankReserve);
    full.cells[0] = 0;
    E.reconfigure(full, cfg);
    assert.equal(full.cells[0], 0, 'the reserve refilled a cleared cell without a higher cap');
    const raised = {...base, maxSnowHeight: 32};
    const offlineRaise = E.create(w, h, 2555);
    E.initialize(offlineRaise, raised, recovered.bank);
    near(offlineRaise.bankReserve, 0);
    near(E.mass(offlineRaise), total);
    E.reconfigure(full, raised);
    near(E.mass(full), total - 12);
    near(full.bankReserve, 0);
    bounded(full, 32);

    // C08. Legacy combinations retain saved values and get safe behavior in the engine.
    const conflicts = [
        {...base, snowplow: true, maxSnowHeight: 10, plowThreshold: 18, plowSpeed: 300, plowCooldownSeconds: 0},
        {...base, snowplow: true, plowThreshold: 1, plowResidualHeight: 8, plowSpeed: 300, plowCooldownSeconds: 0},
    ];
    for (const conflict of conflicts) {
        const legacy = scene(w, h, conflict, conflict.maxSnowHeight);
        assert(E.plowConflict(conflict));
        for (let i = 0; i < 15; i++) E.step(legacy, 1, conflict);
        assert.equal(legacy.plowRuns, 0);
        assert(E.callPlow(legacy, conflict, true));
    }
    const low = {...base, snowplow: true, plowThreshold: 1, plowResidualHeight: 0, plowSpeed: 300, plowCooldownSeconds: 0};
    const clean = scene(w, h, low, 4);
    for (let i = 0; i < 20; i++) E.step(clean, 1, low);
    assert.equal(clean.plowRuns, 1, 'zero cooldown relaunched without new snow');
    assert(!clean.plow);

    const fractional = {...base, snowplow: true, maxSnowHeight: 9.5, plowThreshold: 9.25};
    assert(E.callPlow(scene(w, h, fractional, 9.5), fractional, false));

    const gather = {...base, initialBallMass: 1, minimumBallMass: 10};
    const patchy = scene(w, h, gather, 0);
    patchy.cells[E.index(patchy, 200)] = 19;
    const gathered = E.addBall(patchy, 200, h - 5, gather);
    assert(gathered >= 0);
    near(patchy.balls[gathered].mass, 10);
    near(E.mass(patchy) + patchy.balls[gathered].mass, 19);
    const sparse = scene(w, h, gather, 0);
    sparse.cells[E.index(sparse, 200)] = 3;
    assert.equal(E.addBall(sparse, 200, h - 5, gather), -1);
    near(E.mass(sparse), 3);

    // C09. Hidden banks survive untouched while every landing uses the visible floor.
    const visible = {...base, snowplow: true};
    const hidden = {...visible, accumulation: false, maxSnowHeight: 10};
    const state = scene(w, h, visible, 24);
    assert(E.callPlow(state, visible, true));
    const savedCells = state.cells.slice();
    E.reconfigure(state, hidden);
    assert(!state.plow && !E.callPlow(state, hidden, true));
    assert.equal(E.addBall(state, 200, h - 5, hidden), -1);
    assert.equal(E.groundY(state, 200, hidden), h);
    const flake = {x: 200, y: h - 23, r: 1, speed: 30, drift: 0, alpha: .5, layer: 1};
    const powder = chunk(200, h - 23, 2);
    state.flakes = [flake];
    state.windowChunks = [powder];
    E.stepSnowfall(state, .05, hidden);
    E.stepWindowChunks(state, .05, hidden);
    assert(flake.y > h - 23 && flake.y < h);
    assert(powder.y > h - 23 && powder.y < h && powder.mass === 2);
    E.stepSnowfall(state, 1, hidden);
    E.stepWindowChunks(state, .5, hidden);
    assert(flake.y < 0 && powder.mass === 0);
    near(powder.y, h - powder.r);
    near(state.fragmentUnbanked, 2);
    assert.deepEqual(state.cells, savedCells);
    const hiddenRestart = E.create(w, h, 987);
    E.initialize(hiddenRestart, hidden, E.snapshot(state));
    near(E.mass(hiddenRestart), 24 * state.cells.length);
    E.reconfigure(hiddenRestart, {...hidden, accumulation: true});
    bounded(hiddenRestart, 10);
    near(E.mass(hiddenRestart) + hiddenRestart.bankReserve, 24 * state.cells.length);

    // C10. Overflow starts only once the five-cell landing footprint is full.
    const landing = scene(w, h, base, 34);
    const index = 25;
    const x = (index + .5) * E.CELL;
    landing.cells[index] = 0;
    const mass = E.mass(landing);
    landing.ballFragments = [{x, y: h, r: 1, mass: 25, vx: 0, vy: 0}];
    E.stepBallPhysics(landing, 1/30, base);
    near(landing.ballFragmentLanded, 25);
    near(E.mass(landing), mass + 25);
    near(landing.fragmentOverflow, 0);
    landing.windowChunks = [chunk(x, h, 25)];
    E.stepWindowChunks(landing, 1/30, base);
    near(landing.windowSnowLanded, 9);
    near(landing.fragmentOverflow, 16);
    near(E.mass(landing) + landing.fragmentOverflow, mass + 50);
    landing.ballFragments = Array.from({length: 48}, () => ({}));
    landing.cells[0] = 0;
    E.emitBallFragments(landing, {x: 1, y: h, r: 10, mass: 30, vx: 0}, base);
    near(landing.ballFragmentLanded, 55);
    near(landing.cells[0], 30);
    bounded(landing, 34);

    console.log(`PASS C06–C10 on ${w}×${h}`);
}
