import QtQuick
import Quickshell.Io
import "Engine.js" as Engine

QtObject {
    id: root

    required property string directory
    property bool cacheSettings: false
    onCacheSettingsChanged: if (cacheSettings) Qt.callLater(root.saveSnapshot)
    property var settings: null
    property var defaults: null
    property string settingsError
    property string defaultsError
    property bool settingsChecked: false
    readonly property var effectiveSettings: settings ?? (settingsChecked ? defaults : null)
    property string nextSnapshot
    property string savingSnapshot
    property var savedSnapshot: null

    function validate(text: string, complete: bool): var {
        const data = JSON.parse(text);
        if (data === null || typeof data !== "object" || Array.isArray(data))
            throw new Error("Expected a settings object");

        const schema = JSON.parse(schemaFile.text());
        const has = key => Object.prototype.hasOwnProperty.call(data, key);
        const required = complete
            ? [...schema.booleans, ...Object.keys(schema.numbers), ...Object.keys(schema.choices), "barMonitors"]
            : schema.required;
        for (const key of required) {
            if (!has(key))
                throw new Error("Missing setting: " + key);
        }
        for (const key of schema.booleans) {
            if (has(key) && typeof data[key] !== "boolean")
                throw new Error("Invalid setting: " + key);
        }
        for (const [key, range] of Object.entries(schema.numbers)) {
            if (!has(key))
                continue;
            const value = data[key];
            if (!Number.isFinite(value) || value < range[0] || value > range[1]
                    || (schema.integers.includes(key) && !Number.isInteger(value)))
                throw new Error("Invalid setting: " + key);
        }
        for (const [key, choices] of Object.entries(schema.choices)) {
            if (has(key) && !choices.includes(data[key]))
                throw new Error("Invalid setting: " + key);
        }
        const validOutput = name => typeof name === "string" && name.length > 0 && !/[^A-Za-z0-9_.-]/.test(name);
        if (has("barMonitor") && !validOutput(data.barMonitor))
            throw new Error("Invalid setting: barMonitor");
        if (has("barMonitors")
                && (!Array.isArray(data.barMonitors) || !data.barMonitors.every(validOutput)))
            throw new Error("Invalid setting: barMonitors");
        if (complete) {
            const notices = physicsNotices(data);
            if (notices.plow || notices.gathering)
                throw new Error(qsTr("Conflicting plow or snowball defaults."));
        }
        return data;
    }

    function read(text: string, complete: bool): void {
        try {
            const data = validate(text, complete);
            if (complete) {
                defaults = data;
                defaultsError = "";
            } else {
                settings = data;
                settingsError = "";
                settingsChecked = true;
                nextSnapshot = text;
                if (cacheSettings)
                    Qt.callLater(root.saveSnapshot);
            }
        } catch (error) {
            report(complete, error.message);
        }
    }

    function report(complete: bool, message: string): void {
        if (complete) {
            defaultsError = qsTr("Could not load Christmas Overlay defaults. %1").arg(message);
            console.warn(defaultsError);
        } else {
            if (settings === null) {
                const previous = lastGoodFile.text();
                if (previous) {
                    try {
                        settings = validate(previous, false);
                    } catch (error) {
                        console.warn("Ignoring invalid last-good Christmas Overlay settings:", error.message);
                    }
                }
            }
            settingsError = qsTr("Could not load Christmas Overlay settings. %1").arg(message);
            settingsChecked = true;
            console.warn(settingsError);
        }
    }

    function saveSnapshot(): void {
        if (!cacheSettings || savingSnapshot || !nextSnapshot)
            return;
        if (savedSnapshot === null)
            savedSnapshot = lastGoodFile.text();
        if (nextSnapshot === savedSnapshot)
            return;
        savingSnapshot = nextSnapshot;
        lastGoodFile.setText(savingSnapshot);
    }

    function reload(): void {
        configFile.reload();
    }

    function physicsNotices(cfg: var): var {
        const conflict = Engine.plowConflict(cfg);
        const plow = conflict === "cap"
            ? qsTr("Manual only. Threshold exceeds maximum snow height.")
            : conflict === "trail"
                ? qsTr("Manual only. Threshold must be more than 1 px above the residual.")
                : "";
        const gathering = Engine.limit(cfg,"initialBallMass",5.5) < Engine.limit(cfg,"minimumBallMass",2.2)
            ? qsTr("Gathering uses the minimum because it exceeds starting mass.")
            : "";
        return { plow, gathering };
    }

    function effectiveSnowballBreakSpeed(soft: real, hard: real): real {
        return Engine.hardImpactSpeed({snowballSoftImpact: soft, snowballBreakImpact: hard});
    }

    // Called only after the shared writer has validated and committed the edit.
    function acceptEdit(changes: var): void {
        if (settings !== null)
            settings = Object.assign({}, settings, changes);
    }

    readonly property FileView schemaSource: FileView {
        id: schemaFile
        path: decodeURIComponent(Qt.resolvedUrl("settings-schema.json").toString().replace(/^file:\/\//, ""))
        blockLoading: true
        preload: false
    }

    readonly property FileView lastGoodSource: FileView {
        id: lastGoodFile
        path: root.directory + "/settings.json.last-good"
        blockLoading: true
        preload: false
        printErrors: false
        atomicWrites: true
        onSaved: {
            root.savedSnapshot = root.savingSnapshot;
            root.savingSnapshot = "";
            Qt.callLater(root.saveSnapshot);
        }
        onSaveFailed: error => {
            root.savingSnapshot = "";
            console.warn("Could not cache Christmas Overlay settings:", FileViewError.toString(error));
        }
    }

    readonly property FileView configSource: FileView {
        id: configFile
        path: root.directory + "/settings.json"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: root.read(text(), false)
        onLoadFailed: error => root.report(false, FileViewError.toString(error))
    }

    readonly property FileView defaultsSource: FileView {
        id: defaultsFile
        path: root.directory + "/defaults.json"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: root.read(text(), true)
        onLoadFailed: error => root.report(true, FileViewError.toString(error))
    }
}
