import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: root
    property string title
    property string message
    property string acceptText: "确定"
    property string rejectText: "取消"
    property bool destructive: false
    signal accepted()
    signal rejected()

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: 380
    modal: true
    padding: 22
    closePolicy: Popup.CloseOnEscape

    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, Theme.dark ? 0.5 : 0.25) }

    background: Rectangle {
        radius: 14
        color: Theme.raised
        border.color: Theme.border
    }

    contentItem: ColumnLayout {
        spacing: 10
        Text {
            text: root.title
            color: Theme.text
            font.pixelSize: 15
            font.weight: Font.DemiBold
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        Text {
            text: root.message
            visible: text !== ""
            color: Theme.textSecondary
            font.pixelSize: Theme.fontSize
            lineHeight: 1.3
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }
        RowLayout {
            Layout.topMargin: 10
            Layout.alignment: Qt.AlignRight
            spacing: 8
            AppButton {
                visible: root.rejectText !== ""
                text: root.rejectText
                onClicked: { root.close(); root.rejected() }
            }
            AppButton {
                text: root.acceptText
                variant: root.destructive ? "danger" : "primary"
                onClicked: { root.close(); root.accepted() }
            }
        }
    }
}
