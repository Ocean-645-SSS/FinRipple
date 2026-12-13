"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：新浪行情子进程
负责人：待填写
学号：待填写
模块功能：隔离新浪行情请求，使调用方可终止超时。
对应实验：实验一、实验二
"""
import sys
import akshare as ak


def main():
    """读取命令行股票代码及日期，向标准输出写入原始 JSON；失败返回非零状态。"""
    symbol, start, end = sys.argv[1:4]
    frame = ak.stock_zh_a_daily(symbol=symbol, start_date=start, end_date=end, adjust=sys.argv[4] if len(sys.argv) > 4 else '')
    print(frame.to_json(orient='records', date_format='iso', force_ascii=False))


if __name__ == '__main__':
    main()
