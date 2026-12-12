# -*- coding: utf-8 -*-
"""build_exe.py 与 build_mac.py 共用的 PyInstaller 参数"""
import os

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_NAME = '微博搜索爬虫'

# 打包环境里可能装有、但程序用不到的大型包。
# 其中 IPython 系列是被 scrapy shell 的可选导入带进来的。
EXCLUDED_MODULES = [
    # 其他 Qt 绑定：与 PySide6 同时存在时 PyInstaller 会拒绝打包
    'PyQt5', 'PyQt6', 'PySide2',
    # 交互式 shell 及其依赖
    'IPython', 'jedi', 'parso', 'bpython', 'ptpython', 'prompt_toolkit',
    'ipykernel', 'jupyter_client', 'jupyter_core', 'zmq', 'traitlets',
    # 科学计算 / 绘图
    'matplotlib', 'numpy', 'pandas', 'scipy', 'contourpy', 'kiwisolver',
    # 其他
    'tkinter', 'pydantic', 'pydantic_core', 'pytest', 'setuptools', 'pip',
]

# Scrapy 启动时通过 importlib.metadata 读取这些包的版本号写入日志（LOG_VERSIONS），
# 缺少元数据会直接报错退出
VERSION_LOGGED_PACKAGES = ['scrapy', 'lxml', 'cssselect', 'parsel', 'w3lib', 'twisted', 'cryptography']


def pyinstaller_args():
    args = [
        '--noconfirm',
        '--name', APP_NAME,
        # 覆盖 PySide6 的 QML 收集规则，只打包用到的 QML 模块
        '--additional-hooks-dir', os.path.join(PROJECT_DIR, 'build_hooks'),
        # scrapy 通过字符串路径动态加载中间件、扩展等，需要收集全部子模块
        '--collect-all', 'scrapy',
        # Scrapy 2.13+ 默认通过字符串安装 asyncio reactor，静态分析发现不了
        '--hidden-import', 'twisted.internet.asyncioreactor',
        # 爬虫子进程通过设置中的字符串路径加载
        '--hidden-import', 'weibo_gui.scrapy_ext',
        # project modules
        '--hidden-import', 'weibo',
        '--hidden-import', 'weibo.spiders',
        '--hidden-import', 'weibo.spiders.search',
        '--hidden-import', 'weibo.pipelines',
        '--hidden-import', 'weibo.items',
        '--hidden-import', 'weibo.settings',
        '--hidden-import', 'weibo.utils',
        '--hidden-import', 'weibo.utils.util',
        '--hidden-import', 'weibo.utils.region',
        # data files
        '--add-data', f'{os.path.join(PROJECT_DIR, "weibo")}{os.pathsep}weibo',
        '--add-data', f'{os.path.join(PROJECT_DIR, "scrapy.cfg")}{os.pathsep}.',
        '--add-data', f'{os.path.join(PROJECT_DIR, "weibo_gui", "qml")}{os.pathsep}weibo_gui/qml',
        '--add-data', f'{os.path.join(PROJECT_DIR, "weibo_gui", "assets")}{os.pathsep}weibo_gui/assets',
    ]
    for package in VERSION_LOGGED_PACKAGES:
        args += ['--copy-metadata', package]
    for module in EXCLUDED_MODULES:
        args += ['--exclude-module', module]
    return args
