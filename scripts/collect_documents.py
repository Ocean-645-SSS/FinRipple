"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：公开年报采集
负责人：待填写
学号：待填写
模块功能：从深交所和巨潮公开 PDF 地址采集年报并按页解析。
对应实验：实验二
"""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from data_service.http_client import PoliteClient
from data_service.pdf_parser import parse_pdf
from data_service.repository import FileRepository

SEEDS = [
    {'stock_code': '300750.SZ', 'title': '宁德时代：2024年年度报告', 'published_at': '2025-03-14T00:00:00+08:00',
     'source_url': 'https://disc.static.szse.cn/disc/disk03/finalpage/2025-03-14/60f3502e-72d6-4b20-9f9f-026c73a57c83.PDF'},
    {'stock_code': '002594.SZ', 'title': '比亚迪：2024年年度报告摘要', 'published_at': '2025-03-24T00:00:00+08:00',
     'source_url': 'https://disc.static.szse.cn/download/disc/disk03/finalpage/2025-03-24/8138c744-9637-4877-bf26-d973c51b8c50.PDF'},
]


def collect_documents(root='data/sample', stock_code=None, keyword=''):
    """从已核实目录采集年报；输入目录、可选股票代码和关键词，返回计数及错误。"""
    root = Path(root)
    pdf_dir = root / 'pdf'
    pdf_dir.mkdir(parents=True, exist_ok=True)
    old = FileRepository(root).get_documents()
    seen = {r['source_url'] for r in old}
    client = PoliteClient()
    errors = []
    added = 0
    seeds = SEEDS + json.loads(Path(__file__).with_name('document_discovery.json').read_text(encoding='utf-8'))
    hashes = {r.get('content_hash') for r in old}
    duplicates = 0
    for seed in seeds:
        if stock_code and seed['stock_code'] != stock_code:
            continue
        if keyword and keyword not in seed['title']:
            continue
        url = seed['source_url']
        if url in seen:
            duplicates += 1
            continue
        try:
            if urlparse(url).hostname not in {'disc.static.szse.cn', 'static.cninfo.com.cn'}:
                raise ValueError('非交易所域名')
            body = client.get(url).content
            if not body.startswith(b'%PDF-') or b'%%EOF' not in body[-2048:]:
                raise ValueError('文件不是完整 PDF')
            digest = hashlib.sha256(body).hexdigest()
            if digest in hashes:
                duplicates += 1
                continue
            target = pdf_dir / (digest + '.pdf')
            if not target.exists():
                target.write_bytes(body)
            parsed = parse_pdf(target)
            record = dict(seed, doc_id=hashlib.sha256(url.encode()).hexdigest(), local_path=target.as_posix(),
                          content_hash=digest, pages=parsed['pages'], extracted_text='\n'.join(p['text'] for p in parsed['pages']),
                          scanned_or_empty=parsed['scanned_or_empty'], fetched_at=datetime.now().astimezone().isoformat())
            year = seed['published_at'][:4]
            record['coverage_type'] = 'research_period' if '2023' <= year <= '2025' else 'later_research_period_report'
            hashes.add(digest)
            old.append(record)
            added += 1
            (root / 'documents.json').write_text(json.dumps(old, ensure_ascii=False, indent=2), encoding='utf-8')
            print(seed['stock_code'], '页数', parsed['page_count'], '无文本', parsed['scanned_or_empty'], flush=True)
        except Exception as exc:
            errors.append({'url': url, 'error': str(exc)})
    return {'fetched': added, 'inserted': added, 'duplicates': duplicates, 'errors': errors}


def main():
    """采集内置公开年报目录并打印结果；无参数。"""
    result = collect_documents()
    print(json.dumps(result, ensure_ascii=False))
    if result['errors']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
