import os                  # 用于读取环境变量
import json                # 用于处理 JSON 数据
import re                  # 正则表达式库，用于分句
import time                # 用于时间戳处理
import requests            # 用于 HTTP 请求
import prompts             # 自定义的 prompt 模板模块
from utils import logger   # 自定义日志记录模块
from utils.redis_tool import RedisClient  # Redis 操作工具类


# 聊天历史配置
MAX_HIS = 6                        # 最多保存 6 条记录（user/assistant 各3轮）
TTL = 45                           # Redis 缓存有效时间（秒）
REMIND_TIMEOUT = 2.5              # （当前未使用，可用于超时提示）
REDIS_KEY = "voice:chat_history:{}"  # Redis 中记录历史的 key 模板
_redis_client = RedisClient()        # Redis 客户端实例化


# 模型调用参数（通过环境变量注入）
DOUBAO_API_KEY = os.environ["API_KEY"]
DOUBAO_BOT_URL = os.environ["BOT_URL"]
SYSTEM_PROMPT = prompts.BOT_CHAT_SYSTEM_PROMPT  # System prompt 引导模型行为


def request_chat(query, sender_id, multiturn=True):
    """
    构造消息历史并向对话模型发送请求
    参数：
        query: 当前用户输入
        sender_id: 用户标识
        multiturn: 是否保留上下文
    返回：
        response: 流式响应对象（requests.Response）
    """
    # 读取历史记录（若开启多轮）
    if multiturn:
        history = _redis_client.get(REDIS_KEY.format(sender_id))
        if history:
            history = json.loads(history)
        else:
            history = []
    else:
        history = []

    # 构造请求头
    headers = {
        "Authorization": DOUBAO_API_KEY,
        "Content-Type": "application/json"
    }

    # 拼接 system prompt + 历史 + 当前用户输入
    messages_header = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]
    messages_now = [
        {"role": "user", "content": query}
    ]
    messages = messages_header + history + messages_now

    logger.info(f'request message: {messages}')

    # 构造请求体，使用流式输出
    data = {
        "model": "bot-20250227131955-snjfg",  # 模型 ID
        "messages": messages,
        "stream": True
    }

    try:
        response = requests.post(
            DOUBAO_BOT_URL,
            headers=headers,
            data=json.dumps(data),
            stream=True  # 启用流式返回
        )
        return response
    except Exception as e:
        logger.error("Bot Chat error: " + str(e))
        return "N"


def process_chat(response, query, sender_id):
    """
    处理模型返回的流式响应，按句子/频率进行分片输出，同时记录到 Redis
    参数：
        response: requests 的流式响应对象
        query: 用户输入
        sender_id: 用户标识
    生成：
        每一句模型输出（yield）
    """
    if response is None:
        yield "抱歉，此为敏感信息，请您换个问题"
        return

    if response == "N":
        yield "抱歉，网络有点问题，请您再试一下"
        return

    counter = 1       # 控制每隔几次强制输出
    uttrance = ""     # 当前缓存的语句片段
    answer = ""       # 完整模型回答结果

    for r in response.iter_lines(chunk_size=1, decode_unicode=False, delimiter=b'\n'):
        r = r.decode("utf-8").strip()  # 解码并去除空白

        if not r:
            continue

        r = json.loads(r.lstrip("data: "))  # 去除 SSE 前缀并解析 JSON

        # 检查是否是流式结束标记
        if r["choices"][0].get("finish_reason", {}) == "stop":
            break

        # 提取当前生成的 token 文本
        text = r["choices"][0]["delta"]["content"]
        uttrance += text
        answer += text

        # 如果遇到中文断句符号，立即输出当前片段
        if re.search('，|。|？|；', text):
            yield uttrance
            uttrance = ""
            counter = 1

        # 每 5 次也强制输出一次，防止长时间无反馈
        if counter % 5 == 0:
            yield uttrance
            uttrance = ""

        counter += 1

    # 最后输出剩余片段
    if uttrance.strip():
        yield uttrance

    logger.info(f"bot_Chat Result: {answer}")

    # 更新 Redis 中的聊天历史
    history = _redis_client.get(REDIS_KEY.format(sender_id))
    if history:
        history = json.loads(history)
    else:
        history = []

    # 添加新一轮 user 和 assistant 内容
    history.append({"role": "user", "content": query})
    history.append({"role": "assistant", "content": answer})
    history = history[-MAX_HIS:]  # 保留最新 N 条
    history_str = json.dumps(history, ensure_ascii=False)

    _redis_client.set(REDIS_KEY.format(sender_id), history_str, ex=TTL)


# 本地交互测试入口
if __name__ == '__main__':
    while True:
        query = input("--> ")  # 用户输入
        res = request_chat(query, '1')  # 调用聊天接口
        for frame in process_chat(res, query, '1'):  # 逐步输出生成结果
            print(frame)
