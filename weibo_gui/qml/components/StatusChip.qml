import QtQuick
import QtQuick.Layouts

// 状态标签：status 决定颜色，text 为显示内容（默认为状态名称）
Rectangle {
    id: root
    property string status: "pending"
    property string text: Theme.statusText(status)
    property string detail: ""

    implicitWidth: row.implicitWidth + 16
    implicitHeight: 24
    radius: 12
    color: Theme.statusSoft(status)

    RowLayout {
        id: row
        anchors.centerIn: parent
        spacing: 5
        Icon {
            visible: root.status === "done" || root.status === "failed" || root.status === "running"
            name: root.status === "done" ? "check" : (root.status === "failed" ? "alert" : "activity")
            size: 12
            strokeWidth: 2
            color: Theme.statusColor(root.status)
        }
        Text {
            text: root.text
            color: root.status === "pending" || root.status === "waiting" ? Theme.textSecondary : Theme.statusColor(root.status)
            font.pixelSize: Theme.fontSmall
        }
        Text {
            visible: root.detail !== ""
            text: root.detail
            color: Theme.statusColor(root.status)
            opacity: 0.8
            font.pixelSize: Theme.fontSmall
            font.features: { "tnum": 1 }
        }
    }
}
