import QtQuick
import QtQuick.Layouts

// 页面标题栏：左侧标题与说明，右侧放操作按钮
RowLayout {
    id: root
    property string title
    property string subtitle: ""
    default property alias actions: actionRow.data

    spacing: 12

    ColumnLayout {
        Layout.fillWidth: true
        spacing: 2
        Text {
            Layout.fillWidth: true
            text: root.title
            color: Theme.text
            font.pixelSize: Theme.fontTitle
            font.weight: Font.DemiBold
            elide: Text.ElideRight
        }
        Text {
            Layout.fillWidth: true
            visible: root.subtitle !== ""
            text: root.subtitle
            color: Theme.textSecondary
            font.pixelSize: Theme.fontSize
            elide: Text.ElideRight
        }
    }
    RowLayout {
        id: actionRow
        spacing: 8
    }
}
