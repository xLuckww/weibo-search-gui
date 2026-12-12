import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import "../components"

Item {
    id: page
    property bool active: false

    property var selectedKeywords: []
    property string searchText: ""
    property var extraFilters: ({ date_from: "", date_to: "", min_attitudes: 0, min_reposts: 0, min_comments: 0, authentication: "" })
    property string sortKey: "created_at"
    property bool sortDescending: true
    property int selectedRow: -1
    property var selected: ({})
    property string exportFormat: "csv"
    property string pendingCleanMode: ""

    readonly property int extraFilterCount: {
        var f = extraFilters, n = 0
        if (f.date_from || f.date_to) n++
        if (f.min_attitudes > 0) n++
        if (f.min_reposts > 0) n++
        if (f.min_comments > 0) n++
        if (f.authentication) n++
        return n
    }

    function currentFilterMap() {
        var f = Object.assign({}, extraFilters)
        f.keywords = selectedKeywords
        f.text = searchText
        return f
    }

    function applyFilters() {
        selectedRow = -1
        selected = {}
        backend.queryResults(currentFilterMap(), sortKey, sortDescending)
    }

    function refreshAndApply() {
        backend.refreshAndQueryResults(currentFilterMap(), sortKey, sortDescending)
    }

    function openExport(fmt) {
        exportFormat = fmt
        exportDialog.currentFile = backend.defaultExportUrl(selectedKeywords, fmt)
        exportDialog.open()
    }

    function toggleKeyword(keyword) {
        var list = selectedKeywords.slice()
        var i = list.indexOf(keyword)
        if (i >= 0) list.splice(i, 1)
        else list.push(keyword)
        selectedKeywords = list
        applyFilters()
    }

    function sortBy(key) {
        if (sortKey === key) sortDescending = !sortDescending
        else { sortKey = key; sortDescending = true }
        applyFilters()
    }

    function weiboUrl(item) {
        return "https://weibo.com/" + item.user_id + "/" + item.bid
    }

    onActiveChanged: if (active) refreshAndApply()

    Connections {
        target: backend.resultsModel
        function onModelReset() {
            if (page.selectedRow < 0) return
            var targetId = page.selected ? page.selected.id : ""
            if (targetId) {
                for (var i = 0; i < backend.resultsModel.count; i++) {
                    var row = backend.resultsModel.get(i)
                    if (row.id === targetId) {
                        page.selectedRow = i
                        page.selected = row
                        return
                    }
                }
            }
            page.selectedRow = -1
            page.selected = {}
        }
    }

    Timer {
        id: searchDebounce
        interval: 300
        onTriggered: page.applyFilters()
    }

    ConfirmDialog {
        id: cleanDialog
        title: page.pendingCleanMode === "selected" ? "删除所选关键词的结果？" : "清空全部结果？"
        message: page.pendingCleanMode === "selected"
                 ? "将从结果库中移除已选的 " + page.selectedKeywords.length + " 个关键词及其独有微博（不删除本地 CSV 文件）。"
                 : "将清空结果库中的全部微博记录（保留任务与运行历史，不删除本地 CSV 文件）。此操作无法撤销。"
        acceptText: page.pendingCleanMode === "selected" ? "删除" : "清空"
        destructive: true
        onAccepted: {
            if (page.pendingCleanMode === "selected") {
                var toDelete = page.selectedKeywords.slice()
                page.selectedKeywords = []
                backend.deleteKeywordResults(toDelete)
            } else {
                page.selectedKeywords = []
                backend.clearResults()
            }
            page.applyFilters()
        }
    }

    FileDialog {
        id: exportDialog
        fileMode: FileDialog.SaveFile
        title: "导出结果"
        nameFilters: page.exportFormat === "xlsx" ? ["Excel 文件 (*.xlsx)"] : ["CSV 文件 (*.csv)"]
        onAccepted: backend.exportResults(selectedFile, page.exportFormat)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 28
        anchors.topMargin: 24
        spacing: 16

        PageHeader {
            Layout.fillWidth: true
            title: "结果库"
            subtitle: "共 " + Theme.formatNumber(backend.weiboTotal) + " 条微博，当前筛选 " + Theme.formatNumber(backend.resultTotal) + " 条"

            AppButton {
                text: "刷新"
                iconName: "refresh"
                onClicked: page.refreshAndApply()
            }
            AppButton {
                id: cleanButton
                text: "清理"
                iconName: "trash"
                enabled: backend.weiboTotal > 0
                onClicked: cleanMenu.open()

                Menu {
                    id: cleanMenu
                    y: cleanButton.height + 4
                    background: Rectangle { implicitWidth: 190; radius: Theme.radius; color: Theme.raised; border.color: Theme.borderStrong }
                    MenuOption {
                        text: "删除所选关键词结果"
                        enabled: page.selectedKeywords.length > 0
                        onTriggered: {
                            page.pendingCleanMode = "selected"
                            cleanDialog.open()
                        }
                    }
                    MenuOption {
                        text: "清空全部结果库"
                        onTriggered: {
                            page.pendingCleanMode = "all"
                            cleanDialog.open()
                        }
                    }
                }
            }
            AppButton {
                id: exportButton
                text: backend.exportRunning ? "导出中…" : "导出"
                iconName: "download"
                variant: "primary"
                enabled: !backend.exportRunning && backend.resultTotal > 0
                onClicked: exportMenu.open()

                Menu {
                    id: exportMenu
                    y: exportButton.height + 4
                    background: Rectangle { implicitWidth: 180; radius: Theme.radius; color: Theme.raised; border.color: Theme.borderStrong }
                    MenuOption {
                        text: "导出为 CSV"
                        onTriggered: page.openExport("csv")
                    }
                    MenuOption {
                        text: "导出为 Excel (.xlsx)"
                        onTriggered: page.openExport("xlsx")
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            // ── 关键词列表 ──
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 190
                radius: Theme.radiusLarge
                color: Theme.surface

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 2

                    Text {
                        Layout.leftMargin: 8
                        Layout.topMargin: 4
                        Layout.bottomMargin: 4
                        text: "关键词" + (page.selectedKeywords.length > 1 ? " · 已选 " + page.selectedKeywords.length + " 个" : "")
                        color: Theme.textSecondary
                        font.pixelSize: Theme.fontSmall
                        font.weight: Font.Medium
                    }

                    KeywordItem {
                        Layout.fillWidth: true
                        label: "全部"
                        count: backend.weiboTotal
                        selected: page.selectedKeywords.length === 0
                        onClicked: {
                            page.selectedKeywords = []
                            page.applyFilters()
                        }
                    }

                    ListView {
                        id: keywordList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: backend.keywordModel
                        spacing: 2
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar {}
                        delegate: KeywordItem {
                            required property var model
                            width: keywordList.width
                            label: model.keyword
                            count: model.count
                            selected: page.selectedKeywords.indexOf(model.keyword) >= 0
                            onClicked: page.toggleKeyword(model.keyword)
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        Layout.margins: 8
                        text: "点击可多选，合并查看与导出"
                        color: Theme.textMuted
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                    }
                }
            }

            // ── 结果表格 ──
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    AppTextField {
                        Layout.fillWidth: true
                        leadingIcon: "search"
                        placeholderText: "搜索正文或用户昵称"
                        onTextChanged: {
                            page.searchText = text
                            searchDebounce.restart()
                        }
                    }
                    AppButton {
                        id: filterButton
                        text: page.extraFilterCount > 0 ? "筛选 · " + page.extraFilterCount : "筛选"
                        iconName: "filter"
                        onClicked: filterPopup.open()

                        FilterPopup {
                            id: filterPopup
                            y: filterButton.height + 6
                            x: filterButton.width - width
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: Theme.radiusLarge
                    color: "transparent"
                    border.color: Theme.border
                    clip: true

                    ListView {
                        id: resultList
                        anchors.fill: parent
                        anchors.margins: 1
                        clip: true
                        model: backend.resultsModel
                        boundsBehavior: Flickable.StopAtBounds
                        headerPositioning: ListView.OverlayHeader
                        ScrollBar.vertical: ScrollBar {}
                        header: ResultHeader { width: resultList.width; z: 2 }
                        delegate: ResultRow { width: resultList.width }

                        EmptyState {
                            anchors.centerIn: parent
                            visible: resultList.count === 0
                            iconName: "database"
                            title: backend.weiboTotal === 0 ? "结果库还是空的" : "没有符合条件的微博"
                            message: backend.weiboTotal === 0 ? "运行任务后，爬到的微博会保存在这里" : "试试调整搜索词或筛选条件"
                        }
                    }
                }
            }

            // ── 详情 ──
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 300
                visible: page.selectedRow >= 0
                radius: Theme.radiusLarge
                color: Theme.surface

                Flickable {
                    id: detailFlick
                    anchors.fill: parent
                    anchors.margins: 16
                    contentHeight: detail.implicitHeight
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}

                    ColumnLayout {
                        id: detail
                        width: detailFlick.width
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                Text {
                                    Layout.fillWidth: true
                                    text: page.selected.screen_name || ""
                                    color: Theme.text
                                    font.pixelSize: 15
                                    font.weight: Font.DemiBold
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: [page.selected.user_authentication, page.selected.vip_type].filter(function (v) { return v }).join(" · ")
                                    color: Theme.textSecondary
                                    font.pixelSize: Theme.fontSmall
                                }
                            }
                            AppButton {
                                variant: "ghost"; compact: true; iconName: "close"
                                onClicked: page.selectedRow = -1
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: [page.selected.created_at, page.selected.source, page.selected.location, page.selected.ip ? "IP " + page.selected.ip : ""]
                                  .filter(function (v) { return v }).join(" · ")
                            color: Theme.textSecondary
                            font.pixelSize: Theme.fontSmall
                            wrapMode: Text.Wrap
                        }

                        TextEdit {
                            Layout.fillWidth: true
                            text: page.selected.text || ""
                            color: Theme.text
                            font.pixelSize: 14
                            wrapMode: TextEdit.Wrap
                            readOnly: true
                            selectByMouse: true
                            selectionColor: Theme.accent
                            selectedTextColor: Theme.textOnAccent
                        }

                        RowLayout {
                            spacing: 16
                            Metric { label: "转发"; value: page.selected.reposts_count }
                            Metric { label: "评论"; value: page.selected.comments_count }
                            Metric { label: "点赞"; value: page.selected.attitudes_count }
                        }

                        DetailLine { label: "关键词"; value: page.selected.keywords || "" }
                        DetailLine { label: "话题"; value: page.selected.topics || "" }
                        DetailLine { label: "@用户"; value: page.selected.at_users || "" }
                        DetailLine { label: "转发自"; value: page.selected.retweet_id || "" }

                        Flow {
                            Layout.fillWidth: true
                            spacing: 6
                            visible: !!page.selected.pics || !!page.selected.video_url || !!page.selected.article_url
                            Repeater {
                                model: page.selected.pics ? String(page.selected.pics).split(",") : []
                                AppButton {
                                    required property string modelData
                                    required property int index
                                    text: "图片 " + (index + 1)
                                    compact: true
                                    iconName: "external"
                                    onClicked: backend.openUrl(modelData)
                                }
                            }
                            AppButton {
                                visible: !!page.selected.video_url
                                text: "视频"
                                compact: true
                                iconName: "external"
                                onClicked: backend.openUrl(page.selected.video_url)
                            }
                            AppButton {
                                visible: !!page.selected.article_url
                                text: "头条文章"
                                compact: true
                                iconName: "external"
                                onClicked: backend.openUrl(page.selected.article_url)
                            }
                        }

                        RowLayout {
                            Layout.topMargin: 4
                            spacing: 8
                            AppButton {
                                text: "在微博打开"
                                iconName: "external"
                                variant: "primary"
                                onClicked: backend.openUrl(page.weiboUrl(page.selected))
                            }
                            AppButton {
                                text: "复制正文"
                                iconName: "copy"
                                onClicked: backend.copyText(page.selected.text || "")
                            }
                        }
                    }
                }
            }
        }
    }

    // ── 内部组件 ──

    component MenuOption: MenuItem {
        id: option
        implicitHeight: 32
        contentItem: Text {
            text: option.text
            color: option.enabled ? Theme.text : Theme.textMuted
            font.pixelSize: Theme.fontSize
            verticalAlignment: Text.AlignVCenter
            leftPadding: 6
        }
        background: Rectangle { radius: 5; color: option.highlighted && option.enabled ? Theme.hover : "transparent" }
    }

    component KeywordItem: Rectangle {
        id: item
        property string label
        property int count
        property bool selected: false
        signal clicked()
        implicitHeight: 32
        radius: Theme.radius
        color: selected ? Theme.accentSoft : (hover.hovered ? Theme.hover : "transparent")
        HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: item.clicked() }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 8
            anchors.rightMargin: 8
            spacing: 6
            Text {
                Layout.fillWidth: true
                text: item.label
                color: item.selected ? Theme.accent : Theme.text
                font.weight: item.selected ? Font.Medium : Font.Normal
                elide: Text.ElideRight
            }
            Text {
                text: Theme.formatNumber(item.count)
                color: item.selected ? Theme.accent : Theme.textMuted
                font.pixelSize: Theme.fontSmall
                font.features: { "tnum": 1 }
            }
        }
    }

    component SortHeader: Item {
        id: sortHeader
        property string label
        property string key: ""
        property int align: Text.AlignLeft
        implicitHeight: 32
        implicitWidth: headerText.implicitWidth + 16
        readonly property bool active: key !== "" && page.sortKey === key
        HoverHandler { id: headerHover; enabled: sortHeader.key !== ""; cursorShape: Qt.PointingHandCursor }
        TapHandler { enabled: sortHeader.key !== ""; onTapped: page.sortBy(sortHeader.key) }
        RowLayout {
            anchors.fill: parent
            spacing: 3
            layoutDirection: sortHeader.align === Text.AlignRight ? Qt.RightToLeft : Qt.LeftToRight
            Text {
                id: headerText
                text: sortHeader.label
                color: sortHeader.active || headerHover.hovered ? Theme.text : Theme.textSecondary
                font.pixelSize: Theme.fontSmall
                font.weight: sortHeader.active ? Font.Medium : Font.Normal
            }
            Icon {
                visible: sortHeader.active
                name: page.sortDescending ? "arrowDown" : "arrowUp"
                size: 11
                strokeWidth: 2.2
                color: Theme.text
            }
            Item { Layout.fillWidth: true }
        }
    }

    // 表格较窄（如打开详情面板）时隐藏次要列
    readonly property bool hideCounts: resultList.width < 660
    readonly property bool hideTime: resultList.width < 480

    component ResultHeader: Rectangle {
        implicitHeight: 32
        color: Theme.surface
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            spacing: 12
            SortHeader { label: "用户"; Layout.preferredWidth: 110 }
            SortHeader { label: "正文"; Layout.fillWidth: true; Layout.minimumWidth: 80 }
            SortHeader { label: "发布时间"; key: "created_at"; visible: !page.hideTime; Layout.preferredWidth: 118 }
            SortHeader { label: "转发"; key: "reposts"; visible: !page.hideCounts; align: Text.AlignRight; Layout.preferredWidth: 56 }
            SortHeader { label: "评论"; key: "comments"; visible: !page.hideCounts; align: Text.AlignRight; Layout.preferredWidth: 56 }
            SortHeader { label: "点赞"; key: "attitudes"; align: Text.AlignRight; Layout.preferredWidth: 56 }
        }
    }

    component ResultRow: Rectangle {
        id: resultRow
        required property int index
        required property var model
        readonly property bool isSelected: page.selectedRow === index
        implicitHeight: 40
        color: isSelected ? Theme.accentSoft : (rowHover.hovered ? Theme.hover : "transparent")
        HoverHandler { id: rowHover }
        TapHandler {
            onTapped: {
                page.selectedRow = resultRow.index
                page.selected = backend.resultsModel.get(resultRow.index)
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.border; opacity: 0.6 }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            spacing: 12
            Text { Layout.preferredWidth: 110; text: resultRow.model.screen_name || ""; color: Theme.text; elide: Text.ElideRight }
            Text { Layout.fillWidth: true; Layout.minimumWidth: 80; text: String(resultRow.model.text || "").replace(/\s+/g, " "); color: Theme.text; elide: Text.ElideRight }
            Text { visible: !page.hideTime; Layout.preferredWidth: 118; text: resultRow.model.created_at || ""; color: Theme.textSecondary; font.features: { "tnum": 1 } }
            Text { visible: !page.hideCounts; Layout.preferredWidth: 56; horizontalAlignment: Text.AlignRight; text: Theme.formatNumber(resultRow.model.reposts_count); color: Theme.textSecondary; font.features: { "tnum": 1 } }
            Text { visible: !page.hideCounts; Layout.preferredWidth: 56; horizontalAlignment: Text.AlignRight; text: Theme.formatNumber(resultRow.model.comments_count); color: Theme.textSecondary; font.features: { "tnum": 1 } }
            Text { Layout.preferredWidth: 56; horizontalAlignment: Text.AlignRight; text: Theme.formatNumber(resultRow.model.attitudes_count); color: Theme.textSecondary; font.features: { "tnum": 1 } }
        }
    }

    component Metric: ColumnLayout {
        property string label
        property var value
        spacing: 0
        Text { text: Theme.formatNumber(parent.value); color: Theme.text; font.pixelSize: 16; font.weight: Font.DemiBold }
        Text { text: parent.label; color: Theme.textSecondary; font.pixelSize: Theme.fontSmall }
    }

    component DetailLine: RowLayout {
        property string label
        property string value
        visible: value !== ""
        Layout.fillWidth: true
        spacing: 8
        Text { text: parent.label; color: Theme.textMuted; font.pixelSize: Theme.fontSmall; Layout.preferredWidth: 44; Layout.alignment: Qt.AlignTop }
        Text { text: parent.value; color: Theme.text; font.pixelSize: Theme.fontSmall; Layout.fillWidth: true; wrapMode: Text.Wrap }
    }

    component FilterPopup: Popup {
        id: popup
        width: 340
        padding: 16
        property var draft: ({})
        onAboutToShow: draft = Object.assign({}, page.extraFilters)

        background: Rectangle { radius: Theme.radiusLarge; color: Theme.raised; border.color: Theme.borderStrong }

        contentItem: ColumnLayout {
            spacing: 12

            FieldLabel { text: "发布时间" }
            RowLayout {
                spacing: 8
                DateField {
                    Layout.fillWidth: true
                    allowEmpty: true
                    date: popup.draft.date_from || ""
                    onDateEdited: (value) => popup.draft.date_from = value
                }
                Text { text: "至"; color: Theme.textSecondary }
                DateField {
                    Layout.fillWidth: true
                    allowEmpty: true
                    date: popup.draft.date_to || ""
                    onDateEdited: (value) => popup.draft.date_to = value
                }
            }

            FieldLabel { text: "互动数不少于" }
            RowLayout {
                spacing: 8
                NumberField {
                    id: minRepostsField
                    Layout.fillWidth: true; suffix: "转发"
                    value: popup.draft.min_reposts || 0
                    onValueEdited: (v) => popup.draft.min_reposts = v
                }
                NumberField {
                    id: minCommentsField
                    Layout.fillWidth: true; suffix: "评论"
                    value: popup.draft.min_comments || 0
                    onValueEdited: (v) => popup.draft.min_comments = v
                }
                NumberField {
                    id: minAttitudesField
                    Layout.fillWidth: true; suffix: "点赞"
                    value: popup.draft.min_attitudes || 0
                    onValueEdited: (v) => popup.draft.min_attitudes = v
                }
            }

            FieldLabel { text: "用户认证" }
            AppComboBox {
                id: authCombo
                Layout.fillWidth: true
                readonly property var options: ["", "蓝V", "黄V", "红V", "金V", "普通用户"]
                model: ["全部", "蓝V", "黄V", "红V", "金V", "普通用户"]
                currentIndex: Math.max(0, options.indexOf(popup.draft.authentication || ""))
                onActivated: (i) => popup.draft.authentication = options[i]
            }

            RowLayout {
                Layout.topMargin: 4
                spacing: 8
                AppButton {
                    text: "重置"
                    variant: "ghost"
                    onClicked: {
                        page.extraFilters = { date_from: "", date_to: "", min_attitudes: 0, min_reposts: 0, min_comments: 0, authentication: "" }
                        popup.close()
                        page.applyFilters()
                    }
                }
                Item { Layout.fillWidth: true }
                AppButton {
                    text: "应用"
                    variant: "primary"
                    onClicked: {
                        // 输入框在失去焦点时才提交，先移走焦点并强制提交数字框（处理清空回退）
                        popup.forceActiveFocus()
                        minRepostsField.commit()
                        minCommentsField.commit()
                        minAttitudesField.commit()
                        page.extraFilters = Object.assign({}, popup.draft)
                        popup.close()
                        page.applyFilters()
                    }
                }
            }
        }
    }
}
