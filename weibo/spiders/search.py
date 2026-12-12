# -*- coding: utf-8 -*-
import os
import re
from datetime import datetime, timedelta
from urllib.parse import quote, unquote, urlsplit

import requests
import scrapy
from scrapy import signals
from scrapy.exceptions import CloseSpider

import weibo.utils.util as util
from weibo.items import WeiboItem

_AUTH_MAP = {
    'woo_svg_vblue': '蓝V',
    'woo_svg_vyellow': '黄V',
    'woo_svg_vorange': '红V',
    'woo_svg_vgold': '金V',
}
_LONG_SUFFIX_RE = re.compile(r'\s*收起(?:全文)?[d]?\s*$')


class SearchSpider(scrapy.Spider):
    name = 'search'
    allowed_domains = ['weibo.com']
    base_url = 'https://s.weibo.com'

    def __init__(self, *args, **kwargs):
        settings = kwargs.pop('settings', None)
        super().__init__(*args, **kwargs)
        self.keyword_list = []
        self.weibo_type = '&scope=ori'
        self.contain_type = '&suball=1'
        self.regions = {}
        self.region_setting = ['全部']
        self.start_date = datetime.now().strftime('%Y-%m-%d')
        self.end_date = self.start_date
        self.further_threshold = 46
        self.limit_result = 0
        self.fetch_ip = True
        self.result_count = 0
        self.mongo_error = False
        self.pymongo_error = False
        self.mysql_error = False
        self.pymysql_error = False
        self.sqlite3_error = False
        self._http_session = None
        if settings is not None:
            self._configure(settings)

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        spider._configure(crawler.settings)
        crawler.signals.connect(spider._on_item_scraped, signal=signals.item_scraped)
        crawler.signals.connect(spider._on_spider_closed, signal=signals.spider_closed)
        return spider

    def _configure(self, settings):
        self.settings = settings
        keyword_list = settings.get('KEYWORD_LIST')
        if isinstance(keyword_list, str):
            kw_path = keyword_list
            if not os.path.isabs(kw_path):
                kw_path = os.path.join(os.getcwd(), kw_path)
            if not os.path.isfile(kw_path):
                raise ValueError(f'不存在关键词文件：{kw_path}')
            keyword_list = util.get_keyword_list(kw_path)
        elif keyword_list is None:
            keyword_list = []
        else:
            keyword_list = [str(k).strip() for k in keyword_list if str(k).strip()]
        self.keyword_list = list(keyword_list)

        self.weibo_type = util.convert_weibo_type(settings.getint('WEIBO_TYPE', 1))
        self.contain_type = util.convert_contain_type(settings.getint('CONTAIN_TYPE', 0))
        self.region_setting = settings.get('REGION') or ['全部']
        self.regions = util.get_regions(self.region_setting)

        today = datetime.now().strftime('%Y-%m-%d')
        self.start_date = settings.get('START_DATE', today)
        self.end_date = settings.get('END_DATE', today)
        if util.str_to_time(self.start_date) > util.str_to_time(self.end_date):
            raise ValueError('配置错误：START_DATE 应早于或等于 END_DATE')

        self.further_threshold = settings.getint('FURTHER_THRESHOLD', 46)
        self.limit_result = settings.getint('LIMIT_RESULT', 0)
        self.fetch_ip = settings.getbool('FETCH_IP', True)

    def _on_item_scraped(self, item, response=None, spider=None):
        self.result_count += 1
        if self.limit_result > 0 and self.result_count >= self.limit_result:
            self.logger.info('已达到爬取结果数量限制：%s条，停止爬取', self.limit_result)
            if getattr(self, 'crawler', None) and self.crawler.engine:
                self.crawler.engine.close_spider(self, 'limit_reached')

    def _on_spider_closed(self, spider=None, reason=''):
        if self._http_session is not None:
            self._http_session.close()
            self._http_session = None

    def check_limit(self):
        """检查是否达到爬取结果数量限制"""
        if self.limit_result > 0 and self.result_count >= self.limit_result:
            self.logger.info('已达到爬取结果数量限制：%s条，停止爬取', self.limit_result)
            raise CloseSpider('limit_reached')
        return False

    def _build_search_url(self, keyword, region_param=None):
        encoded_kw = quote(keyword, safe='')
        url = f'https://s.weibo.com/weibo?q={encoded_kw}'
        if region_param:
            url += f'&region={region_param}'
        return url

    def _make_request(self, url, callback, meta):
        return scrapy.Request(
            url=url,
            callback=callback,
            errback=self.handle_request_error,
            meta=meta,
        )

    def handle_request_error(self, failure):
        url = getattr(failure.request, 'url', '')
        self.logger.error('请求失败 %s: %s', url, failure.getErrorMessage())

    def start_requests(self):
        start_date = datetime.strptime(self.start_date, '%Y-%m-%d')
        end_date = datetime.strptime(self.end_date, '%Y-%m-%d') + timedelta(days=1)
        start_str = start_date.strftime('%Y-%m-%d') + '-0'
        end_str = end_date.strftime('%Y-%m-%d') + '-0'
        for keyword in self.keyword_list:
            if not self.region_setting or '全部' in self.region_setting:
                base_url = self._build_search_url(keyword)
                url = (
                    base_url + self.weibo_type + self.contain_type
                    + f'&timescope=custom:{start_str}:{end_str}'
                )
                yield self._make_request(
                    url=url,
                    callback=self.parse,
                    meta={'base_url': base_url, 'keyword': keyword},
                )
            else:
                for region in self.regions.values():
                    base_url = self._build_search_url(keyword, f'custom:{region["code"]}:1000')
                    url = (
                        base_url + self.weibo_type + self.contain_type
                        + f'&timescope=custom:{start_str}:{end_str}'
                    )
                    yield self._make_request(
                        url=url,
                        callback=self.parse,
                        meta={'base_url': base_url, 'keyword': keyword, 'province': region},
                    )

    def check_environment(self):
        """判断配置要求的软件是否已安装"""
        if self.pymongo_error:
            self.logger.error('系统中可能没有安装pymongo库，请先运行 pip install pymongo ，再运行程序')
            raise CloseSpider('environment_error')
        if self.mongo_error:
            self.logger.error('系统中可能没有安装或启动MongoDB数据库，请先根据系统环境安装或启动MongoDB，再运行程序')
            raise CloseSpider('environment_error')
        if self.pymysql_error:
            self.logger.error('系统中可能没有安装pymysql库，请先运行 pip install pymysql ，再运行程序')
            raise CloseSpider('environment_error')
        if self.mysql_error:
            self.logger.error('系统中可能没有安装或正确配置MySQL数据库，请先根据系统环境安装或配置MySQL，再运行程序')
            raise CloseSpider('environment_error')
        if self.sqlite3_error:
            self.logger.error('系统中可能没有安装或正确配置SQLite3数据库，请先根据系统环境安装或配置SQLite3，再运行程序')
            raise CloseSpider('environment_error')

    def check_login(self, response):
        """Cookie 无效、过期或触发访客系统/风控拦截时立即中止"""
        url = response.url or ''
        text = response.text or ''
        if (
            'passport.weibo.com' in url
            or 'passport.sina.cn' in url
            or 'visitor/visitor' in url
            or 'Sina Visitor System' in text
        ):
            self.logger.warning('Cookie 无效或已过期，请重新获取 Cookie 后再运行')
            raise CloseSpider('cookie_invalid')

        has_cards = bool(response.xpath("//div[@class='card-wrap']"))
        is_empty = bool(response.xpath('//div[contains(@class, "card-no-result")]'))
        if not has_cards and not is_empty:
            self.logger.error('微博返回异常页面（HTTP %s, URL=%s）', response.status, url)
            raise CloseSpider('blocked')

    def _consume_page(self, response, keyword):
        """解析当前页并调度下一页（单条解析异常不阻断翻页）"""
        if self.check_limit():
            return
        next_url = response.xpath('//a[@class="next"]/@href').extract_first()
        for output in self.parse_weibo(response):
            self.check_environment()
            yield output
        if next_url:
            if self.check_limit():
                return
            yield self._make_request(
                url=self.base_url + next_url,
                callback=self.parse_page,
                meta={'keyword': keyword},
            )

    def _handle_or_split(self, response, split_fn):
        self.check_login(response)
        if self.check_limit():
            return
        is_empty = bool(response.xpath('//div[contains(@class, "card-no-result")]'))
        if is_empty:
            self.logger.info('当前页面搜索结果为空')
            return
        page_count = len(response.xpath('//ul[@class="s-scroll"]/li'))
        if page_count < self.further_threshold:
            yield from self._consume_page(response, response.meta.get('keyword'))
        else:
            yield from split_fn(response)

    def parse(self, response):
        yield from self._handle_or_split(response, self._split_by_day)

    def _split_by_day(self, response):
        base_url = response.meta.get('base_url')
        keyword = response.meta.get('keyword')
        province = response.meta.get('province')
        start_date = datetime.strptime(self.start_date, '%Y-%m-%d')
        end_date = datetime.strptime(self.end_date, '%Y-%m-%d')
        while start_date <= end_date:
            start_str = start_date.strftime('%Y-%m-%d') + '-0'
            start_date = start_date + timedelta(days=1)
            end_str = start_date.strftime('%Y-%m-%d') + '-0'
            url = (
                base_url + self.weibo_type + self.contain_type
                + f'&timescope=custom:{start_str}:{end_str}&page=1'
            )
            yield self._make_request(
                url=url,
                callback=self.parse_by_day,
                meta={
                    'base_url': base_url,
                    'keyword': keyword,
                    'province': province,
                    'date': start_str[:-2],
                },
            )

    def parse_by_day(self, response):
        """以天为单位筛选"""
        yield from self._handle_or_split(response, self._split_by_hour)

    def _split_by_hour(self, response):
        base_url = response.meta.get('base_url')
        keyword = response.meta.get('keyword')
        province = response.meta.get('province')
        date_str = response.meta.get('date')
        start_date = datetime.strptime(date_str + '-0', '%Y-%m-%d-%H')
        for _ in range(24):
            start_str = start_date.strftime('%Y-%m-%d-X%H').replace('X0', 'X').replace('X', '')
            start_date = start_date + timedelta(hours=1)
            end_str = start_date.strftime('%Y-%m-%d-X%H').replace('X0', 'X').replace('X', '')
            url = (
                base_url + self.weibo_type + self.contain_type
                + f'&timescope=custom:{start_str}:{end_str}&page=1'
            )
            yield self._make_request(
                url=url,
                callback=self.parse_by_hour_province if province else self.parse_by_hour,
                meta={
                    'base_url': base_url,
                    'keyword': keyword,
                    'province': province,
                    'start_time': start_str,
                    'end_time': end_str,
                },
            )

    def parse_by_hour(self, response):
        """以小时为单位筛选"""
        yield from self._handle_or_split(response, self._split_by_province)

    def _split_by_province(self, response):
        keyword = response.meta.get('keyword')
        start_time = response.meta.get('start_time')
        end_time = response.meta.get('end_time')
        for region in self.regions.values():
            url = (
                self._build_search_url(keyword, f'custom:{region["code"]}:1000')
                + self.weibo_type + self.contain_type
                + f'&timescope=custom:{start_time}:{end_time}&page=1'
            )
            yield self._make_request(
                url=url,
                callback=self.parse_by_hour_province,
                meta={
                    'keyword': keyword,
                    'start_time': start_time,
                    'end_time': end_time,
                    'province': region,
                },
            )

    def parse_by_hour_province(self, response):
        """以小时和直辖市/省为单位筛选"""
        yield from self._handle_or_split(response, self._split_by_city)

    def _split_by_city(self, response):
        keyword = response.meta.get('keyword')
        start_time = response.meta.get('start_time')
        end_time = response.meta.get('end_time')
        province = response.meta.get('province')
        for city in province['city'].values():
            url = (
                self._build_search_url(keyword, f'custom:{province["code"]}:{city}')
                + self.weibo_type + self.contain_type
                + f'&timescope=custom:{start_time}:{end_time}&page=1'
            )
            yield self._make_request(
                url=url,
                callback=self.parse_page,
                meta={
                    'keyword': keyword,
                    'start_time': start_time,
                    'end_time': end_time,
                    'province': province,
                    'city': city,
                },
            )

    def parse_page(self, response):
        """解析一页搜索结果的信息"""
        self.check_login(response)
        is_empty = bool(response.xpath('//div[contains(@class, "card-no-result")]'))
        if is_empty:
            self.logger.info('当前页面搜索结果为空')
            return
        yield from self._consume_page(response, response.meta.get('keyword'))

    def get_ip(self, bid):
        """同步获取单条微博 IP 属地（保留兼容方法，带连接复用、超时与异常保护）"""
        if not bid:
            return ''
        if self._http_session is None:
            self._http_session = requests.Session()
        url = f'https://weibo.com/ajax/statuses/show?id={bid}&locale=zh-CN'
        headers = self.settings.get('DEFAULT_REQUEST_HEADERS') if getattr(self, 'settings', None) else {}
        try:
            response = self._http_session.get(url, headers=headers, timeout=(5, 10))
            if response.status_code != 200:
                return ''
            data = response.json()
        except (requests.RequestException, ValueError):
            return ''
        ip_str = (data.get('region_name') or '').strip()
        return ip_str.split()[-1] if ip_str else ''

    def parse_ip(self, response):
        weibo = response.meta['weibo']
        keyword = response.meta['keyword']
        ip_str = ''
        if response.status == 200:
            try:
                data = response.json()
                region_name = (data.get('region_name') or '').strip()
                if region_name:
                    ip_str = region_name.split()[-1]
            except (ValueError, AttributeError, TypeError):
                ip_str = ''
        weibo['ip'] = ip_str
        yield {'weibo': weibo, 'keyword': keyword}

    def handle_ip_error(self, failure):
        if getattr(self, 'crawler', None) and self.crawler.stats:
            self.crawler.stats.inc_value('weibo/ip_exception_count')
        request = failure.request
        weibo = request.meta['weibo']
        keyword = request.meta['keyword']
        weibo['ip'] = ''
        yield {'weibo': weibo, 'keyword': keyword}

    @staticmethod
    def _extract_count(text):
        matches = re.findall(r'\d+.*', text or '')
        return matches[0] if matches else '0'

    @staticmethod
    def _extract_user_auth(selector):
        if selector:
            svg_id = selector.xpath('.//svg/@id').extract_first()
            if svg_id in _AUTH_MAP:
                return _AUTH_MAP[svg_id]
        return '普通用户'

    @staticmethod
    def _clean_text(selector, location='', is_long=False):
        if selector is None:
            return ''
        raw = (selector.xpath('string(.)').extract_first() or '').replace('\u200b', '').replace('\ue627', '')
        if location:
            raw = raw.replace('2' + location, '')
        lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in raw.splitlines()]
        text = '\n'.join(line for line in lines if line)
        if is_long:
            text = _LONG_SUFFIX_RE.sub('', text).strip()
        return text

    @staticmethod
    def _extract_pics(sel):
        is_exist_pic = sel.xpath('.//div[@class="media media-piclist"]')
        if not is_exist_pic:
            return []
        pics = is_exist_pic[0].xpath('ul[1]/li/img/@src').extract()
        clean_pics = []
        for pic in pics:
            if not pic:
                continue
            if pic.startswith('//'):
                pic = 'https:' + pic
            elif not pic.startswith(('http://', 'https://')):
                pic = 'https://' + pic.lstrip('/')
            parsed = urlsplit(pic)
            if not parsed.netloc:
                continue
            new_path = re.sub(r'^/[^/]+/', '/large/', parsed.path, count=1)
            clean_pics.append(f'https://{parsed.netloc}{new_path}')
        return clean_pics

    @staticmethod
    def _extract_video_url(sel):
        is_exist_video = sel.xpath('.//div[@class="thumbnail"]//video-player').extract_first()
        if not is_exist_video:
            return ''
        matches = re.findall(r"src:'(.*?)'", is_exist_video)
        if not matches:
            return ''
        video_url = matches[0].replace('&amp;', '&')
        if video_url.startswith('//'):
            return 'http:' + video_url
        return video_url

    @staticmethod
    def _extract_created_at(raw_text):
        if not raw_text:
            return ''
        cleaned = raw_text.replace(' ', '').replace('\n', '').split('前')[0]
        if not cleaned:
            return ''
        try:
            return util.standardize_date(cleaned)
        except (ValueError, IndexError):
            return cleaned

    def get_article_url(self, selector):
        """获取微博头条文章url"""
        if selector is None:
            return ''
        article_url = ''
        text = (selector.xpath('string(.)').extract_first() or '').replace(
            '\u200b', '').replace('\ue627', '').replace('\n', '').replace(' ', '')
        if text.startswith('发布了头条文章'):
            for url in selector.xpath('.//a'):
                if url.xpath('i[@class="wbicon"]/text()').extract_first() == 'O':
                    href = url.xpath('@href').extract_first() or ''
                    if href.startswith(('http://t.cn', 'https://t.cn')):
                        article_url = href
                    break
        return article_url

    def get_location(self, selector):
        """获取微博发布位置"""
        if selector is None:
            return ''
        for a in selector.xpath('.//a'):
            if a.xpath('./i[@class="wbicon"]') and a.xpath('./i[@class="wbicon"]/text()').extract_first() == '2':
                loc = a.xpath('string(.)').extract_first() or ''
                return loc[1:]
        return ''

    def get_at_users(self, selector):
        """获取微博中@的用户昵称"""
        if selector is None:
            return ''
        at_list = []
        for a in selector.xpath('.//a'):
            href = a.xpath('@href').extract_first() or ''
            text = a.xpath('string(.)').extract_first() or ''
            if not href or len(text) <= 1:
                continue
            unquoted = unquote(href)
            if len(unquoted) > 14 and unquoted[14:] == text[1:]:
                at_user = text[1:]
                if at_user not in at_list:
                    at_list.append(at_user)
        return ','.join(at_list)

    def get_topics(self, selector):
        """获取参与的微博话题"""
        if selector is None:
            return ''
        topic_list = []
        for a in selector.xpath('.//a'):
            text = a.xpath('string(.)').extract_first() or ''
            if len(text) > 2 and text[0] == '#' and text[-1] == '#':
                topic = text[1:-1]
                if topic not in topic_list:
                    topic_list.append(topic)
        return ','.join(topic_list)

    def get_vip(self, selector):
        """获取用户的VIP类型和等级信息"""
        vip_type = '非会员'
        vip_level = 0
        if selector is None:
            return vip_type, vip_level

        vip_container = selector.xpath('.//div[@class="user_vip_icon_container"]')
        if vip_container:
            svvip_img = vip_container.xpath('.//img[contains(@src, "svvip_")]')
            if svvip_img:
                vip_type = '超级会员'
                src = svvip_img.xpath('@src').extract_first() or ''
                level_match = re.search(r'svvip_(\d+)\.png', src)
                if level_match:
                    vip_level = int(level_match.group(1))
            else:
                vip_img = vip_container.xpath('.//img[contains(@src, "vip_")]')
                if vip_img:
                    vip_type = '会员'
                    src = vip_img.xpath('@src').extract_first() or ''
                    level_match = re.search(r'vip_(\d+)\.png', src)
                    if level_match:
                        vip_level = int(level_match.group(1))

        return vip_type, vip_level

    def _populate_text_fields(self, item, txt_sel, is_long):
        item['article_url'] = self.get_article_url(txt_sel)
        item['location'] = self.get_location(txt_sel)
        item['text'] = self._clean_text(txt_sel, item['location'], is_long)
        item['at_users'] = self.get_at_users(txt_sel)
        item['topics'] = self.get_topics(txt_sel)

    def _parse_retweet(self, retweet_sel, retweet_txt_sel, is_long_retweet, pics, video_url):
        action_data = retweet_sel.xpath('.//a[@action-type="feed_list_like"]/@action-data').extract_first() or ''
        retweet_id = action_data[4:] if action_data.startswith('mid=') else action_data
        from_href = retweet_sel.xpath('.//p[@class="from"]/a/@href').extract_first() or ''
        retweet_bid = from_href.split('/')[-1].split('?')[0] if from_href else ''
        info = retweet_sel.xpath('.//div[@node-type="feed_list_forwardContent"]/a[1]')[0]
        user_href = info.xpath('@href').extract_first() or ''

        retweet = WeiboItem()
        retweet['id'] = retweet_id
        retweet['bid'] = retweet_bid
        retweet['user_id'] = user_href.split('?')[0].split('/')[-1] if user_href else ''
        retweet['screen_name'] = info.xpath('@nick-name').extract_first() or ''
        retweet['vip_type'], retweet['vip_level'] = self.get_vip(info)
        self._populate_text_fields(retweet, retweet_txt_sel, is_long_retweet)
        retweet['reposts_count'] = self._extract_count(
            retweet_sel.xpath('.//ul[@class="act s-fr"]/li[1]/a[1]/text()').extract_first()
        )
        retweet['comments_count'] = self._extract_count(
            retweet_sel.xpath('.//ul[@class="act s-fr"]/li[2]/a[1]/text()').extract_first()
        )
        retweet['attitudes_count'] = self._extract_count(
            retweet_sel.xpath(
                './/a[@class="woo-box-flex woo-box-alignCenter woo-box-justifyCenter"]'
                '//span[@class="woo-like-count"]/text()'
            ).extract_first()
        )
        retweet['created_at'] = self._extract_created_at(
            retweet_sel.xpath('.//p[@class="from"]/a[1]/text()').extract_first()
        )
        retweet['source'] = retweet_sel.xpath('.//p[@class="from"]/a[2]/text()').extract_first() or ''
        retweet['pics'] = pics
        retweet['video_url'] = video_url
        retweet['retweet_id'] = ''
        retweet['ip'] = ''
        retweet['user_authentication'] = self._extract_user_auth(retweet_sel)
        return retweet

    def _parse_card(self, sel, keyword):
        info = sel.xpath(
            "div[@class='card']/div[@class='card-feed']/div[@class='content']/div[@class='info']"
        )
        if not info:
            return []

        weibo_id = sel.xpath('@mid').extract_first()
        if not weibo_id:
            return []

        from_href = sel.xpath('.//div[@class="from"]/a[1]/@href').extract_first() or ''
        bid = from_href.split('/')[-1].split('?')[0] if from_href else ''
        user_href = info[0].xpath('div[2]/a/@href').extract_first() or ''

        weibo = WeiboItem()
        weibo['id'] = weibo_id
        weibo['bid'] = bid
        weibo['user_id'] = user_href.split('?')[0].split('/')[-1] if user_href else ''
        weibo['screen_name'] = info[0].xpath('div[2]/a/@nick-name').extract_first() or ''
        weibo['vip_type'], weibo['vip_level'] = self.get_vip(info[0])

        txt_nodes = sel.xpath('.//p[@class="txt"]')
        txt_sel = txt_nodes[0] if txt_nodes else None
        content_full = sel.xpath('.//p[@node-type="feed_list_content_full"]')
        if txt_sel is None and not content_full and not bid:
            return []
        retweet_sel = sel.xpath('.//div[@class="card-comment"]')
        retweet_txt_sel = None
        if retweet_sel:
            rt_nodes = retweet_sel[0].xpath('.//p[@class="txt"]')
            if rt_nodes:
                retweet_txt_sel = rt_nodes[0]

        is_long_weibo = False
        is_long_retweet = False
        if content_full:
            if not retweet_sel:
                txt_sel = content_full[0]
                is_long_weibo = True
            elif len(content_full) == 2:
                txt_sel = content_full[0]
                retweet_txt_sel = content_full[1]
                is_long_weibo = True
                is_long_retweet = True
            elif retweet_sel[0].xpath('.//p[@node-type="feed_list_content_full"]'):
                retweet_txt_sel = retweet_sel[0].xpath('.//p[@node-type="feed_list_content_full"]')[0]
                is_long_retweet = True
            else:
                txt_sel = content_full[0]
                is_long_weibo = True

        self._populate_text_fields(weibo, txt_sel, is_long_weibo)

        reposts_raw = ''.join(sel.xpath('.//a[@action-type="feed_list_forward"]/text()').extract())
        weibo['reposts_count'] = self._extract_count(reposts_raw)
        weibo['comments_count'] = self._extract_count(
            sel.xpath('.//a[@action-type="feed_list_comment"]/text()').extract_first()
        )
        weibo['attitudes_count'] = self._extract_count(
            sel.xpath('.//a[@action-type="feed_list_like"]/button/span[2]/text()').extract_first()
        )
        weibo['created_at'] = self._extract_created_at(
            sel.xpath('.//div[@class="from"]/a[1]/text()').extract_first()
        )
        weibo['source'] = sel.xpath('.//div[@class="from"]/a[2]/text()').extract_first() or ''

        pics = self._extract_pics(sel)
        video_url = self._extract_video_url(sel)
        if not retweet_sel:
            weibo['pics'] = pics
            weibo['video_url'] = video_url
        else:
            weibo['pics'] = []
            weibo['video_url'] = ''

        outputs = []
        weibo['retweet_id'] = ''
        if retweet_sel and retweet_sel[0].xpath('.//div[@node-type="feed_list_forwardContent"]/a[1]'):
            retweet = self._parse_retweet(retweet_sel[0], retweet_txt_sel, is_long_retweet, pics, video_url)
            if retweet['id']:
                outputs.append({'weibo': retweet, 'keyword': keyword})
                weibo['retweet_id'] = retweet['id']

        avator = sel.xpath("div[@class='card']/div[@class='card-feed']/div[@class='avator']")
        weibo['user_authentication'] = self._extract_user_auth(avator)
        self.logger.info('已获取微博 %s（%s）', weibo['id'], weibo['created_at'])

        if self.fetch_ip and bid:
            outputs.append(
                scrapy.Request(
                    url=f'https://weibo.com/ajax/statuses/show?id={bid}&locale=zh-CN',
                    callback=self.parse_ip,
                    errback=self.handle_ip_error,
                    meta={
                        'weibo': weibo,
                        'keyword': keyword,
                        'download_timeout': 15,
                        'handle_httpstatus_all': True,
                    },
                    dont_filter=True,
                    priority=10,
                )
            )
        else:
            weibo['ip'] = ''
            outputs.append({'weibo': weibo, 'keyword': keyword})
        return outputs

    def parse_weibo(self, response):
        """解析网页中的微博信息，单条卡片异常时记录日志并跳过，不中断翻页"""
        self.check_login(response)
        keyword = response.meta.get('keyword')
        for sel in response.xpath("//div[@class='card-wrap']"):
            if self.check_limit():
                return
            try:
                outputs = self._parse_card(sel, keyword)
            except CloseSpider:
                raise
            except Exception as e:
                mid = sel.xpath('@mid').extract_first() or 'unknown'
                self.logger.warning('解析微博卡片失败 (mid=%s): %s', mid, e)
                continue
            for output in outputs:
                yield output
                if self.check_limit():
                    return
