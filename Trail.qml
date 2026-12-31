pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Hyprland
import qs.sdk

PluginWindow {
    id: root
    readonly property var controller: plugin.main
    layer: "overlay"
    exclusiveZone: -1
    keyboardFocus: false
    // Recreating the graphics context stalls the first frames. Keep one
    // inputless pixel between bursts; gesture.lua disables layer scaling.
    property bool warm
    Binding on warm {
        delayed: true
        value: !!root.controller?.ready && !!root.screen && !Hyprland.monitorFor(root.screen)?.activeWorkspace?.hasFullscreen
    }
    visible: effect.ticking || warm
    anchors.left: true
    anchors.top: true
    implicitWidth: effect.ticking ? effect.width : 1
    implicitHeight: effect.ticking ? effect.height : 1
    mask: Region {}

    Effect {
        id: effect
        plugin: root.plugin
        width: Screen.width
        height: Screen.height
        onTickingChanged: {
            if (ticking) {
                reclaim.stop();
                trim.stop();
            } else if (root.warm) {
                reclaim.restart();
            }
        }
    }

    // Present one more tiny frame after the resize so the compositor can
    // release its last full-size buffer. Trim only this window's idle caches.
    Timer {
        id: reclaim
        interval: 120
        onTriggered: {
            const window = effect.Window.window;
            if (!window || window.width !== 1 || window.height !== 1)
                return;
            window.update();
            trim.restart();
        }
    }
    Timer {
        id: trim
        // Let the driver's recently used buffers age out before the last swap.
        interval: 6000
        onTriggered: {
            const window = effect.Window.window;
            if (!window || effect.ticking)
                return;
            window.releaseResources();
            window.update();
        }
    }

    Connections {
        target: root.controller
        function onPosition(px, py) {
            const point = root.controller.localPoint(root.screen, px, py);
            if (!point) {
                effect.release(true);
                return;
            }
            if (effect.held)
                effect.move(point.x, point.y);
            else
                effect.pick(root.controller.material, point.x, point.y);
        }
        function onMaterialChanged() {
            if (effect.held && root.controller.material)
                effect.material = root.controller.material;
        }
        function onEnded(cancelled) {
            effect.release(cancelled);
        }
        function onCleared() {
            effect.clear();
        }
    }
}
