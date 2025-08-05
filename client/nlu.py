import json           # 用于将 Python 对象与 JSON 数据互转
import requests       # 用于发送 HTTP 请求
import re             # 如需正则表达式处理，可用（目前未使用）
import os             # 用于读取环境变量
from utils import logger  # 引入自定义日志模块
from typing import List   # 可能用于类型注解（当前未用）

# 从环境变量中读取 NLU 服务的 URL 地址
NLU_URL = os.environ["NLU_URL"]


def request_nlu(query, trace_id, enable_dm=True):
    """
    调用外部 NLU 模型服务，获取语义解析结果
    参数：
        query: 用户输入语句
        trace_id: 请求的追踪 ID（用于日志追踪）
        enable_dm: 是否启用对话管理（默认启用）
    返回：
        res: 字典类型的 NLU 解析结果
    """
    # 设置 HTTP 请求头
    headers = {
        "Content-Type": "application/json"
    }

    # 构造请求体
    payload = json.dumps({
        "query": query,
        "trace_id": trace_id,
        "enable_dm": enable_dm
    })

    try:
        # 发起 POST 请求
        response = requests.post(
            NLU_URL,
            headers=headers,
            data=payload  # 注意：此处使用 data 而非 json，需先手动序列化
        )

        # 解析响应体为 JSON
        res = response.json()

        # 打印日志，记录模型返回内容
        logger.info(f"NLU模型的输出：{res}")

    except Exception as e:
        # 请求失败时的异常处理
        logger.error(f"call NLU failed: {e}")
        res = {}

    # 返回解析结果（或空字典）
    return res


# 命令行调试入口，可本地手动输入测试 query
if __name__ == '__main__':
    while True:
        query = input("Input:")            # 获取用户输入
        res = request_nlu(query, "123")    # 使用固定 trace_id 调用 NLU 服务
        print(res)                         # 打印模型返回结果
