import os
import json
import uuid
import random
import numpy as np
import requests
import base64
import time
import uvicorn
import prompts
from slot_process import intent_slot               # 槽位提取函数
from function import tools1                        # 所有函数/工具描述列表（function calling schema）
from fastapi import FastAPI, Request
from utils import logger
from dm.factory import DMFactory                   # 对话管理模块工厂

# ---------- 初始化 FastAPI 应用 ----------
app = FastAPI()

# ---------- 配置项 ----------
MAX_CONF = 0.98
TIMEOUT = 5

INTENT_URL = os.environ["INTENT_URL"]              # intent 召回服务地址
GLM_API_KEY = os.environ["API_KEY"]             # 大模型 API Key
GLM_URL = os.environ["BASE_URL"]                # 大模型调用地址

# ---------- 读取意图与函数映射表 ----------
id2func = {}     # intent_id -> func_name
func2name = {}   # func_name -> intent_name
name2id = {}     # intent_name -> intent_id

with open("../config/class.txt", 'r', encoding='utf-8') as mapfile:
    for line in mapfile:
        id, name, func = line.strip().split(":")
        id2func[id] = func
        func2name[func] = name
        name2id[name] = id

# ---------- 构建 tool_name → function schema 映射表 ----------
tool_map = {}
with open("../config/slot_intent.json", "r", encoding="utf-8") as slotfile:
    slot_map = json.load(slotfile)
    for item in tools1:
        name = item["function"]["name"]
        if name not in tool_map:
            tool_map[name] = [item]
        else:
            tool_map[name].append(item)


# ---------- 调用大模型，做 function calling 推理 ----------
def send_messages(messages, tool_lst):
    headers = {
        "Authorization": GLM_API_KEY,
        "Content-Type": "application/json"
    }
    data = {
        "model": "glm-4-plus",
        "messages": messages,
        "tools": tool_lst,
        "temperature": 1e-6,
        "top_p": 0
    }
    try:
        response = requests.post(
            GLM_URL,
            headers=headers,
            data=json.dumps(data),
            timeout=TIMEOUT
        )
        res = response.content.decode('utf-8')
        res = json.loads(res)
        return res['choices'][0]['message']['tool_calls']
    except Exception as e:
        logger.error(f"GLM error: {e}")
        return None


# ---------- 意图召回接口（轻量 BERT 模型） ----------
def intent_recall(query, trace_id):
    headers = {'Content-Type': 'application/json'}
    data = {"query": query, "trace_id": str(uuid.uuid1())}
    response = requests.post(url=INTENT_URL, headers=headers, data=json.dumps(data))
    return response.json()


# ---------- 综合 NLU 入口：意图召回 + LLM function calling + 槽位解析 ----------
def predict(query, trace_id):
    try:
        start = time.time()
        # Step 1: 调用意图召回
        intent_rec = intent_recall(query, trace_id)
        results = intent_rec["data"].split(",")
        max_score = max([float(k) for k in intent_rec["score"].split(",")])
        logger.info(f"top5：{intent_rec['data']}, cost: {time.time() - start}")

        # Step 2: 判断置信度阈值 + 未知意图过滤
        if str(results[0]) == "3" and max_score > MAX_CONF:
            return "未知-无"

        # Step 3: 构建当前调用函数列表（LLM用）
        now_tool = []
        for t in results:
            func = id2func.get(t)
            lst_a = tool_map.get(func)
            if lst_a:
                now_tool.extend(lst_a)

        # Step 4: 构造 prompt 并调用 LLM 推理
        messages = [{"role": "system", "content": prompts.NLU_SYSTEM_PROMPT},
                    {"role": "user", "content": query}]
        start_time = time.time()
        result = send_messages(messages, now_tool)
        logger.info(f"llm结果：{result}")
        logger.info(f"function调用时间: {time.time() - start_time}")

        if not result:
            return "未知-无"

        # Step 5: 从 LLM 的 tool_calls 中解析出意图 + 槽位
        nlu = intent_slot(result, func2name, slot_map)

    except:
        return "未知-无"

    logger.info(f"返回结果：{nlu}")
    return nlu


# ---------- 推理服务接口 ----------
@app.post("/chatnlu-server/v1")
async def inference(request: Request):
    json_info = await request.json()
    begin = time.time()

    query = json_info.get("query")
    enable_dm = json_info.get("enable_dm", True)
    trace_id = json_info.get("trace_id", "1")

    # ---------- NLU ----------
    nlu = predict(query, trace_id)
    nlu_items = nlu.split("-")
    intent = nlu_items[0]
    if len(nlu_items) > 2:
        slots_str = "-".join(nlu_items[1:])
    else:
        slots_str = nlu_items[1]

    # ---------- 槽位处理 ----------
    if slots_str != "无":
        slots = {}
        for item in slots_str.split(","):
            if ":" in item and len(item.split(":")) == 2:
                k, v = item.split(":")
                slots[k] = v
    else:
        slots = {}

    intent_id = name2id.get(intent)
    func_name = id2func.get(intent_id)

    response = {
        "query": query,
        "tarce_id": trace_id,
        "intent": intent,
        "intent_id": intent_id,
        "function": func_name,
        "slots": slots,
    }

    # ---------- 调用任务型对话模块（DM） ----------
    if enable_dm:
        for name in ["weather", "music", "maps"]:
            dm_func = DMFactory.get(name)
            if dm_func:
                dm_result = await dm_func(func_name, query, slots)
                if dm_result:
                    tool_response, nlg = dm_result
                    response["tool"] = tool_response
                    response["nlg"] = nlg

    response["cost"] = time.time() - begin
    return response


# ---------- 启动服务 ----------
if __name__ == '__main__':
    uvicorn.run(app, host='0.0.0.0', port=8009, workers=1)
