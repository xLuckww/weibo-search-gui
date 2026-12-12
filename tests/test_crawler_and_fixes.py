# -*- coding: utf-8 -*-
import csv
import io
import os
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import requests
from PySide6.QtGui import QGuiApplication
from scrapy import Request
from scrapy.crawler import Crawler
from scrapy.exceptions import CloseSpider
from scrapy.http import HtmlResponse, TextResponse
from scrapy.pipelines.files import FSFilesStore
from scrapy.settings import Settings
from scrapy.utils.request import RequestFingerprinter
from twisted.python.failure import Failure

from weibo import settings as default_settings
from weibo.pipelines import CsvPipeline, MyImagesPipeline, MyVideoPipeline
from weibo.spiders.search import SearchSpider
from weibo.utils import util
from weibo_gui import config, crawl_settings, exporter, paths
from weibo_gui import store as store_module
from weibo_gui.bridge import Backend
from weibo_gui.models import DictListModel
from weibo_gui.process import CrawlProcess
from weibo_gui.scrapy_ext import GuiEvents
from weibo_gui.store import ResultFilter, Store
from weibo_gui.task_queue import IDLE, SKIPPING, QueueRunner

FAKE_CRAWLER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fake_crawler.py')
app = QGuiApplication.instance() or QGuiApplication([])


class FakeStats:
    def __init__(self, initial=None):
        self._data = dict(initial or {})

    def get_stats(self):
        return dict(self._data)

    def get_value(self, key, default=None):
        return self._data.get(key, default)

    def inc_value(self, key, count=1):
        self._data[key] = self._data.get(key, 0) + count


class FakeSignals:
    def connect(self, *args, **kwargs):
        pass


class CrawlerAndPipelineFixesTest(unittest.TestCase):
    def test_p0_1_media_pipelines_signature_and_relative_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            store_fs = FSFilesStore(tmp)
            item = {
                'keyword': 'AI/大模型?',
                'weibo': {
                    'id': '12345',
                    'pics': ['https://wx1.sinaimg.cn/large/abc.jpg?Expires=999&KID=imgbed'],
                    'video_url': 'https://f.video.weibocdn.com/test.mp4?foo=bar',
                },
            }

            fake_crawler = Crawler(SearchSpider, settings=Settings({'IMAGES_STORE': tmp, 'FILES_STORE': tmp, 'SAVE_DIR': tmp}))
            fake_crawler.request_fingerprinter = RequestFingerprinter()
            img_pipe = MyImagesPipeline.from_crawler(fake_crawler)
            img_reqs = list(img_pipe.get_media_requests(item, None))
            self.assertEqual(len(img_reqs), 1)
            rel_img = img_pipe.file_path(img_reqs[0], item=item)
            self.assertFalse(os.path.isabs(rel_img))
            self.assertEqual(rel_img, '结果文件/AI_大模型_/images/12345.jpg')
            resolved_img = store_fs._get_filesystem_path(rel_img)
            self.assertEqual(os.fspath(resolved_img), os.path.join(tmp, '结果文件', 'AI_大模型_', 'images', '12345.jpg'))

            vid_pipe = MyVideoPipeline.from_crawler(fake_crawler)
            vid_reqs = list(vid_pipe.get_media_requests(item, None))
            self.assertEqual(len(vid_reqs), 1)
            rel_vid = vid_pipe.file_path(vid_reqs[0], item=item)
            self.assertEqual(rel_vid, '结果文件/AI_大模型_/videos/12345.mp4')
            resolved_vid = store_fs._get_filesystem_path(rel_vid)
            self.assertEqual(os.fspath(resolved_vid), os.path.join(tmp, '结果文件', 'AI_大模型_', 'videos', '12345.mp4'))

    def test_p0_1_pipeline_priorities_and_limit_setting(self):
        params = crawl_settings.normalize_task_params({
            'keywords': ['考研'], 'start_date': '2026-09-01', 'end_date': '2026-09-02',
            'limit': 50, 'download_images': True, 'download_videos': True,
        })
        built = crawl_settings.build({'cookie': 'c', 'save_dir': '/tmp/out'}, params, '考研', 1, '/tmp/d.db')
        pipes = built['ITEM_PIPELINES']
        self.assertLess(pipes['weibo_gui.scrapy_ext.ResultStorePipeline'], pipes['weibo.pipelines.MyImagesPipeline'])
        self.assertLess(pipes['weibo_gui.scrapy_ext.ResultStorePipeline'], pipes['weibo.pipelines.MyVideoPipeline'])
        self.assertEqual(built['CLOSESPIDER_ITEMCOUNT'], 50)

    def test_p0_2_visitor_and_blocked_detection(self):
        spider = SearchSpider(settings=Settings({'KEYWORD_LIST': ['测试'], 'START_DATE': '2026-01-01', 'END_DATE': '2026-01-01'}))

        visitor_resp = HtmlResponse(
            url='https://s.weibo.com/weibo?q=test',
            body='<html><title>Sina Visitor System</title><body>redirect</body></html>',
            encoding='utf-8',
        )
        with self.assertRaises(CloseSpider) as ctx:
            spider.check_login(visitor_resp)
        self.assertEqual(ctx.exception.reason, 'cookie_invalid')

        blocked_resp = HtmlResponse(
            url='https://s.weibo.com/weibo?q=test',
            body='<html><body>请完成滑块验证</body></html>',
            encoding='utf-8',
        )
        with self.assertRaises(CloseSpider) as ctx:
            spider.check_login(blocked_resp)
        self.assertEqual(ctx.exception.reason, 'blocked')

        empty_resp = HtmlResponse(
            url='https://s.weibo.com/weibo?q=test',
            body='<div class="card card-no-result s-pt20b40">抱歉，未找到相关结果</div>',
            encoding='utf-8',
        )
        spider.check_login(empty_resp)  # should not raise

    def test_p0_2_and_p2_1_parse_weibo_resilient_text_and_retweet_auth(self):
        html = """
        <html><body>
          <div class="card-wrap" mid="1001">
            <div class="card"><div class="card-feed">
              <div class="avator"><svg id="woo_svg_vblue"></svg></div>
              <div class="content">
                <div class="info"><div></div><div><a href="//weibo.com/u/999?from=1" nick-name="测试号"></a></div></div>
                <p class="txt"><a>无href链接</a> Hello World 2025 测试正文</p>
                <p node-type="feed_list_content_full">Hello World 2025 完整正文 收起全文d</p>
                <div class="from"><a href="//weibo.com/999/BidOne?refer=1">2025年08月01日 12:30</a></div>
                <div class="thumbnail"><video-player>no_src_here</video-player></div>
                <div class="card-comment">
                  <div node-type="feed_list_forwardContent"><a href="//weibo.com/u/888" nick-name="原博主"></a></div>
                  <p class="from"><a href="//weibo.com/888/RtBid">2025年08月01日 10:00</a></p>
                  <a action-type="feed_list_like" action-data="mid=2002"></a>
                </div>
              </div>
            </div></div>
          </div>
          <div class="card-wrap" mid="bad_card">
            <div class="card"><div class="card-feed"><div class="content">
              <div class="info"></div>
            </div></div></div>
          </div>
          <a class="next" href="/weibo?q=test&page=2">下一页</a>
        </body></html>
        """
        spider = SearchSpider(settings=Settings({
            'KEYWORD_LIST': ['#考公#'],
            'START_DATE': '2026-01-01',
            'END_DATE': '2026-01-01',
            'FETCH_IP': False,
        }))
        resp = HtmlResponse(url='https://s.weibo.com/weibo?q=%23%E8%80%83%E5%85%AC%23', body=html, encoding='utf-8')
        resp.request = Request(resp.url, meta={'keyword': '#考公#'})

        outputs = list(spider.parse(resp))
        items = [o for o in outputs if isinstance(o, dict)]
        reqs = [o for o in outputs if isinstance(o, Request)]

        self.assertEqual(len(items), 2)  # retweet + main weibo
        retweet_item = items[0]['weibo']
        main_item = items[1]['weibo']

        self.assertEqual(retweet_item['id'], '2002')
        self.assertEqual(retweet_item['user_authentication'], '普通用户')
        self.assertEqual(main_item['id'], '1001')
        self.assertEqual(main_item['user_authentication'], '蓝V')
        self.assertEqual(main_item['text'], 'Hello World 2025 完整正文')  # English spaces kept, 收起全文d stripped
        self.assertEqual(main_item['comments_count'], '0')
        self.assertEqual(main_item['attitudes_count'], '0')
        self.assertEqual(main_item['video_url'], '')
        self.assertEqual(len(reqs), 1)
        self.assertIn('page=2', reqs[0].url)
        self.assertEqual(reqs[0].errback, spider.handle_request_error)

        # Verify unexpected card exception does not break pagination
        orig_parse_card = spider._parse_card
        calls = {'n': 0}

        def flaky_card(sel, kw):
            calls['n'] += 1
            if calls['n'] == 1:
                raise RuntimeError('unexpected dom mutation')
            return orig_parse_card(sel, kw)

        with mock.patch.object(spider, '_parse_card', side_effect=flaky_card):
            outputs2 = list(spider.parse(resp))
        reqs2 = [o for o in outputs2 if isinstance(o, Request)]
        self.assertEqual(len(reqs2), 1)
        self.assertIn('page=2', reqs2[0].url)

    def test_p0_3_async_ip_request_and_timeout_fallback(self):
        html = """
        <div class="card-wrap" mid="1001">
          <div class="card"><div class="card-feed">
            <div class="content">
              <div class="info"><div></div><div><a href="//weibo.com/u/999" nick-name="测试"></a></div></div>
              <p class="txt">测试</p>
              <div class="from"><a href="//weibo.com/999/BidXYZ">2025年08月01日 12:30</a></div>
            </div>
          </div></div>
        </div>
        """
        stats = FakeStats()
        spider = SearchSpider(settings=Settings({
            'KEYWORD_LIST': ['测试'], 'START_DATE': '2026-01-01', 'END_DATE': '2026-01-01', 'FETCH_IP': True,
        }))
        spider.crawler = SimpleNamespace(stats=stats)
        resp = HtmlResponse(url='https://s.weibo.com/weibo?q=test', body=html, encoding='utf-8')
        resp.request = Request(resp.url, meta={'keyword': '测试'})

        outputs = list(spider.parse_weibo(resp))
        self.assertEqual(len(outputs), 1)
        self.assertIsInstance(outputs[0], Request)
        self.assertIn('ajax/statuses/show?id=BidXYZ', outputs[0].url)
        self.assertEqual(outputs[0].meta['download_timeout'], 15)

        ip_resp = TextResponse(
            url=outputs[0].url,
            body='{"region_name": "发布于 北京"}',
            encoding='utf-8',
            request=outputs[0],
        )
        resolved = list(spider.parse_ip(ip_resp))
        self.assertEqual(resolved[0]['weibo']['ip'], '北京')

        failure = Failure(RuntimeError('timeout'))
        failure.request = outputs[0]
        fallback = list(spider.handle_ip_error(failure))
        self.assertEqual(fallback[0]['weibo']['ip'], '')
        self.assertEqual(stats.get_value('weibo/ip_exception_count'), 1)

        # Verify sync get_ip uses timeout and handles RequestException
        with mock.patch.object(requests.Session, 'get', side_effect=requests.Timeout('boom')) as m_get:
            self.assertEqual(spider.get_ip('BidXYZ'), '')
            self.assertEqual(m_get.call_args.kwargs['timeout'], (5, 10))

    def test_p0_2_gui_events_error_detection(self):
        def run_closed(reason, stats_dict, spider_errors=0):
            crawler = SimpleNamespace(signals=FakeSignals(), stats=FakeStats(stats_dict))
            ext = GuiEvents(crawler)
            ext.spider_errors = spider_errors
            buf = io.StringIO()
            with mock.patch('sys.stdout', buf):
                ext.spider_closed(reason=reason)
            from weibo_gui import events
            return [events.parse_line(line) for line in buf.getvalue().splitlines() if events.parse_line(line)]

        ev_ok = run_closed('finished', {'downloader/exception_count': 2, 'weibo/ip_exception_count': 2})
        self.assertTrue(ev_ok[-1]['ok'])

        ev_limit = run_closed('closespider_itemcount', {})
        self.assertTrue(ev_limit[-1]['ok'])

        ev_http = run_closed('finished', {'httperror/response_ignored_count': 1})
        self.assertFalse(ev_http[-1]['ok'])
        self.assertIn('HTTP 错误', ev_http[-1]['error'])

        ev_blocked = run_closed('blocked', {})
        self.assertFalse(ev_blocked[-1]['ok'])

    def test_p0_4_special_keywords_url_encoding_and_csv_dedup_no_extra_bom(self):
        self.assertEqual(util.sanitize_filename('AI/大模型?*"<>|'), 'AI_大模型_')
        self.assertEqual(util.sanitize_filename('#考公#'), '#考公#')
        self.assertEqual(util.sanitize_filename('CON'), 'CON_')

        spider = SearchSpider(settings=Settings({
            'KEYWORD_LIST': ['#考公#', 'A&B', 'C++', 'AI/大模型'],
            'START_DATE': '2026-01-01',
            'END_DATE': '2026-01-01',
        }))
        reqs = list(spider.start_requests())
        urls = {r.meta['keyword']: r.url for r in reqs}
        self.assertIn('q=%23%E8%80%83%E5%85%AC%23', urls['#考公#'])
        self.assertIn('q=A%26B', urls['A&B'])
        self.assertIn('q=C%2B%2B', urls['C++'])
        self.assertIn('q=AI%2F', urls['AI/大模型'])

        with tempfile.TemporaryDirectory() as tmp:
            fake_spider = SimpleNamespace(settings={'SAVE_DIR': tmp})
            # First run writes id=1
            pipe1 = CsvPipeline()
            pipe1.open_spider(fake_spider)
            pipe1.process_item({'keyword': 'AI/大模型', 'weibo': {'id': '1', 'text': '第一条', 'pics': []}}, fake_spider)
            pipe1.close_spider(fake_spider)

            # Second run retries id=1 and adds id=2
            pipe2 = CsvPipeline()
            pipe2.open_spider(fake_spider)
            pipe2.process_item({'keyword': 'AI/大模型', 'weibo': {'id': '1', 'text': '重复', 'pics': []}}, fake_spider)
            pipe2.process_item({'keyword': 'AI/大模型', 'weibo': {'id': '2', 'text': '第二条', 'pics': []}}, fake_spider)
            pipe2.close_spider(fake_spider)

            csv_path = os.path.join(tmp, '结果文件', 'AI_大模型', 'AI_大模型.csv')
            with open(csv_path, 'rb') as bf:
                raw = bf.read()
            # Exactly one UTF-8 BOM at file start, none in the middle
            self.assertEqual(raw.count(b'\xef\xbb\xbf'), 1)
            self.assertTrue(raw.startswith(b'\xef\xbb\xbf'))
            with open(csv_path, 'r', encoding='utf-8-sig', newline='') as f:
                rows = list(csv.reader(f))
            self.assertEqual(len(rows), 3)  # header + id=1 + id=2
            self.assertEqual([r[0] for r in rows[1:]], ['1', '2'])

    def test_p0_5_settings_sanitized(self):
        self.assertNotIn('SUB=', default_settings.DEFAULT_REQUEST_HEADERS['cookie'])
        self.assertNotIn('WBPSESS=', default_settings.DEFAULT_REQUEST_HEADERS['cookie'])
        self.assertIsInstance(default_settings.KEYWORD_LIST, list)
        self.assertFalse(str(default_settings.SAVE_DIR).startswith('/Users/'))


class GuiFixesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        settings_file = os.path.join(self.tmp.name, 'settings.json')
        patches = [
            mock.patch.object(paths, 'SETTINGS_FILE', settings_file),
            mock.patch.object(paths, 'LEGACY_CONFIG_FILES', []),
            mock.patch.object(paths, 'DEFAULT_SAVE_DIR', os.path.join(self.tmp.name, 'out')),
            mock.patch.object(paths, 'crawl_command', lambda p: (sys.executable, [FAKE_CRAWLER, p])),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        config.save(dict(config.DEFAULTS, cookie='c=1'), settings_file)
        self.store = Store(os.path.join(self.tmp.name, 'data.db'))
        self.backend = Backend(self.store)
        self.notes = []
        self.backend.notify.connect(lambda level, text: self.notes.append((level, text)))

    def tearDown(self):
        self.backend.shutdown()
        self.store.close()
        self.tmp.cleanup()

    def wait_idle(self, timeout=15):
        deadline = time.monotonic() + timeout
        app.processEvents()
        while self.backend.queueState != IDLE:
            if time.monotonic() > deadline:
                self.fail('队列未结束')
            app.processEvents()
            time.sleep(0.01)
        app.processEvents()

    def test_p1_1_save_task_no_cookie_single_error_toast(self):
        self.backend.setSetting('cookie', '')
        self.notes.clear()
        err = self.backend.saveTask(0, '', {'keywords': ['k1'], 'start_date': '2026-09-01', 'end_date': '2026-09-01'}, True)
        self.assertEqual(err, '')
        self.assertEqual(self.backend.queueState, IDLE)
        self.assertEqual(len(self.notes), 1)
        self.assertEqual(self.notes[0][0], 'error')

    def test_p1_3_dict_list_model_sync_avoids_reset(self):
        model = DictListModel(['taskId', 'items'])
        resets, changes = [], []
        model.modelReset.connect(lambda: resets.append(1))
        model.dataChanged.connect(lambda tl, br: changes.append(tl.row()))

        model.sync_items([{'taskId': 1, 'items': 0}, {'taskId': 2, 'items': 0}], 'taskId')
        self.assertEqual(len(resets), 1)
        model.sync_items([{'taskId': 1, 'items': 5}, {'taskId': 2, 'items': 0}], 'taskId')
        self.assertEqual(len(resets), 1)  # no reset!
        self.assertEqual(changes, [0])
        self.assertEqual(model.get(0)['items'], 5)

    def test_p1_4_cached_weibo_total_and_streaming_export(self):
        for i in range(5):
            self.store.upsert_weibo({'id': str(i), 'text': f't{i}', 'created_at': f'2026-09-0{i+1} 10:00', 'pics': []}, 'k1')
        self.backend.refreshAndQueryResults({'keywords': ['k1']}, 'created_at', True)
        self.assertEqual(self.backend.weiboTotal, 5)
        self.assertEqual(self.backend.resultTotal, 5)

        with mock.patch.object(self.store, 'total_weibo_count', side_effect=AssertionError('should use cache')):
            self.assertEqual(self.backend.weiboTotal, 5)

        out_csv = os.path.join(self.tmp.name, 'stream.csv')
        with mock.patch.object(exporter, 'PAGE_SIZE', 2):
            count = exporter.export(self.store, ResultFilter(), out_csv)
        self.assertEqual(count, 5)

    def test_p1_5_move_running_guard_delete_sync_export_url_and_cleanup(self):
        t1 = self.store.create_task('一', {'keywords': ['a'], 'start_date': '2026-09-01', 'end_date': '2026-09-01'})
        t2 = self.store.create_task('二', {'keywords': ['b'], 'start_date': '2026-09-01', 'end_date': '2026-09-01'})
        run1 = self.store.next_pending_run()
        self.store.start_run(run1['id'])

        # Running task cannot move down, waiting task cannot move above running task
        self.store.move_task(t1, 1)
        self.store.move_task(t2, -1)
        self.assertEqual([t['id'] for t in self.store.list_tasks()], [t1, t2])

        # P2-2: recover_interrupted_runs restores items count from keyword_hit
        self.store.upsert_weibo({'id': 'w1', 'text': 'x', 'pics': []}, 'a', run1['id'])
        self.store.upsert_weibo({'id': 'w2', 'text': 'y', 'pics': []}, 'a', run1['id'])
        self.assertEqual(self.store.recover_interrupted_runs(), 1)
        self.assertEqual(self.store.runs_for_task(t1)[0]['items'], 2)

        # Delete tasks clears currentTaskName / runsModel when none left
        self.backend._refresh_tasks()
        self.backend._show_latest_task_runs()
        self.assertNotEqual(self.backend.currentTaskName, '')
        self.assertEqual(self.backend.deleteTask(t1), '')
        self.assertEqual(self.backend.deleteTask(t2), '')
        self.assertEqual(self.backend.currentTaskName, '')
        self.assertEqual(self.backend.runsModel.count, 0)

        # Default export URL preserves #topic# cleanly
        url = self.backend.defaultExportUrl(['#考公#'], 'csv')
        self.assertTrue(url.isLocalFile())
        self.assertTrue(url.toLocalFile().endswith('#考公#.csv'))

        # Delete keyword results and clear results
        self.store.upsert_weibo({'id': 'w2', 'text': 'y', 'pics': []}, 'b')  # shared by a & b
        self.store.upsert_weibo({'id': 'w3', 'text': 'z', 'pics': []}, 'b')
        self.backend.deleteKeywordResults(['a'])
        self.assertEqual(self.backend.weiboTotal, 2)  # w1 deleted, w2 kept via b, w3 kept
        self.backend.clearResults()
        self.assertEqual(self.backend.weiboTotal, 0)

    def test_p0_2_and_p1_5_blocked_run_and_launch_error_cleanup(self):
        # Test blocked event marks run failed despite exit_code 0
        self.backend.saveTask(0, '风控测试', {'keywords': ['blocked'], 'start_date': '2026-09-01', 'end_date': '2026-09-01'}, True)
        self.wait_idle()
        runs = self.backend.runsModel.items()
        self.assertEqual(runs[0]['status'], store_module.FAILED)
        self.assertIn('触发风控拦截', runs[0]['error'])

        # Test OSError in _launch_next cleans temp file and notifies error
        settings_tmp = os.path.join(self.tmp.name, 'stmp')
        os.makedirs(settings_tmp)
        failed = []
        self.backend.runFailed.connect(lambda: failed.append(True))
        self.notes.clear()
        with mock.patch.object(tempfile, 'tempdir', settings_tmp), \
             mock.patch('weibo_gui.task_queue.os.makedirs', side_effect=PermissionError('read-only')):
            self.backend.saveTask(0, '只读目录', {'keywords': ['ok1'], 'start_date': '2026-09-01', 'end_date': '2026-09-01'}, True)
            app.processEvents()
        self.assertEqual(os.listdir(settings_tmp), [])
        self.assertEqual(self.backend.queueState, IDLE)
        self.assertTrue(any(level == 'error' and '无法准备运行环境' in msg for level, msg in self.notes))
        self.assertTrue(failed)

    @unittest.skipIf(os.name == 'nt', '依赖 SIGTERM')
    def test_p1_5_skipping_state_and_idempotent_stop(self):
        self.backend.saveTask(0, '跳过测试', {'keywords': ['slow', 'ok1'], 'start_date': '2026-09-01', 'end_date': '2026-09-01'}, True)
        deadline = time.monotonic() + 10
        while self.backend.sessionItems < 1 and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        self.backend.skipKeyword()
        self.assertEqual(self.backend.queueState, SKIPPING)
        # Repeated skip does not re-trigger process.stop
        with mock.patch.object(self.backend.runner.process, 'stop') as m_stop:
            self.backend.skipKeyword()
            m_stop.assert_not_called()
        self.wait_idle()
        statuses = [r['status'] for r in self.backend.runsModel.items()]
        self.assertEqual(statuses, [store_module.SKIPPED, store_module.DONE])


if __name__ == '__main__':
    unittest.main()
