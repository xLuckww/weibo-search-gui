import QtQuick
import QtQuick.Controls

CheckBox {
    id: control
    font.pixelSize: Theme.fontSize
    spacing: 8
    hoverEnabled: true

    indicator: Rectangle {
        implicitWidth: 16
        implicitHeight: 16
        x: control.leftPadding
        y: (control.height - height) / 2
        radius: 4
        color: control.checked ? Theme.accent : Theme.raised
        border.width: control.checked ? 0 : 1
        border.color: control.hovered ? Theme.borderStrong : Theme.border
        Icon {
            anchors.centerIn: parent
            visible: control.checked
            name: "check"
            size: 12
            strokeWidth: 2.4
            color: Theme.textOnAccent
        }
    }

    contentItem: Text {
        text: control.text
        font: control.font
        color: Theme.text
        verticalAlignment: Text.AlignVCenter
        leftPadding: control.indicator.width + control.spacing
    }
}
