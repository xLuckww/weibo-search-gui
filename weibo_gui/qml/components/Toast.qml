import QtQuick
import QtQuick.Layouts

// 底部居中的短暂提示
Rectangle {
    id: root
    property string level: "info"

    function show(newLevel, message) {
        level = newLevel
        label.text = message
        opacity = 1
        hideTimer.restart()
    }

    anchors.horizontalCenter: parent.horizontalCenter
    anchors.bottom: parent.bottom
    anchors.bottomMargin: 24
    width: Math.min(row.implicitWidth + 28, parent.width - 80)
    height: Math.max(40, label.implicitHeight + 20)
    radius: 10
    color: Theme.dark ? "#3a3a3f" : "#1d1d1f"
    opacity: 0
    visible: opacity > 0
    z: 1000

    Behavior on opacity { NumberAnimation { duration: 180 } }

    RowLayout {
        id: row
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        spacing: 8
        Icon {
            name: root.level === "error" ? "alert" : (root.level === "success" ? "check" : "info")
            size: 16
            color: root.level === "error" ? "#ff8a8a" : (root.level === "success" ? "#6fd89f" : "#ffffff")
        }
        Text {
            id: label
            Layout.fillWidth: true
            color: "#ffffff"
            font.pixelSize: Theme.fontSize
            wrapMode: Text.Wrap
        }
    }

    MouseArea {
        anchors.fill: parent
        onClicked: root.opacity = 0
    }

    Timer {
        id: hideTimer
        interval: root.level === "error" ? 6000 : 3500
        onTriggered: root.opacity = 0
    }
}
