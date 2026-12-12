# -*- coding: utf-8 -*-
"""应用设置（settings.json）的读写"""
import json
import os

from weibo_gui import paths

DEFAULTS = {
    'cookie': '',
    'save_dir': '',
    'download_delay': 10,
    'further_threshold': 46,
    'fetch_ip': True,
    'appearance': 'system',  # system | light | dark
    'last_task': {},  # 新建任务时预填上次使用的参数
}

# 旧版 .gui_config.json 中可迁移的键 -> 新键
LEGACY_KEYS = {
    'cookie': 'cookie',
    'save_dir': 'save_dir',
    'download_delay': 'download_delay',
    'threshold': 'further_threshold',
}


def load(settings_file=None, legacy_files=None):
    settings_file = settings_file or paths.SETTINGS_FILE
    legacy_files = paths.LEGACY_CONFIG_FILES if legacy_files is None else legacy_files
    settings = dict(DEFAULTS)

    if os.path.isfile(settings_file):
        stored = _read_json(settings_file)
        settings.update({k: v for k, v in stored.items() if k in DEFAULTS})
        return settings

    for legacy in legacy_files:
        if os.path.isfile(legacy):
            stored = _read_json(legacy)
            for old_key, new_key in LEGACY_KEYS.items():
                if old_key in stored:
                    settings[new_key] = stored[old_key]
            break
    return settings


def save(settings, settings_file=None):
    settings_file = settings_file or paths.SETTINGS_FILE
    os.makedirs(os.path.dirname(settings_file), exist_ok=True)
    tmp_path = settings_file + '.tmp'
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, settings_file)


def save_dir(settings):
    """结果保存目录（绝对路径），未设置时使用默认目录"""
    value = (settings.get('save_dir') or '').strip()
    if value:
        return os.path.abspath(os.path.expanduser(value))
    return paths.DEFAULT_SAVE_DIR


def _read_json(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}
