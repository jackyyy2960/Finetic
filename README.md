## Finetic
一个自己做的项目，打算用此做量化研究，包含数据搜集、因子分析、策略回测等模块

数据搜集希望能兼容tushare、ifind、wind等等api

### data_pipeline
每日运行data_controller就能获取每日行情快照数据
data_collector中的main现在不用了
data_loader打算用作于加载数据（行情数据、因子数据）
schema存放了存储数据的schema
data_storer用于存储数据
### recurrent
放了一些研报的复现

### strategies
存放策略
其中，single_factor包含了因子的构造与分析，factors是因子的构造

