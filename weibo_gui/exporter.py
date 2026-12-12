# -*- coding: utf-8 -*-
"""把结果库中的筛选结果导出为 CSV 或 Excel"""
import csv

# (表头, 字段)，与爬虫写出的 CSV 保持一致，额外加上「关键词」列
COLUMNS = [
    ('关键词', 'keywords'), ('id', 'id'), ('bid', 'bid'), ('user_id', 'user_id'),
    ('用户昵称', 'screen_name'), ('微博正文', 'text'), ('头条文章url', 'article_url'),
    ('发布位置', 'location'), ('艾特用户', 'at_users'), ('话题', 'topics'),
    ('转发数', 'reposts_count'), ('评论数', 'comments_count'), ('点赞数', 'attitudes_count'),
    ('发布时间', 'created_at'), ('发布工具', 'source'), ('微博图片url', 'pics'),
    ('微博视频url', 'video_url'), ('retweet_id', 'retweet_id'), ('ip', 'ip'),
    ('user_authentication', 'user_authentication'), ('会员类型', 'vip_type'), ('会员等级', 'vip_level'),
]
PAGE_SIZE = 2000


def iter_rows(store, result_filter, sort='created_at', descending=True):
    for row in store.iter_results(result_filter, sort, descending, batch_size=PAGE_SIZE):
        yield [row.get(field) if row.get(field) is not None else '' for _, field in COLUMNS]


def export(store, result_filter, path, sort='created_at', descending=True):
    """按文件扩展名导出（.xlsx 为 Excel，其余为 CSV），返回导出条数"""
    header = [title for title, _ in COLUMNS]
    rows = iter_rows(store, result_filter, sort, descending)
    if path.lower().endswith('.xlsx'):
        return _export_xlsx(path, header, rows)
    return _export_csv(path, header, rows)


def _export_csv(path, header, rows):
    count = 0
    # utf-8-sig 让 Excel 直接打开时不乱码
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)
            count += 1
    return count


def _export_xlsx(path, header, rows):
    from openpyxl import Workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet('微博')
    sheet.append(header)
    count = 0
    for row in rows:
        # Excel 不接受部分控制字符，微博正文里偶尔会出现
        sheet.append([ILLEGAL_CHARACTERS_RE.sub('', v) if isinstance(v, str) else v for v in row])
        count += 1
    workbook.save(path)
    return count
