# -*- coding: utf-8 -*-
"""
Windows .exe 打包脚本
使用方法: python build_exe.py
需要先安装: pip install pyinstaller
"""
import os
import sys
import shutil
import subprocess

from build_common import PROJECT_DIR, APP_NAME, pyinstaller_args

DIST_DIR = os.path.join(PROJECT_DIR, 'dist')
BUILD_DIR = os.path.join(PROJECT_DIR, 'build')
EXE_NAME = APP_NAME
SPEC_FILE = os.path.join(PROJECT_DIR, EXE_NAME + '.spec')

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
        '--icon', os.path.join(PROJECT_DIR, 'weibo_gui', 'assets', 'icon.ico'),
        *pyinstaller_args(),
        os.path.join(PROJECT_DIR, 'gui.py'),
    ]

    print('=' * 60)
    print('正在打包，请耐心等待...')
    print('=' * 60)
    result = subprocess.run(cmd, cwd=PROJECT_DIR)
    if result.returncode == 0:
        # 文件夹模式：分发时把整个文件夹压缩成 zip
        exe_path = os.path.join(DIST_DIR, EXE_NAME, EXE_NAME + '.exe')
        print()
        print('=' * 60)
        print(f'打包成功! 生成文件:')
        print(f'  {exe_path}')
        print('=' * 60)
    else:
        print('\n打包失败，请检查错误信息。')
        sys.exit(1)


if __name__ == '__main__':
    clean()
    build()
