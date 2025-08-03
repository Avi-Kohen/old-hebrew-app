import QtQuick 6.6
import QtQuick.Controls 6.6
import QtMultimedia 6.6
import QtQuick.Layouts 6.6

ApplicationWindow {
    visible: true
    // Fullscreen on any device
    width: Screen.width
    height: Screen.height
    title: qsTr("Old Hebrew Translator")

    // Camera preview
    Camera { id: camera; active: true }
    CaptureSession { camera: camera; videoOutput: viewfinder }

    VideoOutput {
        id: viewfinder
        objectName: "viewfinder"            // ← needed for Python lookup
        anchors.fill: parent
        fillMode: VideoOutput.PreserveAspectCrop
        z: 0
    }

    // Translucent overlay
    Rectangle {
        anchors.fill: parent
        color: "#00000080"
        z: 1

        ColumnLayout {
            anchors.centerIn: parent
            anchors.margins: 32
            spacing: 16

            // Modern Hebrew
            Text {
                text: backend.hebrewText
                visible: backend.hebrewText.length > 0
                font.pixelSize: 36; color: "white"
                wrapMode: Text.Wrap; maximumLineCount: 3
                horizontalAlignment: Text.AlignHCenter
            }

            // English
            Text {
                text: backend.englishText
                visible: backend.englishText.length > 0
                font.pixelSize: 28; color: "#CCCCCC"
                wrapMode: Text.Wrap; maximumLineCount: 3
                horizontalAlignment: Text.AlignHCenter
            }

            // Error message
            Text {
                text: backend.errorText
                visible: backend.errorText.length > 0
                font.pixelSize: 20; color: "red"
                wrapMode: Text.Wrap; maximumLineCount: 4
                horizontalAlignment: Text.AlignHCenter
            }

            // Loading spinner
            BusyIndicator {
                running: backend.hebrewText === "" && backend.errorText === ""
                visible: running
                Layout.alignment: Qt.AlignHCenter   // ← use Layout.alignment, not anchors
                width: 48; height: 48
            }
        }
    }

    // Optional toolbar for future actions
    ToolBar {
        anchors.top: parent.top
        width: parent.width
        z: 2

        RowLayout {
            anchors.fill: parent
            anchors.margins: 8
            spacing: 8

            ToolButton {
                icon.name: "camera"
                onClicked: backend.capture()
            }
            Label {
                text: qsTr("Old Hebrew")
                Layout.alignment: Qt.AlignCenter
            }
            ToolButton {
                icon.name: "history"
                onClicked: backend.showHistory()
            }
        }
    }
}
