import requests      # 用于发送 HTTP 请求
import json          # 用于处理 JSON 数据
import time          # 用于设置请求超时或日志记录时间
import os            # 用于读取环境变量
from typing import Any  # 类型注解支持
import prompts       # 引入 prompt 模板模块
from utils import logger  # 引入自定义日志工具

# 设置请求超时时间为 10 秒
TIMEOUT = 10.0

# 从环境变量中读取 API 密钥和接口地址（由部署平台提供）
GLM_API_KEY = os.environ["API_KEY"]
GLM_URL = os.environ["BASE_URL"]

# 从 prompts 中加载自然语言生成的 prompt 模板
NLG_PROMPT = prompts.NLG_PROMPT


def request_nlg(query, tool_response):
    """
    向大语言模型请求自然语言生成结果。
    参数：
        query: 用户原始提问
        tool_response: 工具函数处理后的结构化信息（如天气数据）
    返回：
        answer: 自然语言生成的回答
    """
    try:
        # 设置 HTTP 请求头，包含 Content-Type 和鉴权信息
        headers = {
            "Content-Type": "application/json",
            "Authorization": GLM_API_KEY
        }

        # 构造对话上下文，使用 prompt 模板格式化生成输入内容
        messages = [
            {"role": "user", "content": NLG_PROMPT.format(query, tool_response)}
        ]

        # 构建请求体，指定模型名称和对话内容
        body = dict(
            model="glm-4-plus",  # 使用的模型名称（如智谱的 GLM-4-Plus）
            messages=messages
        )

        # 发起 POST 请求，发送到 GLM 接口
        response = requests.post(
            GLM_URL,
            headers=headers,
            json=body,
            timeout=TIMEOUT
        )

        # 将响应解析为 JSON 格式
        response = response.json()

        # 提取模型返回的文本内容
        answer = response["choices"][0]["message"]["content"]

        # 打印日志记录返回结果
        logger.info(f"NLG结果: {answer}")

        return answer

    except Exception:
        # 异常处理，若出错返回空字符串并记录日志
        logger.error("Call NLG API failed.")
        return ""


# 以下为本地测试代码块，可直接运行测试接口调用效果
if __name__ == "__main__":

    # 示例用户输入和工具函数结构化返回
    query = "今天天气怎么样"
    tool_response = "城市：北京市\n天气：阴\n温度：21度\n风向：东北\n风力：1-3级"

    # 调用自然语言生成函数并输出结果
    res = request_nlg(query, tool_response)
    print(res)