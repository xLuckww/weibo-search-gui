# -*- coding: utf-8 -*-
"""暴露给 QML 的列表模型"""
from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt, Property, Signal, Slot

from weibo_gui.store import ResultFilter


class DictListModel(QAbstractListModel):
    """以 dict 列表为数据的通用模型，dict 的键即 QML 中的角色名"""
    countChanged = Signal()

    def __init__(self, keys, parent=None):
        super().__init__(parent)
        self._keys = list(keys)
        self._roles = {Qt.UserRole + i: QByteArray(k.encode()) for i, k in enumerate(self._keys)}
        self._items = []

    def roleNames(self):
        return self._roles

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._items)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._items):
            return None
        key = self._roles.get(role)
        if key is None:
            return None
        return self._items[index.row()].get(bytes(key).decode())

    def _get_count(self):
        return len(self._items)

    count = Property(int, _get_count, notify=countChanged)

    def items(self):
        return self._items

    @Slot(int, result='QVariantMap')
    def get(self, row):
        return dict(self._items[row]) if 0 <= row < len(self._items) else {}

    def set_items(self, items):
        self.beginResetModel()
        self._items = [dict(item) for item in items]
        self.endResetModel()
        self.countChanged.emit()

    def sync_items(self, items, key_field):
        """当主键顺序未变化时就地增量更新，避免触发 beginResetModel 破坏 UI 局部状态"""
        new_items = [dict(item) for item in items]
        if (len(new_items) == len(self._items)
                and all(a.get(key_field) == b.get(key_field) for a, b in zip(new_items, self._items))):
            for row, (old, new) in enumerate(zip(self._items, new_items)):
                if old != new:
                    self._items[row] = new
                    index = self.index(row)
                    self.dataChanged.emit(index, index)
            return
        self.set_items(new_items)

    def prepend(self, item, limit=None):
        self.beginInsertRows(QModelIndex(), 0, 0)
        self._items.insert(0, dict(item))
        self.endInsertRows()
        if limit is not None and len(self._items) > limit:
            self.beginRemoveRows(QModelIndex(), limit, len(self._items) - 1)
            del self._items[limit:]
            self.endRemoveRows()
        self.countChanged.emit()

    def append(self, item, limit=None):
        if limit is not None and len(self._items) >= limit:
            overflow = len(self._items) - limit + 1
            self.beginRemoveRows(QModelIndex(), 0, overflow - 1)
            del self._items[:overflow]
            self.endRemoveRows()
        row = len(self._items)
        self.beginInsertRows(QModelIndex(), row, row)
        self._items.append(dict(item))
        self.endInsertRows()
        self.countChanged.emit()

    def update_row(self, row, changes):
        self._items[row].update(changes)
        index = self.index(row)
        self.dataChanged.emit(index, index)

    @Slot()
    def clear(self):
        self.set_items([])


RESULT_KEYS = [
    'id', 'bid', 'user_id', 'screen_name', 'text', 'article_url', 'location', 'at_users', 'topics',
    'reposts_count', 'comments_count', 'attitudes_count', 'created_at', 'source', 'pics',
    'video_url', 'retweet_id', 'ip', 'user_authentication', 'vip_type', 'vip_level', 'keywords',
]


class ResultsModel(DictListModel):
    """结果库表格：按筛选条件分页加载，滚动到底部时自动加载下一页"""
    PAGE_SIZE = 200

    def __init__(self, store, parent=None):
        super().__init__(RESULT_KEYS, parent)
        self._store = store
        self._filter = ResultFilter()
        self._sort = 'created_at'
        self._descending = True
        self._total = 0

    @property
    def filter(self):
        return self._filter

    @property
    def sort(self):
        return self._sort, self._descending

    @property
    def total(self):
        return self._total

    def reload(self, result_filter=None, sort=None, descending=None):
        if result_filter is not None:
            self._filter = result_filter
        if sort is not None:
            self._sort = sort
        if descending is not None:
            self._descending = descending
        self._total = self._store.count_results(self._filter)
        self.set_items(self._fetch(0))

    def canFetchMore(self, parent=QModelIndex()):
        return not parent.isValid() and len(self._items) < self._total

    def fetchMore(self, parent=QModelIndex()):
        rows = self._fetch(len(self._items))
        if not rows:
            self._total = len(self._items)
            return
        start = len(self._items)
        self.beginInsertRows(QModelIndex(), start, start + len(rows) - 1)
        self._items.extend(rows)
        self.endInsertRows()
        self.countChanged.emit()

    def _fetch(self, offset):
        return self._store.query_results(self._filter, self._sort, self._descending,
                                         limit=self.PAGE_SIZE, offset=offset)
