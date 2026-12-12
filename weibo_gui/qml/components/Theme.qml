pragma Singleton
import QtQuick

// 全局配色与尺寸。appearance 由 Main.qml 绑定到设置（system / light / dark）
QtObject {
    property string appearance: "system"
    readonly property bool dark: appearance === "dark"
                                 || (appearance === "system" && Qt.styleHints.colorScheme === Qt.ColorScheme.Dark)

    readonly property color window: dark ? "#1c1c1e" : "#ffffff"
    readonly property color sidebar: dark ? "#242427" : "#f4f4f6"
    readonly property color surface: dark ? "#2a2a2e" : "#f4f4f6"
    readonly property color raised: dark ? "#2f2f33" : "#ffffff"
    readonly property color hover: dark ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(0, 0, 0, 0.045)
    readonly property color pressed: dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0, 0, 0, 0.08)
    readonly property color border: dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0, 0, 0, 0.09)
    readonly property color borderStrong: dark ? Qt.rgba(1, 1, 1, 0.20) : Qt.rgba(0, 0, 0, 0.18)

    readonly property color text: dark ? "#f2f2f3" : "#1d1d1f"
    readonly property color textSecondary: dark ? "#a5a5ab" : "#6e6e73"
    readonly property color textMuted: dark ? "#707076" : "#a3a3a8"

    readonly property color accent: dark ? "#3b8cff" : "#1f6fe5"
    readonly property color accentHover: dark ? "#5a9eff" : "#1a62cc"
    readonly property color accentSoft: dark ? Qt.rgba(0.23, 0.55, 1, 0.18) : Qt.rgba(0.12, 0.44, 0.9, 0.10)
    readonly property color textOnAccent: "#ffffff"
    readonly property color success: dark ? "#4cc38a" : "#1f8a4c"
    readonly property color successSoft: dark ? Qt.rgba(0.3, 0.76, 0.54, 0.16) : Qt.rgba(0.12, 0.54, 0.3, 0.10)
    readonly property color warning: dark ? "#f0b541" : "#b26b00"
    readonly property color warningSoft: dark ? Qt.rgba(0.94, 0.71, 0.25, 0.16) : Qt.rgba(0.7, 0.42, 0, 0.10)
    readonly property color danger: dark ? "#ff6b6b" : "#d13b3b"
    readonly property color dangerSoft: dark ? Qt.rgba(1, 0.42, 0.42, 0.16) : Qt.rgba(0.82, 0.23, 0.23, 0.09)

    readonly property int radius: 7
    readonly property int radiusLarge: 12
    readonly property int controlHeight: 32
    readonly property int fontSize: 13
    readonly property int fontSmall: 12
    readonly property int fontTitle: 20
    readonly property string monoFamily: Qt.platform.os === "osx" ? "Menlo" : "Consolas"

    // 关键词运行状态与任务状态
    function statusText(status) {
        return ({
            pending: "等待中", running: "运行中", done: "已完成", failed: "失败",
            skipped: "已跳过", stopped: "已停止", waiting: "等待中", partial: "部分未完成"
        })[status] || status
    }
    function statusColor(status) {
        if (status === "running") return accent
        if (status === "done") return success
        if (status === "failed") return danger
        if (status === "skipped" || status === "stopped" || status === "partial") return warning
        return textSecondary
    }
    function statusSoft(status) {
        if (status === "running") return accentSoft
        if (status === "done") return successSoft
        if (status === "failed") return dangerSoft
        if (status === "skipped" || status === "stopped" || status === "partial") return warningSoft
        return hover
    }
    function formatNumber(value) {
        return Number(value || 0).toLocaleString(Qt.locale("en_US"), "f", 0)
    }
}
