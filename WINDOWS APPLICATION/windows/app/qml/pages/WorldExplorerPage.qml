import QtQuick
import QtQuick.Layouts
import "../components"

Item {
    id: page

    Component.onCompleted: bridge.ensureWorldExplorer()

    Rectangle {
        anchors.fill: parent
        radius: 18
        color: Theme.surface
        border.width: 1
        border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, Theme.dark ? 0.12 : 0.10)
        clip: true

        // Loaded only once the loopback server has a URL, so the rest of the
        // QML shell never depends on the WebEngine module being present.
        Loader {
            id: viewLoader
            anchors.fill: parent
            anchors.margins: 1
            active: bridge.worldExplorerUrl.length > 0
            source: "WorldExplorerView.qml"
        }

        ColumnLayout {
            anchors.centerIn: parent
            visible: bridge.worldExplorerUrl.length === 0
            width: Math.min(parent.width - 80, 560)
            spacing: 10

            Text {
                Layout.fillWidth: true
                text: "World Explorer"
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 22
                font.weight: Font.DemiBold
                horizontalAlignment: Text.AlignHCenter
            }
            Text {
                Layout.fillWidth: true
                text: bridge.worldExplorerError.length > 0
                      ? "World Explorer could not start.\n" + bridge.worldExplorerError
                      : "Starting the offline 3D globe…"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignHCenter
            }
            MButton {
                Layout.alignment: Qt.AlignHCenter
                visible: bridge.worldExplorerError.length > 0
                small: true
                primary: true
                text: "Retry"
                iconName: "power"
                busy: bridge.worldExplorerBusy
                enabled: !bridge.worldExplorerBusy
                onClicked: bridge.retryWorldExplorer()
            }
        }
    }
}
