"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：跨类型质量统计
负责人：待填写
学号：待填写
模块功能：汇总行情、财务、新闻和公告覆盖与缺失情况。
对应实验：实验一、实验二
"""
from .cleaner import clean_prices


def summarize(repository):
    """读取公共 Repository，返回各数据集条数、缺失与行情质量统计。"""
    stocks = repository.get_stock_prices()
    _, prices = clean_prices(stocks)
    financials = repository.get_financials()
    news = repository.get_news()
    documents = repository.get_documents()
    def missing(rows, fields):
        """计算字段缺失数量及比例，空集合比例返回 None。"""
        return {field: {'count': sum(row.get(field) is None or row.get(field) == '' for row in rows),
                        'ratio': sum(row.get(field) is None or row.get(field) == '' for row in rows) / len(rows) if rows else None}
                for field in fields}
    prices['datasets'] = {
        'companies': {'count': len(repository.get_companies())},
        'financials': {'count': len(financials), 'missing': missing(financials, ('period_end', 'disclosure_date', 'available_from', 'revenue', 'net_profit', 'assets', 'liabilities', 'operating_cash_flow'))},
        'news': {'count': len(news), 'missing': missing(news, ('title', 'content', 'published_at', 'source_url'))},
        'documents': {'count': len(documents), 'missing': missing(documents, ('title', 'published_at', 'source_url', 'extracted_text'))},
    }
    return prices
