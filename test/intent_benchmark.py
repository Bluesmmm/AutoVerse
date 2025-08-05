"""
运行命令：
locust -f intent_benchmark.py  --host http://127.0.0.1:8008  --headless -u 1000 -r 100 -t 60s
"""

import random
import uuid
from locust import HttpUser, task, between

# 读取测试样本文件，每行为一个 tab 分隔的样本，取第一个字段作为 query
fd = open("../train/data/intent/test.txt")
samples = [k.split("\t")[0] for k in fd]

class User(HttpUser):
    # 每个虚拟用户在任务之间的等待时间（单位秒），这里设为 1 到 1.5 秒之间
    wait_time = between(1, 1.5)

    @task
    def task_post_archive(self):
        # 构造唯一 trace_id，用于追踪请求
        trace_id = f'cevi{uuid.uuid4().hex}'

        # 定义测试服务器地址和接口路径
        testServer = 'http://127.0.0.1:8008'
        path = '/intent-server/v1'
        url = f'{testServer}{path}'

        # 构造请求头
        headers = {
            'Content-Type': 'application/json'
        }

        # 构造请求体，随机选取一个样本作为 query
        data = {
            "query": random.choice(samples),
            "trace_id": trace_id
        }

        # 发送 POST 请求
        self.client.post(url, json=data, headers=headers)
