import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// Full-window interactive 16:9 crop step for the wallpaper choose-image flow.
// Drag the image to reposition and zoom until the rectangle shows the part to
// keep; bridge.applyWallpaperCrop() renders a 1920x1080 preview file which the
// Settings page only stores once the user applies it to selected pages.
Item {
    id: root

    objectName: "wallpaperCropDialog"
    anchors.fill: parent
    visible: bridge.wallpaperCropActive
    z: 185
    focus: visible

    readonly property real aspect: 16.0 / 9.0
    readonly property int viewportW: 512
    readonly property int viewportH: 288
    readonly property real minZoom: 1.0
    readonly property real maxZoom: 4.0
    property real zoom: 1.0
    property real centerX: 0.5
    property real centerY: 0.5
    property real dragStartX: 0
    property real dragStartY: 0
    property real dragCenterX: 0.5
    property real dragCenterY: 0.5

    readonly property real imgW: Math.max(1, cropImage.implicitWidth)
    readonly property real imgH: Math.max(1, cropImage.implicitHeight)
    readonly property real baseCropW: Math.max(1, Math.min(imgW, imgH * aspect))
    readonly property real cropW: baseCropW / zoom
    readonly property real cropH: cropW / aspect
    readonly property real viewScale: viewportW / cropW
    readonly property real halfCropX: cropW / (2 * imgW)
    readonly property real halfCropY: cropH / (2 * imgH)

    function clamp(value, low, high) {
        if (low > high) {
            return (low + high) / 2
        }
        return Math.max(low, Math.min(high, value))
    }

    function clampCenter() {
        centerX = clamp(centerX, halfCropX, 1 - halfCropX)
        centerY = clamp(centerY, halfCropY, 1 - halfCropY)
    }

    function setZoom(value) {
        zoom = clamp(value, minZoom, maxZoom)
        clampCenter()
    }

    function resetCrop() {
        zoom = 1.0
        centerX = 0.5
        centerY = 0.5
        clampCenter()
    }

    function saveCrop() {
        bridge.applyWallpaperCrop(centerX, centerY, zoom)
    }

    onVisibleChanged: {
        if (visible) {
            resetCrop()
            root.forceActiveFocus()
        }
    }

    Connections {
        target: bridge
        function onWallpaperCropChanged() {
            if (bridge.wallpaperCropActive) {
                root.resetCrop()
                root.forceActiveFocus()
            }
        }
    }

    Keys.onEscapePressed: {
        if (root.visible) {
            bridge.cancelWallpaperCrop()
        }
    }

    // Dim the whole shell while cropping.
    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(Theme.backgroundDeep.r, Theme.backgroundDeep.g,
                       Theme.backgroundDeep.b, 0.74)

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.AllButtons
            hoverEnabled: true
            onWheel: function(wheel) { wheel.accepted = true }
        }
    }

    GlassCard {
        anchors.centerIn: parent
        width: 840
        implicitHeight: cropColumn.implicitHeight + 48
        pad: 24
        strong: true

        ColumnLayout {
            id: cropColumn
            anchors.fill: parent
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Text {
                    objectName: "wallpaperCropTitle"
                    text: "Crop wallpaper"
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 20
                    font.weight: Font.Bold
                }
                Pill {
                    text: "16:9 preview"
                    state: "ok"
                }
                Item { Layout.fillWidth: true }
                Text {
                    text: "Drag to move · scroll to zoom"
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 20

                Rectangle {
                    Layout.preferredWidth: root.viewportW
                    Layout.preferredHeight: root.viewportH
                    Layout.alignment: Qt.AlignTop
                    radius: 14
                    color: Theme.backgroundDeep
                    border.width: 2
                    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.85)

                    Item {
                        id: viewportClip
                        anchors.fill: parent
                        clip: true

                        Image {
                            id: cropImage
                            objectName: "wallpaperCropImage"
                            source: bridge.wallpaperCropSource
                            x: root.viewportW / 2 - root.centerX * root.imgW * root.viewScale
                            y: root.viewportH / 2 - root.centerY * root.imgH * root.viewScale
                            width: root.imgW * root.viewScale
                            height: root.imgH * root.viewScale
                            fillMode: Image.Stretch
                            smooth: true
                            asynchronous: false
                            cache: false
                        }

                        Text {
                            anchors.centerIn: parent
                            visible: cropImage.status !== Image.Ready
                            text: "Loading preview."
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }

                    // Rule-of-thirds guides to show the 16:9 frame clearly.
                    Item {
                        anchors.fill: parent
                        opacity: 0.35

                        Rectangle {
                            x: parent.width / 3
                            width: 1
                            height: parent.height
                            color: Theme.white
                        }
                        Rectangle {
                            x: parent.width * 2 / 3
                            width: 1
                            height: parent.height
                            color: Theme.white
                        }
                        Rectangle {
                            y: parent.height / 3
                            width: parent.width
                            height: 1
                            color: Theme.white
                        }
                        Rectangle {
                            y: parent.height * 2 / 3
                            width: parent.width
                            height: 1
                            color: Theme.white
                        }
                    }

                    Rectangle {
                        anchors.fill: parent
                        radius: 14
                        color: "transparent"
                        border.width: 2
                        border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.85)
                    }

                    MouseArea {
                        id: cropDrag
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                        acceptedButtons: Qt.LeftButton
                        onPressed: function(mouse) {
                            root.dragStartX = mouse.x
                            root.dragStartY = mouse.y
                            root.dragCenterX = root.centerX
                            root.dragCenterY = root.centerY
                        }
                        onPositionChanged: function(mouse) {
                            if (!pressed) {
                                return
                            }
                            var dx = mouse.x - root.dragStartX
                            var dy = mouse.y - root.dragStartY
                            var scaleX = root.imgW * root.viewScale
                            var scaleY = root.imgH * root.viewScale
                            root.centerX = root.clamp(
                                        root.dragCenterX - dx / scaleX,
                                        root.halfCropX, 1 - root.halfCropX)
                            root.centerY = root.clamp(
                                        root.dragCenterY - dy / scaleY,
                                        root.halfCropY, 1 - root.halfCropY)
                        }
                        onWheel: function(wheel) {
                            root.setZoom(root.zoom + (wheel.angleDelta.y > 0 ? 0.1 : -0.1))
                            wheel.accepted = true
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: root.viewportH
                    spacing: 8

                    Text {
                        Layout.fillWidth: true
                        text: "Move and zoom the image until the 16:9 frame shows the part you want. Cropping is optional — apply the original image if you skip this step."
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }

                    Item { Layout.fillHeight: true }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Text {
                            text: "Zoom"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.weight: Font.Medium
                        }
                        MButton {
                            small: true
                            text: "-"
                            enabled: root.zoom > root.minZoom + 0.001
                            onClicked: root.setZoom(root.zoom - 0.25)
                        }
                        Slider {
                            id: zoomSlider
                            Layout.fillWidth: true
                            from: root.minZoom
                            to: root.maxZoom
                            stepSize: 0.05
                            snapMode: Slider.SnapAlways
                            value: 1.0
                            onMoved: root.setZoom(value)

                            Binding {
                                target: zoomSlider
                                property: "value"
                                value: root.zoom
                                when: !zoomSlider.pressed
                            }

                            background: Rectangle {
                                x: zoomSlider.leftPadding
                                y: zoomSlider.topPadding
                                   + (zoomSlider.availableHeight - height) / 2
                                width: zoomSlider.availableWidth
                                height: 5
                                radius: 3
                                color: Theme.field
                                Rectangle {
                                    width: zoomSlider.visualPosition * parent.width
                                    height: parent.height
                                    radius: 3
                                    gradient: Gradient {
                                        GradientStop { position: 0.0; color: Theme.blue }
                                        GradientStop { position: 1.0; color: Theme.cyan }
                                    }
                                }
                            }
                            handle: Rectangle {
                                x: zoomSlider.leftPadding
                                   + zoomSlider.visualPosition
                                     * (zoomSlider.availableWidth - width)
                                y: zoomSlider.topPadding
                                   + (zoomSlider.availableHeight - height) / 2
                                width: 17
                                height: 17
                                radius: 9
                                color: Theme.cyan
                                border.width: 2
                                border.color: Theme.white
                            }
                        }
                        MButton {
                            small: true
                            text: "+"
                            enabled: root.zoom < root.maxZoom - 0.001
                            onClicked: root.setZoom(root.zoom + 0.25)
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Text {
                            text: "Zoom level"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 10
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: root.zoom.toFixed(1) + "x"
                            color: Theme.cyan
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: 1
                color: Theme.glassBorder
                opacity: 0.7
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                MButton {
                    objectName: "wallpaperCropCancel"
                    text: "Cancel"
                    subtle: true
                    onClicked: bridge.cancelWallpaperCrop()
                }
                Item { Layout.fillWidth: true }
                MButton {
                    objectName: "wallpaperCropReset"
                    text: "Reset"
                    iconName: "history"
                    subtle: true
                    enabled: Math.abs(root.zoom - 1.0) > 0.001
                             || Math.abs(root.centerX - 0.5) > 0.001
                             || Math.abs(root.centerY - 0.5) > 0.001
                    onClicked: root.resetCrop()
                }
                MButton {
                    objectName: "wallpaperCropSave"
                    text: "Save crop"
                    iconName: "image"
                    primary: true
                    onClicked: root.saveCrop()
                }
            }
        }
    }
}
