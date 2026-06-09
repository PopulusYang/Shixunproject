"""
教师作业批改助手 - 百度 API 服务层
封装智能体对话、ERNIE 直连、OAuth 鉴权、文件文本提取
"""

import io
import json
import time
import uuid
import requests

from config import (
    APP_ID,
    SECRET_KEY,
    AGENT_CONVERSATION_URL,
    AGENT_GETANSWER_URL,
    OAUTH_TOKEN_URL,
    ERNIE_API_BASE,
    ERNIE_SYSTEM_PROMPTS,
    REQUEST_TIMEOUT,
)

# ============================================================
# Access Token 管理（用于 ERNIE 直连模式）
# ============================================================
_access_token_cache = {
    "token": None,
    "expires_at": 0,
}


def get_access_token() -> str:
    """
    通过 OAuth 2.0 获取 access_token，自动缓存（有效期30天，提前1天刷新）。
    用于 ERNIE 直连大模型模式。
    """
    now = time.time()
    if _access_token_cache["token"] and now < _access_token_cache["expires_at"]:
        return _access_token_cache["token"]

    url = OAUTH_TOKEN_URL
    params = {
        "grant_type": "client_credentials",
        "client_id": APP_ID,
        "client_secret": SECRET_KEY,
    }

    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    if "access_token" not in data:
        error_msg = data.get("error_description", data.get("error", "未知错误"))
        raise RuntimeError(f"获取 access_token 失败: {error_msg}")

    token = data["access_token"]
    expires_in = data.get("expires_in", 2592000)  # 默认30天
    # 提前1天刷新
    _access_token_cache["token"] = token
    _access_token_cache["expires_at"] = now + expires_in - 86400

    return token


# ============================================================
# 智能体模式 - 流式对话 (SSE)
# ============================================================


def stream_agent_chat(message: str, thread_id: str = None, open_id: str = None):
    """
    调用百度智能体 Conversation API（流式 SSE）。
    返回 generator，每次 yield 一个文本片段。

    Args:
        message: 用户消息内容
        thread_id: 会话ID（可选，维持上下文）
        open_id: 用户唯一标识（可选，自动生成）
    """
    if not open_id:
        open_id = f"user_{uuid.uuid4().hex[:16]}"

    url = f"{AGENT_CONVERSATION_URL}?appId={APP_ID}&secretKey={SECRET_KEY}"

    payload = {
        "message": {
            "content": {
                "type": "text",
                "value": {
                    "showText": message,
                },
            }
        },
        "source": APP_ID,
        "from": "openapi",
        "openId": open_id,
    }

    if thread_id:
        payload["threadId"] = thread_id

    headers = {"Content-Type": "application/json"}

    try:
        with requests.post(
            url,
            json=payload,
            headers=headers,
            stream=True,
            timeout=REQUEST_TIMEOUT,
        ) as resp:
            if resp.status_code != 200:
                body = resp.text[:500]
                yield json.dumps(
                    {"error": True, "message": f"API 请求失败 (HTTP {resp.status_code}): {body}"},
                    ensure_ascii=False,
                )
                return

            for line in resp.iter_lines(decode_unicode=True):
                if not line:
                    continue

                # SSE 格式: "data:..." 行
                if line.startswith("data:"):
                    data_str = line[5:].strip()
                    if not data_str:
                        continue
                    try:
                        data = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    # 检查错误
                    status = data.get("status", -1)
                    if status != 0:
                        error_msg = _get_error_message(status, data.get("message", ""))
                        yield json.dumps(
                            {"error": True, "message": error_msg},
                            ensure_ascii=False,
                        )
                        return

                    # 提取文本内容（安全解析，防止 None）
                    resp_data = data.get("data") or {}
                    msg = resp_data.get("message") or {}
                    content_list = msg.get("content") or []
                    end_turn = msg.get("endTurn", False)
                    tid = msg.get("threadId", "")

                    for item in content_list:
                        item_data = item.get("data") or {}
                        text = item_data.get("text", "")
                        is_finished = item.get("isFinished", False)
                        if text:
                            yield json.dumps(
                                {
                                    "text": text,
                                    "is_finished": is_finished,
                                    "end_turn": end_turn,
                                    "thread_id": tid,
                                },
                                ensure_ascii=False,
                            )

                    if end_turn:
                        yield json.dumps(
                            {"text": "", "end_turn": True, "thread_id": tid},
                            ensure_ascii=False,
                        )
                        return

                # event:ping 或其他 event 行，忽略
                elif line.startswith("event:"):
                    continue

                # 非 SSE 格式但可能是 JSON 错误响应
                else:
                    try:
                        maybe_json = json.loads(line)
                        if "error" in maybe_json or "status" in maybe_json:
                            status = maybe_json.get("status", -1)
                            if status != 0:
                                error_msg = _get_error_message(status, maybe_json.get("message", ""))
                                yield json.dumps(
                                    {"error": True, "message": error_msg},
                                    ensure_ascii=False,
                                )
                                return
                    except (json.JSONDecodeError, ValueError):
                        pass

    except requests.exceptions.Timeout:
        yield json.dumps(
            {"error": True, "message": "请求超时，批改服务响应较慢，请稍后再试~"},
            ensure_ascii=False,
        )
    except requests.exceptions.ConnectionError as e:
        yield json.dumps(
            {"error": True, "message": f"网络连接失败: {str(e)[:200]}"},
            ensure_ascii=False,
        )
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        yield json.dumps(
            {"error": True, "message": f"批改服务异常: {str(e)}"},
            ensure_ascii=False,
        )
        print(f"[ERROR] stream_agent_chat: {tb}")


# ============================================================
# 智能体模式 - 非流式对话
# ============================================================


def get_agent_answer(message: str, thread_id: str = None, open_id: str = None):
    """
    调用百度智能体 getAnswer API（非流式）。
    返回完整的批改结果字典。
    """
    if not open_id:
        open_id = f"user_{uuid.uuid4().hex[:16]}"

    url = f"{AGENT_GETANSWER_URL}?appId={APP_ID}&secretKey={SECRET_KEY}"

    payload = {
        "message": {
            "content": {
                "type": "text",
                "value": {
                    "showText": message,
                },
            }
        },
        "source": APP_ID,
        "from": "openapi",
        "openId": open_id,
    }

    if thread_id:
        payload["threadId"] = thread_id

    headers = {"Content-Type": "application/json"}

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()

        status = data.get("status", -1)
        if status != 0:
            return {
                "error": True,
                "message": _get_error_message(status, data.get("message", "")),
            }

        content_list = data.get("data", {}).get("content", [])
        full_text = ""
        for item in content_list:
            text = item.get("data", {}).get("text", "")
            if text:
                full_text += text

        return {
            "text": full_text,
            "thread_id": data.get("data", {}).get("threadId", ""),
        }

    except Exception as e:
        return {"error": True, "message": f"批改服务暂时繁忙（{str(e)}）"}


# ============================================================
# ERNIE 直连模式 - 流式对话
# ============================================================


def stream_ernie_chat(message: str, model: str, subject: str = "chinese"):
    """
    直接调用 ERNIE 大模型 API（流式）。
    根据学科注入对应的系统提示词。

    Args:
        message: 用户作业内容
        model: ERNIE 模型 ID（如 ernie-4.0-8k-latest）
        subject: 学科 ID（chinese/math/english）
    """
    try:
        token = get_access_token()
    except RuntimeError as e:
        yield json.dumps({"error": True, "message": str(e)}, ensure_ascii=False)
        return

    url = f"{ERNIE_API_BASE}/{model}?access_token={token}"

    system_prompt = ERNIE_SYSTEM_PROMPTS.get(subject, ERNIE_SYSTEM_PROMPTS["chinese"])

    payload = {
        "messages": [{"role": "user", "content": message}],
        "system": system_prompt,
        "stream": True,
    }

    headers = {"Content-Type": "application/json"}

    try:
        with requests.post(
            url,
            json=payload,
            headers=headers,
            stream=True,
            timeout=REQUEST_TIMEOUT,
        ) as resp:
            if resp.status_code != 200:
                error_body = resp.text[:500]
                yield json.dumps(
                    {"error": True, "message": f"ERNIE API 请求失败 ({resp.status_code}): {error_body}"},
                    ensure_ascii=False,
                )
                return

            for line in resp.iter_lines(decode_unicode=True):
                if not line:
                    continue
                if line.startswith("data:"):
                    data_str = line[5:].strip()
                    if not data_str or data_str == "[DONE]":
                        yield json.dumps(
                            {"text": "", "end_turn": True}, ensure_ascii=False
                        )
                        return
                    try:
                        data = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    text = data.get("result", "")
                    is_finished = data.get("is_end", False)

                    if text:
                        yield json.dumps(
                            {
                                "text": text,
                                "is_finished": is_finished,
                            },
                            ensure_ascii=False,
                        )

                    if is_finished:
                        yield json.dumps(
                            {"text": "", "end_turn": True}, ensure_ascii=False
                        )
                        return

    except requests.exceptions.Timeout:
        yield json.dumps(
            {"error": True, "message": "请求超时，模型响应较慢，请稍后再试~"},
            ensure_ascii=False,
        )
    except Exception as e:
        yield json.dumps(
            {"error": True, "message": f"模型调用失败（{str(e)}）"},
            ensure_ascii=False,
        )


# ============================================================
# 文件文本提取
# ============================================================


def extract_text_from_file(file_storage) -> dict:
    """
    从上传的文件中提取文本内容。
    支持 .txt, .docx, .pdf

    Args:
        file_storage: Flask 的 FileStorage 对象

    Returns:
        {"text": "提取的文本", "filename": "文件名"} 或 {"error": "错误信息"}
    """
    filename = file_storage.filename or "unknown"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    try:
        if ext == "txt":
            content = file_storage.read().decode("utf-8", errors="replace")
            return {"text": content, "filename": filename}

        elif ext == "docx":
            from docx import Document

            doc = Document(io.BytesIO(file_storage.read()))
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            # 也提取表格中的文字
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_text:
                        paragraphs.append(row_text)
            text = "\n".join(paragraphs)
            if not text.strip():
                return {"error": "文档中没有提取到文字内容，请检查文件是否正确"}
            return {"text": text, "filename": filename}

        elif ext == "pdf":
            from PyPDF2 import PdfReader

            reader = PdfReader(io.BytesIO(file_storage.read()))
            pages_text = []
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    pages_text.append(page_text)
            text = "\n".join(pages_text)
            if not text.strip():
                return {"error": "PDF中没有提取到文字内容，可能是扫描件，请手动输入文字"}
            return {"text": text, "filename": filename}

        else:
            return {"error": f"不支持的文件格式: .{ext}，请上传 .txt / .docx / .pdf 文件"}

    except Exception as e:
        return {"error": f"文件解析失败: {str(e)}"}


# ============================================================
# 错误码映射
# ============================================================
_ERROR_MESSAGES = {
    1000: "参数错误，请检查输入内容",
    1001: "服务端内部错误，请稍后再试",
    1002: "请求过于频繁，请稍后再试",
    1003: "生成失败，请重新提交",
    1005: "内容审核未通过，请检查输入内容",
    1006: "智能体服务已下线，请联系管理员",
    1113: "输入内容包含敏感词，请修改后重试",
    1115: "今日批改次数已用完（每日500次），明天再来吧~",
    1116: "密钥校验失败，请检查 API 配置",
}


def _get_error_message(code: int, default_msg: str) -> str:
    return _ERROR_MESSAGES.get(code, default_msg or f"未知错误 (code={code})")
