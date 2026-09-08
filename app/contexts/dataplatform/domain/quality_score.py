"""领域层 - 数据质量评分实体."""



from dataclasses import dataclass  # 导入数据类





# 单条记录的质量评分：完整性 / 一致性 / 时效性三维度

@dataclass

class QualityScore:

    record_id: str  # 关联的数据记录 ID

    completeness: float  # 完整性得分 0~100

    consistency: float  # 一致性得分 0~100

    timeliness: float  # 时效性得分 0~100



    # 计算综合质量分（三维度等权平均）

    @property

    def total(self) -> float:

        return round((self.completeness + self.consistency + self.timeliness) / 3, 2)



    # 序列化为字典

    def to_dict(self) -> dict:

        return {

            "record_id": self.record_id,  # 记录 ID

            "completeness": self.completeness,  # 完整性

            "consistency": self.consistency,  # 一致性

            "timeliness": self.timeliness,  # 时效性

            "total": self.total,  # 综合分

        }



    # 从字典反序列化

    @classmethod

    def from_dict(cls, data: dict) -> "QualityScore":

        return cls(

            record_id=data["record_id"],  # 读取记录 ID

            completeness=float(data["completeness"]),  # 读取完整性

            consistency=float(data["consistency"]),  # 读取一致性

            timeliness=float(data["timeliness"]),  # 读取时效性

        )

