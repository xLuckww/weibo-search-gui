# -*- coding: utf-8 -*-
"""界面启动"""
import os
import sys

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from weibo_gui import paths
from weibo_gui.bridge import Backend
from weibo_gui.store import Store


def run_app():
    # Basic 样式可以完全自定义外观，且各平台表现一致
    QQuickStyle.setStyle('Basic')
    app = QGuiApplication(sys.argv)
    app.setApplicationName(paths.APP_NAME)
    app.setApplicationDisplayName(paths.APP_NAME)
    if os.path.isfile(paths.APP_ICON):
        app.setWindowIcon(QIcon(paths.APP_ICON))

    store = Store(paths.DB_PATH)
    store.recover_interrupted_runs()
    backend = Backend(store)

    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty('backend', backend)
    engine.addImportPath(paths.QML_DIR)
    engine.load(QUrl.fromLocalFile(os.path.join(paths.QML_DIR, 'Main.qml')))
    if not engine.rootObjects():
        return 1

    # 调试用：启动后把窗口实际渲染结果保存为图片并退出，用于检查打包版能否正常显示
    screenshot_path = os.environ.get('WEIBO_GUI_SCREENSHOT')
    if screenshot_path:
        window = engine.rootObjects()[0]
        QTimer.singleShot(3000, lambda: (window.grabWindow().save(screenshot_path), app.quit()))

    code = app.exec()
    backend.shutdown()
    # 先销毁 QML 引擎，避免界面在 backend 释放后仍去读取它
    del engine
    store.close()
    return code
