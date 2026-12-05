"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：碳酸锂期货代理数据采集
负责人：待填写
学号：待填写
模块功能：采集 LC0 主力连续行情，明确标注为期货而不是现货价格。
对应实验：实验二
"""
from datetime import datetime
from pathlib import Path
import akshare as ak


def main():
    """采集 2023—2025 年主力连续期货日线并保存 CSV；请求失败抛出异常。"""
    frame = ak.futures_zh_daily_sina(symbol='LC0')
    frame['date'] = frame['date'].astype(str)
    frame = frame[(frame['date'] >= '2023-01-01') & (frame['date'] <= '2025-12-31')].copy()
    frame['series_type'] = 'lithium_carbonate_futures_continuous_proxy'
    frame['source_url'] = 'https://finance.sina.com.cn/futures/quotes/LC0.shtml'
    frame['fetched_at'] = datetime.now().astimezone().isoformat()
    path = Path('data/sample/lithium_futures_proxy.csv')
    frame.to_csv(path, index=False, encoding='utf-8')
    print('rows', len(frame), 'start', frame['date'].min(), 'end', frame['date'].max())


if __name__ == '__main__':
    main()
