"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：Flask 数据接口
负责人：待填写
学号：待填写
模块功能：以 Blueprint 提供文件数据查询与文献解析接口。
对应实验：实验一、实验二
"""
import tempfile
from pathlib import Path
from flask import Blueprint, current_app, jsonify, request
from .cleaner import iso_date, stock_code
from .pdf_parser import parse_pdf
from .repository import FileRepository

bp = Blueprint('data_service', __name__, url_prefix='/api')


def response(data=None, message='success', status=200):
    """生成统一 JSON；输入数据、消息、HTTP 状态，返回 Flask 响应。"""
    return jsonify({'code': status, 'message': message, 'data': data}), status


def repository():
    """返回应用配置中的 Repository；无配置时使用默认文件目录。"""
    return current_app.config.get('DATA_REPOSITORY') or FileRepository(current_app.config.get('DATA_DIR', 'data/sample'))


def query_args():
    """解析公共查询参数；返回代码列表、日期范围和分页参数，参数非法抛 ValueError。"""
    code = request.args.get('stock_code')
    codes = [stock_code(code)] if code else None
    start, end = request.args.get('start_date'), request.args.get('end_date')
    start = iso_date(start) if start else None
    end = iso_date(end) if end else None
    if start and end and start > end:
        raise ValueError('start_date 不能晚于 end_date')
    limit, offset = int(request.args.get('limit', 100)), int(request.args.get('offset', 0))
    if not 1 <= limit <= 1000 or offset < 0:
        raise ValueError('limit 应为 1 至 1000，offset 不能为负')
    return codes, start, end, limit, offset


@bp.errorhandler(ValueError)
def bad_request(error):
    """处理参数错误；输入异常，返回 400 JSON。"""
    return response(None, str(error), 400)


@bp.errorhandler(Exception)
def internal_error(error):
    """记录未处理错误；输入异常，返回不泄露内部细节的 500 JSON。"""
    current_app.logger.exception('数据接口失败')
    return response(None, '数据服务内部错误', 500)


@bp.get('/companies')
def companies():
    """查询企业；可选 stage，返回 items 及分页总数。"""
    _, _, _, limit, offset = query_args()
    stage = request.args.get('stage')
    rows = [r for r in repository().get_companies() if not stage or r.get('stage_id') == stage]
    return response({'items': rows[offset:offset + limit], 'total': len(rows)})


@bp.get('/stocks')
def stocks():
    """查询行情；支持代码、日期与分页，返回 items 和 total。"""
    codes, start, end, limit, offset = query_args()
    rows = repository().get_stock_prices(codes, start, end)
    return response({'items': rows[offset:offset + limit], 'total': len(rows)})


@bp.get('/news')
def news():
    """查询新闻；支持代码、日期、关键词及分页，返回 items 和 total。"""
    codes, start, end, limit, offset = query_args()
    keyword = request.args.get('keyword', '')
    rows = [r for r in repository().get_news(codes, start, end) if keyword in r.get('title', '') or keyword in r.get('content', '')]
    return response({'items': rows[offset:offset + limit], 'total': len(rows)})


@bp.get('/data/query')
def data_query():
    """按数据集查询；支持 companies、stocks、financials、news、documents，返回分页结果。"""
    codes, start, end, limit, offset = query_args()
    repo, dataset = repository(), request.args.get('dataset')
    if dataset == 'companies':
        rows = repo.get_companies()
    elif dataset == 'stocks':
        rows = repo.get_stock_prices(codes, start, end)
    elif dataset == 'financials':
        rows = repo.get_financials(codes, end)
        if start:
            rows = [r for r in rows if r.get('period_end') and r['period_end'] >= start]
    elif dataset == 'news':
        rows = repo.get_news(codes, start, end)
    elif dataset == 'documents':
        rows = repo.get_documents(codes)
    else:
        raise ValueError('未知 dataset')
    keyword = request.args.get('keyword', '')
    if keyword:
        rows = [r for r in rows if keyword in (r.get('title') or '') or keyword in (r.get('content') or '')]
    return response({'items': rows[offset:offset + limit], 'total': len(rows)})


@bp.post('/documents/upload')
def document_upload():
    """校验并解析 PDF；按哈希保存文献和页级文本，返回文档标识及正文。"""
    import hashlib
    import json
    from datetime import datetime
    code = stock_code(request.form.get('stock_code', ''))
    upload = request.files.get('file')
    if not upload or not upload.filename.lower().endswith('.pdf'):
        raise ValueError('请选择 PDF 文件')
    data = upload.stream.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024 or not data.startswith(b'%PDF-'):
        raise ValueError('PDF 超过 10 MiB 或文件格式无效')
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory) / 'upload.pdf'
        temp.write_bytes(data)
        try:
            parsed = parse_pdf(temp)
        except Exception as exc:
            raise ValueError('PDF 无法解析') from exc
    digest = hashlib.sha256(data).hexdigest()
    root = Path(current_app.config.get('DATA_DIR', 'data/sample'))
    root.joinpath('pdf').mkdir(parents=True, exist_ok=True)
    path = root / 'pdf' / (digest + '.pdf')
    if not path.exists():
        path.write_bytes(data)
    text = '\n'.join(p['text'] for p in parsed['pages'])
    record = {'doc_id': digest, 'stock_code': code, 'title': Path(upload.filename).name,
              'published_at': None, 'source_url': None, 'local_path': path.as_posix(),
              'extracted_text': text, 'pages': parsed['pages'], 'scanned_or_empty': parsed['scanned_or_empty'],
              'fetched_at': datetime.now().astimezone().isoformat(), 'content_hash': digest}
    repo = repository()
    if repo.__class__.__name__ == 'MySQLRepository':
        from .database import connect, batch_upsert
        connection = connect()
        try:
            batch_upsert(connection, 'documents', [record])
        finally:
            connection.close()
    else:
        existing = {r['doc_id']: r for r in FileRepository(root).get_documents()}
        existing[digest] = record
        (root / 'documents.json').write_text(json.dumps(list(existing.values()), ensure_ascii=False, indent=2), encoding='utf-8')
    return response({'doc_id': digest, 'text': text, 'page_count': parsed['page_count'], 'scanned_or_empty': parsed['scanned_or_empty']})


@bp.post('/crawl')
def crawl():
    """触发白名单新闻或公告采集；请求 JSON，返回数量及错误。"""
    import csv
    import json
    from .chinanews_crawler import crawl_chinanews
    from .sina_announcements import collect_announcements
    body = request.get_json(silent=True) or {}
    source = body.get('source_type')
    if source not in ('news', 'document'):
        raise ValueError('source_type 必须为 news 或 document')
    pages = body.get('max_pages', 1)
    if not isinstance(pages, int) or not 1 <= pages <= (1 if source == 'news' else 5):
        raise ValueError('新闻只支持一页，公告支持 1 至 5 页')
    keyword = body.get('keyword', '')
    if not isinstance(keyword, str) or len(keyword) > 100:
        raise ValueError('关键词无效')
    code = stock_code(body['stock_code']) if body.get('stock_code') else None
    start = iso_date(body['start_date']) if body.get('start_date') else None
    end = iso_date(body['end_date']) if body.get('end_date') else None
    if start and end and start > end:
        raise ValueError('start_date 不能晚于 end_date')
    directory = Path(current_app.config.get('DATA_DIR', 'data/sample'))
    directory.mkdir(parents=True, exist_ok=True)
    repo = repository()
    try:
        if source == 'document':
            if not code:
                raise ValueError('公告采集需要 stock_code')
            result = collect_announcements(code, directory, keyword, start, end, max_pages=pages)
            rows = FileRepository(directory).get_documents()
            table = 'documents'
            links = []
        else:
            previous = repo.get_news()
            seen = [x for row in previous for x in (row.get('source_url'), row.get('content_hash')) if x]
            companies = repo.get_companies()
            matches = [c for c in companies if c.get('stock_code') == code] if code else []
            words = [keyword] if keyword else ([matches[0]['company_name']] if matches else ['新能源', '电池', '锂', '汽车'])
            stats = {}
            raw, rows, links, errors = crawl_chinanews(words, companies, 30, seen, stats=stats)
            if start or end:
                rows = [row for row in rows if (not start or row['published_at'][:10] >= start) and (not end or row['published_at'][:10] <= end)]
                allowed = {row['news_id'] for row in rows}
                urls = {row['source_url'] for row in rows}
                raw = [page for page in raw if page['source_url'] in urls]
                links = [link for link in links if link['news_id'] in allowed]
            if code:
                accepted = {link['news_id'] for link in links if link['stock_code'] == code}
                rows = [row for row in rows if row['news_id'] in accepted]
                urls = {row['source_url'] for row in rows}
                raw = [page for page in raw if page['source_url'] in urls]
                links = [link for link in links if link['news_id'] in accepted]
            raw_path = directory / 'news_raw.json'
            previous_raw = json.loads(raw_path.read_text(encoding='utf-8')) if raw_path.exists() else []
            raw_path.write_text(json.dumps(previous_raw + raw, ensure_ascii=False, indent=2), encoding='utf-8')
            result = {'fetched': stats['examined'], 'inserted': len(rows), 'duplicates': stats['duplicates'], 'errors': errors}
            table = 'news'
            if repo.__class__.__name__ != 'MySQLRepository':
                (directory / 'news.json').write_text(json.dumps(previous + rows, ensure_ascii=False, indent=2), encoding='utf-8')
                old_links = FileRepository(directory)._load('news_companies')
                with (directory / 'news_companies.csv').open('w', encoding='utf-8', newline='') as handle:
                    writer = csv.DictWriter(handle, fieldnames=['news_id', 'stock_code'])
                    writer.writeheader()
                    writer.writerows(old_links + links)
        if repo.__class__.__name__ == 'MySQLRepository':
            from .database import connect, batch_upsert
            connection = connect()
            try:
                batch_upsert(connection, table, rows)
                if links:
                    batch_upsert(connection, 'news_companies', links)
            finally:
                connection.close()
        return response(result)
    except (ValueError, KeyError):
        raise
    except Exception:
        current_app.logger.exception('采集失败')
        return response(None, '数据来源不可访问或采集失败', 502)


@bp.get('/data/quality')
def data_quality():
    """查询行情质量；返回当前已存行情的检查结果，不推断历史采集成功率。"""
    from .quality_report import summarize
    return response(summarize(repository()))

@bp.get('/financials')
def financials():
    """按股票和截止日查询已公开财务，支持分页；返回 items 和 total。"""
    codes, start, end, limit, offset = query_args()
    rows = repository().get_financials(codes, end)
    if start:
        rows = [r for r in rows if r.get('period_end') and r['period_end'] >= start]
    return response({'items': rows[offset:offset + limit], 'total': len(rows)})


@bp.get('/documents')
def documents():
    """按股票、关键词和发布时间查询文献，支持分页。"""
    codes, start, end, limit, offset = query_args()
    keyword = request.args.get('keyword', '')
    rows = [r for r in repository().get_documents(codes) if keyword in r.get('title', '')
            and (not start or (r.get('published_at') and r['published_at'][:10] >= start))
            and (not end or (r.get('published_at') and r['published_at'][:10] <= end))]
    return response({'items': rows[offset:offset + limit], 'total': len(rows)})
