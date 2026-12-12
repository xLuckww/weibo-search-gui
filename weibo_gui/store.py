# -*- coding: utf-8 -*-
"""SQLite 结果库：微博结果、关键词命中、任务队列与运行记录。

爬虫子进程通过 ResultStorePipeline 写入微博与命中记录，GUI 进程读取结果并维护任务/运行记录。
数据库使用 WAL 模式，爬取过程中两个进程可以同时访问。
"""
import json
import os
import re
import sqlite3
from datetime import datetime

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS weibo (
    id TEXT PRIMARY KEY,
    bid TEXT,
    user_id TEXT,
    screen_name TEXT,
    text TEXT,
    article_url TEXT,
    location TEXT,
    at_users TEXT,
    topics TEXT,
    reposts_count INTEGER NOT NULL DEFAULT 0,
    comments_count INTEGER NOT NULL DEFAULT 0,
    attitudes_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT,
    source TEXT,
    pics TEXT,
    video_url TEXT,
    retweet_id TEXT,
    ip TEXT,
    user_authentication TEXT,
    vip_type TEXT,
    vip_level INTEGER,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_weibo_created_at ON weibo(created_at);
CREATE INDEX IF NOT EXISTS idx_weibo_attitudes ON weibo(attitudes_count);
CREATE INDEX IF NOT EXISTS idx_weibo_reposts ON weibo(reposts_count);
CREATE INDEX IF NOT EXISTS idx_weibo_comments ON weibo(comments_count);

CREATE TABLE IF NOT EXISTS keyword_hit (
    keyword TEXT NOT NULL,
    weibo_id TEXT NOT NULL,
    run_id INTEGER,
    PRIMARY KEY (keyword, weibo_id)
);
CREATE INDEX IF NOT EXISTS idx_keyword_hit_weibo ON keyword_hit(weibo_id);
CREATE INDEX IF NOT EXISTS idx_keyword_hit_run ON keyword_hit(run_id);

CREATE TABLE IF NOT EXISTS task (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    params TEXT NOT NULL,
    position INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS keyword_run (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL REFERENCES task(id) ON DELETE CASCADE,
    keyword TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    items INTEGER NOT NULL DEFAULT 0,
    started_at TEXT,
    finished_at TEXT,
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_keyword_run_task ON keyword_run(task_id);
"""

# 运行记录状态
PENDING, RUNNING, DONE, FAILED, SKIPPED, STOPPED = (
    'pending', 'running', 'done', 'failed', 'skipped', 'stopped')
UNFINISHED_STATUSES = (FAILED, SKIPPED, STOPPED)

WEIBO_FIELDS = [
    'id', 'bid', 'user_id', 'screen_name', 'text', 'article_url', 'location',
    'at_users', 'topics', 'reposts_count', 'comments_count', 'attitudes_count',
    'created_at', 'source', 'pics', 'video_url', 'retweet_id', 'ip',
    'user_authentication', 'vip_type', 'vip_level',
]
COUNT_FIELDS = ('reposts_count', 'comments_count', 'attitudes_count')
# 再次爬到同一条微博时需要刷新的字段
REFRESH_FIELDS = COUNT_FIELDS + ('ip', 'user_authentication', 'vip_type', 'vip_level')

SORT_COLUMNS = {
    'created_at': 'w.created_at',
    'attitudes': 'w.attitudes_count',
    'reposts': 'w.reposts_count',
    'comments': 'w.comments_count',
}

_COUNT_RE = re.compile(r'([\d.,]+)\s*(万|亿)?')


def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def parse_count(value):
    """把「1.2万」「100万+」「3,456」等互动数转换为整数，无法解析时为 0"""
    if isinstance(value, int):
        return value
    match = _COUNT_RE.search(str(value or ''))
    if not match:
        return 0
    try:
        number = float(match.group(1).replace(',', ''))
    except ValueError:
        return 0
    unit = {'万': 10000, '亿': 100000000}.get(match.group(2), 1)
    return int(round(number * unit))


def connect(path):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=10000')
    conn.executescript(SCHEMA)
    conn.execute(f'PRAGMA user_version={SCHEMA_VERSION}')
    return conn


class ResultFilter:
    """结果库筛选条件"""

    def __init__(self, keywords=None, text='', date_from='', date_to='',
                 min_attitudes=0, min_reposts=0, min_comments=0, authentication=''):
        self.keywords = list(keywords or [])
        self.text = text or ''
        self.date_from = date_from or ''
        self.date_to = date_to or ''
        self.min_attitudes = int(min_attitudes or 0)
        self.min_reposts = int(min_reposts or 0)
        self.min_comments = int(min_comments or 0)
        self.authentication = authentication or ''

    @classmethod
    def from_dict(cls, data):
        data = data or {}
        return cls(**{k: data.get(k) for k in (
            'keywords', 'text', 'date_from', 'date_to', 'min_attitudes',
            'min_reposts', 'min_comments', 'authentication')})

    def where(self):
        """返回 (WHERE 子句, 参数)，表别名 w 为 weibo"""
        clauses, params = [], []
        if self.keywords:
            marks = ','.join('?' * len(self.keywords))
            clauses.append(
                f'EXISTS (SELECT 1 FROM keyword_hit h WHERE h.weibo_id = w.id AND h.keyword IN ({marks}))')
            params += self.keywords
        text = self.text.strip()
        if text:
            pattern = '%' + text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
            clauses.append("(w.text LIKE ? ESCAPE '\\' OR w.screen_name LIKE ? ESCAPE '\\')")
            params += [pattern, pattern]
        if self.date_from:
            clauses.append('w.created_at >= ?')
            params.append(self.date_from)
        if self.date_to:
            # created_at 形如「2026-09-08 21:14」，结束日期当天全部包含
            clauses.append('w.created_at < ?')
            params.append(self.date_to + ' 99')
        for column, value in (('attitudes_count', self.min_attitudes),
                              ('reposts_count', self.min_reposts),
                              ('comments_count', self.min_comments)):
            if value > 0:
                clauses.append(f'w.{column} >= ?')
                params.append(value)
        if self.authentication:
            clauses.append('w.user_authentication = ?')
            params.append(self.authentication)
        return (' AND '.join(clauses) if clauses else '1=1'), params


class Store:
    def __init__(self, path):
        self.path = path
        self.conn = connect(path)

    def close(self):
        self.conn.close()

    # ── 爬虫写入 ──

    def upsert_weibo(self, weibo, keyword, run_id=None):
        """写入一条微博；已存在时刷新互动数据。返回是否为首次入库"""
        row = {field: weibo.get(field) for field in WEIBO_FIELDS}
        for field in COUNT_FIELDS:
            row[field] = parse_count(row[field])
        pics = row['pics']
        if isinstance(pics, (list, tuple)):
            row['pics'] = ','.join(pics)
        row['pics'] = row['pics'] or ''
        row['vip_level'] = parse_count(row['vip_level'])
        timestamp = now()
        row['first_seen'] = row['last_seen'] = timestamp

        columns = list(row)
        updates = ', '.join(f'{c} = excluded.{c}' for c in REFRESH_FIELDS + ('last_seen',))
        with self.conn:
            existed = self.conn.execute('SELECT 1 FROM weibo WHERE id = ?', (row['id'],)).fetchone()
            self.conn.execute(
                f'INSERT INTO weibo ({", ".join(columns)}) VALUES ({", ".join("?" * len(columns))}) '
                f'ON CONFLICT(id) DO UPDATE SET {updates}',
                [row[c] for c in columns])
            self.conn.execute(
                'INSERT OR IGNORE INTO keyword_hit (keyword, weibo_id, run_id) VALUES (?, ?, ?)',
                (keyword, row['id'], run_id))
        return existed is None

    # ── 结果查询 ──

    def keyword_counts(self):
        rows = self.conn.execute(
            'SELECT keyword, COUNT(*) AS count FROM keyword_hit GROUP BY keyword ORDER BY keyword')
        return [(r['keyword'], r['count']) for r in rows]

    def total_weibo_count(self):
        return self.conn.execute('SELECT COUNT(*) FROM weibo').fetchone()[0]

    def count_results(self, result_filter):
        where, params = result_filter.where()
        return self.conn.execute(f'SELECT COUNT(*) FROM weibo w WHERE {where}', params).fetchone()[0]

    def _build_results_sql(self, result_filter, sort='created_at', descending=True):
        where, params = result_filter.where()
        order = SORT_COLUMNS.get(sort, SORT_COLUMNS['created_at'])
        direction = 'DESC' if descending else 'ASC'
        keyword_scope = ''
        keyword_params = []
        if result_filter.keywords:
            keyword_scope = f' AND h.keyword IN ({",".join("?" * len(result_filter.keywords))})'
            keyword_params = list(result_filter.keywords)
        sql = (
            f'SELECT w.*, (SELECT group_concat(h.keyword, \',\') FROM keyword_hit h '
            f'WHERE h.weibo_id = w.id{keyword_scope}) AS keywords '
            f'FROM weibo w WHERE {where} ORDER BY {order} {direction}, w.id DESC')
        return sql, keyword_params + params

    def query_results(self, result_filter, sort='created_at', descending=True, limit=200, offset=0):
        sql, params = self._build_results_sql(result_filter, sort, descending)
        rows = self.conn.execute(sql + ' LIMIT ? OFFSET ?', params + [limit, offset])
        return [dict(r) for r in rows]

    def iter_results(self, result_filter, sort='created_at', descending=True, batch_size=2000):
        """流式遍历筛选结果：单次查询 + fetchmany，避免深分页 O(N^2) 与并发漂移"""
        sql, params = self._build_results_sql(result_filter, sort, descending)
        cursor = self.conn.execute(sql, params)
        try:
            while True:
                batch = cursor.fetchmany(batch_size)
                if not batch:
                    return
                for row in batch:
                    yield dict(row)
        finally:
            cursor.close()

    def delete_keyword_results(self, keywords):
        """删除指定关键词的命中记录，并清理无其他关键词引用的孤立微博"""
        keywords = [k for k in (keywords or []) if k]
        if not keywords:
            return 0
        marks = ','.join('?' * len(keywords))
        with self.conn:
            cursor = self.conn.execute(f'DELETE FROM keyword_hit WHERE keyword IN ({marks})', keywords)
            deleted_hits = cursor.rowcount
            self.conn.execute(
                'DELETE FROM weibo WHERE NOT EXISTS (SELECT 1 FROM keyword_hit h WHERE h.weibo_id = weibo.id)')
        return deleted_hits

    def clear_results(self):
        """清空全部已爬取结果（保留任务与运行历史）"""
        with self.conn:
            count = self.conn.execute('SELECT COUNT(*) FROM weibo').fetchone()[0]
            self.conn.execute('DELETE FROM keyword_hit')
            self.conn.execute('DELETE FROM weibo')
        return count

    # ── 任务与运行记录 ──

    def create_task(self, name, params):
        keywords = params['keywords']
        with self.conn:
            position = self.conn.execute('SELECT COALESCE(MAX(position), 0) + 1 FROM task').fetchone()[0]
            cursor = self.conn.execute(
                'INSERT INTO task (name, params, position, created_at) VALUES (?, ?, ?, ?)',
                (name, json.dumps(params, ensure_ascii=False), position, now()))
            task_id = cursor.lastrowid
            self.conn.executemany(
                'INSERT INTO keyword_run (task_id, keyword) VALUES (?, ?)',
                [(task_id, k) for k in keywords])
        return task_id

    def update_task(self, task_id, name, params):
        """仅允许修改尚未开始的任务（全部运行记录为 pending）"""
        if not self.is_task_editable(task_id):
            raise ValueError('任务已开始运行，不能修改，请复制为新任务')
        with self.conn:
            self.conn.execute('UPDATE task SET name = ?, params = ? WHERE id = ?',
                              (name, json.dumps(params, ensure_ascii=False), task_id))
            self.conn.execute('DELETE FROM keyword_run WHERE task_id = ?', (task_id,))
            self.conn.executemany(
                'INSERT INTO keyword_run (task_id, keyword) VALUES (?, ?)',
                [(task_id, k) for k in params['keywords']])

    def is_task_editable(self, task_id):
        row = self.conn.execute(
            "SELECT COUNT(*) AS total, SUM(status = 'pending') AS pending FROM keyword_run WHERE task_id = ?",
            (task_id,)).fetchone()
        return row['total'] > 0 and row['total'] == row['pending']

    def delete_task(self, task_id):
        """删除任务及运行记录，已爬取的结果保留"""
        with self.conn:
            if self.conn.execute("SELECT 1 FROM keyword_run WHERE task_id = ? AND status = 'running'",
                                 (task_id,)).fetchone():
                raise ValueError('任务正在运行，请先停止')
            self.conn.execute('DELETE FROM task WHERE id = ?', (task_id,))

    def get_task(self, task_id):
        row = self.conn.execute('SELECT * FROM task WHERE id = ?', (task_id,)).fetchone()
        if row is None:
            return None
        task = dict(row)
        task['params'] = json.loads(task['params'])
        return task

    def list_tasks(self):
        """返回全部任务及其运行统计，队列中的任务在前（按 position），历史任务在后（最近的在前）"""
        rows = self.conn.execute("""
            SELECT t.*,
                   COUNT(r.id) AS total,
                   SUM(r.status = 'pending') AS pending,
                   SUM(r.status = 'running') AS running,
                   SUM(r.status = 'done') AS done,
                   SUM(r.status IN ('failed', 'skipped', 'stopped')) AS unfinished,
                   COALESCE(SUM(r.items), 0) AS items,
                   MAX(r.finished_at) AS finished_at
            FROM task t LEFT JOIN keyword_run r ON r.task_id = t.id
            GROUP BY t.id
        """)
        tasks = []
        for row in rows:
            task = dict(row)
            task['params'] = json.loads(task['params'])
            for key in ('pending', 'running', 'done', 'unfinished'):
                task[key] = task[key] or 0
            task['in_queue'] = bool(task['pending'] or task['running'])
            task['status'] = task_status(task)
            tasks.append(task)
        queue = sorted((t for t in tasks if t['in_queue']), key=lambda t: t['position'])
        history = sorted((t for t in tasks if not t['in_queue']),
                         key=lambda t: (t['finished_at'] or t['created_at']), reverse=True)
        return queue + history

    def move_task(self, task_id, offset):
        """在队列中上移（offset=-1）或下移（offset=1），禁止移动运行中任务或越过运行中任务"""
        queue = [t for t in self.list_tasks() if t['in_queue']]
        queue_ids = [t['id'] for t in queue]
        if task_id not in queue_ids:
            return
        index = queue_ids.index(task_id)
        target = index + offset
        if not 0 <= target < len(queue_ids):
            return
        if queue[index]['running'] or queue[target]['running']:
            return
        queue_ids[index], queue_ids[target] = queue_ids[target], queue_ids[index]
        with self.conn:
            for position, tid in enumerate(queue_ids, start=1):
                self.conn.execute('UPDATE task SET position = ? WHERE id = ?', (position, tid))

    def requeue_task(self, task_id):
        """把任务中失败/跳过/停止的关键词重新加入队列，并排到队尾"""
        with self.conn:
            position = self.conn.execute('SELECT COALESCE(MAX(position), 0) + 1 FROM task').fetchone()[0]
            cursor = self.conn.execute(
                f"UPDATE keyword_run SET status = 'pending', items = 0, started_at = NULL, "
                f"finished_at = NULL, error = NULL WHERE task_id = ? AND status IN "
                f"({','.join('?' * len(UNFINISHED_STATUSES))})",
                (task_id, *UNFINISHED_STATUSES))
            if cursor.rowcount:
                self.conn.execute('UPDATE task SET position = ? WHERE id = ?', (position, task_id))
        return cursor.rowcount

    def runs_for_task(self, task_id):
        rows = self.conn.execute('SELECT * FROM keyword_run WHERE task_id = ? ORDER BY id', (task_id,))
        return [dict(r) for r in rows]

    def next_pending_run(self):
        row = self.conn.execute("""
            SELECT r.* FROM keyword_run r JOIN task t ON t.id = r.task_id
            WHERE r.status = 'pending' ORDER BY t.position, r.id LIMIT 1
        """).fetchone()
        return dict(row) if row else None

    def start_run(self, run_id):
        with self.conn:
            self.conn.execute(
                "UPDATE keyword_run SET status = 'running', items = 0, started_at = ?, "
                "finished_at = NULL, error = NULL WHERE id = ?", (now(), run_id))

    def finish_run(self, run_id, status, items, error=None):
        with self.conn:
            self.conn.execute(
                'UPDATE keyword_run SET status = ?, items = ?, finished_at = ?, error = ? WHERE id = ?',
                (status, items, now(), error, run_id))

    def recover_interrupted_runs(self):
        """程序上次退出时仍在运行的记录标记为已停止，并回填实际已写入的条数"""
        with self.conn:
            cursor = self.conn.execute(
                "UPDATE keyword_run SET status = 'stopped', "
                "items = (SELECT COUNT(*) FROM keyword_hit WHERE run_id = keyword_run.id), "
                "finished_at = ?, "
                "error = COALESCE(error, '程序退出时任务仍在运行') WHERE status = 'running'", (now(),))
        return cursor.rowcount


def task_status(task):
    """根据运行统计得出任务状态：running / waiting / done / partial"""
    if task['running']:
        return 'running'
    if task['pending']:
        return 'waiting'
    if task['unfinished']:
        return 'partial'
    return 'done'
