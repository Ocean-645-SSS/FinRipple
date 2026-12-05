"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：新浪上市公司公告爬虫
负责人：待填写
学号：待填写
模块功能：按股票和公告日期读取公开列表并下载允许访问的 PDF。
对应实验：实验二
"""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from .cleaner import stock_code, iso_date
from .http_client import PoliteClient
from .pdf_parser import parse_pdf
from .repository import FileRepository


def collect_announcements(code, root='data/sample', keyword='', start_date=None, end_date=None, max_pages=1, max_items=5, client=None):
    """按代码、日期、关键词和页数采集公告；返回采集、去重及错误计数。"""
    code = stock_code(code)
    if start_date:
        start_date = iso_date(start_date)
    if end_date:
        end_date = iso_date(end_date)
    if start_date and end_date and start_date > end_date:
        raise ValueError('起始日期晚于结束日期')
    if not 1 <= max_pages <= 5 or not 1 <= max_items <= 20:
        raise ValueError('页数或数量超出限制')
    root = Path(root)
    root.joinpath('pdf').mkdir(parents=True, exist_ok=True)
    old = FileRepository(root).get_documents()
    seen = {r.get('source_url') for r in old} | {r.get('content_hash') for r in old}
    client = client or PoliteClient()
    added, duplicates, errors, visited = 0, 0, [], set()
    for page in range(1, max_pages + 1):
        list_url = f'https://vip.stock.finance.sina.com.cn/corp/view/vCB_AllBulletin.php?Page={page}&stockid={code[:6]}'
        listing = client.get(list_url)
        listing.encoding = listing.apparent_encoding
        soup = BeautifulSoup(listing.text, 'html.parser')
        for link in soup.select('a[href*="vCB_AllBulletinDetail"]'):
            title = link.get_text(' ', strip=True)
            previous = str(link.previous_sibling or '')
            match = re.search(r'(\d{4}-\d{2}-\d{2})', previous)
            if not match or keyword not in title:
                continue
            published = match.group(1)
            if (start_date and published < start_date) or (end_date and published > end_date):
                continue
            detail_url = urljoin(list_url, link['href'])
            if detail_url in visited:
                continue
            visited.add(detail_url)
            try:
                detail = client.get(detail_url)
                detail.encoding = detail.apparent_encoding
                detail_soup = BeautifulSoup(detail.text, 'html.parser')
                pdf_link = next((a.get('href') for a in detail_soup.select('a[href]') if '.pdf' in a['href'].lower()), None)
                if not pdf_link:
                    continue
                # 原站给出的 HTTP 链接在同域 HTTPS 可访问；不更改目标主机或绕过限制。
                pdf_url = urljoin(detail_url, pdf_link)
                if pdf_url.startswith('http://'):
                    pdf_url = 'https://' + pdf_url[7:]
                if urlparse(pdf_url).hostname != 'file.finance.sina.com.cn':
                    continue
                if pdf_url in seen:
                    duplicates += 1
                    continue
                body = client.get(pdf_url).content
                if len(body) > 30 * 1024 * 1024 or not body.startswith(b'%PDF-') or b'%%EOF' not in body[-2048:]:
                    raise ValueError('PDF 超出限制或不完整')
                digest = hashlib.sha256(body).hexdigest()
                if digest in seen:
                    duplicates += 1
                    continue
                path = root / 'pdf' / (digest + '.pdf')
                if not path.exists():
                    path.write_bytes(body)
                parsed = parse_pdf(path)
                row = {'doc_id': hashlib.sha256(pdf_url.encode()).hexdigest(), 'stock_code': code, 'title': title,
                       'published_at': published + 'T00:00:00+08:00', 'source_url': pdf_url, 'detail_url': detail_url,
                       'local_path': path.as_posix(), 'content_hash': digest, 'pages': parsed['pages'],
                       'extracted_text': '\n'.join(p['text'] for p in parsed['pages']),
                       'scanned_or_empty': parsed['scanned_or_empty'], 'fetched_at': datetime.now().astimezone().isoformat()}
                old.append(row)
                (root / 'documents.json').write_text(json.dumps(old, ensure_ascii=False, indent=2), encoding='utf-8')
                seen.update((pdf_url, digest))
                added += 1
            except Exception as exc:
                errors.append({'url': detail_url, 'error': str(exc)})
            if added >= max_items:
                break
        if added >= max_items:
            break
    return {'fetched': added, 'inserted': added, 'duplicates': duplicates, 'errors': errors}
