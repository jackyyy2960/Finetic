from typing import Callable, Any

# 定义一个类型别名，用于表示数据收集方法的签名
# 它接受一个 ts_code、start_date、end_date，并返回一个 DataFrame
# Callable[[str, str, str], pd.DataFrame]
# 为了更通用，我们使用 Any 来表示参数和返回值
FetcherMethod = Callable[..., Any]

class DataFetcherFactory:
    """
    根据数据类型和时间周期，返回相应的数据获取函数。

    """
    def __init__(self, collector_instance: Any):
        """
        Args:
            collector_instance (Any): 任何实现了数据获取方法的收集器实例。
        """
        self._collector = collector_instance
        # _fetchers 字典的键是字符串，值是可调用对象（函数）
        self._fetchers: dict[str, FetcherMethod] = {}

    def register_fetcher(self, data_type: str, time_frame: str, fetch_method: FetcherMethod) -> None:
        """
        注册新的数据获取方法。
        
        Args:
            data_type (str): 数据类型，例如 'stock'、'index'。
            time_frame (str): 时间周期，例如 'daily'、'5min'。
            fetch_method (FetcherMethod): 对应的数据获取函数。
        """
        key = f"{data_type}_{time_frame}"
        self._fetchers[key] = fetch_method
    
    def get_fetcher(self, data_type: str, time_frame: str) -> FetcherMethod:
        """
        获取指定数据类型和时间周期的函数。
        
        Args:
            data_type (str): 数据类型。
            time_frame (str): 时间周期。
        
        Returns:
            FetcherMethod: 对应的数据获取函数。
            
        Raises:
            ValueError: 如果指定的数据类型和时间周期组合未注册。
        """
        key = f"{data_type}_{time_frame}"
        fetcher = self._fetchers.get(key)
        if not fetcher:
            raise ValueError(f"No fetcher registered for type '{data_type}' and time frame '{time_frame}'")
        return fetcher