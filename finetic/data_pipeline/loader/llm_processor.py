from ollama import chat
from pydantic import BaseModel

# 1. 定义你想要的数据结构
class DownRevisionTerms(BaseModel):
    window_days: int    # 观察窗口，如 30
    trigger_days: int   # 触发天数，如 15
    threshold_ratio: float  # 下修阈值，如 0.85

# 2. 待处理的条款文本
raw_text = """
转股价格向下修正条款
1、修正权限与修正幅度
在本次发行的可转换公司债券存续期间,当公司A股股票在任意连续三十个交易日中至少有十五个交易日的收盘价低于当期转股价格的85%时,公司董事会有权提出转股价格向下修正方案并提交公司股东会审议表决。
上述方案须经出席会议的股东所持表决权的三分之二以上通过方可实施。股东会进行表决时,持有公司本次发行的可转换公司债券的股东应当回避。修正后的转股价格应不低于该次股东会召开日前二十个交易日公司A股股票交易均价和前一交易日公司A股股票交易均价之间的较高者,同时,修正后的转股价格不得低于最近一期经审计的每股净资产值和股票面值。
若在前述三十个交易日内发生过转股价格调整的情形,则在转股价格调整日前的交易日按调整前的转股价格和收盘价格计算,在转股价格调整日及之后的交易日按调整后的转股价格和收盘价格计算。
2、修正程序
如公司决定向下修正转股价格,公司将在上海证券交易所网站或中国证监会指定的其他上市公司信息披露媒体上刊登相关公告,公告修正幅度、股权登记日及暂停转股期间(如需)等。从股权登记日后的第一个交易日(即转股价格修正日)开始恢复转股申请并执行修正后的转股价格。
若转股价格修正日为转股申请日或之后,转换股份登记日之前,该类转股申请应按修正后的转股价格执行。
"""

# 3. 调用 Ollama 提取
# 建议使用 qwen2.5:7b 或 llama3.1/3.2，这些模型对 JSON 支持很好
response = chat(
    model='qwen2.5:7b',
    messages=[{
        'role': 'user', 
        'content': f"请从以下可转债下修条款中提取三个参数：1. 观察窗口天数；2. 触发天数；3. 阈值比例。：{raw_text}"
    }],
    format=DownRevisionTerms.model_json_schema(), # 强制要求结构化输出
)

# 4. 解析结果
terms = DownRevisionTerms.model_validate_json(response.message.content)

print(f"窗口: {terms.window_days}, 天数: {terms.trigger_days}, 比例: {terms.threshold_ratio}")
# 输出结果：窗口: 30, 天数: 15, 比例: 0.85