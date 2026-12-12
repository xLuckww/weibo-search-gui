# -*- coding: utf-8 -*-
"""任务队列调度：按任务顺序逐个关键词启动爬虫子进程"""
import json
import os
import tempfile
import time
from collections import deque

from PySide6.QtCore import QObject, Signal

from weibo_gui import crawl_settings, store as store_module
from weibo_gui.process import CrawlProcess

IDLE, RUNNING, PAUSING, SKIPPING, STOPPING = 'idle', 'running', 'pausing', 'skipping', 'stopping'
# 失败时保存到运行记录中的日志行数
ERROR_LOG_LINES = 40
RATE_WINDOW_SECONDS = 60


class QueueRunner(QObject):
    stateChanged = Signal(str)
    # 开始运行某个关键词：(run, task)
    runStarted = Signal(dict, dict)
    # 关键词运行结束：(run_id, 状态)
    runFinished = Signal(int, str)
    itemReceived = Signal(dict)
    log = Signal(str)
    cookieInvalid = Signal()
    launchError = Signal(str)
    # 统计数字变化（条数等）
    statsChanged = Signal()

    def __init__(self, store, settings_provider, db_path, parent=None, process=None):
        super().__init__(parent)
        self.store = store
        self._settings_provider = settings_provider
        self._db_path = db_path
        self.process = process or CrawlProcess(self)
        self.process.event.connect(self._on_event)
        self.process.log.connect(self._on_log)
        self.process.finished.connect(self._on_finished)

        self.state = IDLE
        self.current_run = None
        self.current_task = None
        self.session_items = 0
        self.session_started = None
        self._run_items = 0
        self._recent_logs = deque(maxlen=ERROR_LOG_LINES)
        self._item_times = deque()
        self._run_ended_by = None  # None | 'skip' | 'stop'
        self._resume_state_after_skip = RUNNING
        self._cookie_invalid = False
        self._got_finished_event = False
        self._finished_ok = False
        self._finished_error = None

    # ── 控制 ──

    def start(self):
        if self.state == PAUSING:
            # 暂停尚未生效时再次开始，等同于取消暂停
            self._set_state(RUNNING)
            return
        if self.state != IDLE:
            return
        if self.store.next_pending_run() is None:
            self.log.emit('[系统] 队列中没有待运行的关键词')
            return
        self.session_items = 0
        self.session_started = time.monotonic()
        self._item_times.clear()
        self._set_state(RUNNING)
        self._launch_next()

    def pause(self):
        """当前关键词完成后暂停"""
        if self.state == RUNNING:
            self._set_state(PAUSING)

    def stop(self):
        """停止当前关键词并结束队列"""
        if self.state in (RUNNING, PAUSING, SKIPPING):
            self._run_ended_by = 'stop'
            self._set_state(STOPPING)
            self.process.stop()

    def skip(self):
        """结束当前关键词，继续下一个"""
        if self.state in (RUNNING, PAUSING) and self.process.is_running():
            self._resume_state_after_skip = self.state
            self._run_ended_by = 'skip'
            self._set_state(SKIPPING)
            self.process.stop()

    def shutdown(self):
        """程序退出时立即结束子进程"""
        if self.process.is_running():
            self._run_ended_by = 'stop'
            self._set_state(STOPPING)
            self.process.kill(wait_ms=3000)

    def is_task_running(self, task_id):
        return self.current_task is not None and self.current_task['id'] == task_id

    # ── 统计 ──

    def rate_per_minute(self):
        cutoff = time.monotonic() - RATE_WINDOW_SECONDS
        while self._item_times and self._item_times[0] < cutoff:
            self._item_times.popleft()
        return len(self._item_times)

    def elapsed_seconds(self):
        if self.session_started is None:
            return 0
        return int(time.monotonic() - self.session_started)

    # ── 内部 ──

    def _set_state(self, state):
        if state != self.state:
            self.state = state
            self.stateChanged.emit(state)

    def _launch_next(self):
        run = self.store.next_pending_run()
        if run is None:
            self._finish_session('[系统] 队列已全部完成')
            return
        task = self.store.get_task(run['task_id'])
        settings = crawl_settings.build(self._settings_provider(), task['params'],
                                        run['keyword'], run['id'], self._db_path)
        settings_path = None
        try:
            fd, settings_path = tempfile.mkstemp(prefix='weibo_search_', suffix='.json')
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False)
            os.makedirs(settings['SAVE_DIR'], exist_ok=True)
        except OSError as e:
            if settings_path:
                try:
                    os.remove(settings_path)
                except OSError:
                    pass
            msg = f'无法准备运行环境：{e}'
            self.log.emit(f'[错误] {msg}')
            self.launchError.emit(msg)
            self._finish_session()
            return

        self.current_run, self.current_task = run, task
        self._run_items = 0
        self._recent_logs.clear()
        self._run_ended_by = None
        self._cookie_invalid = False
        self._got_finished_event = False
        self._finished_ok = False
        self._finished_error = None
        self.store.start_run(run['id'])
        self.log.emit(f'[系统] 开始爬取「{run["keyword"]}」（任务：{task["name"]}）')
        self.runStarted.emit(run, task)
        self.process.start(settings_path)

    def _on_event(self, event):
        kind = event.get('type')
        if kind == 'item':
            self._run_items += 1
            self.session_items += 1
            self._item_times.append(time.monotonic())
            self.itemReceived.emit(event)
            self.statsChanged.emit()
        elif kind == 'cookie_invalid':
            self._cookie_invalid = True
        elif kind == 'finished':
            self._got_finished_event = True
            if 'ok' in event:
                self._finished_ok = bool(event['ok'])
            else:
                reason = event.get('reason', 'finished')
                self._finished_ok = reason in ('finished', 'closespider_itemcount', 'limit_reached')
            self._finished_error = event.get('error')

    def _on_log(self, line):
        self._recent_logs.append(line)
        self.log.emit(line)

    def _on_finished(self, exit_code):
        run = self.current_run
        if run is None:
            return
        status, error = self._run_outcome(exit_code)
        self.store.finish_run(run['id'], status, self._run_items, error)
        self.log.emit(f'[系统] 「{run["keyword"]}」{STATUS_LOG_TEXT[status]}，共 {self._run_items} 条')
        self.current_run = None
        self.runFinished.emit(run['id'], status)
        self.statsChanged.emit()

        if self._cookie_invalid:
            self.cookieInvalid.emit()
            self._finish_session('[系统] Cookie 已失效，队列已暂停，请在设置中更新 Cookie 后重新开始')
        elif self.state == STOPPING:
            self._finish_session('[系统] 队列已停止')
        elif self.state == PAUSING:
            self._finish_session('[系统] 队列已暂停')
        elif self.state == SKIPPING:
            if self._resume_state_after_skip == PAUSING:
                self._finish_session('[系统] 队列已暂停')
            else:
                self._set_state(RUNNING)
                self._launch_next()
        else:
            self._launch_next()

    def _run_outcome(self, exit_code):
        if self._cookie_invalid:
            return store_module.FAILED, 'Cookie 无效或已过期'
        if self._run_ended_by == 'skip':
            return store_module.SKIPPED, None
        if self._run_ended_by == 'stop':
            return store_module.STOPPED, None
        if exit_code == 0 and self._got_finished_event and self._finished_ok:
            return store_module.DONE, None
        error_parts = []
        if self._finished_error:
            error_parts.append(str(self._finished_error))
        if self._recent_logs:
            error_parts.append('\n'.join(self._recent_logs))
        return store_module.FAILED, '\n'.join(error_parts) or f'爬虫进程异常退出（退出码 {exit_code}）'

    def _finish_session(self, message=None):
        self.current_task = None
        if message:
            self.log.emit(message)
        self._set_state(IDLE)


STATUS_LOG_TEXT = {
    store_module.DONE: '已完成',
    store_module.FAILED: '失败',
    store_module.SKIPPED: '已跳过',
    store_module.STOPPED: '已停止',
}
