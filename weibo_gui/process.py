# -*- coding: utf-8 -*-
"""爬虫子进程的启动、停止与输出解析"""
import os

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal

from weibo_gui import events, paths

# 请求停止后等待爬虫自行收尾的时间，超时则强制结束
STOP_TIMEOUT_MS = 15000


class CrawlProcess(QObject):
    event = Signal(dict)
    log = Signal(str)
    # 退出码；进程无法启动或崩溃时为 -1
    finished = Signal(int)

    def __init__(self, parent=None, command_factory=None):
        super().__init__(parent)
        self._command_factory = command_factory
        self._process = None
        self._buffer = b''
        self._settings_path = None
        self._stopping = False
        self._kill_timer = QTimer(self)
        self._kill_timer.setSingleShot(True)
        self._kill_timer.timeout.connect(self.kill)

    def is_running(self):
        return self._process is not None and self._process.state() != QProcess.NotRunning

    def start(self, settings_path):
        if self.is_running():
            raise RuntimeError('爬虫进程已在运行')
        self._settings_path = settings_path
        self._buffer = b''
        self._stopping = False
        if self._process is not None:
            self._process.deleteLater()

        process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert('PYTHONUNBUFFERED', '1')
        env.insert('PYTHONIOENCODING', 'utf-8')
        process.setProcessEnvironment(env)
        process.setWorkingDirectory(paths.PROJECT_DIR)
        process.setProcessChannelMode(QProcess.MergedChannels)
        process.readyReadStandardOutput.connect(self._read_output)
        process.finished.connect(self._on_finished)
        process.errorOccurred.connect(self._on_error)
        self._process = process

        program, arguments = (self._command_factory or paths.crawl_command)(settings_path)
        process.start(program, arguments)

    def stop(self):
        """请求爬虫收尾退出，超时后强制结束（幂等，重复调用不会重置超时计时器）"""
        if not self.is_running() or self._stopping:
            return
        self._stopping = True
        if os.name == 'nt':
            # 无控制台的 Windows 进程收不到关闭消息，直接结束
            self.kill()
            return
        # SIGTERM 与 Ctrl+C 一样会触发 Scrapy 的优雅关闭
        self._process.terminate()
        self._kill_timer.start(STOP_TIMEOUT_MS)

    def kill(self, wait_ms=0):
        if self.is_running():
            self._process.kill()
            if wait_ms:
                self._process.waitForFinished(wait_ms)

    def _read_output(self):
        self._buffer += bytes(self._process.readAllStandardOutput())
        *lines, self._buffer = self._buffer.split(b'\n')
        for raw in lines:
            self._handle_line(raw)

    def _handle_line(self, raw):
        line = raw.decode('utf-8', errors='replace').rstrip('\r')
        parsed = events.parse_line(line)
        if parsed is not None:
            self.event.emit(parsed)
        elif line.strip():
            self.log.emit(line)

    def _on_error(self, error):
        if error == QProcess.FailedToStart:
            self.log.emit(f'[错误] 无法启动爬虫进程: {self._process.errorString()}')
            self._cleanup()
            self.finished.emit(-1)

    def _on_finished(self, exit_code, exit_status):
        self._read_output()
        if self._buffer:
            self._handle_line(self._buffer)
            self._buffer = b''
        self._cleanup()
        self.finished.emit(exit_code if exit_status == QProcess.NormalExit else -1)

    def _cleanup(self):
        self._kill_timer.stop()
        self._stopping = False
        # 设置文件含 Cookie，用完即删
        if self._settings_path:
            try:
                os.remove(self._settings_path)
            except OSError:
                pass
            self._settings_path = None
