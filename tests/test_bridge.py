# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication

from weibo_gui import config, paths
from weibo_gui.store import Store

FAKE_CRAWLER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fake_crawler.py')
app = QGuiApplication.instance() or QGuiApplication([])


class BackendTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        settings_file = os.path.join(self.tmp.name, 'settings.json')
        patches = [
            mock.patch.object(paths, 'SETTINGS_FILE', settings_file),
            mock.patch.object(paths, 'LEGACY_CONFIG_FILES', []),
            mock.patch.object(paths, 'DEFAULT_SAVE_DIR', os.path.join(self.tmp.name, 'out')),
            mock.patch.object(paths, 'crawl_command', lambda p: (sys.executable, [FAKE_CRAWLER, p])),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        config.save(dict(config.DEFAULTS, cookie='c=1'), settings_file)

        from weibo_gui.bridge import Backend
        self.store = Store(os.path.join(self.tmp.name, 'data.db'))
        self.backend = Backend(self.store)
        self.notes = []
        self.backend.notify.connect(lambda level, text: self.notes.append((level, text)))

    def tearDown(self):
        self.backend.shutdown()
        self.store.close()
        self.tmp.cleanup()

    def wait_idle(self, timeout=20):
        deadline = time.monotonic() + timeout
        app.processEvents()
        while self.backend.queueState != 'idle':
            if time.monotonic() > deadline:
                self.fail('队列未结束')
            app.processEvents()
            time.sleep(0.01)
        app.processEvents()

    def params(self, keywords):
        return {'keywords': keywords, 'start_date': '2026-09-01', 'end_date': '2026-09-02', 'regions': ['北京']}

    def test_save_task_validation(self):
        self.assertEqual(self.backend.saveTask(0, '', {'keywords': []}, False), '请至少填写一个关键词')
        self.assertEqual(self.backend.saveTask(0, '', self.params(['a', 'b']), False), '')
        self.assertEqual(self.backend.queueModel.count, 1)
        task = self.backend.queueModel.get(0)
        self.assertEqual((task['name'], task['total'], task['editable']), ('a 等 2 个', 2, True))
        # 新建任务沿用上次的筛选参数，但关键词和日期重置
        draft = self.backend.newTaskDraft()
        self.assertEqual(draft['params']['regions'], ['北京'])
        self.assertEqual(draft['params']['keywords'], [])

    def test_run_queue_end_to_end(self):
        self.backend.saveTask(0, '测试', self.params(['ok1', 'crash']), True)
        self.assertNotEqual(self.backend.queueState, 'idle')
        failed = []
        self.backend.runFailed.connect(lambda: failed.append(True))
        self.wait_idle()

        self.assertEqual(self.backend.sessionItems, 3)
        self.assertEqual(self.backend.liveModel.count, 3)
        self.assertEqual([(r['keyword'], r['status']) for r in self.backend.runsModel.items()],
                         [('ok1', 'done'), ('crash', 'failed')])
        self.assertEqual(failed, [True])
        self.assertEqual(self.backend.queueModel.count, 0)
        self.assertEqual(self.backend.historyModel.get(0)['status'], 'partial')
        self.assertTrue(any('[系统]' in item['line'] for item in self.backend.logModel.items()))

        task_id = self.backend.historyModel.get(0)['taskId']
        self.backend.requeueTask(task_id)
        self.assertEqual(self.backend.queueModel.count, 1)
        self.assertIn(('info', '已将 1 个关键词重新加入队列'), self.notes)
        self.assertEqual(self.backend.taskDraft(task_id, False)['editable'], False)
        self.assertEqual(self.backend.taskDraft(task_id, True)['id'], 0)

    def test_start_requires_cookie(self):
        self.backend.setSetting('cookie', '')
        self.backend.saveTask(0, '', self.params(['ok1']), True)
        self.assertEqual(self.backend.queueState, 'idle')
        self.assertEqual(self.notes[-1][0], 'error')

    def test_results_and_export(self):
        self.store.upsert_weibo({'id': '1', 'text': '正文\x01', 'created_at': '2026-09-01 10:00', 'pics': []}, '考研')
        self.store.upsert_weibo({'id': '2', 'text': '其他', 'created_at': '2026-09-02 10:00', 'pics': []}, 'MPA')
        self.backend.refreshResults()
        self.assertEqual(self.backend.weiboTotal, 2)
        self.assertEqual(self.backend.keywordModel.count, 2)
        self.backend.queryResults({'keywords': ['考研']}, 'created_at', True)
        self.assertEqual(self.backend.resultTotal, 1)

        for fmt in ('csv', 'xlsx'):
            path = os.path.join(self.tmp.name, 'export')
            self.backend.exportResults(QUrl.fromLocalFile(path), fmt)
            deadline = time.monotonic() + 10
            while self.backend.exportRunning and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.01)
            app.processEvents()
            self.assertTrue(os.path.isfile(path + '.' + fmt), self.notes)
        with open(os.path.join(self.tmp.name, 'export.csv'), encoding='utf-8-sig') as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith('关键词,id'))
        self.assertEqual(self.notes[-1], ('success', '已导出 1 条到 export.xlsx'))


if __name__ == '__main__':
    unittest.main()
