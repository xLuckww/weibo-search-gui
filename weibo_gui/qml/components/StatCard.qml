import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    property string label
    property string value
    property string unit: ""

    implicitHeight: 76
    radius: Theme.radiusLarge
    color: Theme.surface

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 4
        Text {
            text: root.label
            color: Theme.textSecondary
            font.pixelSize: Theme.fontSmall
        }
        RowLayout {
            spacing: 4
            Text {
                text: root.value
                color: Theme.text
                font.pixelSize: 24
                font.weight: Font.DemiBold
                font.features: { "tnum": 1 }
            }
            Text {
                visible: root.unit !== ""
                text: root.unit
                color: Theme.textSecondary
                font.pixelSize: Theme.fontSmall
                Layout.alignment: Qt.AlignBaseline
            }
        }
    }
}
