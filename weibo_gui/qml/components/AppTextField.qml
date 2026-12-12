import QtQuick
import QtQuick.Controls

TextField {
    id: control
    property string leadingIcon: ""

    implicitHeight: Theme.controlHeight
    leftPadding: leadingIcon ? 30 : 10
    rightPadding: 10
    font.pixelSize: Theme.fontSize
    color: enabled ? Theme.text : Theme.textSecondary
    placeholderTextColor: Theme.textMuted
    selectionColor: Theme.accent
    selectedTextColor: Theme.textOnAccent
    verticalAlignment: TextInput.AlignVCenter
    selectByMouse: true

    background: Rectangle {
        radius: Theme.radius
        color: Theme.raised
        border.width: control.activeFocus ? 2 : 1
        border.color: control.activeFocus ? Theme.accent : Theme.border
        Icon {
            visible: control.leadingIcon !== ""
            name: control.leadingIcon
            color: Theme.textMuted
            size: 15
            anchors.left: parent.left
            anchors.leftMargin: 10
            anchors.verticalCenter: parent.verticalCenter
        }
    }
}
