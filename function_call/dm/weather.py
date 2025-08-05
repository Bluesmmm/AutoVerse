import json
from datetime import datetime
from sinan import Sinan                        # 时间解析工具（用于模糊时间处理）
from client.nlg import request_nlg             # 自然语言生成模块
from mcp_core.mcp_client import MCPClient      # MCP 多功能平台客户端

# 实例化 MCP 客户端
mcp_client = MCPClient()


async def process(func_name, query, slots):
    """
    处理天气查询类任务（Query_Weather / Query_Timely_Weather）

    参数：
        func_name: 当前意图名称，如 "Query_Weather"
        query: 用户原始输入文本
        slots: NLU 解析得到的槽位，如 {"city": "上海", "date": "明天"}

    返回：
        (tool_response, nlg_result): 工具层响应 + NLG生成文本
    """
    
    # 仅处理天气类相关意图
    if func_name not in ["Query_Weather", "Query_Timely_Weather"]:
        return

    # ---------- Step 1: 解析时间 ----------
    # 使用 Sinan 工具解析自然语言时间，如“明天”“后天”
    date_parsed = Sinan(slots.get("date", "")).parse()

    if "datetime" in date_parsed:
        # 取出解析后的日期字符串（仅保留 yyyy-mm-dd）
        slots["date"] = date_parsed["datetime"][0].split(" ")[0]
    else:
        # 如果解析失败，则使用当前日期作为默认值
        slots["date"] = datetime.now().strftime("%Y-%m-%d")

    # ---------- Step 2: 设置默认城市 ----------
    # 如果没有城市槽位，默认查询“北京”
    if "city" not in slots:
        slots["city"] = "北京"

    # ---------- Step 3: 调用地图天气接口 ----------
    await mcp_client.connect_to_server("../mcp_core/amp_server.py")

    # 向 MCP 请求天气服务（maps_weather），传入完整 slots 参数
    tool_response = await mcp_client.execute("maps_weather", slots)

    # 将 JSON 字符串结果反序列化成 Python 字典
    tool_response = json.loads(tool_response)

    # ---------- Step 4: 调用 NLG 生成口语化回答 ----------
    nlg = request_nlg(query, tool_response)

    # 返回结构化结果和自然语言响应
    return (tool_response, nlg)
