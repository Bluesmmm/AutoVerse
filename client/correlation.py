import requests
import json
import time
import os
from typing import Any
import prompts
from utils import logger
from utils.redis_tool import RedisClient

# 请求超时时间设置
TIMEOUT = 2.0

# Redis 的 Key 模板，用于记录用户上次服务信息
REDIS_KEY = "voice:last_service:{}"

# 实例化 Redis 客户端，用于读写缓存
_redis_client = RedisClient()

# 从环境变量中读取 API 密钥和接口地址
GLM_API_KEY = os.environ["API_KEY"]
GLM_URL = os.environ["BASE_URL"]

# 相关性判断用到的 system prompt 和 user prompt 模板
CORRELATION_SYSTEM = prompts.CORRELATION_SYSTEM
CORRELATION_PROMPT = prompts.CORRELATION_PROMPT


def request_correlation(query, sender_id):
    """
    判断当前 query 是否和上一次被拒绝的请求存在语义相关性。
    返回 "是" 或 "否"
    """
    try:
        # 从 Redis 中读取用户上一次服务记录
        last = _redis_client.get(REDIS_KEY.format(sender_id))
        if not last:
            return "否"  # 如果没有历史记录，默认不相关

        # 解包记录内容，格式：时间戳#上次query#是否被拒绝#其他
        _, last_query, last_reject, _ = last.split("#")

        # 如果新旧 query 一致（去除单字或空输入），认为相关
        if len(query) > 1 and last_query == query:
            return "是"

        # 如果上次是非拒识（last_reject = "N"），则默认不相关
        if last_reject == "N":
            return "否"

        # 构建 HTTP 请求头
        headers = {
            "Content-Type": "application/json",
            "Authorization": GLM_API_KEY
        }

        # 构造对话消息体，包括 system prompt 和 user prompt（填充 query）
        messages = [
            {"role": "system", "content": CORRELATION_SYSTEM},
            {"role": "user", "content": CORRELATION_PROMPT.format(last_query, query)}
        ]

        # 构造请求体，发送到裁决模型
        body = dict(
            model="glm-4-plus",  # 指定使用的模型
            messages=messages,
            temperature=0                    # 设置为 0 保证输出稳定性
        )

        # 发起 POST 请求
        response = requests.post(
            GLM_URL,
            headers=headers,
            json=body,
            timeout=TIMEOUT
        )

        # 获取 JSON 格式响应
        response = response.json()

        # 解析模型返回内容
        answer = response["choices"][0]["message"]["content"]

        # 只取回答的第一个字符作为最终判断（防止模型输出如“是的”）
        if answer and len(answer) > 0:
            answer = answer[0]

        # 若不是明确回答“是”，则认为是不相关
        if answer != "是":
            answer = "否"

        # 记录日志
        logger.info(f"相关性LLM判定结果: {answer}")
        return answer

    except Exception:
        # 请求或解析失败时返回默认结果
        logger.error("Call Correlation API failed.")
        return "否"


# 命令行调试主函数
if __name__ == "__main__":
    sender_id = "123"  # 测试用户ID
    while True:
        query = input("输入：")  # 获取用户输入
        res = request_correlation(query, sender_id)  # 请求相关性判断
        print(res)  # 输出结果：“是”或“否”
