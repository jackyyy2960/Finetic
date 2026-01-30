from abc import ABC, abstractmethod
import pandas as pd

from typing import Optional, Union

class FactorBase(ABC):
    """
    因子基类，定义所有因子类的公共接口和属性。
    """
    def __init__(self, factor_name: Optional[str]=None, params: dict={}, dependency_factors: Optional[list[str]] = None):
        # 命名使用默认使用类名
        self.factor_name: str = factor_name or self.__class__.__name__
        self.dependency_factors: list[str] = dependency_factors if dependency_factors else []
        self.params: dict = params
        
        if self.params:
            self.factor_name = self._generate_id()

    def _generate_id(self) -> str:
        """
        根据参数生成唯一标识符，用于区分不同配置的因子实例。
        """
        param_str = "_".join(f"{k}{v}" for k, v in sorted(self.params.items()))
        return f"{self.factor_name}_{param_str}"

    def _align_all_data(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        对齐所有输入数据的索引，确保它们具有相同的时间范围和标的代码。

        Args:
            data (dict[str, pd.DataFrame]): 包含所需数据的字典，键为数据名称，值为对应的 DataFrame。

        Returns:
            dict[str, pd.DataFrame]: 对齐后的数据字典。
        """
        common_index = None
        for df in data.values():
            if common_index is None:
                common_index, common_columns = df.index, df.columns
            else:
                common_index = common_index.intersection(df.index)
                common_columns = common_columns.intersection(df.columns)
        
        return {key: df.loc[common_index, common_columns].sort_index(axis=0).sort_index(axis=1) for key, df in data.items()} # type: ignore
    
    def _validate_dependency_factors(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        Args:
            data (dict[str, pd.DataFrame]): 包含所需数据的字典，键为数据名称，值为对应的 DataFrame。
        
        Returns:
            dict[str, pd.DataFrame]: 仅包含依赖因子的对齐数据字典。
        """
        missing = [dep for dep in self.dependency_factors if dep not in data]
        if missing:
            raise ValueError(f"[{self.factor_name}] 缺失必要的数据依赖: {missing}")
        
        # 性能优化：仅保留需要的列，防止数据池过大导致内存浪费
        return {dep: data[dep] for dep in self.dependency_factors}

    def check_data(self, df: pd.DataFrame) -> bool:
        """
        检查输入数据的有效性。

        Args:
            df (pd.DataFrame): 需要检查的数据。

        Returns:
            bool: 如果数据有效则返回 True，否则返回 False。
        """
        return not df.empty and df.isnull().sum().sum() == 0
    
    @abstractmethod
    def calculate(self, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
        """
        计算因子值的抽象方法，必须在子类中实现。

        Args:
            data (dict[str, pd.DataFrame]): 包含所需数据的字典，键为数据名称，值为对应的 DataFrame。

        Returns:
            pd.DataFrame: 计算得到的因子值。
        """
        pass

    def _post_process(self, factor_df: pd.DataFrame, method: str="zscore") -> pd.DataFrame:
        """
        计算完因子后需要进行去极值与标准化,并且剔除缺失值
        1. 去极值：中位数的正负3MAD缩尾
        2. 标准化：zscore，减去均值再除以标准差从而消除量纲
        """
        factor_df = factor_df.astype(float)
        factor_df = factor_df.dropna(how='all', axis=0)
        median = factor_df.median(axis=1, skipna=True)
        mad = factor_df.sub(median, axis=0).abs().median(axis=1)
        up = median + 3 * 1.4826 * mad
        down = median - 3 * 1.4826 * mad
        factor_df = factor_df.clip(lower=down,upper=up, axis=0)

        if method == "zscore":
            factor_df = factor_df.sub(factor_df.mean(axis=1), axis=0).div(factor_df.std(axis=1), axis=0)
        
        return factor_df
    
    def _apply_mask(self, factor_df: pd.DataFrame, mask: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        """
        应用股票池掩码，剔除北交所、停牌或不符合条件的股票。
        """
        if mask is not None:
            # 确保 mask 和 factor_df 索引对齐
            common_idx = factor_df.index.intersection(mask.index)
            common_cols = factor_df.columns.intersection(mask.columns)
            # 不在 mask 中的或 mask 值为 False 的全部设为 NaN
            factor_df = factor_df.loc[common_idx, common_cols].where(mask)
        return factor_df

    def run(self, data: Union[pd.DataFrame, dict[str, pd.DataFrame]]) -> pd.DataFrame:
        if isinstance(data, pd.DataFrame):
            if len(self.dependency_factors) == 1:
                data_dict = {self.dependency_factors[0]: data}
            else:
                raise ValueError("单个 DataFrame 输入仅适用于单一依赖因子的情况。")
        else:
            data_dict = data

        filtered_data = self._validate_dependency_factors(data_dict)
        aligned_data = self._align_all_data(filtered_data)
        res = self.calculate(aligned_data)
        res = self._post_process(res)

        return res