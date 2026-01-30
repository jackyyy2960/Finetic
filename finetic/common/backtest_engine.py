import backtrader as bt
import pandas as pd
from typing import Type, Any, Dict

from finetic.common.portfolio import PortfolioManager
from finetic.common.analyzer import get_basic_metrics

class BacktestEngine:
    """
    统一的回测引擎封装，处理 backtrader 的配置和运行。
    """
    def __init__(self, initial_cash: float = 100000.0, commission: float = 0.001):
        self.cerebro = bt.Cerebro()
        self.cerebro.broker.setcash(initial_cash)
        self.cerebro.broker.setcommission(commission=commission)
        self.initial_cash = initial_cash

    def add_data(self, df: pd.DataFrame, name: str = 'main_data') -> None:
        """添加数据源（这里使用 Pandas DataFeed）"""
        data = bt.feeds.PandasData(dataname=df, name=name) # type: ignore
        self.cerebro.adddata(data)

    def add_strategy(self, strategy_class: Type[bt.Strategy], **kwargs: Any) -> None:
        """添加策略和其参数"""
        self.cerebro.addstrategy(strategy_class, **kwargs)

    def add_portfolio_manager(self, manager: PortfolioManager) -> None:
        """添加组合管理器（Sizer）"""
        sizer_class, params = manager.get_sizer()
        self.cerebro.addsizer(sizer_class, **params)

    def add_standard_analyzers(self) -> None:
        """添加标准分析器，用于结果提取"""
        self.cerebro.addanalyzer(bt.analyzers.SharpeRatio_A, _name='SharpeRatio',timeframe=bt.TimeFrame.Days, riskfreerate=0.02) # type: ignore
        self.cerebro.addanalyzer(bt.analyzers.DrawDown, _name='DrawDown')
        self.cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='TradeAnalyzer')
        # self.cerebro.addanalyzer(bt.analyzers.PeriodStats, _name='PeriodStats')

    def use_coc(self) -> None:
        """启用 COC 计算（如果需要）"""
        if self.cerebro.broker.p.coo is True:
            raise ValueError("COO 已启用，不能设置COC")
        self.cerebro.broker.set_coc(True)
    
    def use_coo(self) -> None:
        """启用 COO 计算（如果需要）"""
        if self.cerebro.broker.p.coc is True:
            raise ValueError("COC 已启用，不能设置COO")
        self.cerebro.broker.set_coo(True)

    def run(self) -> Dict[str, float]:
        """运行回测，返回格式化的性能指标"""
        self.add_standard_analyzers()
        print(f"开始回测，初始资金: {self.initial_cash:.2f}")
        
        results = self.cerebro.run()
        final_value = self.cerebro.broker.getvalue()
        # 使用自定义分析器格式化结果
        metrics = get_basic_metrics(results)
        print("\n--- 回测结果摘要 ---")
        print(pd.Series(metrics))
        
        return final_value