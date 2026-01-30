from typing import Any
import backtrader as bt

class FixedAllocationSizer(bt.Sizer):
    """
    简单的固定比例资金分配器
    每次交易将账户现金固定百分比用于开仓
    """
    params = (
        ('stake_percent', 0.99),  # 每次交易使用的资金比例，默认99%
        # ('risk_per_trade', 0.02),  # 可选：每次交易承担的最大风险比例
    )

    def _getsizing(self, comminfo, cash, data, isbuy):
        """
        计算买卖的股数/手数
        """

        # 获取当前收盘价
        price = data.close[0]

        if isbuy:
            # 1. 简单的资金管理：按固定百分比投入
            target_cash_amount = cash * self.p.stake_percent
            size = target_cash_amount // price

            if size > 0:
                print(f"[Portfolio] 账户现金: {cash:.2f}, 目标投入: {target_cash_amount:.2f} -> 决定买入 {int(size)} 股 @ {price:.2f}")
                return int(size)
            return 0
        
        return self.broker.getposition(data).size # type: ignore
    
class PortfolioManager:
    
    def __init__(self, sizer_class: bt.Sizer = FixedAllocationSizer, **kwargs) -> None: # type: ignore
        self.sizer_class = sizer_class
        self.sizer_params = kwargs

    def get_sizer(self):
        """
        返回Sizer类的实例和参数，供backtrader_engine使用
        """
        return self.sizer_class, self.sizer_params
