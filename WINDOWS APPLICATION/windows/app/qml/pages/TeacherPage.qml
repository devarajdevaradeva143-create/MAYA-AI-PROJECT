import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page

    property string topic: bridge.teacherTopic
    property string level: bridge.teacherLevel
    property bool showExplanation: false
    property string lastLessonId: ""

    function generate() {
        showExplanation = false
        bridge.generateLesson(topic, level, "mixed")
    }

    function check() {
        if (answerField.text.trim().length === 0) {
            bridge.toast("Type your answer first.", "warn")
            return
        }
        bridge.submitTeacherAnswer(answerField.text)
        showExplanation = true
    }

    function nextLesson() {
        answerField.text = ""
        showExplanation = false
        bridge.generateLesson(topic, level, "mixed")
    }

    function progressValue(progress, path, fallback) {
        var value = progress
        var parts = path.split(".")
        for (var i = 0; i < parts.length; i++) {
            if (value === null || value === undefined) {
                return fallback
            }
            value = value[parts[i]]
        }
        return value === null || value === undefined ? fallback : value
    }

    Component.onCompleted: {
        topic = bridge.teacherTopic
        level = bridge.teacherLevel
        bridge.refreshTeacherProgress()
    }

    Connections {
        target: bridge
        function onTeacherChanged() {
            topic = bridge.teacherTopic
            level = bridge.teacherLevel
            var lesson = bridge.teacherLesson || ({})
            if (lesson.id !== undefined && String(lesson.id) !== page.lastLessonId) {
                page.lastLessonId = String(lesson.id)
                answerField.text = ""
                page.showExplanation = false
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        // -- lesson setup toolbar -------------------------------------
        GlassCard {
            Layout.fillWidth: true
            pad: 14
            implicitHeight: 106

            ColumnLayout {
                anchors.fill: parent
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        text: "TOPIC"
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 10
                        font.weight: Font.DemiBold
                        font.letterSpacing: 1.3
                        Layout.preferredWidth: 48
                    }
                    Repeater {
                        model: bridge.teacherTopics
                        delegate: MButton {
                            required property var modelData
                            small: true
                            text: modelData
                            checked: page.topic === modelData
                            enabled: !bridge.teacherBusy
                            onClicked: page.topic = modelData
                        }
                    }
                    Item { Layout.fillWidth: true }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        text: "LEVEL"
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 10
                        font.weight: Font.DemiBold
                        font.letterSpacing: 1.3
                        Layout.preferredWidth: 48
                    }
                    Repeater {
                        model: bridge.teacherLevels
                        delegate: MButton {
                            required property var modelData
                            small: true
                            text: modelData
                            checked: page.level === modelData
                            enabled: !bridge.teacherBusy
                            onClicked: page.level = modelData
                        }
                    }
                    Item { Layout.fillWidth: true }
                    MButton {
                        primary: true
                        text: bridge.teacherBusy ? "Generating…" : "New lesson"
                        iconName: "book"
                        busy: bridge.teacherBusy
                        enabled: !bridge.teacherBusy
                        onClicked: page.generate()
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            // -- lesson card ------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 520
                pad: 20

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text {
                            text: "Lesson"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                        Pill {
                            visible: (bridge.teacherLesson.topic || "").length > 0
                            text: bridge.teacherLesson.topic || ""
                        }
                        Pill {
                            visible: (bridge.teacherLesson.level || "").length > 0
                            text: bridge.teacherLesson.level || ""
                        }
                        Item { Layout.fillWidth: true }
                        Pill {
                            visible: bridge.teacherLesson && bridge.teacherLesson.source === "fallback"
                            text: "Offline practice"
                            state: "warn"
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1
                        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.08)
                    }

                    // empty / thinking state
                    Item {
                        visible: !(bridge.teacherLesson && bridge.teacherLesson.prompt)
                                 || bridge.teacherBusy
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Column {
                            anchors.centerIn: parent
                            width: Math.min(parent.width - 40, 420)
                            spacing: 10

                            Icon {
                                anchors.horizontalCenter: parent.horizontalCenter
                                name: bridge.teacherBusy ? "history" : "book"
                                glyphSize: 38
                                token: "textMuted"
                                opacity: bridge.teacherBusy ? 0.5 : 0.85
                            }
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: bridge.teacherBusy
                                      ? "Maya is preparing a lesson…"
                                      : "Pick a topic and level, then start a lesson."
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    // lesson content
                    ScrollView {
                        id: lessonScroll
                        visible: !!(bridge.teacherLesson && bridge.teacherLesson.prompt)
                                 && !bridge.teacherBusy
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        contentWidth: availableWidth

                        ColumnLayout {
                            width: lessonScroll.availableWidth
                            spacing: 12

                            Text {
                                Layout.fillWidth: true
                                text: (bridge.teacherLesson && bridge.teacherLesson.prompt) || ""
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 16
                                font.weight: Font.Medium
                                wrapMode: Text.Wrap
                                lineHeight: 1.3
                            }

                            // result feedback
                            Rectangle {
                                visible: bridge.teacherResult && bridge.teacherResult.feedback !== undefined
                                Layout.fillWidth: true
                                Layout.preferredHeight: resultCol.implicitHeight + 24
                                radius: 12
                                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b,
                                               bridge.teacherResult.correct === true ? 0.12 : 0.06)
                                border.width: 1
                                border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b,
                                                      bridge.teacherResult.correct === true ? 0.38 : 0.16)

                                Column {
                                    id: resultCol
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.leftMargin: 14
                                    anchors.rightMargin: 14
                                    spacing: 4

                                    Text {
                                        text: bridge.teacherResult.correct === true
                                              ? "Correct!"
                                              : (bridge.teacherResult.correct === false ? "Not quite" : "Checked")
                                        color: Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 13
                                        font.weight: Font.DemiBold
                                    }
                                    Text {
                                        width: parent.width
                                        text: bridge.teacherResult.feedback || ""
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 12
                                        wrapMode: Text.Wrap
                                    }
                                }
                            }

                            // explanation
                            Text {
                                visible: page.showExplanation
                                        && bridge.teacherLesson
                                        && (bridge.teacherLesson.explanation || "").length > 0
                                Layout.fillWidth: true
                                text: "Explanation: " + ((bridge.teacherLesson && bridge.teacherLesson.explanation) || "")
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                wrapMode: Text.Wrap
                                lineHeight: 1.25
                            }
                        }
                    }

                    // answer row
                    RowLayout {
                        visible: !!(bridge.teacherLesson && bridge.teacherLesson.prompt)
                                 && !bridge.teacherBusy
                        Layout.fillWidth: true
                        spacing: 8

                        MTextField {
                            id: answerField
                            Layout.fillWidth: true
                            placeholderText: "Type your answer…"
                            onAccepted: page.check()
                        }
                        MButton {
                            primary: true
                            text: "Check"
                            iconName: "send"
                            enabled: answerField.text.trim().length > 0
                            onClicked: page.check()
                        }
                        MButton {
                            small: true
                            subtle: true
                            text: "Explain"
                            checked: page.showExplanation
                            enabled: bridge.teacherLesson && (bridge.teacherLesson.explanation || "").length > 0
                            onClicked: page.showExplanation = !page.showExplanation
                        }
                        MButton {
                            small: true
                            subtle: true
                            text: "Next"
                            iconName: "history"
                            onClicked: page.nextLesson()
                        }
                    }
                }
            }

            // -- progress card ----------------------------------------
            GlassCard {
                Layout.preferredWidth: 270
                Layout.fillHeight: true
                pad: 18

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 12

                    Text {
                        text: "Progress"
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2
                        columnSpacing: 10
                        rowSpacing: 10

                        Repeater {
                            model: [
                                { label: "Attempts", value: String(page.progressValue(bridge.teacherProgress, "totals.attempts", 0)) },
                                { label: "Correct", value: String(page.progressValue(bridge.teacherProgress, "totals.correct", 0)) },
                                { label: "Streak", value: String(page.progressValue(bridge.teacherProgress, "streak", 0)) },
                                { label: "Best", value: String(page.progressValue(bridge.teacherProgress, "best_streak", 0)) }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredHeight: 66
                                radius: 12
                                color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.045)
                                border.width: 1
                                border.color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.08)

                                Column {
                                    anchors.centerIn: parent
                                    spacing: 2
                                    Text {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: modelData.value
                                        color: Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 20
                                        font.weight: Font.DemiBold
                                    }
                                    Text {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: modelData.label
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 10
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1
                        color: Qt.rgba(Theme.text.r, Theme.text.g, Theme.text.b, 0.08)
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4

                        Text {
                            text: "Lessons completed"
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                        Text {
                            text: String(page.progressValue(bridge.teacherProgress, "completed", 0))
                                  + " / "
                                  + String(page.progressValue(bridge.teacherProgress, "total_lessons", 0))
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                    }

                    Item { Layout.fillHeight: true }

                    Text {
                        Layout.fillWidth: true
                        text: "Lessons are generated on your local model and progress is saved on this laptop."
                        color: Theme.textMuted
                        opacity: 0.8
                        font.family: Theme.fontFamily
                        font.pixelSize: 10
                        wrapMode: Text.WordWrap
                    }

                    MButton {
                        Layout.fillWidth: true
                        small: true
                        subtle: true
                        text: "Reset progress"
                        onClicked: bridge.resetTeacherProgress()
                    }
                }
            }
        }
    }
}
