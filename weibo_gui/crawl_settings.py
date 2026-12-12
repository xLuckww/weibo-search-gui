# -*- coding: utf-8 -*-
"""由应用设置 + 任务参数生成单个关键词的爬虫设置"""
from datetime import date, datetime

from weibo_gui import config

WEIBO_TYPES = ['全部微博', '原创微博', '热门微博', '关注人微博', '认证用户微博', '媒体微博', '观点微博']
CONTAIN_TYPES = ['不筛选', '包含图片', '包含视频', '包含音乐', '包含短链接']
PROVINCES = [
    '安徽', '北京', '重庆', '福建', '甘肃', '广东', '广西', '贵州', '海南', '河北',
    '黑龙江', '河南', '湖北', '湖南', '内蒙古', '江苏', '江西', '吉林', '辽宁', '宁夏',
    '青海', '山西', '山东', '上海', '四川', '天津', '西藏', '新疆', '云南', '浙江',
    '陕西', '台湾', '香港', '澳门', '海外', '其他',
]


def default_task_params():
    today = date.today().isoformat()
    return {
        'keywords': [],
        'start_date': today,
        'end_date': today,
        'weibo_type': 1,
        'contain_type': 0,
        'regions': [],  # 空列表表示全部地区
        'limit': 0,  # 每个关键词的结果数量上限，0 为不限
        'download_images': False,
        'download_videos': False,
    }


def normalize_task_params(raw):
    """校验并补全任务参数。参数无效时抛出 ValueError（信息可直接展示给用户）"""
    params = default_task_params()
    params.update({k: v for k, v in (raw or {}).items() if k in params})

    keywords = []
    for keyword in params['keywords'] or []:
        keyword = str(keyword).strip()
        if keyword and keyword not in keywords:
            keywords.append(keyword)
    if not keywords:
        raise ValueError('请至少填写一个关键词')
    params['keywords'] = keywords

    for key in ('start_date', 'end_date'):
        try:
            datetime.strptime(params[key], '%Y-%m-%d')
        except (TypeError, ValueError):
            raise ValueError('日期格式应为 YYYY-MM-DD')
    if params['start_date'] > params['end_date']:
        raise ValueError('开始日期不能晚于结束日期')

    params['weibo_type'] = _bounded_int(params['weibo_type'], len(WEIBO_TYPES) - 1, 1)
    params['contain_type'] = _bounded_int(params['contain_type'], len(CONTAIN_TYPES) - 1, 0)
    params['regions'] = [r for r in params['regions'] or [] if r in PROVINCES]
    params['limit'] = max(0, int(params['limit'] or 0))
    params['download_images'] = bool(params['download_images'])
    params['download_videos'] = bool(params['download_videos'])
    return params


def default_task_name(keywords):
    if not keywords:
        return ''
    if len(keywords) == 1:
        return keywords[0]
    return f'{keywords[0]} 等 {len(keywords)} 个'


def build(app_settings, params, keyword, run_id, db_path):
    # 旧任务可能缺少后来新增的参数
    params = {**default_task_params(), **params}
    save_dir = config.save_dir(app_settings)
    pipelines = {
        'weibo.pipelines.DuplicatesPipeline': 300,
        'weibo.pipelines.CsvPipeline': 301,
        # 早于媒体下载管道执行，确保图片/视频下载失败不会阻断文本入库
        'weibo_gui.scrapy_ext.ResultStorePipeline': 302,
    }
    if params['download_images']:
        pipelines['weibo.pipelines.MyImagesPipeline'] = 304
    if params['download_videos']:
        pipelines['weibo.pipelines.MyVideoPipeline'] = 305

    built = {
        'LOG_LEVEL': 'INFO',
        'DEFAULT_REQUEST_HEADERS': {
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-US;q=0.7',
            'cookie': (app_settings.get('cookie') or '').strip(),
        },
        'KEYWORD_LIST': [keyword],
        'WEIBO_TYPE': params['weibo_type'],
        'CONTAIN_TYPE': params['contain_type'],
        'REGION': params['regions'] or ['全部'],
        'START_DATE': params['start_date'],
        'END_DATE': params['end_date'],
        'DOWNLOAD_DELAY': int(app_settings.get('download_delay') or 10),
        'FURTHER_THRESHOLD': int(app_settings.get('further_threshold') or 46),
        'FETCH_IP': bool(app_settings.get('fetch_ip', True)),
        'LIMIT_RESULT': params['limit'],
        'SAVE_DIR': save_dir,
        'ITEM_PIPELINES': pipelines,
        'IMAGES_STORE': save_dir,
        'FILES_STORE': save_dir,
        'EXTENSIONS': {'weibo_gui.scrapy_ext.GuiEvents': 500},
        'GUI_DB_PATH': db_path,
        'GUI_KEYWORD': keyword,
        'GUI_RUN_ID': run_id,
    }
    if params['limit'] > 0:
        built['CLOSESPIDER_ITEMCOUNT'] = params['limit']
    return built


def _bounded_int(value, maximum, default):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    return value if 0 <= value <= maximum else default
