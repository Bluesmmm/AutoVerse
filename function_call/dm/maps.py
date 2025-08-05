import json
from datetime import datetime              # 用于获取当前日期
from sinan import Sinan                    # （未使用，可能是遗留模块）
from client.nlg import request_nlg         # 自然语言生成模块
from mcp_core.mcp_client import MCPClient  # MCP（多功能控制平台）客户端接口

# 实例化 MCP 客户端
mcp_client = MCPClient()


async def process(func_name, query, slots):
    """
    处理意图为 Go_POI（查找地标/地点）的任务调用逻辑

    参数：
        func_name: 当前调用的意图函数名，例如 "Go_POI"
        query: 用户原始输入
        slots: 上游 NLU 识别出的语义槽位，例如 {"city": "北京", "POI": "中山公园"}

    返回：
        (tool_response, nlg_result): 工具执行结果 + NLG 生成的语言响应
    """
    # 若不是地图类任务则直接跳过
    if func_name not in ["Go_POI"]:
        return

    # 添加当前日期到槽位，用于地图查询接口（部分接口可能依赖）
    slots["date"] = datetime.now().strftime("%Y-%m-%d")

    # 构造供 MCP 查询的参数
    formated_slots = {}
    keyword = ""
    if "city" in slots:
        keyword += slots["city"]
    if "landmark" in slots:
        keyword += slots["landmark"]
    if "POI" in slots:
        keyword += slots["POI"]

    formated_slots["keywords"] = keyword

    if "city" in slots:
        formated_slots["city"] = slots["city"]

    # 异步连接 MCP 后台服务（注意：路径是相对路径，适用于开发环境）
    await mcp_client.connect_to_server("../mcp_core/amp_server.py")

    # 调用地图服务的文本搜索功能
    tool_response = await mcp_client.execute("maps_text_search", formated_slots)

    # 返回结果为字符串形式，需先反序列化为 dict
    tool_response = json.loads(tool_response)

    # 使用 query + tool_response 生成自然语言答案
    nlg = request_nlg(query, tool_response)

    return (tool_response, nlg)
