from .factorys import CollectorFactory
from .tushare_collector import TushareCollector

CollectorFactory.register_collector('tushare', TushareCollector)