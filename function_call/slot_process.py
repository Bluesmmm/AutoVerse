import json

def value_process(key, value):
    """
    槽值标准化处理，根据 key 不同类型做特定转换

    参数：
        key: 槽位名（如 POSITION, NUMBER）
        value: 原始槽位值（如 "主驾", "80%", "最亮"）

    返回：
        处理后的槽值（标准英文枚举或数字等）
    """
    position_map = {
        "主驾": "MAIN",
        "副驾": "VICE",
        "左侧": "LEFT",
        "右侧": "RIGHT",
        "前排": "FRONT",
        "后排": "REAR",
        "左后": "LEFT_REAR",
        "右后": "RIGHT_REAR",
        "主对角": "MAIN_DIAGONAL",
        "副对角": "VICE_DIAGONAL",
        "所有": "ALL",
        "吹脚": "FOOT",
        "吹脸": "FACE",
        "吹窗": "WINDOW",
        "吹脸吹脚": "FACE_AND_FOOT",
        "吹窗吹脚": "WINDOW_AND_FOOT",
        "左前": "MAIN",
        "右前": "VICE",
        "主副驾": "FRONT"
    }

    # 百分比或数字型槽值处理
    if key in ["NUMBER", "RATIO"]:
        if '%' in value:
            value = float(eval(value.replace('%', '')) / 100)
        else:
            value = float(eval(value))

    # 位置信息标准化映射
    elif key in ["POSITION"]:
        value = position_map.get(value, value)

    # 对话时长（单位清洗）
    elif key == "对话时长":
        value = value.replace("秒", "")

    # 极值表达归一化
    elif key == "Extreme":
        if value in ["最大", "最高", "最强", "最亮", "最热"]:
            value = "最大"
        if value in ["最小", "最低", "最弱", "最暗", "最冷"]:
            value = "最小"

    return value


def intent_slot(function, map_intent, slot_map):
    """
    将大模型返回的 function-calling 信息转换为最终 NLU 格式：意图-槽位串

    参数：
        function: LLM 返回的 tool_calls 列表（已解析）
        map_intent: 函数名 → 中文意图名 映射
        slot_map: 函数名 → 槽位 key 映射（标准化槽位名）

    返回：
        result: 字符串，格式如 "打开空调-温度:25,位置:MAIN"
                若无槽值则返回 "意图-无"
                异常时返回 "未知-无"
    """
    try:
        # 取出函数名和意图名
        predict_e = function[0].get("function", {}).get("name", "NULL")
        predict_z = map_intent.get(predict_e, predict_e)

        # 提取 arguments 字段（JSON 格式）
        slots_predict = function[0].get("function", {}).get("arguments", "{}")
        slots_predict = json.loads(slots_predict)

        # 准备结果字符串，初始为 "意图名-"
        result = predict_z + "-"
        slot_lst = []  # 槽位列表（未使用）
        dict_slot = slot_map.get(predict_e)  # 获取当前函数名对应的标准槽位名映射

        # 遍历槽位键值对
        if slots_predict:
            for key, value in slots_predict.items():
                if value and isinstance(dict_slot, dict) and value != "不限":
                    key = dict_slot.get(key, key)  # 替换槽位标准名
                    value = value_process(key, value)  # 对值进行标准化
                    slot_lst.append({key: value})  # 可用于后续结构化
                    result = result + f"{key}:{str(value)}" + ","
                else:
                    continue

            # 去掉末尾逗号
            result = result.rsplit(",", 1)[0]

        # 若无有效槽位，返回 "意图-无"
        if ":" not in result:
            result = result + "无"

    except Exception as e:
        return "未知-无"

    return result
