import json           # 处理 JSON 数据的序列化与反序列化
import requests       # 用于发送 HTTP 请求
import re             # 正则表达式库（当前未使用，可删除）
import os             # 用于读取环境变量
from utils import logger  # 自定义日志工具，用于记录信息和错误
from typing import List   # 类型注解（当前未使用）

# 拒识阈值，当模型给出的拒识概率 ≥ THRESHOLD，则判定为“拒识”
THRESHOLD = 0.5

# 从环境变量中读取拒识模型的接口地址
REJECT_URL = os.environ["REJECT_URL"]


def request_reject(query, trace_id):
    """
    向拒识服务发送请求，判断输入 query 是否为无效/异常/不应答的内容。
    
    参数：
        query: 用户输入的原始问题
        trace_id: 请求追踪ID，用于日志关联
    返回：
        text: 拒识结果，字符串 “是” 或 “否”
    """
    # 设置请求头，声明发送的是 JSON 格式数据
    headers = {
        "Content-Type": "application/json"
    }

    # 构造请求体，包括 query、阈值和 trace_id
    payload = json.dumps({
        "query": query,
        "thres": THRESHOLD,
        "trace_id": trace_id
    })

    try:
        # 发送 POST 请求到拒识服务接口
        response = requests.post(
            REJECT_URL,
            headers=headers,
            data=payload
        )

        # 解析响应 JSON 内容
        res = response.json()

        # 提取模型返回的数据部分（"data" 字段）
        text = res["data"]

        # 日志记录模型输出结果
        logger.info(f"拒识模型的输出：{text}")

    except Exception as e:
        # 出现异常时，默认返回“是”表示拒识，避免异常请求误判为正常
        logger.error(f"call reject failed: {e}")
        text = "是"

    # 返回最终拒识判断结果
    return text


# 命令行测试入口，可用于本地调试
if __name__ == '__main__':
    while True:
        query = input("Input:")               # 读取用户输入
        res = request_reject(query, "123")    # 使用固定 trace_id 测试
        print(res)                            # 打印拒识结果（“是”或“否”）
