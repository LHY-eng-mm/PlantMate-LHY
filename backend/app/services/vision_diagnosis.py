"""多模态异常识别与诊断（创新点 3 / E4）。

纯服务：只依赖 httpx + 标准库，不触碰数据库、无外部依赖。
调用 qwen3-vl-plus 视觉模型，输出规范化 JSON 诊断结果。
不打印/返回 API Key；不把图片 base64 写入日志或错误信息。
"""
from __future__ import annotations

import base64
import json

import httpx

from backend.app.core.config import get_settings

_SEVERITIES = {"low", "medium", "high"}


def diagnose_image(image_file: str, context_text: str, note: str | None = None) -> dict:
    """识别图片并返回诊断结果。

    返回二选一：
      {"status":"succeeded","symptoms":[...],"candidates":[...],"care_advice":str,"need_review":bool}
      {"status":"unavailable","message":str}
    """
    settings = get_settings()
    if not settings.dashscope_api_key:
        return {"status": "unavailable", "message": "照片诊断服务尚未配置，请稍后再试或补充描述症状。"}

    try:
        with open(image_file, "rb") as f:
            raw = f.read()
    except OSError:
        return {"status": "unavailable", "message": "照片诊断服务暂时不可用，请稍后重试或补充描述症状。"}

    mime = "image/png" if image_file.lower().endswith(".png") else "image/jpeg"
    data_url = f"data:{mime};base64,{base64.b64encode(raw).decode()}"

    note_text = note or "无"
    prompt = (
        "你是植物养护与病害识别助手。请观察图片并结合用户植物档案与上下文判断。"
        "只输出一个 JSON 对象，不要 markdown 代码块，不要任何解释文字。\n"
        "JSON 字段约束：\n"
        "- symptoms：string[]，观测到的异常症状，无异常给 []，最多 5 项；\n"
        "- candidates：0-3 项，每项为 {\"name\":\"疑似原因或病害/虫害名\",\"confidence\":0到1的两位小数,\"severity\":\"low|medium|high\",\"reason\":\"中文判断依据\"}，按置信度降序；\n"
        "- care_advice：string，针对上下文的养护建议，不超过 200 字；\n"
        "- need_review：bool，低置信、图片不清或超出能力时为 true。\n"
        "若照片不是植物或看不清：candidates 给空数组，care_advice 写明需重拍或补充描述，need_review 为 true。\n"
        f"用户植物档案与上下文：{context_text}\n"
        f"用户补充描述：{note_text}\n"
        "请结合上下文判断，但不要泄漏或编造档案之外的信息。"
    )

    try:
        response = httpx.post(
            f"{settings.dashscope_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.dashscope_api_key}", "Content-Type": "application/json"},
            json={"model": settings.dashscope_vision_model, "messages": [
                {"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": data_url}},
                    {"type": "text", "text": prompt},
                ]},
            ], "temperature": 0.2, "max_tokens": 700},
            timeout=45.0,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    except httpx.TimeoutException:
        return {"status": "unavailable", "message": "照片诊断超时，请稍后重试或补充描述症状。"}
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return {"status": "unavailable", "message": "照片诊断服务暂时不可用，请稍后重试或补充描述症状。"}

    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
        content = "\n".join(parts)
    if not isinstance(content, str):
        return {"status": "unavailable", "message": "未能解析诊断结果，请稍后重试或补充描述症状。"}

    content = content.strip()
    if content.startswith("```"):
        content = content.strip("`")
        content = content.replace("json", "", 1).strip()
    start = content.find("{")
    end = content.rfind("}")
    if start == -1 or end == -1 or end < start:
        return {"status": "unavailable", "message": "未能解析诊断结果，请稍后重试或补充描述症状。"}
    try:
        parsed = json.loads(content[start:end + 1])
    except (json.JSONDecodeError, ValueError):
        return {"status": "unavailable", "message": "未能解析诊断结果，请稍后重试或补充描述症状。"}

    if not isinstance(parsed, dict) or "candidates" not in parsed:
        return {"status": "unavailable", "message": "未能解析诊断结果，请稍后重试或补充描述症状。"}

    # symptoms 归一化
    symptoms: list[str] = []
    raw_symptoms = parsed.get("symptoms")
    if isinstance(raw_symptoms, list):
        for s in raw_symptoms:
            if isinstance(s, str) and s.strip():
                symptoms.append(s.strip()[:60])
            if len(symptoms) >= 5:
                break

    # candidates 归一化
    raw_candidates = parsed.get("candidates")
    if not isinstance(raw_candidates, list):
        return {"status": "unavailable", "message": "未能解析诊断结果，请稍后重试或补充描述症状。"}
    need_review = bool(parsed.get("need_review", False))
    candidates: list[dict] = []
    for c in raw_candidates[:3]:
        if not isinstance(c, dict):
            continue
        name = c.get("name")
        reason = c.get("reason")
        if not isinstance(name, str) or not name.strip():
            continue
        if not isinstance(reason, str) or not reason.strip():
            continue
        try:
            confidence = round(min(1.0, max(0.0, float(c.get("confidence", 0)))), 2)
        except (TypeError, ValueError):
            confidence = 0.0
        severity = c.get("severity")
        if severity not in _SEVERITIES:
            severity = "medium"
            need_review = True
        candidates.append({
            "name": name.strip()[:40],
            "confidence": confidence,
            "severity": severity,
            "reason": reason.strip()[:120],
        })
    candidates.sort(key=lambda x: -x["confidence"])

    care_advice = parsed.get("care_advice", "")
    if not isinstance(care_advice, str):
        care_advice = ""

    return {
        "status": "succeeded",
        "symptoms": symptoms,
        "candidates": candidates,
        "care_advice": care_advice.strip()[:300],
        "need_review": need_review,
    }
