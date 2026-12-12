# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

from PySide6.QtCore import QCoreApplication

from weibo_gui import store as store_module
from weibo_gui.process import CrawlProcess
from weibo_gui.store import Store
from weibo_gui.task_queue import IDLE, QueueRunner

FAKE_CRAWLER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fake_crawler.py')
app = QCoreApplication.instance() or QCoreApplication([])


def fake_command(settings_path):
    return sys.executable, [FAKE_CRAWLER, settings_path]


class QueueRunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # 设置文件写到独立的临时目录，便于检查是否被清理
        self.settings_tmp = os.path.join(self.tmp.name, 'settings_tmp')
        os.makedirs(self.settings_tmp)
        patcher = mock.patch.object(tempfile, 'tempdir', self.settings_tmp)
        patcher.start()
        self.addCleanup(patcher.stop)
        db_path = os.path.join(self.tmp.name, 'data.db')
        self.store = Store(db_path)
        settings = {'cookie': 'c', 'save_dir': os.path.join(self.tmp.name, 'out')}
        process = CrawlProcess(command_factory=fake_command)
        self.runner = QueueRunner(self.store, lambda: settings, db_path, process=process)
        self.logs, self.finished, self.cookie_signals = [], [], []
        self.runner.log.connect(self.logs.append)
        self.runner.runFinished.connect(lambda run_id, status: self.finished.append(status))
        self.runner.cookieInvalid.connect(lambda: self.cookie_signals.append(True))

    def tearDown(self):
        self.runner.shutdown()
        self.store.close()
        self.tmp.cleanup()

    def add_task(self, keywords):
        return self.store.create_task('t', {'keywords': keywords, 'start_date': '2026-09-01',
                                            'end_date': '2026-09-01'})

    def wait_until(self, predicate, timeout=20):
        deadline = time.monotonic() + timeout
        while not predicate():
            if time.monotonic() > deadline:
                self.fail('等待超时，日志：\n' + '\n'.join(self.logs))
            app.processEvents()
            time.sleep(0.01)

    def statuses(self, task_id):
        return [(r['keyword'], r['status'], r['items']) for r in self.store.runs_for_task(task_id)]

    def test_runs_all_keywords_and_continues_after_failure(self):
        t1 = self.add_task(['ok1', 'crash'])
        t2 = self.add_task(['ok2'])
        self.runner.start()
        self.wait_until(lambda: self.runner.state == IDLE)

        self.assertEqual(self.statuses(t1), [('ok1', 'done', 3), ('crash', 'failed', 0)])
        self.assertEqual(self.statuses(t2), [('ok2', 'done', 3)])
        self.assertEqual(self.runner.session_items, 6)
        self.assertIn('something broke', self.store.runs_for_task(t1)[1]['error'])
        self.assertIn('fake crawler for ok1', self.logs)
        # 设置文件用完即删
        self.assertEqual(os.listdir(self.settings_tmp), [])

    def test_cookie_invalid_pauses_queue(self):
        task_id = self.add_task(['cookie', 'ok1'])
        self.runner.start()
        self.wait_until(lambda: self.runner.state == IDLE)
        self.assertEqual(self.statuses(task_id), [('cookie', 'failed', 0), ('ok1', 'pending', 0)])
        self.assertEqual(self.cookie_signals, [True])

    @unittest.skipIf(os.name == 'nt', '依赖 SIGTERM')
    def test_skip_then_stop(self):
        task_id = self.add_task(['slow', 'ok1', 'slow', 'ok2'])
        self.runner.start()
        self.wait_until(lambda: self.runner.session_items == 1)
        self.runner.skip()
        self.wait_until(lambda: len(self.finished) == 2)  # slow 被跳过，ok1 完成
        self.wait_until(lambda: self.runner.session_items == 5)  # 第二个 slow 已开始
        self.runner.stop()
        self.wait_until(lambda: self.runner.state == IDLE)
        self.assertEqual([s for _, s, _ in self.statuses(task_id)],
                         [store_module.SKIPPED, store_module.DONE, store_module.STOPPED, store_module.PENDING])

    def test_pause_after_current_keyword(self):
        task_id = self.add_task(['ok1', 'ok2'])
        self.runner.start()
        self.runner.pause()
        self.wait_until(lambda: self.runner.state == IDLE)
        self.assertEqual([s for _, s, _ in self.statuses(task_id)], [store_module.DONE, store_module.PENDING])


if __name__ == '__main__':
    unittest.main()
