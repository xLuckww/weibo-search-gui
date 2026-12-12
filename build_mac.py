# -*- coding: utf-8 -*-
"""
macOS .app 打包脚本
使用方法: python3 build_mac.py
需要先安装: pip3 install pyinstaller
"""
import os
import sys
import shutil
import subprocess

from build_common import PROJECT_DIR, APP_NAME, pyinstaller_args

DIST_DIR = os.path.join(PROJECT_DIR, 'dist')
BUILD_DIR = os.path.join(PROJECT_DIR, 'build')
SPEC_FILE = os.path.join(PROJECT_DIR, '微博搜索爬虫.spec')


def clean():
    for d in [DIST_DIR, BUILD_DIR]:
        if os.path.isdir(d):
            shutil.rmtree(d)
    if os.path.isfile(SPEC_FILE):
        os.remove(SPEC_FILE)


def build():
    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--windowed',
        # bundle identifier 必须是 ASCII：默认会用中文 App 名，导致 Metal 着色器缓存路径损坏、界面一片空白
        '--osx-bundle-identifier', 'com.xluckww.weibo-search-gui',
        '--icon', os.path.join(PROJECT_DIR, 'weibo_gui', 'assets', 'icon.icns'),
        *pyinstaller_args(),
        os.path.join(PROJECT_DIR, 'gui.py'),
    ]

    print('=' * 60)
    print('正在打包 macOS .app，请耐心等待...')
    print('=' * 60)
    result = subprocess.run(cmd, cwd=PROJECT_DIR)
    if result.returncode == 0:
        app_path = os.path.join(DIST_DIR, APP_NAME + '.app')
        print()
        print('=' * 60)
        print(f'打包成功! 生成文件:')
        print(f'  {app_path}')
        print('=' * 60)
    else:
        print('\n打包失败，请检查错误信息。')
        sys.exit(1)


if __name__ == '__main__':
    clean()
    build()
