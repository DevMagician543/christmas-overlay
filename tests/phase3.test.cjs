const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

let wall = 2_000_000;
const E = vm.createContext({Date: {now: () => wall}});
const W = vm.createContext({});
const A = vm.createContext({});
for (const [context, file] of [[E, 'Engine'], [W, 'WindowSnow'], [A, 'SnowArt']]) {
    vm.runInContext(fs.readFileSync(`${__dirname}/../src/${file}.js`, 'utf8').replace(/^\.pragma library\n/, ''), context);
}
const defaults = JSON.parse(fs.readFileSync(__dirname + '/../config/defaults.json', 'utf8'));
const cfg = {...defaults, snowfall: false, snowplow: true, plowCooldownSeconds: 60};
const sum = values => values.reduce((total, value) => total + value, 0);
const near = (actual, expected) => assert(Math.abs(actual - expected) < 1e-7, `${actual} != ${expected}`);

for (const [w, h, nextW, nextH] of [[1920, 1080, 1280, 720], [1080, 1920, 540, 960]]) {
    // C11. A one-pixel shrink sheds the trimmed cell, with or without motion.
    const s = E.create(w, h, 17);
    E.initialize(s, cfg);
    s.cells.fill(10);
    const client = {floating: true, fullscreen: 0, at: [100, 100], size: [101, 140], address: '0x55'};
    const geometry = () => [ [{client}], {x: 0, y: 0}, w, h, 8, 11, 16 ];
    const initial = W.reconcileCaps([], ...geometry());
    initial[0].cells.fill(3);
    client.size[0]--;
    const smaller = W.reconcileCaps(initial, ...geometry());
    assert.equal(smaller[0].cells.length, 8);
    E.shedWindowSnow(s, initial[0], smaller[0], .1, false);
    near(sum(smaller[0].cells), 24);
    near(sum(s.windowChunks.map(part => part.mass)), 3);

    // Saturating the fallout pool must still conserve cap and airborne mass.
    const savedChunk = s.windowChunks[0];
    s.windowChunks = Array.from({length: E.WINDOW_CHUNK_LIMIT}, () => ({...savedChunk, mass: 1}));
    E.shedWindowSnow(s, initial[0], smaller[0], .1);
    assert.equal(s.windowChunks.length, E.WINDOW_CHUNK_LIMIT);
    near(sum(s.windowChunks.map(part => part.mass)), E.WINDOW_CHUNK_LIMIT + 3);
    client.size[0]--;
    const withdrawn = [];
    assert.equal(W.reconcileCaps(smaller, ...geometry(), withdrawn).length, 0);
    assert.equal(withdrawn.length, 1);
    E.shedWindowSnow(s, withdrawn[0], null, .1);
    near(sum(s.windowChunks.map(part => part.mass)), E.WINDOW_CHUNK_LIMIT + 27);
    const bottom = E.mass(s);
    for (let i = 0; i < 240; i++) E.step(s, 1/30, {...cfg, snowplow: false});
    near(E.mass(s) - bottom + s.fragmentOverflow, E.WINDOW_CHUNK_LIMIT + 27);

    // C12. Resizing and a logical scale change retain composition and reset drag velocities.
    const index = E.addBall(s, w - 35, h - 250, cfg);
    const ball = s.balls[index];
    ball.vx = 820;
    ball.roll = 1.2;
    const men = [{x: w - 100, r: [30, 21, 12], motion: {vy: 800}}, {x: w + 10, r: [25, 19, 11]}];
    s.snowmen = men;
    s.ballFragments = [{x: w / 2, y: h / 2, r: 1, mass: 2}];
    const beforeMass = ball.mass;
    const next = E.create(nextW, nextH, 18);
    E.initialize(next, cfg, s);
    E.reprojectActors(next, s, cfg, A.snowmanWidth);
    near(ball.mass, beforeMass);
    assert.equal(ball.roll, 1.2);
    near(ball.x, (w - 35) * nextW / w);
    assert(!ball.held && ball.vx === 0 && ball.vy === 0);
    near(ball.y, E.groundY(next, ball.x, cfg) - ball.r);
    assert(next.snowmenDirty && !men[0].motion);
    near(men[0].x, (w - 100) * nextW / w);
    near(men[1].x + A.snowmanWidth(men[1].r)/2, nextW);
    assert.equal(next.ballFragments[0].mass, 2);
    near(next.ballFragments[0].x, nextW / 2);
    near(next.ballFragments[0].y, nextH / 2);
    men[1].x = -25;
    E.fitSnowmen(next, A.snowmanWidth);
    near(men[1].x, A.snowmanWidth(men[1].r)/2);

    // C14. Neither direction of wall-clock jump affects in-session eligibility.
    let tick = 110;
    const clock = () => tick;
    const plow = E.create(w, h, 17);
    E.initialize(plow, cfg);
    plow.cells.fill(32);
    assert(E.callPlow(plow, cfg, false, clock));
    E.finishPlow(plow);
    wall += 800_000;
    tick += 59;
    assert(!E.callPlow(plow, cfg, false, clock));
    wall -= 1_600_000;
    tick++;
    assert(E.callPlow(plow, cfg, false, clock));
    E.finishPlow(plow);
    const reset = E.create(nextW, nextH, 17);
    E.initialize(reset, cfg, plow, tick);
    assert(!E.callPlow(reset, cfg, false, clock));
    tick += 60;
    assert(E.callPlow(reset, cfg, false, clock));

    const oldStamp = {...E.snapshot(plow), lastPlowAt: wall - 21_000};
    const old = E.create(w, h, 17);
    E.initialize(old, cfg, oldStamp, tick);
    tick += 38;
    assert(!E.callPlow(old, cfg, false, clock));
    tick++;
    assert(E.callPlow(old, cfg, false, clock));

    const futureStamp = {...oldStamp, lastPlowAt: wall + 86_400_000};
    const future = E.create(w, h, 17);
    E.initialize(future, cfg, futureStamp, tick);
    assert.equal(future.lastPlowAt, wall);
    assert(future.snowDirty && !E.callPlow(future, cfg, false, clock));
    tick += 60;
    assert(E.callPlow(future, cfg, false, clock));
}
console.log('PASS C11, C12 and C14 model checks on landscape and portrait grids');
