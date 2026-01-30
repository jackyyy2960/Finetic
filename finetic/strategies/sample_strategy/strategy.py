# QFL/strategies/sample_strategy/strategy.py
from finetic.common.base_strategy import BaseStrategy
import backtrader as bt

class SMACross(BaseStrategy):
    """
    简单的双均线交叉策略：
    当快线 (SMA10) 上穿 慢线 (SMA30) 时，买入。
    当快线 (SMA10) 下穿 慢线 (SMA30) 时，卖出。
    """
    params = (
        ('pfast', 10),
        ('pslow', 30),
    )

    def __init__(self):
        super().__init__()
        # 引用数据
        self.dataclose = self.datas[0].close
        self.order = None
        self.sma_fast = bt.indicators.SimpleMovingAverage(  # type: ignore
            self.datas[0], period=self.p.pfast
        )
        self.sma_slow = bt.indicators.SimpleMovingAverage(  # type: ignore
            self.datas[0], period=self.p.pslow
        )
        # 交叉指标
        self.crossover = bt.indicators.CrossOver(self.sma_fast, self.sma_slow)  # type: ignore

    def next(self):
        if self.order:
            return  # 正在处理订单，跳过

        if not self.position:  # 没有持仓
            if self.crossover > 0:
                # 快线上穿慢线：买入
                self.log(f'BUY CREATE @ {self.datas[0].datetime.date(0)} @ {self.dataclose[0]}')
                size = self.broker.getcash()*0.99 // self.dataclose[0]
                self.order = self.buy(size=size)

        elif self.crossover < 0:
            # 快线下穿慢线：卖出/平仓
            self.log(f'SELL CREATE @ {self.datas[0].datetime.date(0)} @ {self.dataclose[0]}')
            size = self.getposition().size
            self.order = self.sell(size=size)