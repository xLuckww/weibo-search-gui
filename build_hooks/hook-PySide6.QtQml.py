# -*- coding: utf-8 -*-
"""覆盖 PyInstaller 自带的 PySide6.QtQml hook：只收集界面实际用到的 QML 模块。

自带 hook 会打包 Qt 安装中的全部 QML 模块（含 WebEngine、3D、各种控件样式等），
使程序体积增加数百 MB，而这些模块本程序都用不到。
"""
from pathlib import PurePath

from PyInstaller.utils.hooks.qt import add_qt6_dependencies, pyside6_library_info

# 相对于 qml 目录的路径前缀；新增 QML import 时需要同步加到这里
USED_QML_MODULES = [
    'QtQml',
    'QtQuick/Controls/Basic',
    'QtQuick/Controls/impl',
    'QtQuick/Dialogs',
    'QtQuick/Layouts',
    'QtQuick/Shapes',
    'QtQuick/Templates',
    'QtQuick/Window',
]
# 这些目录只收集目录本身的文件（qmldir、插件），不包含子目录
USED_QML_MODULE_ROOTS = ['QtQuick', 'QtQuick/Controls']

hiddenimports, binaries, datas = add_qt6_dependencies(__file__)
qml_binaries, qml_datas = pyside6_library_info.collect_qtqml_files()
qml_root = PurePath(pyside6_library_info.qt_rel_dir) / 'qml'


def is_used(dest_dir):
    try:
        relative = PurePath(dest_dir).relative_to(qml_root)
    except ValueError:
        return True
    relative = relative.as_posix()
    if relative in USED_QML_MODULE_ROOTS:
        return True
    return any(relative == prefix or relative.startswith(prefix + '/') for prefix in USED_QML_MODULES)


binaries += [(src, dest) for src, dest in qml_binaries if is_used(dest)]
datas += [(src, dest) for src, dest in qml_datas if is_used(dest)]
