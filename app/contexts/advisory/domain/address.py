"""领域层 - 收货地址值对象."""





from dataclasses import dataclass  # 导入数据类装饰器




# 跨境电商收货地址（不可变值对象）

@dataclass(frozen=True)

class ShippingAddress:

    recipient: str  # 收件人姓名

    country: str  # 国家代码，如 CN / US

    province: str  # 省/州

    city: str  # 城市

    street: str  # 街道地址

    postal_code: str  # 邮编

    phone: str = ""  # 联系电话



    # 序列化为字典，便于持久化与 API 返回

    def to_dict(self) -> dict:

        return {

            "recipient": self.recipient,

            "country": self.country,

            "province": self.province,

            "city": self.city,

            "street": self.street,

            "postal_code": self.postal_code,

            "phone": self.phone,

        }



    # 从字典还原地址值对象

    @classmethod

    def from_dict(cls, data: dict | None) -> "ShippingAddress | None":

        if not data:  # 空数据

            return None

        return cls(

            recipient=str(data.get("recipient", "")),

            country=str(data.get("country", "CN")),

            province=str(data.get("province", "")),

            city=str(data.get("city", "")),

            street=str(data.get("street", "")),

            postal_code=str(data.get("postal_code", "")),

            phone=str(data.get("phone", "")),

        )

