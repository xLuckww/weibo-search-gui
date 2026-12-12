# -*- coding: utf-8 -*-
"""爬虫子进程与 GUI 之间的进度事件协议：stdout 中以 PREFIX 开头的一行 JSON"""
import json

PREFIX = '@@EVENT '


def encode(event):
    return PREFIX + json.dumps(event, ensure_ascii=False, separators=(',', ':'))


def parse_line(line):
    """是事件行时返回事件 dict，否则返回 None"""
    if not line.startswith(PREFIX):
        return None
    try:
        event = json.loads(line[len(PREFIX):])
    except ValueError:
        return None
    if not isinstance(event, dict) or 'type' not in event:
        return None
    return event
