"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：新闻网页爬虫
负责人：待填写
学号：待填写
模块功能：从新浪财经公开 RSS 发现新闻，抓取网页正文并去重。
对应实验：实验二
"""
import hashlib
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from .http_client import PoliteClient

FEED = 'https://rss.sina.com.cn/finance/roll.xml'


def crawl_news(keyword, max_items=30, client=None, existing=()):
    """按关键词筛选 RSS 最近新闻；返回原始 HTML、标准记录及失败列表；RSS 不提供历史检索。"""
    client = client or PoliteClient()
    feed = ET.fromstring(client.get(FEED).content)
    seen = set(existing)
    raw, records, errors = [], [], []
    for item in feed.findall('.//item'):
        title = (item.findtext('title') or '').strip()
        url = (item.findtext('link') or '').strip()
        if keyword and keyword not in title:
            continue
        if not url.startswith('https://') or not (urlparse(url).hostname or '').endswith('.sina.com.cn') or url in seen:
            continue
        try:
            response = client.get(url)
            soup = BeautifulSoup(response.text, 'html.parser')
            article = soup.select_one('#artibody, .article, article')
            if article is None:
                raise ValueError('正文节点未识别')
            for node in article.select('script, style, nav, .ad, .advertisement'):
                node.decompose()
            content = re.sub(r'\s+', ' ', article.get_text(' ', strip=True))
            digest = hashlib.sha256(content.encode('utf-8')).hexdigest()
            if not content or digest in seen:
                continue
            published = parsedate_to_datetime(item.findtext('pubDate')).isoformat() if item.findtext('pubDate') else None
            news_id = hashlib.sha256(url.encode()).hexdigest()
            records.append({'news_id': news_id, 'title': title, 'content': content, 'published_at': published,
                            'source_url': url, 'fetched_at': datetime.now().astimezone().isoformat(), 'content_hash': digest, 'source': '新浪财经'})
            raw.append({'source_url': url, 'html': response.text})
            seen.update((url, digest))
        except Exception as exc:
            errors.append({'url': url, 'error': str(exc)})
        if len(records) >= max_items:
            break
    return raw, records, errors

