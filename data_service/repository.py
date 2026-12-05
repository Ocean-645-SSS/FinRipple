"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：文件数据访问
负责人：待填写
学号：待填写
模块功能：按统一契约查询 CSV 和 JSON 文件。
对应实验：实验一、实验二
"""
import csv
import json
from pathlib import Path


class FileRepository:
    """读取数据目录；root 为样本或运行时目录，不在导入时执行 I/O。"""
    def __init__(self, root='data/sample'):
        """初始化文件路径；root 为数据目录，无返回值。"""
        self.root = Path(root)

    def _load(self, name):
        """读取指定数据集；name 为内部固定名称，返回字典列表；缺失文件视为空数据。"""
        path = self.root / (name + ('.json' if name in ('news', 'documents', 'events', 'graph_nodes', 'relations', 'predictions') else '.csv'))
        if not path.exists():
            return []
        with path.open(encoding='utf-8-sig', newline='') as handle:
            rows = json.load(handle) if path.suffix == '.json' else list(csv.DictReader(handle))
        # CSV 空字段代表缺失；数值字段转换为 JSON 数字，保留股票代码前导零。
        numeric = {'open', 'high', 'low', 'close', 'volume', 'amount', 'turnover', 'change_pct',
                   'revenue', 'net_profit', 'assets', 'liabilities', 'operating_cash_flow', 'debt_ratio', 'gross_margin', 'net_profit_growth'}
        for row in rows:
            for key, value in row.items():
                if value == '':
                    row[key] = None
                elif key in numeric and isinstance(value, str):
                    row[key] = float(value)
        return rows

    def get_companies(self):
        """查询企业；无参数，返回企业字典列表。"""
        return self._load('companies')

    def get_stock_prices(self, stock_codes=None, start_date=None, end_date=None):
        """查询行情；代码列表和日期区间均可选，返回符合条件的字典列表。"""
        rows = self._load('stock_prices')
        return [r for r in rows if (not stock_codes or r.get('stock_code') in stock_codes)
                and (not start_date or r.get('trade_date', '') >= start_date)
                and (not end_date or r.get('trade_date', '') <= end_date)]

    def get_financials(self, stock_codes=None, as_of_date=None):
        """查询财务；只返回 as_of_date 当日及之前已披露记录，缺少披露日期时排除。"""
        rows = self._load('financials') + self._load('financials_quarterly')
        return [r for r in rows if (not stock_codes or r.get('stock_code') in stock_codes)
                and (not as_of_date or (r.get('disclosure_date') and r['disclosure_date'] <= as_of_date and ('available_from' not in r or (r.get('available_from') and r['available_from'] <= as_of_date))))]

    def get_news(self, stock_codes=None, start_date=None, end_date=None):
        """查询新闻；按关联表和包含端点的日期区间筛选，返回新闻列表。"""
        rows = self._load('news')
        ids = {r['news_id'] for r in self._load('news_companies') if r.get('stock_code') in (stock_codes or [])}
        return [r for r in rows if (not stock_codes or r.get('news_id') in ids)
                and (not start_date or (r.get('published_at') or '')[:10] >= start_date)
                and (not end_date or (r.get('published_at') or '')[:10] <= end_date)]

    def get_documents(self, stock_codes=None):
        """查询文献；stock_codes 为可选代码列表，返回文献列表。"""
        return [r for r in self._load('documents') if not stock_codes or r.get('stock_code') in stock_codes]

    def get_graph(self):
        """读取 A 维护的图谱；无参数，返回 nodes 和 edges。"""
        return {'nodes': self._load('graph_nodes'), 'edges': self._load('relations')}

    def get_events(self, start_date=None, end_date=None):
        """读取 A 维护的事件；日期区间可选，返回事件列表。"""
        return [r for r in self._load('events') if (not start_date or (r.get('published_at') or '')[:10] >= start_date)
                and (not end_date or (r.get('published_at') or '')[:10] <= end_date)]

    def save_predictions(self, records):
        """按公共主键保存预测；records 为记录列表，返回记录数。"""
        existing = self._load('predictions')
        key = lambda r: (r['run_id'], r['stock_code'], r['as_of_date'], r['model_type'])
        rows = {key(r): r for r in existing}
        rows.update({key(r): r for r in records})
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / 'predictions.json').write_text(json.dumps(list(rows.values()), ensure_ascii=False, indent=2), encoding='utf-8')
        return len(records)
