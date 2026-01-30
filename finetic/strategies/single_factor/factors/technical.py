import pandas as pd
from finetic.strategies.single_factor.core.factor_base import FactorBase

class MomentumFactor(FactorBase):
    def __init__(self, name, window:int=10):
        super().__init__(factor_name=name, dependency_factors=["close"], params={"window": window})

    def calculate(self, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
        close_prices = data["close"]
        return close_prices.pct_change(periods=self.params["window"])
    
class VolumeFactor(FactorBase):
    def __init__(self, name, window: int = 20):
        super().__init__(factor_name=name, dependency_factors=["volume"], params={"window": window})

    def calculate(self, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
        volume = data["volume"]
        return volume.rolling(window=self.params["window"]).mean()
    
class CombineFactor(FactorBase):
    def __init__(self, name, dependencies=['Alpha_A_window10', 'Alpha_B_window20']):
        super().__init__(factor_name=name, dependency_factors=dependencies)

    def calculate(self, data):
        # 简单等权复合：50% 价格动量 + 50% 成交量动量
        # 因为数据在 FactorBase.run 中已经标准化，这里可以直接相加
        return 0.5 * data['Alpha_A_window10'] + 0.5 * data['Alpha_B_window20']