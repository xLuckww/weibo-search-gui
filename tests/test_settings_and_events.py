# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from weibo_gui import config, crawl_settings, events


class EventsTest(unittest.TestCase):
    def test_round_trip(self):
        line = events.encode({'type': 'item', 'text': '中文'})
        self.assertEqual(events.parse_line(line), {'type': 'item', 'text': '中文'})

    def test_non_event_lines(self):
        self.assertIsNone(events.parse_line('2026-09-13 [scrapy] INFO: hi'))
        self.assertIsNone(events.parse_line(events.PREFIX + '{broken'))
        self.assertIsNone(events.parse_line(events.PREFIX + '[1, 2]'))
        self.assertIsNone(events.parse_line(events.PREFIX + '{"no_type": 1}'))


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings_file = os.path.join(self.tmp.name, 'settings.json')

    def tearDown(self):
        self.tmp.cleanup()

    def test_migrates_legacy_config(self):
        legacy = os.path.join(self.tmp.name, '.gui_config.json')
        with open(legacy, 'w', encoding='utf-8') as f:
            json.dump({'cookie': 'c=1', 'threshold': 40, 'keywords': 'x'}, f)
        settings = config.load(self.settings_file, [os.path.join(self.tmp.name, 'missing'), legacy])
        self.assertEqual((settings['cookie'], settings['further_threshold']), ('c=1', 40))
        self.assertNotIn('keywords', settings)

    def test_save_and_load(self):
        settings = config.load(self.settings_file, [])
        settings['cookie'] = 'abc'
        config.save(settings, self.settings_file)
        self.assertEqual(config.load(self.settings_file, [])['cookie'], 'abc')


class CrawlSettingsTest(unittest.TestCase):
    def test_normalize(self):
        params = crawl_settings.normalize_task_params({
            'keywords': [' 考研 ', '', '考研', '#话题#'], 'start_date': '2026-09-01', 'end_date': '2026-09-02',
            'weibo_type': 99, 'regions': ['北京', '火星'], 'limit': '5'})
        self.assertEqual(params['keywords'], ['考研', '#话题#'])
        self.assertEqual(params['weibo_type'], 1)
        self.assertEqual(params['regions'], ['北京'])
        self.assertEqual(params['limit'], 5)

    def test_normalize_errors(self):
        with self.assertRaises(ValueError):
            crawl_settings.normalize_task_params({'keywords': []})
        with self.assertRaises(ValueError):
            crawl_settings.normalize_task_params({'keywords': ['a'], 'start_date': '2026-09-03', 'end_date': '2026-09-01'})
        with self.assertRaises(ValueError):
            crawl_settings.normalize_task_params({'keywords': ['a'], 'start_date': '2026/09/03'})

    def test_build(self):
        params = crawl_settings.normalize_task_params({
            'keywords': ['考研'], 'start_date': '2026-09-01', 'end_date': '2026-09-02', 'download_images': True})
        built = crawl_settings.build({'cookie': ' c ', 'save_dir': '/tmp/x'}, params, '考研', 7, '/tmp/data.db')
        self.assertEqual(built['KEYWORD_LIST'], ['考研'])
        self.assertEqual(built['REGION'], ['全部'])
        self.assertEqual(built['DEFAULT_REQUEST_HEADERS']['cookie'], 'c')
        self.assertIn('weibo.pipelines.MyImagesPipeline', built['ITEM_PIPELINES'])
        self.assertNotIn('weibo.pipelines.MyVideoPipeline', built['ITEM_PIPELINES'])
        self.assertEqual((built['GUI_RUN_ID'], built['SAVE_DIR']), (7, os.path.abspath('/tmp/x')))

    def test_task_name(self):
        self.assertEqual(crawl_settings.default_task_name(['a']), 'a')
        self.assertEqual(crawl_settings.default_task_name(['a', 'b', 'c']), 'a 等 3 个')


if __name__ == '__main__':
    unittest.main()
