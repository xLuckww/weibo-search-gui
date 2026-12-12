# -*- coding: utf-8 -*-
"""爬虫子进程入口：读取 GUI 生成的设置文件，运行 search 爬虫。

每个关键词启动一个新进程：Twisted reactor 无法在同一进程内重启，
且子进程的 print / 日志 / 进度事件都能通过 stdout 回传给 GUI。
"""
import json
import os
import sys
import types

from weibo_gui import paths


def run_crawl(settings_path):
    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            stream.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    # Windows 窗口程序在没有重定向时 stdout 为 None，避免 print 报错
    if sys.stdout is None:
        sys.stdout = open(os.devnull, 'w')
    if sys.stderr is None:
        sys.stderr = open(os.devnull, 'w')

    with open(settings_path, 'r', encoding='utf-8') as f:
        overrides = json.load(f)

    # 以 weibo/settings.py 为默认值叠加 GUI 设置，注册为 weibo.gui_settings 模块，
    # 这样 spider 类定义中的 get_project_settings() 也能读到正确的值
    import weibo.settings as base_settings
    settings_module = types.ModuleType('weibo.gui_settings')
    for key in dir(base_settings):
        if key.isupper():
            setattr(settings_module, key, getattr(base_settings, key))
    for key, value in overrides.items():
        setattr(settings_module, key, value)
    sys.modules['weibo.gui_settings'] = settings_module
    os.environ['SCRAPY_SETTINGS_MODULE'] = 'weibo.gui_settings'
    os.chdir(paths.PROJECT_DIR)

    import warnings
    from scrapy.crawler import CrawlerProcess
    from scrapy.exceptions import ScrapyDeprecationWarning
    from scrapy.utils.project import get_project_settings
    # 新版 Scrapy 对原项目写法的弃用提示对用户无意义，避免刷屏
    warnings.filterwarnings('ignore', category=ScrapyDeprecationWarning)
    process = CrawlerProcess(get_project_settings())
    process.crawl('search')
    process.start()
