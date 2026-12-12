# -*- coding: utf-8 -*-
"""程序入口：带 --crawl 参数时作为爬虫子进程运行，否则启动界面"""
import sys


def main():
    if sys.argv[1:2] == ['--crawl']:
        # 爬虫子进程不加载任何 Qt 组件
        from weibo_gui.crawl_runner import run_crawl
        run_crawl(sys.argv[2])
        return 0
    from weibo_gui.app import run_app
    return run_app()
