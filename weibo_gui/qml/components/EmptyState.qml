import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: root
    property string iconName: "info"
    property string title
    property string message: ""
    default property alias actions: actionRow.data

    spacing: 8

    Icon {
        Layout.alignment: Qt.AlignHCenter
        name: root.iconName
        size: 28
        strokeWidth: 1.5
        color: Theme.textMuted
    }
    Text {
        Layout.alignment: Qt.AlignHCenter
        text: root.title
        color: Theme.text
        font.pixelSize: 14
        font.weight: Font.Medium
    }
    Text {
        Layout.alignment: Qt.AlignHCenter
        Layout.maximumWidth: 360
        visible: root.message !== ""
        text: root.message
        color: Theme.textSecondary
        font.pixelSize: Theme.fontSize
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
    }
    RowLayout {
        id: actionRow
        Layout.alignment: Qt.AlignHCenter
        Layout.topMargin: 6
        spacing: 8
    }
}
