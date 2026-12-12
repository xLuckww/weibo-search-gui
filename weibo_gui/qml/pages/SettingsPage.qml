import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import "../components"

Item {
    id: page
    property string cookieStatus: ""
    property bool cookieValid: false
    property bool checkingCookie: false

    function flushPendingSaves() {
        cookieSaveTimer.stop()
        saveDirSaveTimer.stop()
        backend.setSetting("cookie", cookieArea.text.trim())
        backend.setSetting("save_dir", saveDirField.text.trim())
        delayField.commit()
        thresholdField.commit()
    }

    Timer {
        id: cookieSaveTimer
        interval: 400
        onTriggered: backend.setSetting("cookie", cookieArea.text.trim())
    }

    Timer {
        id: saveDirSaveTimer
        interval: 400
        onTriggered: backend.setSetting("save_dir", saveDirField.text.trim())
    }

    ConfirmDialog {
        id: clearDbDialog
        title: "清空结果库？"
        message: "将删除结果库中的全部已爬取微博记录（保留任务队列与历史，不删除本地 CSV 文件）。此操作无法撤销。"
        acceptText: "清空"
        destructive: true
        onAccepted: backend.clearResults()
    }

    Connections {
        target: backend
        function onCookieCheckFinished(valid, message) {
            page.checkingCookie = false
            page.cookieValid = valid
            page.cookieStatus = message
        }
    }

    FolderDialog {
        id: folderDialog
        title: "选择结果保存目录"
        onAccepted: {
            var path = decodeURIComponent(selectedFolder.toString().replace(/^file:\/\//, ""))
            if (Qt.platform.os === "windows") path = path.replace(/^\//, "")
            saveDirSaveTimer.stop()
            saveDirField.text = path
            backend.setSetting("save_dir", path)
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
            width: Math.min(flick.width - 56, 720)
            spacing: 18

            PageHeader {
                Layout.fillWidth: true
                title: "设置"
                subtitle: "修改后自动保存，下一个开始运行的关键词生效"
            }

            Section {
                title: "Cookie"
                description: "在浏览器登录 weibo.com，按 F12 打开开发者工具 → 网络(Network) → 刷新页面 → 点任意请求 → 在请求头中复制 Cookie 整行。"

                AppTextArea {
                    id: cookieArea
                    Layout.fillWidth: true
                    implicitHeight: 110
                    text: backend.cookie
                    placeholderText: "粘贴 Cookie"
                    area.font.family: Theme.monoFamily
                    area.font.pixelSize: Theme.fontSmall
                    area.onTextChanged: if (area.activeFocus) cookieSaveTimer.restart()
                    onEditingFinished: {
                        cookieSaveTimer.stop()
                        backend.setSetting("cookie", text.trim())
                    }
                }
                RowLayout {
                    spacing: 10
                    AppButton {
                        text: page.checkingCookie ? "检测中…" : "检测是否有效"
                        iconName: "check"
                        enabled: !page.checkingCookie
                        onClicked: {
                            page.flushPendingSaves()
                            page.forceActiveFocus()
                            page.checkingCookie = true
                            page.cookieStatus = ""
                            backend.checkCookie()
                        }
                    }
                    Text {
                        visible: page.cookieStatus !== ""
                        text: page.cookieStatus
                        color: page.cookieValid ? Theme.success : Theme.danger
                        font.pixelSize: Theme.fontSmall
                    }
                }
            }

            Section {
                title: "保存位置"
                description: "每个关键词的 CSV、图片和视频保存在「结果文件」下的同名文件夹中。"

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    AppTextField {
                        id: saveDirField
                        Layout.fillWidth: true
                        text: backend.saveDirSetting
                        placeholderText: "默认：" + backend.defaultSaveDir
                        onTextChanged: if (activeFocus) saveDirSaveTimer.restart()
                        onEditingFinished: {
                            saveDirSaveTimer.stop()
                            backend.setSetting("save_dir", text.trim())
                        }
                    }
                    AppButton { text: "选择…"; onClicked: folderDialog.open() }
                    AppButton {
                        text: "打开"
                        iconName: "folder"
                        onClicked: {
                            page.flushPendingSaves()
                            backend.openFolder(backend.resultDir)
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    FieldLabel { text: "结果库文件" }
                    Text {
                        Layout.fillWidth: true
                        text: backend.dbPath
                        color: Theme.textSecondary
                        font.pixelSize: Theme.fontSmall
                        elide: Text.ElideMiddle
                    }
                    AppButton {
                        text: "清空结果库"
                        variant: "danger"
                        compact: true
                        enabled: backend.weiboTotal > 0
                        onClicked: clearDbDialog.open()
                    }
                }
            }

            Section {
                title: "爬取参数"

                GridLayout {
                    columns: 2
                    columnSpacing: 16
                    rowSpacing: 12
                    ColumnLayout {
                        spacing: 2
                        Text { text: "下载延迟"; color: Theme.text }
                        Text { text: "每访问一个页面后等待的时间，过小容易被限流"; color: Theme.textSecondary; font.pixelSize: Theme.fontSmall }
                    }
                    NumberField {
                        id: delayField
                        from: 1; to: 60; suffix: "秒"
                        value: backend.downloadDelay
                        onValueEdited: (v) => backend.setSetting("download_delay", v)
                    }
                    ColumnLayout {
                        spacing: 2
                        Text { text: "细分搜索阈值"; color: Theme.text }
                        Text { text: "结果页数达到该值时按天、小时、地区细分搜索，建议 40–50"; color: Theme.textSecondary; font.pixelSize: Theme.fontSmall }
                    }
                    NumberField {
                        id: thresholdField
                        from: 1; to: 100; suffix: "页"
                        value: backend.furtherThreshold
                        onValueEdited: (v) => backend.setSetting("further_threshold", v)
                    }
                    ColumnLayout {
                        spacing: 2
                        Text { text: "抓取 IP 属地"; color: Theme.text }
                        Text { text: "每条微博会额外请求详情接口，关闭可大幅减少请求数并降低限流风险"; color: Theme.textSecondary; font.pixelSize: Theme.fontSmall }
                    }
                    AppCheckBox {
                        checked: backend.fetchIp
                        text: checked ? "已开启" : "已关闭"
                        onToggled: backend.setSetting("fetch_ip", checked)
                    }
                }
            }

            Section {
                title: "外观"
                Row {
                    spacing: 0
                    Repeater {
                        model: [["system", "跟随系统"], ["light", "浅色"], ["dark", "深色"]]
                        Rectangle {
                            required property var modelData
                            required property int index
                            readonly property bool current: backend.appearance === modelData[0]
                            width: 96
                            height: Theme.controlHeight
                            color: current ? Theme.accentSoft : (segHover.hovered ? Theme.hover : Theme.raised)
                            border.color: current ? Theme.accent : Theme.border
                            radius: Theme.radius
                            z: current ? 1 : 0
                            Text {
                                anchors.centerIn: parent
                                text: modelData[1]
                                color: parent.current ? Theme.accent : Theme.text
                            }
                            HoverHandler { id: segHover; cursorShape: Qt.PointingHandCursor }
                            TapHandler {
                                onTapped: {
                                    page.flushPendingSaves()
                                    backend.setSetting("appearance", modelData[0])
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    component Section: ColumnLayout {
        id: section
        property string title
        property string description: ""
        default property alias content: body.data
        Layout.fillWidth: true
        spacing: 10

        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
        Text {
            Layout.topMargin: 6
            text: section.title
            color: Theme.text
            font.pixelSize: 14
            font.weight: Font.DemiBold
        }
        Text {
            Layout.fillWidth: true
            visible: section.description !== ""
            text: section.description
            color: Theme.textSecondary
            font.pixelSize: Theme.fontSmall
            wrapMode: Text.Wrap
            lineHeight: 1.25
        }
        ColumnLayout {
            id: body
            Layout.fillWidth: true
            spacing: 10
        }
    }
}
