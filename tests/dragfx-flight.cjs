const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../Flight.js'), 'utf8');
const math = Object.create(Math);
math.random = () => 0.5;
const { launch, advance } = vm.runInNewContext(
    source.replace(/^\.pragma library/, '') + '\n;({launch, advance})', { Math: math });

function flight(kind, sprite = kind) {
    const f = {};
    launch(f, kind, sprite, 100, 100, 0, 1, false);
    return f;
}

test('loose sheets drift down and bank after the heavier folder lands', () => {
    const folder = flight('folder');
    const bit = {};
    assert.equal(advance(folder, bit, 1.5), false);
    for (const paper of [flight('text'), flight('markdown'), flight('folder', 'page')]) {
        const start = {}, mid = {}, end = {};
        advance(paper, start, 0);
        advance(paper, mid, 0.75);
        assert.equal(advance(paper, end, 0.75), true);
        assert.ok(end.y > start.y + 35 && end.y > mid.y);
        assert.ok(Math.abs(mid.rotation - start.rotation) > 10);
        assert.ok(end.opacity > 0.5);
        assert.equal(advance(paper, end, 1), false);
    }
});

test('notes float above the pickup while sheets descend, regardless of frame delivery', () => {
    for (const kind of ['audio', 'text']) {
        const regular = flight(kind), delayed = flight(kind);
        const start = {}, a = {}, b = {};
        advance(regular, start, 0);
        for (let i = 0; i < 108; ++i) advance(regular, a, 1 / 90);
        for (let i = 0; i < 24; ++i) advance(delayed, b, 0.05);
        assert.ok(kind === 'audio' ? a.y < start.y : a.y > start.y);
        for (const field of ['x', 'y', 'rotation', 'scale', 'opacity'])
            assert.ok(Math.abs(a[field] - b[field]) < 1e-8, `${kind}: ${field}`);
    }
});

test('reversing a drag changes only new fragments, with bounded carry on a hard shake', () => {
    const forward = {}, reverse = {}, still = {};
    const leave = (f, vx) => launch(f, 'folder', 'folder', 100, 100, Math.PI / 2, 1, false, vx, 0);
    leave(forward, 1e6);
    const before = {}, after = {}, back = {}, base = {};
    advance(forward, before, 0.18);
    leave(reverse, -1e6);
    leave(still, 0);
    advance(forward, after, 0.32);
    advance(reverse, back, 0.5);
    advance(still, base, 0.5);
    assert.ok(after.x > before.x && before.x > base.x && back.x < base.x);
    assert.ok(after.x - base.x < 60 && base.x - back.x < 60);
    assert.ok(Math.abs(after.x + back.x - 2 * base.x) < 1e-8);
});

test('folder motifs rise, rain, float or hop; tiny previews keep fragments centered', () => {
    const sample = (kind, sprite, dt) => {
        const bit = {};
        assert.ok(advance(flight(kind, sprite), bit, dt));
        return bit;
    };
    const note = sample('folderMusic', 'note', 0.72);
    const photo = sample('folderPictures', 'image', 0.72);
    const arrow = sample('folderDownloads', 'down', 0.72);
    assert.ok(note.y < photo.y && photo.y < arrow.y);
    const cat = t => sample('folder', 'cat', t).y;
    assert.ok(cat(0.37) < cat(0) && cat(0.74) > cat(1.11));

    for (const [kind, sprite] of [
        ['blender', 'wire'], ['blender', 'facet'], ['voxel', 'chip'], ['voxel', 'soil'],
        ['voxel', 'leaf'], ['image', 'pixel'], ['folderMusic'], ['folderDownloads'], ['folderPictures'],
        ['markdown', 'heading'], ['markdown', 'emphasis'], ['markdown', 'taskDone'], ['file', 'tag']
    ]) {
        const f = flight(kind, sprite), bit = {};
        for (const dt of [0, 0.4]) {
            assert.ok(advance(f, bit, dt, 7, 5));
            assert.equal(bit.x + 8, 3.5);
            assert.equal(bit.y + 8, 2.5);
            for (const field of ['scale', 'opacity', 'fold', 'rotation'])
                assert.ok(Number.isFinite(bit[field]), `${kind}: ${field}`);
        }
        assert.equal(advance(f, bit, 5, 7, 5), false);
    }
});

test('a tumbling cube rebounds on both axes at a corner, even across a missed frame', () => {
    const cube = flight('voxel', 'chip');
    const before = {}, corner = {}, after = {}, delayed = {};
    advance(cube, before, 0.6, 181, 121);
    advance(cube, corner, 0.1, 181, 121);
    advance(cube, after, 0.1, 181, 121);
    assert.ok(before.x < corner.x && before.y < corner.y);
    assert.ok(corner.x > after.x && corner.y > after.y);
    assert.ok(corner.x - after.x < 10 && corner.y - after.y < 15);
    advance(flight('voxel', 'chip'), delayed, 0.8, 181, 121);
    assert.ok(Math.hypot(delayed.x - after.x, delayed.y - after.y) < 1e-8);

    const wire = flight('blender', 'wire');
    advance(wire, corner, 0, 120, 200);
    advance(wire, after, 0.15, 120, 200);
    assert.ok(after.x < corner.x && after.x > corner.x - 16);
});

test('paper comes to rest flat at the floor instead of drifting along it', () => {
    const sheet = flight('folder', 'page');
    const landed = {}, later = {};
    advance(sheet, landed, 1.2, 200, 120);
    assert.ok(advance(sheet, later, 0.4, 200, 120));
    assert.ok(Math.abs(landed.y - 104) < 1e-8 && landed.fold < 0.5);
    assert.ok(Math.abs(landed.rotation) < 1e-8);
    assert.equal(later.x, landed.x);
    assert.equal(later.y, landed.y);
    assert.ok(later.opacity < landed.opacity);
});

test('a drop splashes away from the first surface and fades in place', () => {
    for (const [x, y, angle, dt, normal] of [
        [148, 100, 0, 0.26, -90], [52, 100, Math.PI, 0.26, 90],
        [100, 150, Math.PI / 2, 0.56, 0], [100, 50, -Math.PI / 2, 0.25, 180]
    ]) {
        const drop = {}, bit = { sprite: 'drop' };
        launch(drop, 'paint', 'drop', x, y, angle, 1, false);
        assert.ok(advance(drop, bit, dt, 200, 200));
        assert.equal(bit.sprite, 'splash');
        assert.equal(bit.rotation, normal);
        const first = { ...bit };
        assert.ok(advance(drop, bit, 0.14, 200, 200));
        assert.equal(bit.x, first.x);
        assert.equal(bit.y, first.y);
        assert.ok(bit.opacity < first.opacity && bit.scale < first.scale && bit.fold < first.fold);
        assert.equal(advance(drop, bit, 0.2, 200, 200), false);
    }
});

test('a corner splash fans inward once and a recycled drop forgets the impact', () => {
    const drop = {}, bit = { sprite: 'drop' };
    launch(drop, 'paint', 'drop', 190, 190, Math.PI / 4, 1, false, 0, 1200);
    advance(drop, bit, 0, 200, 200);
    assert.equal(bit.sprite, 'splash');
    assert.equal(bit.rotation, -45);
    const initial = bit.scale;
    advance(drop, bit, 0.075, 200, 200);
    assert.ok(bit.scale > initial);
    bit.sprite = 'drop';
    launch(drop, 'paint', 'drop', 100, 100, 0, 1, false);
    advance(drop, bit, 0.35, 200, 200);
    assert.equal(bit.sprite, 'drop');
    assert.ok(bit.x > 114 && bit.y < 92);
});
