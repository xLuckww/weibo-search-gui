import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: page
    signal newTaskRequested()
    signal navigateRequested(int page)

    readonly property string state_: backend.queueState
    readonly property bool idle: state_ === "idle"
    property bool logExpanded: false

    function subtitleText() {
        if (state_ === "running")
            return "正在爬取「" + backend.currentKeyword + "」 · 第 " + backend.keywordIndex + " / " + backend.keywordTotal + " 个关键词"
        if (state_ === "pausing")
            return "「" + backend.currentKeyword + "」完成后暂停"
        if (state_ === "skipping")
            return "正在跳过「" + backend.currentKeyword + "」，等待进行中的请求完成…"
        if (state_ === "stopping")
            return "正在停止，等待进行中的请求完成…"
        if (backend.queueTaskCount > 0)
            return "队列中有 " + backend.queueTaskCount + " 个任务待运行"
        return backend.keywordTotal > 0 ? "队列已清空，下面是最近一次任务" : "新建一个任务开始爬取"
    }

    Connections {
        target: backend
        function onRunFailed() { page.logExpanded = true }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 28
        anchors.topMargin: 24
        spacing: 18

        PageHeader {
            Layout.fillWidth: true
            title: backend.currentTaskName || "进行中"
            subtitle: page.subtitleText()

            AppButton {
                visible: page.idle
                text: "开始队列"
                iconName: "play"
                variant: "primary"
                enabled: backend.queueTaskCount > 0
                onClicked: backend.startQueue()
            }
            AppButton {
                visible: page.state_ === "running"
                text: "暂停"
                iconName: "pause"
                ToolTip.text: "当前关键词完成后暂停"
                onClicked: backend.pauseQueue()
            }
            AppButton {
                visible: page.state_ === "pausing"
                text: "继续"
                iconName: "play"
                onClicked: backend.startQueue()
            }
            AppButton {
                visible: page.state_ === "running" || page.state_ === "pausing"
                text: "跳过关键词"
                iconName: "skip"
                ToolTip.text: "结束当前关键词，继续下一个"
                onClicked: backend.skipKeyword()
            }
            AppButton {
                visible: page.state_ === "running" || page.state_ === "pausing" || page.state_ === "skipping"
                text: "停止"
                iconName: "stop"
                variant: "danger"
                onClicked: backend.stopQueue()
            }
        }

        // ── 统计卡片 ──
        GridLayout {
            Layout.fillWidth: true
            columns: 4
            columnSpacing: 12
            StatCard {
                Layout.fillWidth: true
                readonly property bool hasSession: !page.idle || backend.sessionItems > 0 || backend.elapsedText !== "00:00"
                label: page.idle ? "上次运行爬取" : "本次已爬"
                value: hasSession ? Theme.formatNumber(backend.sessionItems) : "—"
                unit: hasSession ? "条" : ""
            }
            StatCard {
                Layout.fillWidth: true
                label: "关键词进度"
                value: backend.keywordTotal > 0 ? backend.keywordIndex + " / " + backend.keywordTotal : "—"
            }
            StatCard {
                Layout.fillWidth: true
                label: "速度（近 1 分钟）"
                value: page.idle ? "—" : String(backend.ratePerMinute)
                unit: page.idle ? "" : "条/分"
            }
            StatCard {
                Layout.fillWidth: true
                label: "已用时"
                value: page.idle && backend.elapsedText === "00:00" ? "—" : backend.elapsedText
            }
        }

        // ── 关键词状态 ──
        Flow {
            Layout.fillWidth: true
            visible: backend.runsModel.count > 0
            spacing: 6
            Repeater {
                model: backend.runsModel
                StatusChip {
                    required property var model
                    status: model.status
                    text: model.keyword
                    detail: model.status === "pending" ? "" : Theme.formatNumber(model.items)
                    ToolTip.visible: chipArea.containsMouse && ToolTip.text !== ""
                    ToolTip.text: model.error ? String(model.error).split("\n").slice(-3).join("\n") : ""
                    MouseArea { id: chipArea; anchors.fill: parent; hoverEnabled: true }
                }
            }
        }

        // ── 实时结果 ──
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: Theme.radiusLarge
            color: "transparent"
            border.color: Theme.border

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1
                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 36
                    Layout.leftMargin: 14
                    Layout.rightMargin: 14
                    spacing: 12
                    Text { text: "实时结果"; color: Theme.text; font.weight: Font.Medium }
                    Text { text: "最新在上，最多显示 300 条"; color: Theme.textMuted; font.pixelSize: Theme.fontSmall; Layout.fillWidth: true }
                    AppButton {
                        text: "在结果库查看"
                        variant: "ghost"
                        compact: true
                        iconName: "chevronRight"
                        onClicked: page.navigateRequested(2)
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }

                LiveHeader { Layout.fillWidth: true }

                ListView {
                    id: liveList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: backend.liveModel
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}
                    delegate: LiveRow { width: liveList.width }

                    EmptyState {
                        anchors.centerIn: parent
                        visible: liveList.count === 0
                        iconName: page.idle ? "activity" : "refresh"
                        title: page.idle ? "暂无实时结果" : "等待第一条结果…"
                        message: page.idle ? "开始运行后，爬到的微博会实时出现在这里" : "搜索页面之间有下载延迟，请稍候"
                        AppButton {
                            visible: page.idle && backend.queueTaskCount === 0
                            text: "新建任务"
                            iconName: "plus"
                            onClicked: page.newTaskRequested()
                        }
                    }
                }
            }
        }

        // ── 运行日志 ──
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: page.logExpanded ? 220 : 38
            radius: Theme.radiusLarge
            color: Theme.surface
            clip: true
            Behavior on Layout.preferredHeight { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: page.logExpanded = !page.logExpanded
                    }
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 8
                        spacing: 8
                        Icon { name: page.logExpanded ? "chevronDown" : "chevronUp"; size: 14; color: Theme.textSecondary }
                        Text { text: "运行日志"; color: Theme.text; font.weight: Font.Medium }
                        Text {
                            Layout.fillWidth: true
                            text: page.logExpanded || backend.logModel.count === 0 ? ""
                                  : backend.logModel.get(backend.logModel.count - 1).line || ""
                            color: Theme.textMuted
                            font.family: Theme.monoFamily
                            font.pixelSize: Theme.fontSmall
                            elide: Text.ElideRight
                        }
                        AppButton {
                            visible: page.logExpanded
                            text: "清空"
                            variant: "ghost"
                            compact: true
                            onClicked: backend.logModel.clear()
                        }
                    }
                }

                ListView {
                    id: logList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.leftMargin: 14
                    Layout.rightMargin: 6
                    Layout.bottomMargin: 8
                    visible: page.logExpanded
                    clip: true
                    model: backend.logModel
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}
                    property bool followTail: true
                    onMovementEnded: followTail = atYEnd
                    onCountChanged: if (followTail) Qt.callLater(positionViewAtEnd)
                    delegate: TextEdit {
                        required property string line
                        width: logList.width - 12
                        text: line
                        readOnly: true
                        selectByMouse: true
                        wrapMode: TextEdit.WrapAnywhere
                        color: line.indexOf("[错误]") >= 0 || line.indexOf("Traceback") >= 0 || line.indexOf("ERROR") >= 0
                               ? Theme.danger : (line.indexOf("[系统]") === 0 ? Theme.accent : Theme.textSecondary)
                        font.family: Theme.monoFamily
                        font.pixelSize: Theme.fontSmall
                    }
                }
            }
        }
    }

    component LiveHeader: Rectangle {
        implicitHeight: 30
        color: Theme.surface
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            spacing: 12
            Text { text: "用户"; Layout.preferredWidth: 120; color: Theme.textSecondary; font.pixelSize: Theme.fontSmall }
            Text { text: "正文"; Layout.fillWidth: true; color: Theme.textSecondary; font.pixelSize: Theme.fontSmall }
            Text { text: "发布时间"; Layout.preferredWidth: 120; color: Theme.textSecondary; font.pixelSize: Theme.fontSmall }
            Text { text: "点赞"; Layout.preferredWidth: 56; horizontalAlignment: Text.AlignRight; color: Theme.textSecondary; font.pixelSize: Theme.fontSmall }
        }
    }

    component LiveRow: Rectangle {
        id: row
        required property int index
        required property string screen_name
        required property string text
        required property string created_at
        required property var attitudes
        implicitHeight: 38
        color: hover.hovered ? Theme.hover : "transparent"
        HoverHandler { id: hover }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.border; opacity: 0.6 }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            spacing: 12
            Text { text: row.screen_name; Layout.preferredWidth: 120; elide: Text.ElideRight; color: Theme.text }
            Text { text: row.text.replace(/\s+/g, " "); Layout.fillWidth: true; elide: Text.ElideRight; color: Theme.text }
            Text { text: row.created_at; Layout.preferredWidth: 120; color: Theme.textSecondary; font.features: { "tnum": 1 } }
            Text { text: String(row.attitudes); Layout.preferredWidth: 56; horizontalAlignment: Text.AlignRight; color: Theme.textSecondary }
        }
    }
}
