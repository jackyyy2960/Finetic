from typing import TypeVar, Type, Any, Callable

# 定义一个类型变量，用于表示 Collector 类的实例
T = TypeVar('T', bound=Any)
# 为了更通用，我们使用 Any 来表示参数和返回值
FetcherMethod = Callable[..., Any]

class CollectorFactory:
    """
    根据数据源名称创建对应的实例
    """
    _collectors:dict[str, Type[T]] = {} # type: ignore

    @classmethod
    def register_collector(cls, source_name: str, collector_class: Type[T]) -> None:
        cls._collectors[source_name] = collector_class

    @classmethod
    def create_collector(cls, source_name: str, **kwargs: Any) -> T: # type: ignore
        collector_class = cls._collectors.get(source_name)
        if not collector_class:
            raise ValueError(f"数据源: {source_name} 未注册")
        return collector_class(**kwargs)