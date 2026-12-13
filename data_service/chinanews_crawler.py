"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：中新网财经网页爬虫
负责人：待填写
学号：待填写
模块功能：遵守 robots 抓取公开财经列表和新闻正文，并保存关联企业。
对应实验：实验二
"""
import hashlib
import re
from datetime import datetime
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from .http_client import PoliteClient

LIST_URL = 'https://www.chinanews.com.cn/finance/'


def crawl_chinanews(keywords, companies, max_items=30, existing=(), client=None, stats=None, urls=None):
    """抓取首页相关新闻；输入关键词、企业列表、数量、已有标识及可选客户端，返回原始页、新闻、关联、错误。"""
    client = client or PoliteClient()
    stats = stats if stats is not None else {}
    stats.update({'duplicates': 0, 'examined': 0})
    if urls is None:
        listing = client.get(LIST_URL)
        soup = BeautifulSoup(listing.content, 'html.parser')
        candidates = [(urljoin(LIST_URL, a['href']), a.get_text(' ', strip=True).strip('-'))
                      for a in soup.select('a[href]')]
    else:
        # 历史候选仅提供链接，标题、日期和正文仍取原网页。
        candidates = [(url, '') for url in urls]
    seen, visited = set(existing), set()
    raw, news, links, errors = [], [], [], []
    for url, title in candidates:
        if urlparse(url).hostname != 'www.chinanews.com.cn' or not re.search(r'/cj/\d{4}/\d{2}-\d{2}/\d+\.shtml$', url):
            continue
        if (urls is None and not any(k in title for k in keywords)) or url in visited:
            continue
        visited.add(url)
        if url in seen:
            stats['duplicates'] += 1
            continue
        try:
            response = client.get(url)
            stats['examined'] += 1
            response.encoding = response.apparent_encoding
            page = BeautifulSoup(response.text, 'html.parser')
            article = page.select_one('.left_zw')
            if not article:
                raise ValueError('未发现正文节点')
            for node in article.select('script,style,nav,.ad'):
                node.decompose()
            content = re.sub(r'\s+', ' ', article.get_text(' ', strip=True))
            content = re.sub(r'\s*【编辑[:：].*?】\s*$', '', content)
            digest = hashlib.sha256(content.encode('utf-8')).hexdigest()
            if not content:
                continue
            if digest in seen:
                stats['duplicates'] += 1
                continue
            page_text = page.get_text(' ', strip=True)
            match = re.search(r'(20\d{2})年(\d{1,2})月(\d{1,2})日\s+(\d{1,2}):(\d{2})', page_text)
            if not match:
                raise ValueError('缺少可靠发布时间')
            year, month, day, hour, minute = map(int, match.groups())
            published = datetime(year, month, day, hour, minute).strftime('%Y-%m-%dT%H:%M:00+08:00')
            source_match = re.search(r'来源[：:]\s*([^\s]+)', page_text)
            news_id = hashlib.sha256(url.encode('utf-8')).hexdigest()
            title_node = page.select_one('h1')
            record = {'news_id': news_id, 'title': title_node.get_text(strip=True) if title_node else title,
                      'content': content, 'published_at': published, 'source_url': url,
                      'source': source_match.group(1) if source_match else '中国新闻网',
                      'fetched_at': datetime.now().astimezone().isoformat(), 'content_hash': digest}
            news.append(record)
            for company in companies:
                if company['company_name'] in record['title'] + content or company['stock_code'][:6] in record['title'] + content:
                    links.append({'news_id': news_id, 'stock_code': company['stock_code']})
            raw.append({'source_url': url, 'html': response.text})
            seen.update((url, digest))
        except Exception as exc:
            errors.append({'url': url, 'error': str(exc)})
        if len(news) >= max_items:
            break
    return raw, news, links, errors
