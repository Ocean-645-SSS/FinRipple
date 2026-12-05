"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：网络访问辅助
负责人：待填写
学号：待填写
模块功能：遵守 robots、限制请求频率和超时并记录失败。
对应实验：实验二
"""
import logging
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import requests

logger = logging.getLogger(__name__)


class PoliteClient:
    """遵守目标域 robots 及访问限制的 HTTP 客户端。"""
    def __init__(self, delay=1.0, timeout=15, retries=2):
        """配置秒级间隔、超时与重试；不访问网络。"""
        self.delay, self.timeout, self.retries = delay, timeout, retries
        self.session = requests.Session()
        self.agent = 'FinRippleResearchBot/1.0'
        self.session.headers.update({'User-Agent': self.agent})
        self.robots = {}
        self.last_request = 0.0

    def _request(self, url):
        """执行限速 GET；url 为目标地址，返回响应，失败抛出异常。"""
        for attempt in range(self.retries + 1):
            try:
                time.sleep(max(0, self.delay - (time.monotonic() - self.last_request)))
                self.last_request = time.monotonic()
                response = self.session.get(url, timeout=self.timeout, allow_redirects=False)
                response.raise_for_status()
                if response.is_redirect:
                    raise RuntimeError('拒绝未经 robots 检查的重定向')
                return response
            except requests.RequestException as exc:
                if isinstance(exc, requests.HTTPError) and exc.response is not None and exc.response.status_code in (404, 403, 401, 429):
                    raise
                logger.exception('请求失败 %s 第 %s 次', url, attempt + 1)
                if attempt == self.retries:
                    raise
                time.sleep(2 ** attempt)

    def get(self, url):
        """检查 robots 后获取页面；url 为 HTTPS 地址，返回响应；无法核实权限时拒绝请求。"""
        parsed = urlparse(url)
        if parsed.scheme != 'https' or not parsed.hostname:
            raise ValueError('仅支持 HTTPS')
        origin = f'{parsed.scheme}://{parsed.netloc}'
        if origin not in self.robots:
            try:
                response = self._request(origin + '/robots.txt')
            except requests.HTTPError as exc:
                # robots 明确返回 404 表示文件不存在；其他错误继续拒绝。
                if exc.response is None or exc.response.status_code != 404:
                    raise
                response = None
            if response is not None and '<html' in response.text.lower():
                raise PermissionError('robots 返回 HTML，无法确认访问规则')
            parser = RobotFileParser()
            parser.parse(response.text.splitlines() if response is not None else [])
            self.robots[origin] = parser
        if not self.robots[origin].can_fetch(self.agent, url):
            raise PermissionError('robots.txt 不允许访问 ' + url)
        return self._request(url)
