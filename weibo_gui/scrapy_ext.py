# -*- coding: utf-8 -*-
"""GUI 爬虫子进程专用的 Scrapy 组件：结果库写入与进度事件"""
import sys

from scrapy import signals

from weibo_gui import events
from weibo_gui.store import Store

# 实时结果表格只需要摘要，正文截断以减小事件体积
PREVIEW_TEXT_LENGTH = 200


def emit(event):
    sys.stdout.write(events.encode(event) + '\n')
    sys.stdout.flush()


class ResultStorePipeline:
    """把每条微博写入 GUI 结果库（GUI_DB_PATH），并记录命中的关键词（GUI_KEYWORD）"""

    def __init__(self, db_path, keyword, run_id):
        self.db_path = db_path
        self.keyword = keyword
        self.run_id = run_id
        self.store = None

    @classmethod
    def from_crawler(cls, crawler):
        settings = crawler.settings
        return cls(settings.get('GUI_DB_PATH'), settings.get('GUI_KEYWORD'), settings.getint('GUI_RUN_ID') or None)

    def open_spider(self, spider=None):
        self.store = Store(self.db_path)

    def process_item(self, item, spider=None):
        self.store.upsert_weibo(dict(item['weibo']), self.keyword, self.run_id)
        return item

    def close_spider(self, spider=None):
        if self.store:
            self.store.close()


NORMAL_CLOSE_REASONS = {'finished', 'closespider_itemcount', 'limit_reached'}


class GuiEvents:
    """在 stdout 中输出进度事件：每条入库的微博、爬虫结束原因与异常汇总"""

    def __init__(self, crawler):
        self.crawler = crawler
        self.items = 0
        self.spider_errors = 0
        self.last_error = ''
        crawler.signals.connect(self.item_scraped, signal=signals.item_scraped)
        crawler.signals.connect(self.spider_error, signal=signals.spider_error)
        crawler.signals.connect(self.spider_closed, signal=signals.spider_closed)

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler)

    def item_scraped(self, item, response=None, spider=None):
        self.items += 1
        weibo = item['weibo']
        emit({
            'type': 'item',
            'id': weibo.get('id', ''),
            'screen_name': weibo.get('screen_name', ''),
            'text': (weibo.get('text') or '')[:PREVIEW_TEXT_LENGTH],
            'created_at': weibo.get('created_at', ''),
            'attitudes': weibo.get('attitudes_count', ''),
        })

    def spider_error(self, failure, response=None, spider=None):
        self.spider_errors += 1
        self.last_error = failure.getErrorMessage() if hasattr(failure, 'getErrorMessage') else str(failure)

    def spider_closed(self, spider=None, reason=''):
        if reason == 'cookie_invalid':
            emit({'type': 'cookie_invalid'})
            emit({
                'type': 'finished',
                'reason': reason,
                'items': self.items,
                'ok': False,
                'error': 'Cookie 无效或已过期',
            })
            return

        if reason == 'blocked':
            emit({
                'type': 'finished',
                'reason': reason,
                'items': self.items,
                'ok': False,
                'error': '微博返回异常页面（可能触发访客验证或风控拦截）',
            })
            return

        stats = self.crawler.stats
        all_stats = stats.get_stats() if stats else {}
        dl_errors = max(
            0,
            int(all_stats.get('downloader/exception_count', 0))
            - int(all_stats.get('weibo/ip_exception_count', 0)),
        )
        http_errors = int(all_stats.get('httperror/response_ignored_count', 0))
        spider_exc = max(
            self.spider_errors,
            sum(int(v) for k, v in all_stats.items() if k.startswith('spider_exceptions/')),
        )

        ok = True
        error = ''
        if reason not in NORMAL_CLOSE_REASONS:
            ok = False
            error = f'爬虫提前终止（原因：{reason}）'
        elif dl_errors > 0 or http_errors > 0 or spider_exc > 0:
            ok = False
            parts = []
            if dl_errors > 0:
                parts.append(f'网络请求异常 {dl_errors} 次')
            if http_errors > 0:
                parts.append(f'HTTP 错误 {http_errors} 次')
            if spider_exc > 0:
                parts.append(f'解析异常 {spider_exc} 次')
            error = '爬取过程中发生错误：' + '、'.join(parts)
            if self.last_error:
                error += f'（{self.last_error}）'

        payload = {'type': 'finished', 'reason': reason, 'items': self.items, 'ok': ok}
        if error:
            payload['error'] = error
        emit(payload)
