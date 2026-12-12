# -*- coding: utf-8 -*-
"""程序各类文件的位置"""
import os
import sys

APP_NAME = '微博搜索爬虫'
IS_FROZEN = getattr(sys, 'frozen', False)

# weibo 包、weibo_gui/qml 与 scrapy.cfg 所在目录（打包模式下为 PyInstaller 的资源目录）
if IS_FROZEN:
    PROJECT_DIR = sys._MEIPASS
else:
    PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

QML_DIR = os.path.join(PROJECT_DIR, 'weibo_gui', 'qml')
ASSETS_DIR = os.path.join(PROJECT_DIR, 'weibo_gui', 'assets')
APP_ICON = os.path.join(ASSETS_DIR, 'icon.png')

# 配置/数据库目录与默认结果目录
LEGACY_CONFIG_FILES = []
if not IS_FROZEN:
    DATA_DIR = PROJECT_DIR
    DEFAULT_SAVE_DIR = PROJECT_DIR
elif sys.platform == 'darwin':
    # .app 包内不应写入（会破坏签名，从下载目录打开时还可能被系统挪到只读位置），改用用户目录
    DATA_DIR = os.path.join(os.path.expanduser('~'), 'Library', 'Application Support', APP_NAME)
    DEFAULT_SAVE_DIR = os.path.join(os.path.expanduser('~'), 'Documents', APP_NAME)
    # 更早的版本把配置写在 .app/Contents/MacOS 下
    LEGACY_CONFIG_FILES.append(os.path.join(os.path.dirname(sys.executable), '.gui_config.json'))
else:
    # Windows 作为便携程序使用，配置和结果放在 exe 旁边
    DATA_DIR = os.path.dirname(sys.executable)
    DEFAULT_SAVE_DIR = DATA_DIR

# 调试或测试时可以用环境变量指定数据目录
if os.environ.get('WEIBO_GUI_DATA_DIR'):
    DATA_DIR = os.path.abspath(os.environ['WEIBO_GUI_DATA_DIR'])

SETTINGS_FILE = os.path.join(DATA_DIR, 'settings.json')
DB_PATH = os.path.join(DATA_DIR, 'data.db')
# 旧版 GUI 的配置文件，首次启动时从中迁移 Cookie 等设置
LEGACY_CONFIG_FILES.insert(0, os.path.join(DATA_DIR, '.gui_config.json'))


def crawl_command(settings_path):
    """启动爬虫子进程的命令行（程序, 参数列表）"""
    if IS_FROZEN:
        return sys.executable, ['--crawl', settings_path]
    return sys.executable, ['-u', os.path.join(PROJECT_DIR, 'gui.py'), '--crawl', settings_path]
