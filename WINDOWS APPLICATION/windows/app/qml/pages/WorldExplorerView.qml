import QtQuick
import QtWebEngine

WebEngineView {
    id: view

    backgroundColor: "#05070f"
    url: bridge.worldExplorerUrl
    settings.showScrollBars: false
    settings.localContentCanAccessRemoteUrls: true
}
