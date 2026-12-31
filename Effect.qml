pragma ComponentBehavior: Bound
import QtQuick

Item {
    id: scene
    required property var plugin
    property bool example: false
    readonly property real unit: plugin.s(40) / 40
    readonly property real density: [1, 0.58, 1, 1.48][plugin.setting("particles", 2)]
    property var material: null
    property bool held: false
    property bool ticking: false
    readonly property bool alive: held || ticking
    property real centerX
    property real centerY
    property real travel: 0
    property real lastMove: 0
    property real vx: 0
    property real vy: 0
    property real sinceLast: 0
    property real linger: 0

    function pick(item, x, y) {
        dust.beginGesture();
        travel = sinceLast = linger = vx = vy = 0;
        material = item;
        centerX = x + item.offset[0];
        centerY = y + item.offset[1];
        held = true;
        lastMove = Date.now();
        dust.pick(item, centerX, centerY, Math.max(item.items.length, Math.round(4 * density)));
        ticking = true;
    }

    function move(x, y) {
        x += material.offset[0];
        y += material.offset[1];
        const dx = x - centerX, dy = y - centerY;
        const distance = Math.hypot(dx, dy);
        if (!distance)
            return;
        centerX = x;
        centerY = y;

        // Short signed velocity sample in logical px/s. Coalesced events
        // cannot impart an unlimited kick, nor can a pause carry old motion.
        const now = Date.now();
        const elapsed = now - lastMove;
        lastMove = now;
        if (elapsed > 80)
            travel = 0;
        const ms = Math.max(8, Math.min(32, elapsed));
        const speed = Math.min(1000 / ms, 1800 / distance);
        const blend = dx * vx + dy * vy < 0 ? 1 : ms / 32;
        vx += (dx * speed - vx) * blend;
        vy += (dy * speed - vy) * blend;
        travel += distance / unit;

        // Emit only on fresh motion. Dropped frames and an idle pointer
        // cannot drain old travel into a stationary trail.
        if (ticking ? travel >= 36 / density && sinceLast >= 0.064 / density : travel >= 8) {
            dust.shed(material, centerX, centerY, 1, vx, vy, null);
            travel = sinceLast = 0;
            ticking = true;
        }
    }

    function release(cancelled) {
        if (!held)
            return;
        held = false;
        if (!ticking) {
            material = null;
            return;
        }
        if (!cancelled && (travel > 0 || sinceLast > 0.15)) {
            const moving = Date.now() - lastMove <= 80;
            dust.shed(material, centerX, centerY, Math.round(2 * density), moving ? vx : 0, moving ? vy : 0, null);
        }
        linger = 0;
    }

    function clear() {
        held = ticking = false;
        dust.clear();
        material = null;
    }

    function advance(dt) {
        const flying = dust.advance(dt);
        if (!held) {
            linger += dt;
            if (!flying)
                clear();
            return;
        }
        sinceLast += dt;
        if (!flying) {
            travel = 0;
            ticking = false;
        }
    }

    FrameAnimation {
        running: scene.ticking && (!scene.example || scene.visible)
        onTriggered: scene.advance(Math.min(0.1, frameTime))
    }
    Dust {
        id: dust
        anchors.fill: parent
        unit: scene.unit
        photoColors: scene.material?.palette && (scene.example || scene.plugin.setting("photos", false)) ? scene.material.palette : null
    }
    // Only the inventory draws a movable item. On the desktop the original
    // application owns the icon, pointer hotspot, count badge and drop action.
    Charm {
        visible: scene.example && scene.held
        width: 40 * scene.unit
        x: scene.centerX - width / 2
        y: scene.centerY - height / 2
        readonly property var item: scene.example && scene.held ? scene.material.items[0] : null
        sprite: item?.kind || ""
        accent: item?.accent || ""
        pattern: item?.pattern || null
        icon: item?.icon || ""
    }
}
