pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import qs.sdk

PluginMain {
    id: root

    property bool online: false
    property bool trying: false
    property bool closing: false
    property string owner: ""
    readonly property bool supported: !!Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE") && Hyprland.monitors.values.length > 0
    readonly property bool permitted: plugin.grantedList.includes("exec") && plugin.grantedList.includes("compositor")
    readonly property bool desktopEnabled: plugin.setting("desktop", true) && plugin.setting("particles", 2) > 0
    readonly property bool requested: online && supported && permitted && desktopEnabled
    readonly property bool ready: requested && owner !== ""
    readonly property bool photos: plugin.setting("photos", false)
    readonly property string status: !desktopEnabled ? "preview" : !permitted ? "permissions" : !supported ? "unsupported" : ready ? "ready" : "unavailable"
    property int pending: 0
    property point pointer
    property bool following: false
    property var material: null

    signal position(real px, real py)
    signal ended(bool cancelled)
    signal cleared

    function reset() {
        pending = 0;
        following = false;
        material = null;
        cleared();
    }

    function start() {
        if (!requested || closing || worker.running)
            return;
        worker.stdinEnabled = true;
        worker.running = true;
    }

    function stop() {
        reset();
        owner = "";
        if (worker.stdinEnabled) {
            closing = true;
            worker.stdinEnabled = false;
        }
    }

    onLoaded: online = true
    onUnloading: online = false
    onRequestedChanged: requested ? start() : stop()
    Component.onDestruction: stop()
    onPhotosChanged: if (!photos && material?.palette) material = Object.assign({}, material, {palette: null})

    // Closing stdin also revokes the two non-consuming mouse bindings.
    Process {
        id: worker
        command: ["python3", "-I", "-B", root.plugin.path + "/bridge.py"]
        stdout: SplitParser {
            onRead: line => {
                if (root.closing || !root.requested)
                    return;
                const message = JSON.parse(line);
                if (message.owner) {
                    root.owner = message.owner;
                } else if (root.pending && root.pending === message.id) {
                    if (message.items) {
                        for (const item of message.items) {
                            if (item.icon)
                                item.icon = Quickshell.iconPath(item.icon, true);
                        }
                        root.material = message;
                        // The compositor and helper use different sockets. Wait
                        // for both the current position and the actual offer.
                        if (root.following)
                            root.position(root.pointer.x, root.pointer.y);
                    } else if (root.photos && root.material && message.palette) {
                        root.material = Object.assign({}, root.material, message);
                    }
                }
            }
        }
        onRunningChanged: {
            if (running)
                return;
            stdinEnabled = false;
            root.owner = "";
            root.reset();
            if (root.closing) {
                root.closing = false;
                if (root.requested)
                    Qt.callLater(root.start);
            } else if (root.requested) {
                root.plugin.log.warn(root.plugin.t("unavailable"));
            }
        }
    }

    // Half-open logical bounds give a single owner on shared monitor edges.
    function localPoint(screen, x, y) {
        if (!screen)
            return null;
        x -= screen.x;
        y -= screen.y;
        return x >= 0 && y >= 0 && x < screen.width && y < screen.height ? Qt.point(x, y) : null;
    }

    function observe(phase, id, x, y) {
        if (phase === "pick") {
            if (trying)
                return;
            pending = id;
            following = false;
        } else if (!pending || pending !== id) {
            return;
        } else if (phase === "move") {
            following = true;
            pointer = Qt.point(x, y);
            if (material)
                position(x, y);
            return;
        } else if (phase !== "late") {
            pending = 0;
            if (material && following) {
                if (phase === "release" && (pointer.x !== x || pointer.y !== y))
                    position(x, y);
                ended(phase === "cancel");
            }
            following = false;
            material = null;
            return;
        }
        if (following || material)
            return;
        for (const screen of Quickshell.screens) {
            const p = localPoint(screen, x, y);
            if (p) {
                worker.write([pending, p.x, p.y, Number(photos)].join(" ") + "\n");
                break;
            }
        }
    }

    Connections {
        target: root.requested ? Hyprland : null
        function onRawEvent(event) {
            if (event.name === "configreloaded") {
                root.reset();
                root.owner = "";
                if (worker.running && !root.closing)
                    worker.write("reload\n");
                else
                    root.start();
                return;
            }
            if (event.name !== "custom" || !root.ready || !event.data.startsWith("mrmodel.dragfx "))
                return;
            const m = /^mrmodel\.dragfx (\d+) (pick|late|move|release|cancel) (\d+) (-?\d+) (-?\d+)$/.exec(event.data);
            if (m && m[1] === root.owner)
                root.observe(m[2], Number(m[3]), Number(m[4]), Number(m[5]));
        }
    }

    Ipc {
        function status(): string { return root.status; }
    }
}
