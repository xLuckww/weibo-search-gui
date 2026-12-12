# -*- coding: utf-8 -*-
"""测试用的假爬虫子进程：根据关键词模拟不同结局"""
import json
import os
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from weibo_gui import events  # noqa: E402


def emit(event):
    print(events.encode(event), flush=True)


def main():
    with open(sys.argv[1], encoding='utf-8') as f:
        keyword = json.load(f)['GUI_KEYWORD']
    print(f'fake crawler for {keyword}', flush=True)

    if keyword.startswith('ok'):
        for i in range(3):
            emit({'type': 'item', 'id': f'{keyword}-{i}', 'text': '正文'})
        emit({'type': 'finished', 'reason': 'finished', 'items': 3})
    elif keyword == 'crash':
        print('Traceback: something broke', flush=True)
        sys.exit(1)
    elif keyword == 'cookie':
        emit({'type': 'cookie_invalid'})
        emit({'type': 'finished', 'reason': 'cookie_invalid', 'items': 0, 'ok': False})
    elif keyword == 'blocked':
        emit({'type': 'finished', 'reason': 'blocked', 'items': 0, 'ok': False, 'error': '触发风控拦截'})
    elif keyword == 'slow':
        def graceful(signum, frame):
            emit({'type': 'finished', 'reason': 'shutdown', 'items': 1})
            sys.exit(0)
        signal.signal(signal.SIGTERM, graceful)
        emit({'type': 'item', 'id': 'slow-0'})
        time.sleep(30)


if __name__ == '__main__':
    main()
