"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：股票行情采集
负责人：待填写
学号：待填写
模块功能：从东方财富或新浪采集不复权行情并统一单位。
对应实验：实验一、实验二
"""
import json
import logging
import subprocess
import sys
from datetime import datetime
from .cleaner import stock_code, iso_date, clean_prices

logger = logging.getLogger(__name__)


def fetch_prices(code, start_date, end_date, retries=1):
    """采集单只不复权行情；代码、日期、重试次数为输入，返回标准数据及质量统计。"""
    import akshare as ak
    code = stock_code(code)
    start_date, end_date = iso_date(start_date), iso_date(end_date)
    if start_date > end_date:
        raise ValueError('起始日期晚于结束日期')
    errors = []
    rows = None
    # 新浪成交量已是股；单独进程设置硬超时，防止第三方接口长时间阻塞。
    if code.endswith(('.SH', '.SZ')):
        try:
            symbol = code[-2:].lower() + code[:6]
            process = subprocess.run([sys.executable, '-m', 'data_service.sina_worker', symbol, start_date.replace('-', ''), end_date.replace('-', '')], capture_output=True, timeout=30, check=True, encoding='utf-8')
            rows = json.loads(process.stdout)
            for row in rows:
                row['trade_date'] = row.pop('date')[:10]
                row.update(stock_code=code, adjust_type='none', source_url=f'https://finance.sina.com.cn/realstock/company/{symbol}/hisdata_klc2/klc_kl.js', fetched_at=datetime.now().astimezone().isoformat())
        except (subprocess.SubprocessError, ValueError) as exc:
            errors.append('新浪: ' + str(exc))
            logger.warning('新浪行情失败 %s: %s', code, exc)
    if rows is None:
        for attempt in range(retries + 1):
            try:
                frame = ak.stock_zh_a_hist(symbol=code[:6], period='daily', start_date=start_date.replace('-', ''), end_date=end_date.replace('-', ''), adjust='', timeout=15)
                mapping = {'日期': 'trade_date', '开盘': 'open', '收盘': 'close', '最高': 'high', '最低': 'low', '成交量': 'volume', '成交额': 'amount', '换手率': 'turnover', '涨跌幅': 'change_pct'}
                rows = frame.rename(columns=mapping).to_dict('records')
                for row in rows:
                    row.update(stock_code=code, adjust_type='none', source_url='https://quote.eastmoney.com/', fetched_at=datetime.now().astimezone().isoformat())
                    # 东方财富成交量以手计；转换为股，百分数转换为小数。
                    row['volume'] = float(row['volume']) * 100
                    for field in ('turnover', 'change_pct'):
                        if row.get(field) is not None:
                            row[field] = float(row[field]) / 100
                break
            except Exception as exc:
                errors.append('东方财富: ' + str(exc))
                logger.warning('东方财富行情失败 %s 第 %s 次: %s', code, attempt + 1, exc)
    if rows is None:
        raise RuntimeError('; '.join(errors))
    return clean_prices(rows)


def fetch_many(codes, start_date, end_date):
    """批量采集；输入股票列表及日期，返回记录和失败列表。"""
    rows, errors = [], []
    for code in codes:
        try:
            data, _ = fetch_prices(code, start_date, end_date)
            rows.extend(data)
        except Exception as exc:
            errors.append({'stock_code': code, 'error': str(exc)})
    return rows, errors
