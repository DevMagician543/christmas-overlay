import QtQuick
import Quickshell
import Quickshell.Io
import "Paths.js" as Paths

Item {
    id: root
    readonly property string directory: Paths.directory(
        Quickshell.env("CHRISTMAS_OVERLAY_CONFIG_DIR"), Quickshell.env("XDG_CONFIG_HOME"),
        Quickshell.env("HOME"), ".config")
    property bool christmasEnabled: false

    function localPath(relativePath): string {
        return decodeURIComponent(Qt.resolvedUrl(relativePath).toString().replace(/^file:\/\//, ""));
    }

    FileView {
        path: root.directory + "/mode"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: root.christmasEnabled = text().trim() === "on"
        onLoadFailed: root.christmasEnabled = false
    }

    Process {
        command: ["python3", root.localPath("../bin/start-session-overlay.py"),
                  String(Quickshell.processId), root.localPath("shell.qml")]
        running: root.christmasEnabled
    }
}
