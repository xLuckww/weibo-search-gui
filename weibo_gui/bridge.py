# -*- coding: utf-8 -*-
"""QML 调用 Python 的接口（在 QML 中为 backend）"""
import os
import threading
from datetime import date

import requests
from PySide6.QtCore import QObject, Property, QTimer, QUrl, Qt, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication

from weibo.utils import util
from weibo_gui import config, crawl_settings, exporter, paths
from weibo_gui import store as store_module
from weibo_gui.models import DictListModel, ResultsModel
from weibo_gui.store import ResultFilter, Store
from weibo_gui.task_queue import IDLE, QueueRunner

LIVE_RESULT_LIMIT = 300
LOG_LIMIT = 3000
HISTORY_PAGE_SIZE = 50
COOKIE_CHECK_URL = 'https://s.weibo.com/weibo?q=%E5%BE%AE%E5%8D%9A'

TASK_KEYS = ['taskId', 'name', 'status', 'total', 'done', 'pending', 'unfinished', 'items',
             'dateRange', 'keywordsText', 'editable', 'running', 'finishedAt']
RUN_KEYS = ['id', 'keyword', 'status', 'items', 'error']
LIVE_KEYS = ['id', 'screen_name', 'text', 'created_at', 'attitudes']
KEYWORD_KEYS = ['keyword', 'count']


class Backend(QObject):
    queueStateChanged = Signal()
    currentChanged = Signal()
    statsChanged = Signal()
    tasksChanged = Signal()
    resultsChanged = Signal()
    settingsChanged = Signal()
    exportRunningChanged = Signal()
    # 需要提示用户的消息：(级别 info/success/error, 文本)
    notify = Signal(str, str)
    cookieInvalid = Signal()
    runFailed = Signal()
    cookieCheckFinished = Signal(bool, str)
    # 子线程任务完成后回到主线程处理
    _exportDone = Signal(bool, str)

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        self.settings = config.load()

        self._queue_model = DictListModel(TASK_KEYS, self)
        self._history_model = DictListModel(TASK_KEYS, self)
        self._runs_model = DictListModel(RUN_KEYS, self)
        self._live_model = DictListModel(LIVE_KEYS, self)
        self._log_model = DictListModel(['line'], self)
        self._keyword_model = DictListModel(KEYWORD_KEYS, self)
        self._results_model = ResultsModel(store, self)
        self._runs_task_name = ''
        self._export_running = False
        self._weibo_total = 0
        self._history_limit = HISTORY_PAGE_SIZE
        self._history_total = 0

        self.runner = QueueRunner(store, lambda: self.settings, store.path, self)
        self.runner.stateChanged.connect(self._on_state_changed)
        self.runner.runStarted.connect(self._on_run_started)
        self.runner.runFinished.connect(self._on_run_finished)
        self.runner.itemReceived.connect(self._on_item)
        self.runner.log.connect(lambda line: self._log_model.append({'line': line}, LOG_LIMIT))
        self.runner.statsChanged.connect(self.statsChanged)
        self.runner.cookieInvalid.connect(self.cookieInvalid)
        self.runner.launchError.connect(self._on_launch_error)
        self._exportDone.connect(self._on_export_done)

        # 运行中每秒刷新用时、速度
        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self.statsChanged)

        self._apply_appearance()
        self._refresh_tasks()
        self._show_latest_task_runs()
        self.refreshResults()

    # ── 模型 ──

    def _model_property(name):
        return Property(QObject, lambda self: getattr(self, name), constant=True)

    queueModel = _model_property('_queue_model')
    historyModel = _model_property('_history_model')
    runsModel = _model_property('_runs_model')
    liveModel = _model_property('_live_model')
    logModel = _model_property('_log_model')
    keywordModel = _model_property('_keyword_model')
    resultsModel = _model_property('_results_model')

    # ── 队列状态与统计 ──

    queueState = Property(str, lambda self: self.runner.state, notify=queueStateChanged)
    currentTaskName = Property(str, lambda self: self._runs_task_name, notify=currentChanged)

    def _current_keyword(self):
        return self.runner.current_run['keyword'] if self.runner.current_run else ''

    currentKeyword = Property(str, _current_keyword, notify=currentChanged)

    def _keyword_position(self):
        items = self._runs_model.items()
        finished = sum(1 for r in items if r['status'] not in (store_module.PENDING, store_module.RUNNING))
        running = any(r['status'] == store_module.RUNNING for r in items)
        return finished + (1 if running else 0)

    keywordIndex = Property(int, _keyword_position, notify=currentChanged)
    keywordTotal = Property(int, lambda self: self._runs_model.count, notify=currentChanged)
    sessionItems = Property(int, lambda self: self.runner.session_items, notify=statsChanged)
    ratePerMinute = Property(int, lambda self: self.runner.rate_per_minute(), notify=statsChanged)

    def _elapsed_text(self):
        seconds = self.runner.elapsed_seconds()
        hours, rest = divmod(seconds, 3600)
        return f'{hours}:{rest // 60:02d}:{rest % 60:02d}' if hours else f'{rest // 60:02d}:{rest % 60:02d}'

    elapsedText = Property(str, _elapsed_text, notify=statsChanged)
    queueTaskCount = Property(int, lambda self: self._queue_model.count, notify=tasksChanged)
    historyTotal = Property(int, lambda self: self._history_total, notify=tasksChanged)
    hasMoreHistory = Property(bool, lambda self: self._history_total > self._history_model.count, notify=tasksChanged)

    def _last_task(self):
        history = self._history_model.items()
        return dict(history[0]) if history else {}

    lastTask = Property('QVariantMap', _last_task, notify=tasksChanged)

    # ── 结果库 ──

    resultTotal = Property(int, lambda self: self._results_model.total, notify=resultsChanged)
    weiboTotal = Property(int, lambda self: self._weibo_total, notify=resultsChanged)
    exportRunning = Property(bool, lambda self: self._export_running, notify=exportRunningChanged)

    # ── 设置 ──

    cookie = Property(str, lambda self: self.settings['cookie'], notify=settingsChanged)
    saveDirSetting = Property(str, lambda self: self.settings['save_dir'], notify=settingsChanged)
    resultDir = Property(str, lambda self: os.path.join(config.save_dir(self.settings), '结果文件'),
                         notify=settingsChanged)
    downloadDelay = Property(int, lambda self: int(self.settings['download_delay']), notify=settingsChanged)
    furtherThreshold = Property(int, lambda self: int(self.settings['further_threshold']), notify=settingsChanged)
    fetchIp = Property(bool, lambda self: bool(self.settings.get('fetch_ip', True)), notify=settingsChanged)
    appearance = Property(str, lambda self: self.settings['appearance'], notify=settingsChanged)
    defaultSaveDir = Property(str, lambda self: paths.DEFAULT_SAVE_DIR, constant=True)
    dbPath = Property(str, lambda self: self.store.path, constant=True)
    weiboTypes = Property('QVariantList', lambda self: crawl_settings.WEIBO_TYPES, constant=True)
    containTypes = Property('QVariantList', lambda self: crawl_settings.CONTAIN_TYPES, constant=True)
    provinces = Property('QVariantList', lambda self: crawl_settings.PROVINCES, constant=True)

    @Slot(str, 'QVariant')
    def setSetting(self, key, value):
        if key not in config.DEFAULTS:
            return
        if key in ('download_delay', 'further_threshold'):
            value = int(value)
        elif key == 'fetch_ip':
            value = bool(value)
        if self.settings.get(key) == value:
            return
        self.settings[key] = value
        self._save_settings()
        if key == 'appearance':
            self._apply_appearance()
        if key == 'save_dir':
            self.refreshResults()
        self.settingsChanged.emit()

    @Slot()
    def checkCookie(self):
        cookie = self.settings['cookie'].strip()
        if not cookie:
            self.cookieCheckFinished.emit(False, '请先填写 Cookie')
            return

        def worker():
            try:
                response = requests.get(COOKIE_CHECK_URL, headers={'cookie': cookie}, timeout=15)
            except requests.RequestException as e:
                self.cookieCheckFinished.emit(False, f'网络请求失败：{e}')
                return
            if 'passport.weibo.com' in response.url:
                self.cookieCheckFinished.emit(False, 'Cookie 无效或已过期，请重新获取')
            elif 'card-wrap' in response.text or 'card-no-result' in response.text:
                self.cookieCheckFinished.emit(True, 'Cookie 有效')
            else:
                self.cookieCheckFinished.emit(False, f'无法确认 Cookie 状态（HTTP {response.status_code}），可以直接尝试运行')

        threading.Thread(target=worker, daemon=True).start()

    # ── 任务 ──

    @Slot(result='QVariantMap')
    def newTaskDraft(self):
        """新建任务时的预填内容：沿用上次的筛选参数，关键词与日期重置"""
        params = crawl_settings.default_task_params()
        last = self.settings.get('last_task') or {}
        for key in ('weibo_type', 'contain_type', 'regions', 'limit', 'download_images', 'download_videos'):
            if key in last:
                params[key] = last[key]
        return {'id': 0, 'name': '', 'params': params, 'editable': True}

    @Slot(int, bool, result='QVariantMap')
    def taskDraft(self, task_id, as_copy):
        """编辑或复制已有任务时的预填内容"""
        task = self.store.get_task(task_id)
        if task is None:
            return self.newTaskDraft()
        if as_copy:
            return {'id': 0, 'name': task['name'], 'params': task['params'], 'editable': True}
        return {'id': task_id, 'name': task['name'], 'params': task['params'],
                'editable': self.store.is_task_editable(task_id)}

    @Slot(int, str, 'QVariantMap', bool, result=str)
    def saveTask(self, task_id, name, raw_params, start_now):
        """保存任务，成功返回空字符串，失败返回错误信息"""
        try:
            params = crawl_settings.normalize_task_params(raw_params)
        except ValueError as e:
            return str(e)
        name = name.strip() or crawl_settings.default_task_name(params['keywords'])
        is_edit = bool(task_id)
        try:
            if task_id:
                self.store.update_task(task_id, name, params)
            else:
                task_id = self.store.create_task(name, params)
        except ValueError as e:
            return str(e)

        self.settings['last_task'] = {k: v for k, v in params.items() if k != 'keywords'}
        self._save_settings()
        self._refresh_tasks()
        if self.runner.state == IDLE:
            self._show_task_runs(task_id)
        if start_now:
            if not self.settings['cookie'].strip():
                self.notify.emit('error', '任务已加入队列。请先在设置中填写 Cookie 再开始')
            else:
                self.startQueue()
                self.notify.emit('success', '任务已加入队列并开始运行')
        else:
            self.notify.emit('success', '任务已保存' if is_edit else '任务已加入队列')
        return ''

    @Slot(int, result=str)
    def deleteTask(self, task_id):
        try:
            self.store.delete_task(task_id)
        except ValueError as e:
            return str(e)
        self._refresh_tasks()
        if self.runner.state == IDLE:
            self._show_latest_task_runs()
        return ''

    @Slot(int, int)
    def moveTask(self, task_id, offset):
        self.store.move_task(task_id, offset)
        self._refresh_tasks()

    @Slot(int)
    def requeueTask(self, task_id):
        count = self.store.requeue_task(task_id)
        self._refresh_tasks()
        if self.runner.state == IDLE:
            self._show_latest_task_runs()
        self.notify.emit('info', f'已将 {count} 个关键词重新加入队列' if count else '没有需要重跑的关键词')

    @Slot()
    def showMoreHistory(self):
        self._history_limit += HISTORY_PAGE_SIZE
        self._refresh_tasks()

    @Slot(int, result='QVariantList')
    def taskRuns(self, task_id):
        return [{k: r[k] for k in RUN_KEYS} for r in self.store.runs_for_task(task_id)]

    # ── 队列控制 ──

    @Slot()
    def startQueue(self):
        if not self.settings['cookie'].strip():
            self.notify.emit('error', '请先在设置中填写 Cookie')
            return
        if self.runner.state == IDLE:
            self._live_model.clear()
        self.runner.start()

    @Slot()
    def pauseQueue(self):
        self.runner.pause()

    @Slot()
    def stopQueue(self):
        self.runner.stop()

    @Slot()
    def skipKeyword(self):
        self.runner.skip()

    @Slot()
    def shutdown(self):
        self.runner.shutdown()

    # ── 结果库 ──

    def _refresh_result_summary(self):
        self._keyword_model.set_items([{'keyword': k, 'count': c} for k, c in self.store.keyword_counts()])
        self._weibo_total = self.store.total_weibo_count()

    @Slot()
    def refreshResults(self):
        self._refresh_result_summary()
        self._results_model.reload()
        self.resultsChanged.emit()

    @Slot('QVariantMap', str, bool)
    def refreshAndQueryResults(self, filter_data, sort, descending):
        self._refresh_result_summary()
        self._results_model.reload(ResultFilter.from_dict(filter_data), sort, descending)
        self.resultsChanged.emit()

    @Slot('QVariantMap', str, bool)
    def queryResults(self, filter_data, sort, descending):
        self._results_model.reload(ResultFilter.from_dict(filter_data), sort, descending)
        self.resultsChanged.emit()

    @Slot('QVariantList', str, result=QUrl)
    def defaultExportUrl(self, selected_keywords, fmt):
        keywords = list(selected_keywords or [])
        base_name = keywords[0] if len(keywords) == 1 else '微博结果'
        safe_name = util.sanitize_filename(base_name, default='微博结果')
        suffix = '.xlsx' if fmt == 'xlsx' else '.csv'
        res_dir = os.path.join(config.save_dir(self.settings), '结果文件')
        export_dir = res_dir if os.path.isdir(res_dir) else config.save_dir(self.settings)
        return QUrl.fromLocalFile(os.path.join(export_dir, safe_name + suffix))

    @Slot('QVariantList')
    def deleteKeywordResults(self, keywords):
        deleted = self.store.delete_keyword_results(list(keywords or []))
        self.refreshResults()
        self.notify.emit('success', f'已删除 {deleted} 条关键词命中记录' if deleted else '没有可删除的结果')

    @Slot()
    def clearResults(self):
        deleted = self.store.clear_results()
        self.refreshResults()
        self.notify.emit('success', f'已清空结果库（共 {deleted} 条微博）' if deleted else '结果库已经是空的')

    @Slot(QUrl, str)
    def exportResults(self, file_url, fmt):
        """fmt 为 csv 或 xlsx"""
        if self._export_running:
            return
        path = file_url.toLocalFile()
        suffix = '.xlsx' if fmt == 'xlsx' else '.csv'
        if not path.lower().endswith(suffix):
            path += suffix
        result_filter = self._results_model.filter
        sort, descending = self._results_model.sort
        self._export_running = True
        self.exportRunningChanged.emit()

        def worker():
            # sqlite 连接不能跨线程使用，导出线程单独打开
            export_store = Store(self.store.path)
            try:
                count = exporter.export(export_store, result_filter, path, sort, descending)
                self._exportDone.emit(True, f'已导出 {count} 条到 {os.path.basename(path)}')
            except Exception as e:
                self._exportDone.emit(False, f'导出失败：{e}')
            finally:
                export_store.close()

        threading.Thread(target=worker, daemon=True).start()

    # ── 其他 ──

    @Slot(QUrl, result='QVariantMap')
    def readKeywordFile(self, file_url):
        path = file_url.toLocalFile()
        try:
            with open(path, 'r', encoding='utf-8-sig') as f:
                keywords = [line.strip() for line in f.read().splitlines() if line.strip()]
        except UnicodeDecodeError:
            return {'ok': False, 'error': '关键词文件应为 UTF-8 编码'}
        except OSError as e:
            return {'ok': False, 'error': f'无法读取文件：{e}'}
        if not keywords:
            return {'ok': False, 'error': '文件中没有关键词'}
        return {'ok': True, 'keywords': keywords}

    @Slot(str)
    def copyText(self, text):
        QGuiApplication.clipboard().setText(text)
        self.notify.emit('success', '已复制')

    @Slot(str)
    def openUrl(self, url):
        QDesktopServices.openUrl(QUrl(url))

    @Slot(str)
    def openFolder(self, path):
        try:
            os.makedirs(path, exist_ok=True)
        except OSError as e:
            self.notify.emit('error', f'无法打开目录：{e}')
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    @Slot(result=str)
    def today(self):
        return date.today().isoformat()

    # ── 内部 ──

    def _save_settings(self):
        try:
            config.save(self.settings)
        except OSError as e:
            self.notify.emit('error', f'设置保存失败：{e}')

    def _apply_appearance(self):
        scheme = {
            'light': Qt.ColorScheme.Light,
            'dark': Qt.ColorScheme.Dark,
        }.get(self.settings['appearance'], Qt.ColorScheme.Unknown)
        QGuiApplication.styleHints().setColorScheme(scheme)

    def _refresh_tasks(self):
        queue, history = [], []
        for task in self.store.list_tasks():
            params = task['params']
            item = {
                'taskId': task['id'], 'name': task['name'], 'status': task['status'],
                'total': task['total'], 'done': task['done'], 'pending': task['pending'],
                'unfinished': task['unfinished'], 'items': task['items'],
                'dateRange': f'{params.get("start_date", "")} ~ {params.get("end_date", "")}',
                'keywordsText': '、'.join(params.get('keywords', [])),
                'editable': task['pending'] == task['total'] and task['total'] > 0,
                'running': self.runner.is_task_running(task['id']),
                'finishedAt': (task['finished_at'] or '')[:16],
            }
            (queue if task['in_queue'] else history).append(item)
        self._history_total = len(history)
        self._queue_model.sync_items(queue, 'taskId')
        self._history_model.sync_items(history[:self._history_limit], 'taskId')
        self.tasksChanged.emit()

    def _show_task_runs(self, task_id):
        task = self.store.get_task(task_id)
        self._runs_task_name = task['name'] if task else ''
        self._runs_model.set_items(self.taskRuns(task_id) if task else [])
        self.currentChanged.emit()

    def _show_latest_task_runs(self):
        tasks = self.store.list_tasks()
        if tasks:
            # 有排队任务时显示队首，否则显示最近完成的任务
            self._show_task_runs(tasks[0]['id'])
        else:
            self._runs_task_name = ''
            self._runs_model.set_items([])
            self.currentChanged.emit()

    def _on_launch_error(self, message):
        self.notify.emit('error', message)
        self.runFailed.emit()

    def _on_state_changed(self, state):
        if state == IDLE:
            self._clock.stop()
            self.refreshResults()
        else:
            self._clock.start()
        self._refresh_tasks()
        self.queueStateChanged.emit()
        self.statsChanged.emit()

    def _on_run_started(self, run, task):
        self._show_task_runs(task['id'])
        self._refresh_tasks()

    def _on_run_finished(self, run_id, status):
        # runFinished 发出时 current_task 仍指向刚结束的关键词所属任务
        if self.runner.current_task:
            self._show_task_runs(self.runner.current_task['id'])
        self._refresh_tasks()
        if status == store_module.FAILED:
            self.runFailed.emit()

    def _on_item(self, event):
        self._live_model.prepend({k: event.get(k, '') for k in LIVE_KEYS}, LIVE_RESULT_LIMIT)
        current = self.runner.current_run
        if current:
            for row, run in enumerate(self._runs_model.items()):
                if run['id'] == current['id']:
                    self._runs_model.update_row(row, {'items': run['items'] + 1, 'status': store_module.RUNNING})
                    break

    def _on_export_done(self, ok, message):
        self._export_running = False
        self.exportRunningChanged.emit()
        self.notify.emit('success' if ok else 'error', message)
