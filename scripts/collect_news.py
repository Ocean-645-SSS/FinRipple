"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：新闻采集命令
负责人：待填写
学号：待填写
模块功能：保存中新网财经列表新闻、原始页面和企业关联。
对应实验：实验二
"""
import csv
import json
from pathlib import Path
from data_service.chinanews_crawler import crawl_chinanews
from data_service.repository import FileRepository


def main():
    """采集新能源相关关键词，输出去重后的新闻和原始网页；无参数。"""
    root = Path('data/sample')
    repo = FileRepository(root)
    old = repo.get_news()
    seen = [x for row in old for x in (row.get('source_url'), row.get('content_hash')) if x]
    stats = {}
    raw, rows, links, errors = crawl_chinanews(['新能源', '电池', '锂', '汽车'], repo.get_companies(), 30, seen, stats=stats)
    raw_path = root / 'news_raw.json'
    previous_raw = json.loads(raw_path.read_text(encoding='utf-8')) if raw_path.exists() else []
    raw_path.write_text(json.dumps(previous_raw + raw, ensure_ascii=False, indent=2), encoding='utf-8')
    (root / 'news.json').write_text(json.dumps(old + rows, ensure_ascii=False, indent=2), encoding='utf-8')
    associations = repo._load('news_companies') + links
    with (root / 'news_companies.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['news_id', 'stock_code'])
        writer.writeheader()
        writer.writerows(associations)
    print(json.dumps({'added': len(rows), 'duplicates': stats['duplicates'], 'associations': len(links), 'errors': errors}, ensure_ascii=False))


if __name__ == '__main__':
    main()
