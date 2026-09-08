"""领域层 - 数据分层枚举."""



from enum import Enum  # 导入枚举基类





# 数据中台三层建模枚举：ODS 原始层 / DWD 明细层 / DWS 汇总层

class DataLayer(str, Enum):

    ODS = "ods"  # 操作数据层：多源原始接入

    DWD = "dwd"  # 明细数据层：清洗标准化后

    DWS = "dws"  # 汇总数据层：聚合指标与宽表

