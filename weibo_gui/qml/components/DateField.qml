import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// 日期输入（YYYY-MM-DD），可手动输入或从日历选择；allowEmpty 时可以清空
AppTextField {
    id: root
    property string date: ""
    property bool allowEmpty: false
    signal dateEdited(string date)

    implicitWidth: 140
    rightPadding: 32
    text: date
    placeholderText: allowEmpty ? "不限" : "YYYY-MM-DD"
    inputMask: ""

    onDateChanged: if (!activeFocus) text = date
    onEditingFinished: commit(text.trim())

    function isValid(value) {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
        var d = new Date(value + "T00:00:00")
        return !isNaN(d.getTime()) && Qt.formatDate(d, "yyyy-MM-dd") === value
    }

    function commit(value) {
        if (value === "" && allowEmpty) {
            // 允许清空
        } else if (!isValid(value)) {
            text = date
            return
        }
        text = value
        if (value !== date) {
            date = value
            dateEdited(value)
        }
    }

    AppButton {
        variant: "ghost"
        iconName: "calendar"
        compact: true
        anchors.right: parent.right
        anchors.rightMargin: 3
        anchors.verticalCenter: parent.verticalCenter
        onClicked: {
            var base = root.isValid(root.date) ? new Date(root.date + "T00:00:00") : new Date()
            calendar.month = base.getMonth()
            calendar.year = base.getFullYear()
            picker.open()
        }
    }

    Popup {
        id: picker
        y: root.height + 4
        padding: 10
        width: 252
        background: Rectangle {
            radius: Theme.radiusLarge
            color: Theme.raised
            border.color: Theme.borderStrong
        }

        contentItem: ColumnLayout {
            spacing: 6
            RowLayout {
                Layout.fillWidth: true
                AppButton {
                    variant: "ghost"; compact: true; iconName: "chevronLeft"
                    onClicked: calendar.shift(-1)
                }
                Text {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: calendar.year + " 年 " + (calendar.month + 1) + " 月"
                    color: Theme.text
                    font.pixelSize: Theme.fontSize
                    font.weight: Font.Medium
                }
                AppButton {
                    variant: "ghost"; compact: true; iconName: "chevronRight"
                    onClicked: calendar.shift(1)
                }
            }
            DayOfWeekRow {
                Layout.fillWidth: true
                locale: Qt.locale("zh_CN")
                delegate: Text {
                    required property string shortName
                    text: shortName.replace("周", "")
                    color: Theme.textMuted
                    font.pixelSize: Theme.fontSmall
                    horizontalAlignment: Text.AlignHCenter
                }
            }
            MonthGrid {
                id: calendar
                Layout.fillWidth: true
                locale: Qt.locale("zh_CN")
                function shift(delta) {
                    var m = month + delta
                    year += Math.floor(m / 12)
                    month = (m % 12 + 12) % 12
                }
                delegate: Rectangle {
                    required property var model
                    readonly property string iso: Qt.formatDate(model.date, "yyyy-MM-dd")
                    implicitWidth: 30
                    implicitHeight: 28
                    radius: 6
                    color: iso === root.date ? Theme.accent : (cellArea.containsMouse ? Theme.hover : "transparent")
                    Text {
                        anchors.centerIn: parent
                        text: model.day
                        font.pixelSize: Theme.fontSmall
                        color: parent.iso === root.date ? Theme.textOnAccent
                               : (model.month === calendar.month ? Theme.text : Theme.textMuted)
                        font.weight: model.today ? Font.Bold : Font.Normal
                    }
                    MouseArea {
                        id: cellArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: {
                            root.commit(parent.iso)
                            picker.close()
                        }
                    }
                }
            }
            AppButton {
                visible: root.allowEmpty
                text: "清除"
                variant: "ghost"
                compact: true
                Layout.alignment: Qt.AlignRight
                onClicked: {
                    root.commit("")
                    picker.close()
                }
            }
        }
    }
}
