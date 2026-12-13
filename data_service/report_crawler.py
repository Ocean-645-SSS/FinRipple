"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：公告采集
负责人：待填写
学号：待填写
模块功能：从指定公开披露页面发现 PDF，并在 robots 许可时下载解析。
对应实验：实验二
"""
import hashlib
from pathlib import Path
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from .http_client import PoliteClient
from .pdf_parser import parse_pdf

ALLOWED = {'www.cninfo.com.cn', 'static.cninfo.com.cn', 'disc.static.szse.cn'}


def collect_from_page(page_url, output_dir, keyword='', max_items=20, client=None):
    """从白名单公告页面查找 PDF；输入页面、目录、关键词和数量，返回记录及失败信息。"""
    client = client or PoliteClient()
    if urlparse(page_url).hostname not in ALLOWED:
        raise ValueError('公告页面不在白名单')
    soup = BeautifulSoup(client.get(page_url).content, 'html.parser')
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    records, errors, seen = [], [], set()
    for link in soup.select('a[href]'):
        url = urljoin(page_url, link['href'])
        title = link.get_text(' ', strip=True)
        if not url.lower().split('?')[0].endswith('.pdf') or keyword not in title or url in seen:
            continue
        if urlparse(url).hostname not in ALLOWED:
            continue
        seen.add(url)
        try:
            response = client.get(url)
            body = response.content
            # PDF 文件头及解析器共同检查完整性，失败时不保存伪造的有效结果。
            if not body.startswith(b'%PDF-') or b'%%EOF' not in body[-2048:]:
                raise ValueError('PDF 文件不完整或格式无效')
            digest = hashlib.sha256(body).hexdigest()
            path = output / (digest + '.pdf')
            if not path.exists():
                path.write_bytes(body)
            parsed = parse_pdf(path)
            records.append({'doc_id': hashlib.sha256(url.encode()).hexdigest(), 'title': title,
                            'source_url': url, 'local_path': str(path), 'content_hash': digest,
                            'pages': parsed['pages'], 'extracted_text': '\n'.join(p['text'] for p in parsed['pages']),
                            'scanned_or_empty': parsed['scanned_or_empty']})
        except Exception as exc:
            errors.append({'url': url, 'error': str(exc)})
        if len(records) >= max_items:
            break
    return records, errors
