import time
import json
import os
import requests
import prompts
from utils import logger
from utils.redis_tool import RedisClient

# 配置常量
TIMEOUT = 2.0              # 请求超时时间（秒）
MAX_HIS = 6                # Redis 中保存的最多历史记录条数
TTL = 60                   # Redis 缓存过期时间（秒）
CHUNK_SIZE = 1024          # HTTP 响应数据块大小（字节）
MAX_TOKEN = 2048           # LLM 返回的最大 token 数量
REDIS_KEY = "voice:arbitration_history:"  # Redis 中存储历史的前缀 key
_redis_client = RedisClient()             # 实例化 Redis 客户端

# 从环境变量中读取 API 配置
API_KEY = os.environ["API_KEY"]             # 获取 API 密钥
GLM_URL = os.environ["BASE_URL"]         # 获取请求地址
SYSTEM_PROMPT = prompts.ARBITRAION_SYSTEM_PROMPT  # 系统提示词（system prompt）

def request_arbitration(query, sender_id):
    """
    向裁决模型发送请求，根据 query 和历史上下文判断应走哪类处理流程。
    参数：
        query: 用户当前输入内容
        sender_id: 用户唯一标识（用于缓存上下文）
    返回：
        task / faq / chat 三类指令之一
    """
    headers = {
        "Content-Type": "application/json",
        "Authorization": API_KEY  # 鉴权信息
    }

    # 构建 messages：开头加入系统提示词
    message = [{"role": "system", "content": SYSTEM_PROMPT}]

    try:
        start_time = time.time()  # 记录起始时间
        # 从 Redis 获取历史记录
        history = _redis_client.get(REDIS_KEY + sender_id)
        if history:
            history = json.loads(history)  # JSON 反序列化
        else:
            history = []

        # 将当前 query 追加到历史中
        history.append({"role": "user", "content": query})
        message.extend(history)  # 合并 system prompt + 历史 + 当前输入

        # 构造请求体
        body = dict(
            model="glm-4-plus",  # 模型名称
            messages=message,
            max_tokens=MAX_TOKEN,
            temperature=0,  # 设置为 0 保证结果确定性
            stream=True     # 启用流式响应
        )

        # 发送 POST 请求到模型服务
        response = requests.post(
            GLM_URL,
            headers=headers,
            json=body,
            stream=True,            # 开启流式处理
            timeout=TIMEOUT         # 设置请求超时
        )

        text = "A"  # 默认返回 A，防止出错时无返回值
        for r in response.iter_lines(chunk_size=CHUNK_SIZE, decode_unicode=False, delimiter=b'\n'):
            r = r.decode("utf-8")  # 解码字节流
            if not r:
                continue
            r = r.lstrip("data: ")  # 去除 SSE 的前缀
            if r == "[DONE]":       # 流式结束标志
                break
            r = json.loads(r.lstrip("data: "))  # 加载 JSON 格式响应
            text = r["choices"][0]["delta"]["content"]  # 取模型生成的第一个字符
            if not text:
                continue
            break  # 只取第一个非空返回的字符

        # 日志记录 query、上下文、返回结果和耗时
        logger.info(
            f"Arbitration history: {history}, query:{query}, result:{text}, cost time:{time.time() - start_time}"
        )

        # 兜底策略：如果返回不是 ABCD，则默认返回 A
        if text not in ["A", "B", "C", "D"]:
            text = "A"

        # 将模型返回作为 assistant 的回复追加进历史记录
        history.append({"role": "assistant", "content": text})
        history = history[-MAX_HIS:]  # 只保留最近 MAX_HIS 条记录
        history_str = json.dumps(history, ensure_ascii=False)  # 序列化存入 Redis
        _redis_client.set(REDIS_KEY + sender_id, history_str, ex=TTL)  # 设置过期时间

        # 将返回的类别标签转为系统内部业务标签
        if text in ["C", "D"]:
            text = "chat"
        elif text == "B":
            text = "faq"
        else:
            text = "task"

        return text

    except Exception as e:
        # 如果请求或处理异常，返回默认值
        logger.info(f"Arbitration API error: {e}")
        return "task"

# 命令行交互主函数，便于本地测试
if __name__ == '__main__':
    while True:
        query = input("输入:")  # 获取用户输入
        res = request_arbitration(query, "131")  # 测试 sender_id 固定为 131
        print(res)  # 打印模型判定类别
