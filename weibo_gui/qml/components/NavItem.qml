import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    property string text
    property string iconName
    property bool selected: false
    property string badge: ""
    property bool pulsing: false
    signal clicked()

    implicitHeight: 34
    radius: Theme.radius
    color: selected ? Theme.accentSoft : (area.containsMouse ? Theme.hover : "transparent")

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        spacing: 10
        Icon {
            name: root.iconName
            size: 17
            color: root.selected ? Theme.accent : Theme.textSecondary
        }
        Text {
            Layout.fillWidth: true
            text: root.text
            color: root.selected ? Theme.accent : Theme.text
            font.pixelSize: Theme.fontSize
            font.weight: root.selected ? Font.Medium : Font.Normal
        }
        Rectangle {
            visible: root.pulsing
            width: 7
            height: 7
            radius: 3.5
            color: Theme.success
            SequentialAnimation on opacity {
                running: root.pulsing
                loops: Animation.Infinite
                NumberAnimation { to: 0.35; duration: 700; easing.type: Easing.InOutQuad }
                NumberAnimation { to: 1; duration: 700; easing.type: Easing.InOutQuad }
            }
        }
        Text {
            visible: root.badge !== ""
            text: root.badge
            color: Theme.textSecondary
            font.pixelSize: Theme.fontSmall
            font.features: { "tnum": 1 }
        }
    }

    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
