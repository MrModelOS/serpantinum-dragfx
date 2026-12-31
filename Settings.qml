pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import qs.sdk
import "Sprites.js" as Art

SettingsPage {
    id: page
    readonly property var theme: plugin.theme
    readonly property var main: plugin.main
    readonly property string problem: main && main.desktopEnabled && !main.ready ? main.status : ""

    Rectangle {
        id: field
        Layout.fillWidth: true
        implicitHeight: inventory.implicitHeight + page.plugin.s(48) + caption.implicitHeight
        radius: page.theme.borderRadius
        color: page.theme.mantle
        clip: true
        property string hover: ""
        property string focused: ""
        property string playing: ""
        property bool dragging: false
        readonly property string selected: hover || focused
        readonly property int gap: page.plugin.s(5)
        readonly property int cellSize: Math.max(1, Math.min(page.plugin.s(58), Math.floor((width - gap * 5) / inventory.columns) - gap))
        readonly property bool dim: trial.held || (trial.alive && trial.linger < 0.72)
        // Match the miniature's sky, sun and hills without opening a photo.
        readonly property var sample: [Art.palette["*"], Art.palette.b, Art.palette.Y, Art.palette.G, Art.palette.E]

        onDraggingChanged: if (page.main) page.main.trying = dragging
        onVisibleChanged: if (!visible && playing) cancel()

        function play(kind, x, y) {
            rest.stop();
            const item = {kind: kind};
            if (kind === "file")
                item.accent = page.theme.mauve.toString();
            trial.pick({items: [item], offset: [0, 0], palette: kind === "image" ? sample : null}, x, y);
            playing = kind;
        }
        function demonstrate(kind) {
            if (dragging) return;
            play(kind, width / 2, height * 0.36);
            rest.start();
        }
        function cancel() {
            rest.stop();
            dragging = false;
            hover = "";
            trial.clear();
        }
        Timer {
            id: rest
            interval: 480
            onTriggered: trial.release(false)
        }

        Grid {
            id: inventory
            anchors.top: parent.top
            anchors.topMargin: page.plugin.s(18)
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: field.gap
            layoutDirection: Qt.LeftToRight
            columns: field.width >= page.plugin.s(640) ? 12
                   : field.width >= page.plugin.s(482) ? 9
                   : field.width >= page.plugin.s(344) ? 7 : 5
            readonly property int lastRow: tiles.count % columns
            opacity: field.dim ? 0.14 : 1
            Behavior on opacity { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
            Repeater {
                id: tiles
                model: Object.keys(Art.families)
                delegate: Rectangle {
                    id: cell
                    required property int index
                    required property string modelData
                    readonly property bool hot: field.selected === modelData && !field.dim
                    width: field.cellSize
                    height: width
                    // Centre an incomplete row without changing the tab order.
                    transform: Translate {
                        x: cell.index < tiles.count - inventory.lastRow ? 0
                           : Math.round((inventory.columns - inventory.lastRow) * (field.cellSize + field.gap) / 2)
                    }
                    radius: Math.min(page.theme.borderRadius, width * 0.17)
                    color: hot ? page.theme.surface1 : Qt.tint(page.theme.base, Qt.alpha(page.theme.surface1, 0.23))
                    border.color: hot ? page.theme.mauve : "transparent"
                    activeFocusOnTab: true
                    Accessible.name: page.plugin.t(modelData)
                    Accessible.role: Accessible.Button
                    Accessible.onPressAction: field.demonstrate(modelData)
                    Keys.onPressed: event => {
                        if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                            event.accepted = true;
                            if (!event.isAutoRepeat) field.demonstrate(modelData);
                        } else if (event.key === Qt.Key_Escape && trial.alive) {
                            event.accepted = true;
                            field.cancel();
                        }
                    }
                    onActiveFocusChanged: {
                        if (activeFocus) {
                            field.hover = "";
                            field.focused = modelData;
                        } else if (field.focused === modelData) {
                            field.focused = "";
                        }
                    }
                    Behavior on color { ColorAnimation { duration: 100 } }
                    Charm {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: cell.hot ? -page.plugin.s(2) : 0
                        width: Math.round(parent.width * 0.61)
                        sprite: cell.modelData
                        accent: sprite === "file" ? page.theme.mauve.toString() : ""
                        scale: pointer.pressed && field.dragging ? 0 : cell.hot ? 1.13 : 1
                        Behavior on scale {
                            NumberAnimation {
                                duration: pointer.pressed ? 65 : 165
                                easing.type: Easing.OutBack
                            }
                        }
                    }
                    MouseArea {
                        id: pointer
                        anchors.fill: parent
                        hoverEnabled: true
                        preventStealing: true
                        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                        onEntered: field.hover = cell.modelData
                        onExited: if (field.hover === cell.modelData) field.hover = ""
                        onPressed: mouse => {
                            field.dragging = true;
                            const p = pointer.mapToItem(field, mouse.x, mouse.y);
                            field.play(cell.modelData, p.x, p.y);
                        }
                        onPositionChanged: mouse => {
                            if (!pressed || !field.dragging) return;
                            const p = pointer.mapToItem(field, mouse.x, mouse.y);
                            trial.move(p.x, p.y);
                        }
                        onReleased: {
                            if (!field.dragging) return;
                            field.dragging = false;
                            trial.release(false);
                        }
                        onCanceled: field.cancel()
                    }
                }
            }
        }
        PluginText {
            id: caption
            anchors.top: inventory.bottom
            anchors.topMargin: page.plugin.s(14)
            anchors.horizontalCenter: parent.horizontalCenter
            horizontalAlignment: Text.AlignHCenter
            width: Math.max(1, parent.width - field.gap * 4)
            wrapMode: Text.Wrap
            color: field.dim ? page.theme.text : page.theme.subtext1
            text: page.plugin.t((field.dim ? field.playing : field.selected) || "play")
        }
        Effect {
            id: trial
            anchors.fill: parent
            example: true
            plugin: page.plugin
            onMaterialChanged: if (!material) field.playing = ""
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: page.plugin.s(12)
        ColumnLayout {
            Layout.fillWidth: true
            spacing: page.plugin.s(3)
            PluginText {
                Layout.fillWidth: true
                text: page.plugin.t("desktop")
                wrapMode: Text.Wrap
            }
            PluginText {
                Layout.fillWidth: true
                visible: text !== ""
                text: page.problem ? page.plugin.t(page.problem) : ""
                color: page.theme.subtext1
                font.pixelSize: page.plugin.s(11)
                wrapMode: Text.Wrap
            }
        }
        PluginSwitch {
            plugin: page.plugin
            Accessible.name: page.plugin.t("desktop")
            Binding on checked { value: !!page.main?.desktopEnabled }
            onToggled: value => {
                if (value && page.plugin.setting("particles", 2) === 0)
                    page.plugin.setSetting("particles", 2);
                page.plugin.setSetting("desktop", value);
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        visible: !!page.main?.desktopEnabled
        PluginText {
            Layout.fillWidth: true
            text: page.plugin.t("particles")
            wrapMode: Text.Wrap
        }
        PluginDropdown {
            Layout.preferredWidth: Math.min(implicitWidth, Math.round(page.width * 0.44))
            plugin: page.plugin
            settingKey: "particles"
            values: [1, 2, 3]
            options: ["soft", "normal", "lively"].map(key => page.plugin.t(key))
            defaultValue: 2
            fuzzySearch: false
            Accessible.name: page.plugin.t("particles")
        }
    }
    RowLayout {
        Layout.fillWidth: true
        visible: !!page.main?.desktopEnabled
        spacing: page.plugin.s(12)
        ColumnLayout {
            Layout.fillWidth: true
            spacing: page.plugin.s(3)
            PluginText {
                Layout.fillWidth: true
                text: page.plugin.t("photos")
                wrapMode: Text.Wrap
            }
            PluginText {
                Layout.fillWidth: true
                color: page.theme.subtext1
                font.pixelSize: page.plugin.s(11)
                text: page.plugin.t("local")
                wrapMode: Text.Wrap
            }
        }
        PluginSwitch {
            plugin: page.plugin
            settingKey: "photos"
            defaultValue: false
            Accessible.name: page.plugin.t("photos")
        }
    }
    Component.onDestruction: if (main) main.trying = false
}
