pragma ComponentBehavior: Bound
import QtQuick
import "Sprites.js" as Art
import "Flight.js" as Flight
import "Sequences.js" as Sequence

Item {
    id: dust
    required property real unit
    readonly property int capacity: 48
    // Even a sustained shake leaves room for a new pickup (6 fragments
    // plus the largest single scene, 12 pixels) without evicting old flights.
    readonly property int trailLimit: capacity - 18
    property var photoColors: null
    property var pool: []
    property int live: 0
    property int serial: 0

    component Fragment: Charm {
        id: bit
        readonly property var flight: ({})
        property bool staged: false
        property string tint: ""
        property int photo: -1
        // Only live image fragments subscribe to late colour samples.
        accent: photo >= 0 && dust.photoColors?.length ? dust.photoColors[photo % dust.photoColors.length] : tint
        property real fold: 1
        transform: Scale {
            origin.x: 8
            origin.y: 8
            yScale: bit.fold
        }
    }
    Component {
        id: fragment
        Fragment {}
    }

    function retire(bit: Fragment) {
        bit.visible = false;
        bit.photo = -1;
    }

    function beginGesture() {
        serial = 0;
        // A late palette belongs only to its own pickup. Keep the last
        // visible colours on older flights before switching materials.
        for (let i = 0; i < live; ++i) {
            const bit = pool[i] as Fragment;
            if (bit.photo >= 0) {
                bit.tint = bit.accent;
                bit.photo = -1;
            }
        }
    }

    function clear() {
        for (let i = 0; i < live; ++i)
            retire(pool[i]);
        live = 0;
    }

    function tintFor(kind, index) {
        switch (kind) {
        case "image": return Art.palette["BCgYRPV"[index % 7]];
        case "audio": return Art.palette["CGgYORP"[index % 7]];
        case "code": return Art.palette["bPgYVc"[index % 6]];
        case "torrent": return Art.palette["CGgB"[index % 4]];
        default: return "";
        }
    }

    function take(item, index, staged, primary) {
        if (live === pool.length)
            pool.push(fragment.createObject(dust));
        const bit = pool[live++] as Fragment;
        bit.staged = staged;
        bit.tint = item.accent || tintFor(item.kind, index);
        bit.photo = item.kind === "image" && !item.accent ? index : -1;
        // Keep the user's icon on the file; its companion flies separately.
        bit.pattern = primary ? item.pattern || null : item.mark !== undefined ? Art.badge(item.mark) : null;
        bit.icon = primary && item.icon ? item.icon : "";
        return bit;
    }

    function pick(material, cx, cy, amount) {
        let folder = null, scenes = 0;
        for (const item of material.items) {
            if (item.kind.startsWith("folder"))
                folder = item;
            if (Sequence.count(item.kind))
                ++scenes;
        }
        const cat = folder && Math.random() < 0.01 ? folder : null;
        // Reserve a primary for every item (including packed artwork) before
        // starting any multi-part action. Never play a cut-off sequence.
        shed(material, cx, cy, amount, 0, 0, cat, capacity);
        if (!scenes)
            return;

        // Separate simultaneous actions along the side of the native icon.
        const row = Math.min(76 * unit, height / scenes);
        let y = Math.max(row / 2, Math.min(height - (scenes - 0.5) * row, cy - (scenes - 1) * row / 2));
        for (const item of material.items) {
            const count = Sequence.count(item.kind);
            if (!count || live + count > capacity)
                continue;
            for (let i = 0; i < count; ++i) {
                const bit = take(item, i, true, false);
                Sequence.begin(bit.flight, item.kind, i, cx, y, unit, width, height);
                Sequence.advance(bit.flight, bit, 0);
                bit.visible = true;
            }
            y += row;
        }
    }

    // Walk the selection before changing motifs, so even a short pickup
    // represents different kinds. A burst fans out; a trail follows the hand.
    function shed(material, cx, cy, amount, vx, vy, cat, limit = trailLimit) {
        const items = material.items;
        const total = amount + (cat ? 1 : 0);
        const fan = total > 1;
        const start = fan ? Math.random() * Math.PI : Math.atan2(-vy, -vx);
        for (let i = 0; i < total && live < limit; ++i) {
            const extra = i === amount;
            const item = extra ? cat : items[serial % items.length];
            const family = Art.families[item.kind];
            const round = Math.floor(serial / items.length);
            const variant = round % family.length;
            const sprite = extra ? "cat" : family[variant];
            const bit = take(item, round, false, !extra && variant === 0);
            if (!extra)
                ++serial;
            bit.sprite = sprite;
            const angle = start + (fan ? i * 2 * Math.PI / total : 0) + (Math.random() - 0.5) * (fan ? 0.48 : 2.45);
            Flight.launch(bit.flight, item.kind, sprite, cx, cy, angle, unit, fan, vx, vy);
            Flight.advance(bit.flight, bit, 0, width, height);
            bit.visible = true;
        }
    }

    // The active prefix is dense. Put expired sprites at the end and reuse
    // them on the next emission, without scanning or repainting idle slots.
    function advance(dt) {
        let count = live;
        for (let i = count - 1; i >= 0; --i) {
            const bit = pool[i] as Fragment;
            const flying = bit.staged ? Sequence.advance(bit.flight, bit, dt) : Flight.advance(bit.flight, bit, dt, width, height);
            if (!flying) {
                retire(bit);
                pool[i] = pool[--count];
                pool[count] = bit;
            }
        }
        live = count;
        return live > 0;
    }
}
