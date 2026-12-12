# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

from weibo_gui import store as store_module
from weibo_gui.store import ResultFilter, Store, parse_count


def make_weibo(weibo_id, **overrides):
    weibo = {
        'id': weibo_id, 'bid': 'B' + weibo_id, 'user_id': 'u1', 'screen_name': '学术小站',
        'text': '公共管理学考研经验', 'reposts_count': '12', 'comments_count': '3',
        'attitudes_count': '1.2万', 'created_at': '2026-09-08 21:14', 'pics': ['https://a/1.jpg', 'https://a/2.jpg'],
        'video_url': '', 'user_authentication': '蓝V', 'vip_level': 0,
    }
    weibo.update(overrides)
    return weibo


class ParseCountTest(unittest.TestCase):
    def test_values(self):
        self.assertEqual(parse_count('1.2万'), 12000)
        self.assertEqual(parse_count('100万+'), 1000000)
        self.assertEqual(parse_count('3,456'), 3456)
        self.assertEqual(parse_count('1亿'), 100000000)
        self.assertEqual(parse_count('0'), 0)
        self.assertEqual(parse_count(''), 0)
        self.assertEqual(parse_count(None), 0)
        self.assertEqual(parse_count('转发'), 0)
        self.assertEqual(parse_count(7), 7)


class StoreTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(os.path.join(self.tmp.name, 'sub', 'data.db'))

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()


class ResultTest(StoreTestCase):
    def test_upsert_refreshes_counts_and_records_keywords(self):
        self.assertTrue(self.store.upsert_weibo(make_weibo('1'), '考研'))
        self.assertFalse(self.store.upsert_weibo(make_weibo('1', attitudes_count='2万'), 'MPA'))

        rows = self.store.query_results(ResultFilter())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['attitudes_count'], 20000)
        self.assertEqual(rows[0]['pics'], 'https://a/1.jpg,https://a/2.jpg')
        self.assertEqual(sorted(rows[0]['keywords'].split(',')), ['MPA', '考研'])
        self.assertEqual(dict(self.store.keyword_counts()), {'MPA': 1, '考研': 1})
        self.assertEqual(self.store.total_weibo_count(), 1)

    def test_filters(self):
        self.store.upsert_weibo(make_weibo('1', attitudes_count='5', created_at='2026-09-01 08:00'), '考研')
        self.store.upsert_weibo(make_weibo('2', text='100%_真实', screen_name='政务观察',
                                           created_at='2026-09-05 23:59', user_authentication='普通用户'), '考研')
        self.store.upsert_weibo(make_weibo('3', created_at='2026-09-10 00:00'), 'MPA')

        def ids(**kwargs):
            return [r['id'] for r in self.store.query_results(ResultFilter(**kwargs), sort='created_at', descending=False)]

        self.assertEqual(ids(keywords=['考研']), ['1', '2'])
        self.assertEqual(ids(text='政务'), ['2'])
        self.assertEqual(ids(text='%_'), ['2'])  # 通配符按字面匹配
        self.assertEqual(ids(text='_'), ['2'])
        self.assertEqual(ids(date_from='2026-09-02', date_to='2026-09-05'), ['2'])
        self.assertEqual(ids(min_attitudes=100), ['2', '3'])
        self.assertEqual(ids(authentication='普通用户'), ['2'])
        self.assertEqual(self.store.count_results(ResultFilter(keywords=['MPA', '考研'])), 3)

    def test_sort_and_paging(self):
        for i, likes in enumerate(['5', '50', '500']):
            self.store.upsert_weibo(make_weibo(str(i), attitudes_count=likes), '考研')
        rows = self.store.query_results(ResultFilter(), sort='attitudes', descending=True, limit=2)
        self.assertEqual([r['attitudes_count'] for r in rows], [500, 50])
        rows = self.store.query_results(ResultFilter(), sort='attitudes', descending=True, limit=2, offset=2)
        self.assertEqual([r['attitudes_count'] for r in rows], [5])

    def test_filter_from_dict(self):
        f = ResultFilter.from_dict({'keywords': ['a'], 'min_attitudes': '10', 'unknown': 1})
        self.assertEqual(f.keywords, ['a'])
        self.assertEqual(f.min_attitudes, 10)


class TaskTest(StoreTestCase):
    def params(self, keywords):
        return {'keywords': keywords, 'start_date': '2026-09-01', 'end_date': '2026-09-02'}

    def test_queue_order_and_status(self):
        t1 = self.store.create_task('一', self.params(['a', 'b']))
        t2 = self.store.create_task('二', self.params(['c']))

        run = self.store.next_pending_run()
        self.assertEqual((run['task_id'], run['keyword']), (t1, 'a'))

        self.store.move_task(t2, -1)
        self.assertEqual(self.store.next_pending_run()['keyword'], 'c')
        self.store.move_task(t2, 1)

        self.store.start_run(run['id'])
        self.assertFalse(self.store.is_task_editable(t1))
        self.assertTrue(self.store.is_task_editable(t2))
        tasks = {t['id']: t for t in self.store.list_tasks()}
        self.assertEqual(tasks[t1]['status'], 'running')
        self.assertEqual(tasks[t2]['status'], 'waiting')

        self.store.finish_run(run['id'], store_module.DONE, 10)
        b = self.store.next_pending_run()
        self.store.start_run(b['id'])
        self.store.finish_run(b['id'], store_module.FAILED, 0, 'boom')
        tasks = self.store.list_tasks()
        self.assertEqual([t['id'] for t in tasks], [t2, t1])  # 队列在前，历史在后
        t1_info = tasks[1]
        self.assertEqual((t1_info['status'], t1_info['items'], t1_info['in_queue']), ('partial', 10, False))

        self.assertEqual(self.store.requeue_task(t1), 1)
        tasks = self.store.list_tasks()
        self.assertEqual([t['id'] for t in tasks], [t2, t1])
        self.assertTrue(tasks[1]['in_queue'])
        self.assertEqual(self.store.next_pending_run()['keyword'], 'c')

    def test_update_and_delete(self):
        task_id = self.store.create_task('一', self.params(['a']))
        self.store.update_task(task_id, '改', self.params(['x', 'y']))
        self.assertEqual([r['keyword'] for r in self.store.runs_for_task(task_id)], ['x', 'y'])
        self.assertEqual(self.store.get_task(task_id)['name'], '改')

        run = self.store.next_pending_run()
        self.store.start_run(run['id'])
        with self.assertRaises(ValueError):
            self.store.update_task(task_id, '再改', self.params(['z']))
        with self.assertRaises(ValueError):
            self.store.delete_task(task_id)

        self.assertEqual(self.store.recover_interrupted_runs(), 1)
        self.assertEqual(self.store.runs_for_task(task_id)[0]['status'], store_module.STOPPED)
        self.store.upsert_weibo(make_weibo('1'), 'x', run['id'])
        self.store.delete_task(task_id)
        self.assertIsNone(self.store.get_task(task_id))
        self.assertEqual(self.store.runs_for_task(task_id), [])
        self.assertEqual(self.store.total_weibo_count(), 1)  # 删除任务不删除结果


if __name__ == '__main__':
    unittest.main()
