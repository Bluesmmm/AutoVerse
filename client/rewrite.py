import os                 # 用于读取环境变量
import json               # 用于序列化/反序列化 JSON 数据
import re                 # 当前未使用（可选保留）
import requests           # 用于发送 HTTP 请求
import prompts            # 引入 prompt 模板
from utils import logger  # 自定义日志模块
from utils.redis_tool import RedisClient  # Redis 封装类


# 配置参数
TTL = 40                                 # Redis 缓存有效期（秒）
MAX_HISTORY = 6                          # 历史最多保留的轮数（user+assistant 是偶数）
GLM_API_KEY = os.environ["API_KEY"]   # API 鉴权 token
GLM_URL = os.environ["BASE_URL"]      # 模型服务请求地址
REDIS_KEY = "voice:rewrite_history:{}"   # Redis key 模板
_redis_client = RedisClient()            # Redis 客户端实例


def request_rewrite(query, last_answer, sender_id):
    """
    向改写模型发起请求，对当前 query 进行基于上下文的改写。
    参数：
        query: 用户当前输入
        last_answer: 上一轮 assistant 的回答
        sender_id: 当前用户标识（用于记录历史）
    返回：
        result: 改写后的 query，若无需改写则原样返回
    """
    # 设置请求头
    headers = {
        "Authorization": GLM_API_KEY,
        "Content-Type": "application/json"
    }

    # 从 Redis 获取历史上下文
    history = _redis_client.get(REDIS_KEY.format(sender_id))
    if history:
        history = json.loads(history)
    else:
        history = []

    # 保留最近 MAX_HISTORY 条历史
    history = history[-MAX_HISTORY:]

    # 如果有上一次 assistant 回答，则补全最后一轮
    if history and last_answer:
        history[-1]["content"] = last_answer

    # 构造开头的 system prompt
    messages_header = [
        {"role": "system", "content": prompts.REWRITE_SYSTEM_PROMPT}
    ]

    # 如果没有历史记录则跳过改写
    if not history:
        result = "否"
    else:
        # 将 history 分成双数对（user, assistant）
        split_history = [history[i:i+2] for i in range(0, len(history), 2)]
        history_msgs = []

        # 组装历史消息为文本形式，形如 A：xxx\nB：yyy
        for index, item in enumerate(split_history):
            if item[1]["content"]:
                msg = "A：{}\nB：{}".format(item[0]["content"], item[1]["content"])
            else:
                msg = "A：{}".format(item[0]["content"])
            history_msgs.append(msg)

        # 合并历史对话内容并拼接当前用户输入
        history_msgs = "\n".join(history_msgs)
        prompt = "#对话历史#\n{}\nA：{}\n".format(history_msgs, query)

        logger.info(f"对话历史：{prompt}")

        # 构造本轮 user prompt
        messages_now = [
            {"role": "user", "content": prompt}
        ]
        messages = messages_header + messages_now

        # 构造请求体
        data = {
            "model": "glm-4-plus",
            "messages": messages,
            "temperature": 0.001,                # 保证输出确定性
            "top_p": 0
        }

        # 发起 POST 请求
        response = requests.post(
            GLM_URL,
            headers=headers,
            data=json.dumps(data)
        )

        # 解码返回内容
        res = response.content.decode('utf-8')
        res = json.loads(res)
        result = res['choices'][0]['message']['content']

        # 检查改写结果是否合理，避免错误改写
        if len(set(result).intersection(query)) < len(query) / 4:
            result = "否"

    # 若未改写，则保留原 query
    if result == "否":
        result = query

    logger.info("改写后：{}".format(result))

    # 将新一轮 user 输入追加到历史中，同时预留 assistant 空回答位
    history.append({"role": "user", "content": result})
    history.append({"role": "assistant", "content": ""})

    # 存入 Redis，并设置过期时间
    _redis_client.set(
        REDIS_KEY.format(sender_id),
        json.dumps(history, ensure_ascii=False),
        ex=TTL
    )

    # 返回最终结果（改写后的 query 或原 query）
    return result
