import QtQuick

// Painted line glyph from `app.ui.widgets.glyphs` via the `mayaglyph` provider.
Image {
    id: icon

    property string name: "info"
    property string token: "text"
    property real glyphSize: 18

    width: glyphSize
    height: glyphSize
    sourceSize: Qt.size(48, 48)
    fillMode: Image.PreserveAspectFit
    smooth: true
    cache: true
    source: "image://mayaglyph/" + name + "__" + token
            + "?v=" + (Theme.dark ? "d" : "l") + Theme.mode
}
