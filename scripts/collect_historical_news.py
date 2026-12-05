"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：历史新闻快照
负责人：待填写
学号：待填写
模块功能：从定向检索得到的公开地址采集历史财经新闻及证据。
对应实验：实验二
"""
import json
from collections import Counter
from pathlib import Path
from data_service.chinanews_crawler import crawl_chinanews
from data_service.repository import FileRepository
from scripts.collect_data import save_csv

TOPICS = {'原材料': ('碳酸锂', '锂盐'), '价格竞争': ('价格战', '降价'),
          '电池供需': ('动力电池', '装机量'), '政策': ('政策', '补贴', '购置税'),
          '经营风险': ('亏损', '风险'), '供应链': ('供应链', '停产'),
          '业绩': ('净利润', '营收', '业绩')}


def main():
    """抓取研究期候选正文，保留关联证据并汇总年度与主题覆盖。"""
    root = Path('data/sample')
    repo = FileRepository(root)
    old = repo.get_news()
    seen = [v for r in old for v in (r.get('source_url'), r.get('content_hash')) if v]
    candidates = Path(__file__).with_name('historical_news_urls.txt').read_text(encoding='utf-8-sig').splitlines()
    discovery = json.loads(Path(__file__).with_name('news_discovery.json').read_text(encoding='utf-8-sig'))
    candidates = list(dict.fromkeys(candidates + [item['url'] for item in discovery]))
    companies = repo.get_companies()
    stats = {}
    raw, found, _, errors = crawl_chinanews([], companies, max_items=len(candidates), existing=seen, urls=candidates, stats=stats)
    historical, associations = [], []
    for row in old + found:
        if not '2023-01-01' <= (row.get('published_at') or '')[:10] <= '2025-12-31':
            continue
        body = row['title'] + ' ' + row['content']
        row['topics'] = [label for label, terms in TOPICS.items() if any(term in body for term in terms)]
        # 主题相关仅关联到产业链，不自动分配给具体上市企业。
        direct = [c for c in companies if c['company_name'] in body]
        row['association_type'] = 'direct_mention' if direct else 'industry_related' if row['topics'] else 'unassociated'
        row['association_evidence'] = [c['company_name'] for c in direct] or row['topics']
        associations.extend({'news_id': row['news_id'], 'stock_code': c['stock_code']} for c in direct)
        historical.append(row)
    ids = {r['news_id'] for r in historical}
    published = [r for r in old if r['news_id'] not in ids] + historical
    root.joinpath('news.json').write_text(json.dumps(published, ensure_ascii=False, indent=2), encoding='utf-8')
    accepted = {r['source_url'] for r in historical}
    raw_path = root / 'news_history_raw.json'
    previous = json.loads(raw_path.read_text(encoding='utf-8')) if raw_path.exists() else []
    raw_path.write_text(json.dumps(previous + [x for x in raw if x['source_url'] in accepted], ensure_ascii=False), encoding='utf-8')
    existing = repo._load('news_companies')
    links = {(r['news_id'], r['stock_code']): r for r in existing + associations}
    save_csv(root / 'news_companies.csv', list(links.values()))
    report = dict(stats, total=len(historical), by_year=Counter(r['published_at'][:4] for r in historical),
                  by_type=Counter(r['association_type'] for r in historical),
                  by_topic=Counter(t for r in historical for t in r['topics']),
                  by_company={c['stock_code']: sum(x['stock_code'] == c['stock_code'] for x in associations) for c in companies}, errors=errors)
    root.joinpath('news_history_quality.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
