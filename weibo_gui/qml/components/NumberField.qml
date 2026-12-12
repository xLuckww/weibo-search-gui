import QtQuick

// 整数输入框，value 在失去焦点或回车时更新
AppTextField {
    id: root
    property int value: 0
    property int from: 0
    property int to: 999999
    property string suffix: ""
    signal valueEdited(int value)

    implicitWidth: 110
    rightPadding: suffixText.visible ? suffixText.implicitWidth + 16 : 10
    text: String(value)
    inputMethodHints: Qt.ImhDigitsOnly
    validator: IntValidator { bottom: 0; top: root.to }

    function commit() {
        var parsed = parseInt(text)
        if (isNaN(parsed)) parsed = from
        parsed = Math.max(from, Math.min(to, parsed))
        text = String(parsed)
        if (parsed !== value) {
            value = parsed
            valueEdited(parsed)
        }
    }

    onValueChanged: if (!activeFocus) text = String(value)
    onEditingFinished: commit()
    onActiveFocusChanged: if (!activeFocus) commit()

    Text {
        id: suffixText
        visible: root.suffix !== ""
        text: root.suffix
        color: Theme.textSecondary
        font.pixelSize: Theme.fontSmall
        anchors.right: parent.right
        anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
    }
}
