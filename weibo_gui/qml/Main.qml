import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "components"
import "pages"

ApplicationWindow {
    id: window
    width: 1200
    height: 780
    minimumWidth: 980
    minimumHeight: 640
    visible: true
    title: "微博搜索爬虫"
    color: Theme.window
    font.pixelSize: Theme.fontSize

    property int currentPage: 0
    property bool quitConfirmed: false

    onCurrentPageChanged: settingsPage.flushPendingSaves()

    Binding {
        target: Theme
        property: "appearance"
        value: backend.appearance
    }

    function openNewTask() {
        taskEditor.openDraft(backend.newTaskDraft())
    }
    function openTask(taskId, asCopy) {
        taskEditor.openDraft(backend.taskDraft(taskId, asCopy))
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ── 侧边栏 ──
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 208
            color: Theme.sidebar

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                anchors.topMargin: Qt.platform.os === "osx" ? 18 : 14
                spacing: 2

                RowLayout {
                    Layout.leftMargin: 8
                    Layout.bottomMargin: 16
                    spacing: 8
                    Image {
                        source: Qt.resolvedUrl("../assets/icon.png")
                        Layout.preferredWidth: 28
                        Layout.preferredHeight: 28
                        sourceSize: Qt.size(56, 56)
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                        mipmap: true
                    }
                    Text {
                        text: "微博搜索"
                        color: Theme.text
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }
                }

                NavItem {
                    Layout.fillWidth: true
                    text: "进行中"
                    iconName: "activity"
                    selected: window.currentPage === 0
                    pulsing: backend.queueState !== "idle"
                    onClicked: window.currentPage = 0
                }
                NavItem {
                    Layout.fillWidth: true
                    text: "队列"
                    iconName: "list"
                    badge: backend.queueTaskCount > 0 ? String(backend.queueTaskCount) : ""
                    selected: window.currentPage === 1
                    onClicked: window.currentPage = 1
                }
                NavItem {
                    Layout.fillWidth: true
                    text: "结果库"
                    iconName: "database"
                    badge: backend.weiboTotal > 0 ? Theme.formatNumber(backend.weiboTotal) : ""
                    selected: window.currentPage === 2
                    onClicked: window.currentPage = 2
                }
                NavItem {
                    Layout.fillWidth: true
                    text: "设置"
                    iconName: "settings"
                    selected: window.currentPage === 3
                    onClicked: window.currentPage = 3
                }

                Item { Layout.fillHeight: true }

                AppButton {
                    Layout.fillWidth: true
                    text: "新建任务"
                    iconName: "plus"
                    variant: "primary"
                    onClicked: window.openNewTask()
                }
            }

            Rectangle {
                anchors.right: parent.right
                width: 1
                height: parent.height
                color: Theme.border
            }
        }

        // ── 页面 ──
        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: window.currentPage

            RunningPage {
                onNewTaskRequested: window.openNewTask()
                onNavigateRequested: (page) => window.currentPage = page
            }
            QueuePage {
                onNewTaskRequested: window.openNewTask()
                onTaskRequested: (taskId, asCopy) => window.openTask(taskId, asCopy)
            }
            ResultsPage {
                active: window.currentPage === 2
            }
            SettingsPage {
                id: settingsPage
            }
        }
    }

    TaskEditor {
        id: taskEditor
        onSaved: (started) => { if (started) window.currentPage = 0 }
    }

    Toast { id: toast }

    ConfirmDialog {
        id: quitDialog
        title: "爬虫正在运行"
        message: "退出会立即结束当前关键词的爬取，已爬到的数据会保留。确定要退出吗？"
        acceptText: "退出"
        destructive: true
        onAccepted: {
            window.quitConfirmed = true
            window.close()
        }
    }

    ConfirmDialog {
        id: cookieDialog
        title: "Cookie 已失效"
        message: "微博跳转到了登录页，队列已暂停。请在设置中粘贴新的 Cookie，然后重新开始队列。"
        acceptText: "去设置"
        rejectText: "稍后"
        onAccepted: window.currentPage = 3
    }

    Connections {
        target: backend
        function onNotify(level, text) { toast.show(level, text) }
        function onCookieInvalid() { cookieDialog.open() }
    }

    onClosing: (close) => {
        settingsPage.flushPendingSaves()
        if (backend.queueState !== "idle" && !quitConfirmed) {
            close.accepted = false
            quitDialog.open()
        }
    }
}
