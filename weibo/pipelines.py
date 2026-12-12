# -*- coding: utf-8 -*-

import copy
import csv
import os
from urllib.parse import urlsplit

import scrapy
from scrapy.exceptions import DropItem
from scrapy.pipelines.files import FilesPipeline
from scrapy.pipelines.images import ImagesPipeline

from weibo.utils import util


CSV_HEADER = [
    'id', 'bid', 'user_id', '用户昵称', '微博正文', '头条文章url',
    '发布位置', '艾特用户', '话题', '转发数', '评论数', '点赞数', '发布时间',
    '发布工具', '微博图片url', '微博视频url', 'retweet_id', 'ip', 'user_authentication',
    '会员类型', '会员等级'
]


class CsvPipeline(object):
    def open_spider(self, spider):
        self.save_dir = spider.settings.get('SAVE_DIR', '.')
        self._files = {}
        self._existing_ids = {}

    def _get_writer(self, keyword):
        safe_kw = util.sanitize_filename(keyword)
        base_dir = os.path.join(self.save_dir, '结果文件', safe_kw)
        file_path = os.path.join(base_dir, safe_kw + '.csv')
        if file_path not in self._files:
            os.makedirs(base_dir, exist_ok=True)
            is_first_write = not os.path.isfile(file_path) or os.path.getsize(file_path) == 0
            seen = set()
            if not is_first_write:
                try:
                    with open(file_path, 'r', encoding='utf-8-sig', newline='') as rf:
                        reader = csv.reader(rf)
                        next(reader, None)
                        for row in reader:
                            if row and row[0]:
                                seen.add(row[0])
                except OSError:
                    pass
            # 仅首次写入时使用 utf-8-sig 输出 BOM，追加写入使用 utf-8 避免文件中间出现多余 BOM
            encoding = 'utf-8-sig' if is_first_write else 'utf-8'
            f = open(file_path, 'a', encoding=encoding, newline='')
            writer = csv.writer(f)
            if is_first_write:
                writer.writerow(CSV_HEADER)
                f.flush()
            self._files[file_path] = (f, writer)
            self._existing_ids[file_path] = seen
        f, writer = self._files[file_path]
        return f, writer, self._existing_ids[file_path]

    def process_item(self, item, spider):
        if item:
            weibo = item['weibo']
            f, writer, seen = self._get_writer(item['keyword'])
            weibo_id = str(weibo.get('id') or '')
            if weibo_id and weibo_id in seen:
                return item
            if weibo_id:
                seen.add(weibo_id)
            pics = weibo.get('pics') or []
            pics_str = ','.join(pics) if isinstance(pics, (list, tuple)) else str(pics)
            writer.writerow([
                weibo.get('id', ''),
                weibo.get('bid', ''),
                weibo.get('user_id', ''),
                weibo.get('screen_name', ''),
                weibo.get('text', ''),
                weibo.get('article_url', ''),
                weibo.get('location', ''),
                weibo.get('at_users', ''),
                weibo.get('topics', ''),
                weibo.get('reposts_count', ''),
                weibo.get('comments_count', ''),
                weibo.get('attitudes_count', ''),
                weibo.get('created_at', ''),
                weibo.get('source', ''),
                pics_str,
                weibo.get('video_url', ''),
                weibo.get('retweet_id', ''),
                weibo.get('ip', ''),
                weibo.get('user_authentication', ''),
                weibo.get('vip_type', ''),
                weibo.get('vip_level', 0)
            ])
            f.flush()
        return item

    def close_spider(self, spider):
        for f, _ in self._files.values():
            try:
                f.close()
            except OSError:
                pass
        self._files.clear()
        self._existing_ids.clear()

class SQLitePipeline(object):
    def open_spider(self, spider):
        try:
            import sqlite3
            save_dir = spider.settings.get('SAVE_DIR', '.')
            base_dir = os.path.join(save_dir, '结果文件')
            if not os.path.isdir(base_dir):
                os.makedirs(base_dir)
            db_name = spider.settings.get('SQLITE_DATABASE', 'weibo.db')
            self.conn = sqlite3.connect(os.path.join(base_dir, db_name))
            self.cursor = self.conn.cursor()
            sql = """
            CREATE TABLE IF NOT EXISTS weibo (
                id varchar(20) NOT NULL PRIMARY KEY,
                bid varchar(12) NOT NULL,
                user_id varchar(20),
                screen_name varchar(30),
                text varchar(2000),
                article_url varchar(100),
                topics varchar(200),
                at_users varchar(1000),
                pics varchar(3000),
                video_url varchar(1000),
                location varchar(100),
                created_at DATETIME,
                source varchar(30),
                attitudes_count INTEGER,
                comments_count INTEGER,
                reposts_count INTEGER,
                retweet_id varchar(20),
                ip varchar(100),
                user_authentication varchar(100),
                vip_type varchar(50),
                vip_level INTEGER
            )"""
            self.cursor.execute(sql)
            self.conn.commit()
        except Exception as e:
            print(f"SQLite数据库创建失败: {e}")
            spider.sqlite3_error = True
            self.conn = None

    def process_item(self, item, spider):
        if not getattr(self, 'conn', None):
            return item
        data = dict(item['weibo'])
        pics = data.get('pics') or []
        data['pics'] = ','.join(pics) if isinstance(pics, (list, tuple)) else str(pics)
        keys = ', '.join(data.keys())
        placeholders = ', '.join(['?'] * len(data))
        sql = f"""INSERT OR REPLACE INTO weibo ({keys})
                 VALUES ({placeholders})"""
        try:
            self.cursor.execute(sql, tuple(data.values()))
            self.conn.commit()
        except Exception as e:
            print(f"SQLite保存出错: {e}")
            spider.sqlite3_error = True
            self.conn.rollback()
        return item

    def close_spider(self, spider):
        if getattr(self, 'conn', None):
            self.conn.close()

class MyImagesPipeline(ImagesPipeline):
    def get_media_requests(self, item, info):
        pics = item['weibo'].get('pics') or []
        if isinstance(pics, str):
            pics = [p for p in pics.split(',') if p]
        if len(pics) == 1:
            yield scrapy.Request(pics[0],
                                 meta={
                                     'item': item,
                                     'sign': ''
                                 })
        else:
            for sign, image_url in enumerate(pics):
                yield scrapy.Request(image_url,
                                     meta={
                                         'item': item,
                                         'sign': '-' + str(sign)
                                     })

    def file_path(self, request, response=None, info=None, *, item=None):
        item = item or request.meta['item']
        sign = request.meta.get('sign', '')
        safe_kw = util.sanitize_filename(item['keyword'])
        _, ext = os.path.splitext(urlsplit(request.url).path)
        if not ext or len(ext) > 10:
            ext = '.jpg'
        return f"结果文件/{safe_kw}/images/{item['weibo']['id']}{sign}{ext}"


class MyVideoPipeline(FilesPipeline):
    def get_media_requests(self, item, info):
        video_url = item['weibo'].get('video_url')
        if video_url:
            yield scrapy.Request(video_url, meta={'item': item})

    def file_path(self, request, response=None, info=None, *, item=None):
        item = item or request.meta['item']
        safe_kw = util.sanitize_filename(item['keyword'])
        return f"结果文件/{safe_kw}/videos/{item['weibo']['id']}.mp4"


class MongoPipeline(object):
    def open_spider(self, spider):
        try:
            from pymongo import MongoClient
            self.client = MongoClient(spider.settings.get('MONGO_URI'))
            self.db = self.client['weibo']
            self.collection = self.db['weibo']
        except ModuleNotFoundError:
            spider.pymongo_error = True

    def process_item(self, item, spider):
        try:
            import pymongo

            new_item = copy.deepcopy(item)
            if not self.collection.find_one({'id': new_item['weibo']['id']}):
                self.collection.insert_one(dict(new_item['weibo']))
            else:
                self.collection.update_one({'id': new_item['weibo']['id']},
                                           {'$set': dict(new_item['weibo'])})
        except pymongo.errors.ServerSelectionTimeoutError:
            spider.mongo_error = True

    def close_spider(self, spider):
        try:
            self.client.close()
        except AttributeError:
            pass


class MysqlPipeline(object):
    def create_database(self, mysql_config, db_name):
        import pymysql
        sql = """CREATE DATABASE IF NOT EXISTS %s DEFAULT
            CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""" % db_name
        db = pymysql.connect(**mysql_config)
        cursor = db.cursor()
        cursor.execute(sql)
        db.close()

    def create_table(self):
        sql = """
                CREATE TABLE IF NOT EXISTS weibo (
                id varchar(20) NOT NULL,
                bid varchar(12) NOT NULL,
                user_id varchar(20),
                screen_name varchar(30),
                text varchar(2000),
                article_url varchar(100),
                topics varchar(200),
                at_users varchar(1000),
                pics varchar(3000),
                video_url varchar(1000),
                location varchar(100),
                created_at DATETIME,
                source varchar(30),
                attitudes_count INT,
                comments_count INT,
                reposts_count INT,
                retweet_id varchar(20),
                PRIMARY KEY (id),
                ip varchar(100),
                user_authentication varchar(100),
                vip_type varchar(50),
                vip_level INT
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"""
        self.cursor.execute(sql)

    def open_spider(self, spider):
        try:
            import pymysql
            cfg = spider.settings
            mysql_config = {
                'host': cfg.get('MYSQL_HOST', 'localhost'),
                'port': cfg.get('MYSQL_PORT', 3306),
                'user': cfg.get('MYSQL_USER', 'root'),
                'password': cfg.get('MYSQL_PASSWORD', '123456'),
                'charset': 'utf8mb4'
            }
            db_name = cfg.get('MYSQL_DATABASE', 'weibo')
            self.create_database(mysql_config, db_name)
            mysql_config['db'] = db_name
            self.db = pymysql.connect(**mysql_config)
            self.cursor = self.db.cursor()
            self.create_table()
        except ImportError:
            spider.pymysql_error = True
        except pymysql.OperationalError:
            spider.mysql_error = True

    def process_item(self, item, spider):
        data = dict(item['weibo'])
        data['pics'] = ','.join(data['pics'])
        keys = ', '.join(data.keys())
        values = ', '.join(['%s'] * len(data))
        sql = """INSERT INTO {table}({keys}) VALUES ({values}) ON
                     DUPLICATE KEY UPDATE""".format(table='weibo',
                                                    keys=keys,
                                                    values=values)
        update = ','.join([" {key} = {key}".format(key=key) for key in data])
        sql += update
        try:
            self.cursor.execute(sql, tuple(data.values()))
            self.db.commit()
        except Exception:
            self.db.rollback()
        return item

    def close_spider(self, spider):
        try:
            self.db.close()
        except Exception:
            pass


class DuplicatesPipeline(object):
    def __init__(self):
        self.ids_seen = set()

    def process_item(self, item, spider):
        if item['weibo']['id'] in self.ids_seen:
            raise DropItem("过滤重复微博: %s" % item['weibo']['id'])
        else:
            self.ids_seen.add(item['weibo']['id'])
            return item
