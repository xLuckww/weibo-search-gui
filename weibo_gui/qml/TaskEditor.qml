import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import "components"

// 新建 / 编辑 / 复制任务的右侧抽屉
Drawer {
    id: drawer
    signal saved(bool started)

    property int taskId: 0
    property bool editable: true
    property string errorText: ""

    // 表单状态
    property string startDate: ""
    property string endDate: ""
    property var regions: []

    edge: Qt.RightEdge
    width: Math.min(500, parent ? parent.width * 0.6 : 500)
    height: parent ? parent.height : 0
    modal: true
    dim: true
    padding: 0

    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, Theme.dark ? 0.45 : 0.18) }

    background: Rectangle {
        color: Theme.window
        Rectangle { width: 1; height: parent.height; color: Theme.border }
    }

    function openDraft(draft) {
        var p = draft.params
        taskId = draft.id
        editable = draft.editable
        errorText = ""
        nameField.text = draft.name || ""
        keywordArea.text = (p.keywords || []).join("\n")
        startDate = p.start_date
        endDate = p.end_date
        weiboTypeCombo.currentIndex = p.weibo_type
        containTypeCombo.currentIndex = p.contain_type
        regions = (p.regions || []).slice()
        limitField.value = p.limit || 0
        imagesCheck.checked = !!p.download_images
        videosCheck.checked = !!p.download_videos
        flick.contentY = 0
        open()
        if (editable) keywordArea.area.forceActiveFocus()
    }

    function keywordList() {
        return keywordArea.text.split("\n").map(function (k) { return k.trim() }).filter(function (k) { return k !== "" })
    }

    function setRecentDays(days) {
        var end = new Date()
        var start = new Date()
        start.setDate(end.getDate() - days + 1)
        startDate = Qt.formatDate(start, "yyyy-MM-dd")
        endDate = Qt.formatDate(end, "yyyy-MM-dd")
    }

    function toggleRegion(name) {
        var list = regions.slice()
        var i = list.indexOf(name)
        if (i >= 0) list.splice(i, 1)
        else list.push(name)
        regions = list
    }

    function submit(startNow) {
        // 让正在编辑的输入框提交内容（包含被退格清空的数字框）
        contentColumn.forceActiveFocus()
        limitField.commit()
        var params = {
            keywords: keywordList(),
            start_date: startDate,
            end_date: endDate,
            weibo_type: weiboTypeCombo.currentIndex,
            contain_type: containTypeCombo.currentIndex,
            regions: regions,
            limit: limitField.value,
            download_images: imagesCheck.checked,
            download_videos: videosCheck.checked
        }
        var error = backend.saveTask(taskId, nameField.text, params, startNow)
        if (error) {
            errorText = error
            return
        }
        close()
        saved(startNow && backend.queueState !== "idle")
    }

    FileDialog {
        id: keywordFileDialog
        title: "导入关键词文件"
        nameFilters: ["文本文件 (*.txt)", "所有文件 (*)"]
        onAccepted: {
            var result = backend.readKeywordFile(selectedFile)
            if (!result.ok) {
                drawer.errorText = result.error
                return
            }
            var merged = drawer.keywordList()
            result.keywords.forEach(function (k) { if (merged.indexOf(k) < 0) merged.push(k) })
            keywordArea.text = merged.join("\n")
            drawer.errorText = ""
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ── 标题 ──
        RowLayout {
            Layout.fillWidth: true
            Layout.margins: 20
            Layout.bottomMargin: 12
            Text {
                Layout.fillWidth: true
                text: drawer.taskId === 0 ? "新建任务" : (drawer.editable ? "编辑任务" : "任务详情")
                color: Theme.text
                font.pixelSize: 18
                font.weight: Font.DemiBold
            }
            AppButton { variant: "ghost"; iconName: "close"; onClicked: drawer.close() }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.leftMargin: 20
            Layout.rightMargin: 20
            Layout.bottomMargin: 8
            visible: !drawer.editable
            implicitHeight: lockedText.implicitHeight + 16
            radius: Theme.radius
            color: Theme.warningSoft
            Text {
                id: lockedText
                anchors.fill: parent
                anchors.margins: 8
                text: "任务已经开始运行，不能修改。可以在队列中「复制为新任务」后调整。"
                color: Theme.warning
                font.pixelSize: Theme.fontSmall
                wrapMode: Text.Wrap
            }
        }

        // ── 表单 ──
        Flickable {
            id: flick
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentHeight: contentColumn.implicitHeight + 20
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}

            ColumnLayout {
                id: contentColumn
                x: 20
                width: flick.width - 40
                spacing: 18
                enabled: drawer.editable
                focus: true

                Field {
                    label: "关键词"
                    hint: "每行一个，话题用 #话题名# 包裹 · " + drawer.keywordList().length + " 个"
                    AppTextArea {
                        id: keywordArea
                        Layout.fillWidth: true
                        implicitHeight: 130
                        placeholderText: "公共管理学\n考研\n#考公#"
                    }
                    AppButton {
                        text: "从 txt 文件导入"
                        iconName: "file"
                        compact: true
                        onClicked: keywordFileDialog.open()
                    }
                }

                Field {
                    label: "任务名称"
                    AppTextField {
                        id: nameField
                        Layout.fillWidth: true
                        placeholderText: drawer.keywordList().length > 0
                                         ? (drawer.keywordList().length > 1 ? drawer.keywordList()[0] + " 等 " + drawer.keywordList().length + " 个" : drawer.keywordList()[0])
                                         : "默认使用关键词命名"
                    }
                }

                Field {
                    label: "发布时间"
                    RowLayout {
                        spacing: 8
                        DateField {
                            Layout.fillWidth: true
                            date: drawer.startDate
                            onDateEdited: (value) => drawer.startDate = value
                        }
                        Text { text: "至"; color: Theme.textSecondary }
                        DateField {
                            Layout.fillWidth: true
                            date: drawer.endDate
                            onDateEdited: (value) => drawer.endDate = value
                        }
                    }
                    RowLayout {
                        spacing: 6
                        AppButton { text: "今天"; compact: true; onClicked: drawer.setRecentDays(1) }
                        AppButton { text: "最近 7 天"; compact: true; onClicked: drawer.setRecentDays(7) }
                        AppButton { text: "最近 30 天"; compact: true; onClicked: drawer.setRecentDays(30) }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Field {
                        label: "微博类型"
                        AppComboBox { id: weiboTypeCombo; Layout.fillWidth: true; model: backend.weiboTypes }
                    }
                    Field {
                        label: "包含内容"
                        AppComboBox { id: containTypeCombo; Layout.fillWidth: true; model: backend.containTypes }
                    }
                }

                Field {
                    label: "发布地区"
                    hint: drawer.regions.length === 0 ? "全部地区" : "已选 " + drawer.regions.length + " 个"
                    Flow {
                        Layout.fillWidth: true
                        spacing: 6
                        RegionChip {
                            label: "全部"
                            selected: drawer.regions.length === 0
                            onClicked: drawer.regions = []
                        }
                        Repeater {
                            model: backend.provinces
                            RegionChip {
                                required property string modelData
                                label: modelData
                                selected: drawer.regions.indexOf(modelData) >= 0
                                onClicked: drawer.toggleRegion(modelData)
                            }
                        }
                    }
                }

                Field {
                    label: "每个关键词最多爬取"
                    hint: "0 表示不限制"
                    NumberField { id: limitField; from: 0; to: 1000000; suffix: "条"; implicitWidth: 160 }
                }

                Field {
                    label: "附加下载"
                    RowLayout {
                        spacing: 20
                        AppCheckBox { id: imagesCheck; text: "下载图片" }
                        AppCheckBox { id: videosCheck; text: "下载视频" }
                    }
                }
            }
        }

        // ── 底部按钮 ──
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
        RowLayout {
            Layout.fillWidth: true
            Layout.margins: 16
            Layout.leftMargin: 20
            Layout.rightMargin: 20
            spacing: 8
            Text {
                Layout.fillWidth: true
                text: drawer.errorText
                color: Theme.danger
                font.pixelSize: Theme.fontSmall
                wrapMode: Text.Wrap
            }
            AppButton { text: "取消"; onClicked: drawer.close() }
            AppButton {
                visible: drawer.editable
                text: drawer.taskId === 0 ? "加入队列" : "保存"
                onClicked: drawer.submit(false)
            }
            AppButton {
                visible: drawer.editable
                text: backend.queueState === "idle" ? (drawer.taskId === 0 ? "立即开始" : "保存并开始") : "加入并继续"
                variant: "primary"
                iconName: "play"
                onClicked: drawer.submit(true)
            }
        }
    }

    component Field: ColumnLayout {
        id: field
        property string label
        property string hint: ""
        default property alias content: body.data
        Layout.fillWidth: true
        spacing: 6
        RowLayout {
            spacing: 8
            FieldLabel { text: field.label }
            Text { visible: field.hint !== ""; text: field.hint; color: Theme.textMuted; font.pixelSize: 11 }
        }
        ColumnLayout {
            id: body
            Layout.fillWidth: true
            spacing: 8
        }
    }

    component RegionChip: Rectangle {
        id: chip
        property string label
        property bool selected: false
        signal clicked()
        implicitWidth: chipText.implicitWidth + 20
        implicitHeight: 26
        radius: 13
        color: selected ? Theme.accentSoft : (chipHover.hovered ? Theme.hover : "transparent")
        border.color: selected ? Qt.alpha(Theme.accent, 0.5) : Theme.border
        Text {
            id: chipText
            anchors.centerIn: parent
            text: chip.label
            color: chip.selected ? Theme.accent : Theme.text
            font.pixelSize: Theme.fontSmall
        }
        HoverHandler { id: chipHover; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: chip.clicked() }
    }
}
