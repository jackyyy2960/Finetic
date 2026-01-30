from backtrader import Strategy
from finetic.common.logging_config import get_logger
import inspect

class BaseStrategy(Strategy):

    def __init__(self):
        strategy_name = self.__class__.__name__
        self.logger = get_logger(f'strategy.{strategy_name}')
        super().__init__()

    def notify_order(self, order):
        ''' 接收订单通知，处理订单状态变化 '''
        if order.status in [order.Submitted, order.Accepted]:
            # 订单已提交或已被经纪商接受，无需通知
            return

        # 检查订单是否已完成
        if order.status in [order.Completed]:
            if order.isbuy():
                self.log(f'买入执行, 价格: {order.executed.price:.2f}, '
                         f'成本: {order.executed.value:.2f}, '
                         f'佣金: {order.executed.comm:.2f}')

            elif order.issell():
                self.log(f'卖出执行, 价格: {order.executed.price:.2f}, '
                         f'成本: {order.executed.value:.2f}, '
                         f'佣金: {order.executed.comm:.2f}')

            self.bar_executed = len(self) # 记录执行的 bar 序号

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单取消/保证金不足/拒绝')

        # 清除订单追踪
        self.order = None

    def log(self, txt, dt=None):
        ''' 修正后的策略日志函数 '''
        # 优先使用传入的日期，否则使用当前数据的日期
        dt = dt or self.datas[0].datetime.date(0)
        self.logger.info(f'{dt.isoformat()}, {txt}')