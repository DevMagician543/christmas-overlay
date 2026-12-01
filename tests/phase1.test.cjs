const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');

function loadLibrary(filename) {
    const text = readFileSync(join(__dirname, '..', 'src', filename), 'utf8');
    const context = vm.createContext({});
    vm.runInContext(text.replace(/^\.pragma library\n/, ''), context);
    return context;
}

const Engine = loadLibrary('Engine.js');
const WindowSnow = loadLibrary('WindowSnow.js');
const cfg = JSON.parse(readFileSync(join(__dirname, '../config/defaults.json'), 'utf8'));
const json = value => JSON.parse(JSON.stringify(value));

const clean = {version: 2, w: 32, lastPlowAt: 123, cells: [2, 4, 6, 8]};
assert.deepEqual(json(Engine.recoverSnowbank(clean)), {bank: clean, damaged: false});
const damaged = {...clean, cells: [6, 'bad', null, 8], lastPlowAt: -4};
const recovery = Engine.recoverSnowbank(damaged);
assert.equal(recovery.damaged, true);
assert.deepEqual(Array.from(recovery.bank.cells), [6, 6 + 2 / 3, 6 + 4 / 3, 8]);
assert.equal(recovery.bank.lastPlowAt, 0);
assert.deepEqual(damaged.cells, [6, 'bad', null, 8]);
assert.deepEqual(Array.from(Engine.recoverSnowbank({...clean, cells: [null, -1, 4, 1e300]}).bank.cells),
    [4, 4, 4, 4]);
for (const invalid of [null, {...clean, w: Infinity}, {...clean, w: 1}, {...clean, version: 3},
    {...clean, cells: [-5, '4', null, Infinity]}])
    assert.equal(Engine.recoverSnowbank(invalid).bank, null);
const restored = Engine.create(32, 80, 17);
Engine.initialize(restored, cfg, recovery.bank);
assert(restored.cells.every(Number.isFinite));
assert.deepEqual(Array.from(restored.cells), Array.from(recovery.bank.cells));

const validMen = [{x: 125, r: [27, 19, 12]}, {x: 1500.25, r: [18, 12, 8]}];
assert.equal(Engine.recoverSnowmen({x: 1}), null);
assert.deepEqual(json(Engine.recoverSnowmen([
    null, validMen[0], {x: '70', r: [27, 19, 12]}, {x: 42, r: [27, 19]},
    {x: 42, r: [27, 12, 19]}, {x: 42, r: [27, 19, 0]},
    {x: 42, r: [70000, 19, 12]}, {x: Infinity, r: [27, 19, 12]}, validMen[1],
])), validMen);

assert.deepEqual([0, 1, 2, 3].map(WindowSnow.isFullscreen), [false, false, true, true]);
assert.equal(WindowSnow.isFullscreen('2'), false);
assert.equal(WindowSnow.isFullscreen(-1), false);
console.log('PASS C02 snowbank recovery, C03 snowman validation, C05 four fullscreen states');
