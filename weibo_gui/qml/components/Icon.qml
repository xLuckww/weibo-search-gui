import QtQuick
import QtQuick.Shapes

// 线条图标（24×24 坐标系的 SVG 路径），颜色可随主题变化
Item {
    id: root
    property string name
    property color color: Theme.text
    property real size: 16
    property real strokeWidth: 1.8

    implicitWidth: size
    implicitHeight: size

    readonly property var paths: ({
        activity: "M3 12h4l3 -8l4 16l3 -8h4",
        list: "M9 6h11 M9 12h11 M9 18h11 M5 6v.01 M5 12v.01 M5 18v.01",
        database: "M4 6a8 3 0 1 0 16 0a8 3 0 1 0 -16 0 M4 6v6a8 3 0 0 0 16 0v-6 M4 12v6a8 3 0 0 0 16 0v-6",
        settings: "M4 6h8 M16 6h4 M14 4v4 M4 12h2 M10 12h10 M8 10v4 M4 18h11 M19 18h1 M17 16v4",
        plus: "M12 5v14 M5 12h14",
        search: "M3 10a7 7 0 1 0 14 0a7 7 0 1 0 -14 0 M21 21l-6 -6",
        download: "M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2 -2v-2 M7 11l5 5l5 -5 M12 4v12",
        folder: "M5 4h4l3 3h7a2 2 0 0 1 2 2v8a2 2 0 0 1 -2 2h-14a2 2 0 0 1 -2 -2v-11a2 2 0 0 1 2 -2",
        close: "M18 6l-12 12 M6 6l12 12",
        check: "M5 12l5 5l10 -10",
        chevronDown: "M6 9l6 6l6 -6",
        chevronUp: "M6 15l6 -6l6 6",
        chevronLeft: "M15 6l-6 6l6 6",
        chevronRight: "M9 6l6 6l-6 6",
        arrowUp: "M12 5v14 M18 11l-6 -6 M6 11l6 -6",
        arrowDown: "M12 5v14 M18 13l-6 6 M6 13l6 6",
        external: "M12 6h-6a2 2 0 0 0 -2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2 -2v-6 M11 13l9 -9 M15 4h5v5",
        trash: "M4 7h16 M10 11v6 M14 11v6 M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2 -2l1 -12 M9 7v-3a1 1 0 0 1 1 -1h4a1 1 0 0 1 1 1v3",
        copy: "M10 8h8a2 2 0 0 1 2 2v8a2 2 0 0 1 -2 2h-8a2 2 0 0 1 -2 -2v-8a2 2 0 0 1 2 -2 M16 8v-2a2 2 0 0 0 -2 -2h-8a2 2 0 0 0 -2 2v8a2 2 0 0 0 2 2h2",
        edit: "M4 20h4l10.5 -10.5a2.828 2.828 0 1 0 -4 -4l-10.5 10.5v4 M13.5 6.5l4 4",
        refresh: "M20 11a8.1 8.1 0 0 0 -15.5 -2 M4 5v4h4 M4 13a8.1 8.1 0 0 0 15.5 2 M20 19v-4h-4",
        play: "M7 4v16l13 -8z",
        pause: "M6 5h4v14h-4z M14 5h4v14h-4z",
        stop: "M6 6h12v12h-12z",
        skip: "M4 5v14l12 -7z M20 5v14",
        filter: "M4 4h16v2.2a2 2 0 0 1 -.6 1.4l-4.4 4.4v7l-6 2v-8.5l-4.5 -4.9a2 2 0 0 1 -.5 -1.3v-2.3z",
        calendar: "M4 7a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2v-12z M16 3v4 M8 3v4 M4 11h16",
        file: "M14 3v4a1 1 0 0 0 1 1h4 M17 21h-10a2 2 0 0 1 -2 -2v-14a2 2 0 0 1 2 -2h7l5 5v11a2 2 0 0 1 -2 2z",
        alert: "M12 9v4 M12 17h.01 M10.24 3.96l-8.42 14.06a2 2 0 0 0 1.7 2.98h16.84a2 2 0 0 0 1.7 -2.98l-8.42 -14.06a2 2 0 0 0 -3.4 0z",
        info: "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0 -18 M12 8h.01 M11 12h1v4h1",
        terminal: "M5 7l5 5l-5 5 M12 19h7"
    })

    Shape {
        width: 24
        height: 24
        scale: root.size / 24
        anchors.centerIn: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: root.color
            strokeWidth: root.strokeWidth
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: root.paths[root.name] || "" }
        }
    }
}
