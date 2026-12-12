import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page
    signal newTaskRequested()
    signal taskRequested(int taskId, bool asCopy)

    property int pendingDeleteId: 0
    property var expandedIds: ({})

    function toggleExpanded(taskId) {
        var next = Object.assign({}, expandedIds)
        if (next[taskId]) delete next[taskId]
        else next[taskId] = true
        expandedIds = next
    }

    ConfirmDialog {
        id: deleteDialog
        title: "删除任务？"
        message: "只删除任务和运行记录，已经爬到的结果仍保留在结果库和 CSV 文件中。"
        acceptText: "删除"
        destructive: true
        onAccepted: {
            var error = backend.deleteTask(page.pendingDeleteId)
            if (error) backend.notify("error", error)
        }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: column.implicitHeight + 56
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}

        ColumnLayout {
            id: column
            x: 28
            y: 24
            width: flick.width - 56
            spacing: 14

            PageHeader {
                Layout.fillWidth: true
                title: "队列"
                subtitle: backend.queueTaskCount > 0
                          ? backend.queueTaskCount + " 个任务按顺序执行，每次爬取一个关键词"
                          : "没有待运行的任务"

                AppButton {
                    visible: backend.queueState === "idle"
                    text: "开始队列"
                    iconName: "play"
                    enabled: backend.queueTaskCount > 0
                    onClicked: backend.startQueue()
                }
                AppButton {
                    visible: backend.queueState === "running"
                    text: "完成当前关键词后暂停"
                    iconName: "pause"
                    onClicked: backend.pauseQueue()
                }
                AppButton {
                    text: "新建任务"
                    iconName: "plus"
                    variant: "primary"
                    onClicked: page.newTaskRequested()
                }
            }

            SectionTitle { text: "待运行"; count: backend.queueModel.count }

            EmptyState {
                Layout.fillWidth: true
                Layout.topMargin: 12
                Layout.bottomMargin: 12
                visible: backend.queueModel.count === 0
                iconName: "list"
                title: "队列是空的"
                message: "新建任务后会加入这里，按顺序逐个关键词运行"
            }

            Repeater {
                model: backend.queueModel
                TaskRow {
                    Layout.fillWidth: true
                    inQueue: true
                    isFirst: index === 0
                    isLast: index === backend.queueModel.count - 1
                    prevRunning: index > 0 && !!backend.queueModel.get(index - 1).running
                }
            }

            SectionTitle {
                Layout.topMargin: 14
                text: "历史"
                count: backend.historyTotal
                visible: backend.historyTotal > 0
            }

            Repeater {
                model: backend.historyModel
                TaskRow {
                    Layout.fillWidth: true
                    inQueue: false
                }
            }

            AppButton {
                Layout.alignment: Qt.AlignHCenter
                visible: backend.hasMoreHistory
                text: "显示更多历史（已显示 " + backend.historyModel.count + " / " + backend.historyTotal + "）"
                variant: "ghost"
                onClicked: backend.showMoreHistory()
            }
        }
    }

    component SectionTitle: RowLayout {
        property alias text: label.text
        property int count: 0
        spacing: 6
        Text { id: label; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold }
        Text { text: parent.count; color: Theme.textMuted; font.pixelSize: Theme.fontSmall }
    }

    component TaskRow: Rectangle {
        id: row
        required property int index
        required property int taskId
        required property string name
        required property string status
        required property int total
        required property int done
        required property int unfinished
        required property int items
        required property string dateRange
        required property string keywordsText
        required property bool editable
        required property bool running
        required property string finishedAt
        property bool inQueue: true
        property bool isFirst: false
        property bool isLast: false
        property bool prevRunning: false
        readonly property bool expanded: !!page.expandedIds[taskId]
        property var runs: []

        implicitHeight: content.implicitHeight + 24
        radius: Theme.radiusLarge
        color: rowHover.hovered ? Qt.tint(Theme.window, Theme.hover) : Theme.window
        border.color: running ? Qt.alpha(Theme.accent, 0.5) : Theme.border

        function refreshRuns() {
            if (expanded) runs = backend.taskRuns(taskId)
        }

        Component.onCompleted: refreshRuns()
        onExpandedChanged: refreshRuns()
        onStatusChanged: refreshRuns()
        onItemsChanged: refreshRuns()
        onDoneChanged: refreshRuns()
        onUnfinishedChanged: refreshRuns()

        HoverHandler { id: rowHover }

        ColumnLayout {
            id: content
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 12
            anchors.leftMargin: 14
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                AppButton {
                    variant: "ghost"
                    compact: true
                    iconName: row.expanded ? "chevronDown" : "chevronRight"
                    ToolTip.text: row.expanded ? "收起关键词" : "查看各关键词状态"
                    onClicked: page.toggleExpanded(row.taskId)
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3
                    RowLayout {
                        spacing: 8
                        Text {
                            text: row.name
                            color: Theme.text
                            font.pixelSize: 14
                            font.weight: Font.Medium
                            elide: Text.ElideRight
                            Layout.maximumWidth: 360
                        }
                        StatusChip { status: row.status }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: row.dateRange + "   ·   " + row.keywordsText
                        color: Theme.textSecondary
                        font.pixelSize: Theme.fontSmall
                        elide: Text.ElideRight
                    }
                }

                ColumnLayout {
                    spacing: 3
                    Text {
                        Layout.alignment: Qt.AlignRight
                        text: row.done + " / " + row.total + " 个关键词"
                        color: Theme.textSecondary
                        font.pixelSize: Theme.fontSmall
                    }
                    Text {
                        Layout.alignment: Qt.AlignRight
                        text: Theme.formatNumber(row.items) + " 条" + (row.inQueue || !row.finishedAt ? "" : " · " + row.finishedAt)
                        color: Theme.textMuted
                        font.pixelSize: Theme.fontSmall
                    }
                }

                RowLayout {
                    spacing: 2
                    AppButton {
                        visible: row.inQueue
                        variant: "ghost"; compact: true; iconName: "arrowUp"
                        enabled: !row.isFirst && !row.running && !row.prevRunning
                        ToolTip.text: "上移"
                        onClicked: backend.moveTask(row.taskId, -1)
                    }
                    AppButton {
                        visible: row.inQueue
                        variant: "ghost"; compact: true; iconName: "arrowDown"
                        enabled: !row.isLast && !row.running
                        ToolTip.text: "下移"
                        onClicked: backend.moveTask(row.taskId, 1)
                    }
                    AppButton {
                        visible: !row.inQueue && row.unfinished > 0
                        variant: "ghost"; compact: true; iconName: "refresh"
                        ToolTip.text: "重跑失败、跳过或停止的关键词"
                        onClicked: backend.requeueTask(row.taskId)
                    }
                    AppButton {
                        visible: row.editable
                        variant: "ghost"; compact: true; iconName: "edit"
                        ToolTip.text: "编辑"
                        onClicked: page.taskRequested(row.taskId, false)
                    }
                    AppButton {
                        variant: "ghost"; compact: true; iconName: "copy"
                        ToolTip.text: "复制为新任务"
                        onClicked: page.taskRequested(row.taskId, true)
                    }
                    AppButton {
                        variant: "ghost"; compact: true; iconName: "trash"
                        enabled: !row.running
                        ToolTip.text: "删除"
                        onClicked: {
                            page.pendingDeleteId = row.taskId
                            deleteDialog.open()
                        }
                    }
                }
            }

            Flow {
                Layout.fillWidth: true
                Layout.leftMargin: 38
                visible: row.expanded
                spacing: 6
                Repeater {
                    model: row.expanded ? row.runs : []
                    StatusChip {
                        required property var modelData
                        status: modelData.status
                        text: modelData.keyword
                        detail: modelData.status === "pending" ? "" : Theme.formatNumber(modelData.items)
                        ToolTip.visible: runHover.hovered && !!modelData.error
                        ToolTip.text: modelData.error ? String(modelData.error).split("\n").slice(-3).join("\n") : ""
                        HoverHandler { id: runHover }
                    }
                }
            }
        }
    }
}
