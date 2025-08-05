import os
import requests
import uuid
import json
from tqdm import tqdm  # 用于显示进度条

# 从环境变量中获取待测试的 API 地址
URL = os.environ["INTENT_URL"]

def get_completion(query):
    """调用 API，发送 query 并返回 JSON 响应"""
    headers = {'Content-Type': 'application/json'}
    data = {
        "query": query,
        "trace_id": str(uuid.uuid1())  # 为每个请求生成唯一的 trace_id
    }
    # 发送 POST 请求，返回 JSON 响应
    response = requests.post(url=URL, headers=headers, data=json.dumps(data))
    return response.json()

if __name__ == '__main__':
    # 打开意图分类的测试数据文件（格式：文本 \t 标签）
    fd = open("../train/data/intent/test.txt")
    right = 0  # 统计预测正确数
    total = 0  # 总样本数
    data = fd.readlines()  # 读取所有样本行

    # 遍历每一条测试样本
    for index in tqdm(range(len(data))):
        line = data[index]
        text, label = line.strip().split("\t")  # 按 tab 分割文本和标签
        label = int(label)  # 标签转为整数
        response = get_completion(text)  # 调用接口获得预测结果
        # 只取 API 返回的 top-1 预测结果，并与真实标签比较
        if int(response["data"].split(",")[0]) == label:
            right += 1
        total += 1

    # 输出最终准确率
    print("test avg acc@1:", right / total)
