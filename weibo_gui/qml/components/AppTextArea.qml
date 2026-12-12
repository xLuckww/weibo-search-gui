import QtQuick
import QtQuick.Controls

ScrollView {
    id: root
    property alias text: area.text
    property alias placeholderText: area.placeholderText
    property alias readOnly: area.readOnly
    property alias area: area
    signal editingFinished()

    implicitHeight: 96
    clip: true

    background: Rectangle {
        radius: Theme.radius
        color: Theme.raised
        border.width: area.activeFocus ? 2 : 1
        border.color: area.activeFocus ? Theme.accent : Theme.border
    }

    TextArea {
        id: area
        padding: 8
        font.pixelSize: Theme.fontSize
        color: Theme.text
        placeholderTextColor: Theme.textMuted
        selectionColor: Theme.accent
        selectedTextColor: Theme.textOnAccent
        wrapMode: TextEdit.Wrap
        selectByMouse: true
        background: null
        onEditingFinished: root.editingFinished()
    }
}
