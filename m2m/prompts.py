"""Model-facing text for the versioned one-call baselines."""

from pathlib import Path


def model_prompt(instruction):
    """Keep the example as plain JSON, using the same format required of the model."""
    prompt = instruction.partition("## 文件交付")[0].strip()
    if "```json" in prompt:
        prompt = prompt.replace("```json\n", "").replace("\n```", "")
        prompt += (
            "\n\n请只输出一行 JSON，首字符是 {，末字符是 }。所有字段分别填写，省略没有的信息。"
        )
    return prompt


def trace_prompt(prompt):
    text = "图中是工具逐帧重建的笔迹。请按从左到右、从上到下的顺序逐字还原简体中文消息。"
    return text + "\n\n" + prompt


def examples_prompt():
    return (Path(__file__).with_name("templates") / "trace-examples.txt").read_text().strip()


def uses_trace(prompt):
    """The released word and digit tasks explicitly document the orange stylus."""
    return "无墨迹书写" in prompt and "笔端橙色表示落笔" in prompt


def stylus_tool(prompt):
    if "无颜色标记的合成无墨迹书写" in prompt:
        return "kinematics.py"
    if uses_trace(prompt) or ("合成" in prompt and "无墨迹书写" in prompt):
        return "trace.py"
    return None


def board_prompt(prompt):
    if uses_trace(prompt):
        if "固定词表" in prompt:
            return "图片是从视频复原的书写轨迹。请在词表中找出对应的简体汉字。\n\n" + prompt
        return "图片是从视频复原的书写轨迹。请读出图中的中文数字。\n\n" + prompt
    note = (
        "图片中 4 行 4 列是同一段无声视频的 16 个等间隔时刻。"
        "按每行从左到右、再从上到下的顺序观察。所有格子合起来只有一个答案。"
    )
    if "口型" in prompt or "嘴部" in prompt:
        note += "请作读唇判断，写出说话人说的话。不要写嘴唇怎样张合。"
    if "台湾手语" in prompt:
        note += "按台湾手语词义翻译。数字手语需要同时看手形和朝向。"
    if "国家通用手语" in prompt:
        note += "请按中国国家通用手语翻译，结合相对位置、运动方向和手形。"
        if "稀疏采样帧" in prompt:
            note += "相邻两格可能来自同一幅采样画面。"
    if "隔空操作手势" in prompt:
        note += "跟踪手掌中心在画面中的移动，注意动作前后的手形变化。"
    return note + "\n\n" + prompt


def left_control(prompt):
    """Mirror exactly the two occurrences of the direction in the format example."""
    original = '{"text":"双指向画面右侧滑动","facts":{"动作":"双指滑动","方向":"右"}}'
    if prompt.count(original) != 1 or "隔空操作手势" not in prompt:
        raise ValueError("Expected the public gesture format example")
    return prompt.replace(original, original.replace("右", "左"))


def replay_prompt(name, instruction):
    prompt = model_prompt(instruction)
    if name == "m2m-trace":
        return trace_prompt(prompt)
    if name == "m2m-trace-examples":
        return examples_prompt()
    if name == "m2m-native":
        return prompt
    if name == "m2m-board":
        return board_prompt(prompt)
    if name == "m2m-board-left-control":
        return board_prompt(left_control(prompt))
    return None
