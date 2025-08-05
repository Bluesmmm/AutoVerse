from typing import Text
from dm import weather   # 引入 weather 模块（需提供 process 函数）
from dm import music     # 引入 music 模块
from dm import maps      # 引入 maps 模块

# 定义模块名到处理函数的映射表
PARSER_MAPPING = {
    "weather": weather,  # weather 模块
    "maps": maps,        # maps 模块
    "music": music       # music 模块
}


class DMFactory:
    """
    DMFactory（对话管理器工厂类）
    用于根据模块名称返回对应的处理函数（如天气查询、地图导航、音乐播放等）

    使用方法：
        handler = DMFactory.get("weather")
        result = handler(xxx)  # 调用 weather.process()
    """

    @staticmethod
    def get(name: Text):
        """
        根据名称返回对应模块的处理入口（即模块内的 process 函数）
        参数：
            name: 模块名称，如 "weather" / "maps" / "music"
        返回：
            对应模块的 process 函数，若未匹配返回 None
        """
        if name in PARSER_MAPPING:
            return PARSER_MAPPING[name].process
        else:
            return None
