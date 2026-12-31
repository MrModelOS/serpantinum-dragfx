const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../Sequences.js'), 'utf8');
const { count, begin, advance } = vm.runInNewContext(
    source.replace(/^\.pragma library/, '') + '\n;({count, begin, advance})');

function at(kind, seconds, bounds = [200, 150, 1, 400, 300]) {
    const visible = [];
    for (let i = 0; i < count(kind); ++i) {
        const f = {}, bit = {};
        begin(f, kind, i, ...bounds);
        if (advance(f, bit, seconds) && bit.opacity > 0) visible.push(bit);
    }
    return visible;
}

function spread(bits, field) {
    const values = bits.map(bit => bit[field]);
    return Math.max(...values) - Math.min(...values);
}

test('Markdown writes from the left, checks tasks in order and leaves the cursor clear', () => {
    const short = at('markdown', 0.19).find(b => b.sprite === 'mdTitle');
    const long = at('markdown', 0.46).find(b => b.sprite === 'mdTitle');
    assert.ok(short.scale < long.scale);
    assert.ok(Math.abs((short.x - 6 * short.scale) - (long.x - 6 * long.scale)) < 1e-8);
    const tasks = t => at('markdown', t).filter(b => b.sprite.startsWith('task')).map(b => b.sprite);
    assert.deepEqual(tasks(0.54), ['taskBox', 'taskBox']);
    assert.deepEqual(tasks(0.85), ['taskDone', 'taskBox']);
    assert.deepEqual(tasks(1.1), ['taskDone', 'taskDone']);
    for (const bit of at('markdown', 1.1, [159, 2, 1, 160, 104])) {
        assert.ok(bit.x + 8 + 6 * bit.scale < 159 - 24);
        assert.ok(bit.y >= 0 && bit.y + 16 <= 104);
    }
    assert.deepEqual(at('markdown', 2), []);
});

test('zipper parts behind the pull before papers spill out', () => {
    const start = at('archive', 0);
    const mid = at('archive', 0.35);
    const pull = mid.find(b => b.sprite === 'zipPull');
    assert.ok(pull.y > start.find(b => b.sprite === 'zipPull').y);
    const tapes = mid.filter(b => b.sprite !== 'zipPull');
    assert.ok(spread(tapes.filter(b => b.y < pull.y - 6), 'x') > 30);
    assert.ok(spread(tapes.filter(b => b.y > pull.y + 6), 'x') < 10);
    const loose = at('archive', 1.1);
    assert.ok(loose.some(b => b.sprite === 'page' && b.y > pull.y && b.rotation));
    assert.ok(loose.some(b => b.sprite === 'file' && b.rotation));
});

test('film pays out a contiguous strip, then the frames break apart', () => {
    const strip = at('video', 0.6);
    assert.ok(spread(strip, 'x') > spread(at('video', 0.12), 'x'));
    for (let i = 1; i < strip.length; ++i) {
        assert.equal(strip[i].x - strip[i - 1].x, 16 * strip[i].scale);
        assert.equal(strip[i].y, strip[0].y);
    }
    const torn = at('video', 1.12);
    assert.ok(spread(torn, 'y') > 10 && spread(torn, 'rotation') > 60);
});

test('meter pulses on one baseline before handing off to rising notes', () => {
    const bars = at('audio', 0.2);
    assert.ok(spread(bars, 'fold') > 0.5);
    const baseline = bars.map(b => b.y + 7 * b.scale * b.fold);
    assert.ok(Math.max(...baseline) - Math.min(...baseline) < 1e-8);
    const mix = at('audio', 0.7);
    assert.ok(mix.some(b => b.sprite === 'band') && mix.some(b => b.sprite === 'note'));
    assert.ok(at('audio', 1.2).every(b => b.sprite !== 'band' && b.y < bars[0].y - 20));
});

test('nozzle traces the growing edge and leaves a narrow-necked vase', () => {
    const first = at('print', 0.13);
    const head = first.find(b => b.sprite === 'nozzle');
    const bead = first.find(b => b.sprite === 'printLayer');
    assert.ok(Math.abs(bead.x + 7 * bead.scale - head.x) < 1e-8);
    const next = at('print', 0.26).find(b => b.sprite === 'nozzle');
    assert.ok(next.y < head.y);
    const vase = at('print', 1.42).sort((a, b) => a.y - b.y);
    assert.ok(vase.every(b => b.sprite === 'printLayer'));
    assert.equal(spread(vase, 'x'), 0);
    assert.ok(vase[0].scale > vase[1].scale && vase[4].scale > vase[0].scale);
});

test('photo pixels splinter from a grid; torrent tiles assemble clear of a corner icon', () => {
    const grid = at('image', 0);
    const burst = at('image', 0.84);
    assert.ok(spread(burst, 'x') > 2 * spread(grid, 'x'));
    assert.ok(spread(burst, 'y') > 2 * spread(grid, 'y'));
    const corner = [156, 100, 1, 160, 104];
    const scatter = at('torrent', 0, corner);
    const arrow = at('torrent', 1, corner);
    assert.ok(spread(scatter, 'x') > spread(arrow, 'x') * 1.5);
    for (const b of [...scatter, ...arrow]) {
        assert.ok(b.x >= 0 && b.x + 16 <= corner[0] - 24);
        assert.ok(b.y >= 0 && b.y + 16 <= corner[4]);
    }
    const rows = [...new Set(arrow.map(b => b.y))].sort((a, b) => a - b);
    assert.deepEqual(rows.map(y => arrow.filter(b => b.y === y).length), [1, 1, 5, 3, 1]);
});

test('a reused folded frame catches up to the note phase in a single step and expires', () => {
    const f = {}, bit = {};
    begin(f, 'video', 1, 200, 150, 1, 400, 300);
    advance(f, bit, 0.08);
    begin(f, 'audio', 0, 200, 150, 1, 400, 300);
    assert.equal(advance(f, bit, 0), true);
    assert.deepEqual(bit, at('audio', 0)[0]);
    advance(f, bit, 0.5);
    advance(f, bit, 0.5);
    assert.deepEqual(bit, at('audio', 1)[0]);
    assert.equal(advance(f, bit, 2), false);
});
