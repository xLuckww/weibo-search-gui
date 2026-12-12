import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// variant: secondary（默认）| primary | danger | ghost
Button {
    id: control
    property string variant: "secondary"
    property string iconName: ""
    property bool compact: false

    readonly property color foreground: {
        if (!enabled) return Theme.textMuted
        if (variant === "primary") return Theme.textOnAccent
        if (variant === "danger") return Theme.danger
        return Theme.text
    }

    implicitHeight: compact ? 26 : Theme.controlHeight
    leftPadding: text ? (compact ? 9 : 12) : 0
    rightPadding: text ? (compact ? 9 : 12) : 0
    implicitWidth: text ? implicitContentWidth + leftPadding + rightPadding : implicitHeight
    font.pixelSize: compact ? Theme.fontSmall : Theme.fontSize
    hoverEnabled: true
    focusPolicy: Qt.TabFocus

    contentItem: Item {
        implicitWidth: contentRow.implicitWidth
        implicitHeight: contentRow.implicitHeight
        RowLayout {
            id: contentRow
            anchors.centerIn: parent
            width: Math.min(implicitWidth, parent.width)
            spacing: 6
            Icon {
                visible: control.iconName !== ""
                name: control.iconName
                color: control.foreground
                size: control.compact ? 14 : 16
                Layout.alignment: Qt.AlignVCenter
            }
            Text {
                visible: control.text !== ""
                text: control.text
                font: control.font
                color: control.foreground
                elide: Text.ElideRight
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
            }
        }
    }

    background: Rectangle {
        radius: Theme.radius
        color: {
            if (control.variant === "primary") {
                if (!control.enabled) return Theme.hover
                return control.hovered ? Theme.accentHover : Theme.accent
            }
            if (control.down) return Theme.pressed
            if (control.hovered && control.enabled) return control.variant === "danger" ? Theme.dangerSoft : Theme.hover
            return "transparent"
        }
        border.width: control.variant === "secondary" || control.variant === "danger" ? 1 : 0
        border.color: control.variant === "danger" && control.enabled ? Qt.alpha(Theme.danger, 0.45) : Theme.border
    }

    ToolTip.visible: hovered && ToolTip.text !== ""
    ToolTip.delay: 500
}
