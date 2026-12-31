import QtQuick
import "Sprites.js" as Art

Item {
    id: root
    property string sprite: ""
    property string accent: ""
    property string icon: ""
    property var pattern: null
    width: 16
    height: width

    // Draw once per design, at its native pixel resolution. Flying copies
    // only change scene-graph transforms; the source file is never a texture.
    Canvas {
        id: tile
        width: 16
        height: 16
        scale: root.width / 16
        transformOrigin: Item.TopLeft
        antialiasing: false
        smooth: false
        visible: themed.status !== Image.Ready
        readonly property var rows: root.pattern || Art.sprites[root.sprite]
        readonly property string tint: root.accent || Art.palette["*"]
        onRowsChanged: requestPaint()
        onTintChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d");
            ctx.clearRect(0, 0, 16, 16);
            if (!rows?.length)
                return;
            const left = (16 - rows[0].length) >> 1;
            const top = (16 - rows.length) >> 1;
            for (let y = 0; y < rows.length; ++y) {
                const line = rows[y];
                for (let x = 0; x < line.length;) {
                    const start = x;
                    const key = line[x++];
                    while (line[x] === key)
                        ++x;
                    if (key !== ".") {
                        ctx.fillStyle = key === "*" ? tint : Art.palette[key];
                        ctx.fillRect(left + start, top + y, x - start, 1);
                    }
                }
            }
        }
    }
    Image {
        id: themed
        anchors.fill: parent
        asynchronous: true
        source: root.pattern ? "" : root.icon
        visible: status === Image.Ready
        onStatusChanged: {
            if (status !== Image.Ready)
                tile.requestPaint();
        }
        sourceSize: Qt.size(32, 32)
        fillMode: Image.PreserveAspectFit
    }
}
