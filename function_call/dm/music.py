import json
import asyncio
from datetime import datetime
from client.nlg import request_nlg              # 引入自然语言生成模块
from mcp_core.music_server import search_music  # 引入音乐搜索服务（MCP）

async def process(func_name, query, slots):
    """
    处理音乐搜索请求（意图：Search_Music）
    
    参数：
        func_name: 当前调用的意图函数名，应为 "Search_Music"
        query: 用户原始输入，如 “推荐点周杰伦的歌”
        slots: 上游 NLU 提取的语义槽位，例如 {"artist": "周杰伦", "genre": "流行"}
    
    返回：
        (tool_response, nlg): 工具层返回的音乐信息 + NLG 返回的自然语言结果
    """
    
    # 仅支持意图为 Search_Music 的任务，其它跳过
    if func_name not in ["Search_Music"]:
        return

    # 如果未识别出任何槽位，默认添加一个音乐类型
    if not slots:
        slots["genre"] = "流行"

    # 将所有槽位拼成关键词（如 "周杰伦 流行"）
    formated_slots = {
        "keyword": " ".join(list(slots.values()))
    }

    # 调用 MCP 的搜索音乐服务（异步）
    tool_response = await search_music(formated_slots["keyword"])

    # 调用 NLG 构造用户可理解的语言响应
    nlg = request_nlg(query, tool_response)

    return (tool_response, nlg)
