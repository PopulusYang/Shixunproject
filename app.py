"""
教师作业批改助手 - Flask 主应用
路由: 主页渲染 / 流式对话 / 文件上传 / 模型列表
"""

import os
import uuid

from flask import Flask, render_template, request, jsonify, Response, stream_with_context

from config import MODELS, SUBJECTS, MAX_FILE_SIZE, ALLOWED_EXTENSIONS
from baidu_service import (
    stream_agent_chat,
    stream_ernie_chat,
    extract_text_from_file,
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE


# ============================================================
# 主页
# ============================================================
@app.route("/")
def index():
    """渲染主页面"""
    return render_template("index.html")


# ============================================================
# 流式对话 (SSE)
# ============================================================
@app.route("/api/chat", methods=["POST"])
def chat():
    """
    流式对话接口。根据 model 参数选择调用路径：
    - model=agent → 智能体模式（百度智能体 API）
    - model=ernie-* → 直连大模型模式（ERNIE API）

    请求 JSON:
    {
        "message": "作业内容",
        "subject": "chinese|math|english",
        "model": "agent|ernie-4.0-8k-latest|...",
        "thread_id": "可选"
    }

    响应: SSE text/event-stream
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": True, "message": "请求格式错误"}), 400

    message = data.get("message", "").strip()
    subject = data.get("subject", "chinese")
    model = data.get("model", "agent")
    auto_detect = data.get("auto_detect", False)
    thread_id = data.get("thread_id", "")

    if not message:
        return jsonify({"error": True, "message": "请输入需要批改的作业内容"}), 400

    # 生成用户标识
    open_id = request.cookies.get("open_id", f"user_{uuid.uuid4().hex[:16]}")

    # 智能体模式：添加学科前缀触发意图识别
    if model == "agent":
        if auto_detect:
            # 自动识别模式：不添加学科前缀，由智能体工作流自动判断
            full_message = message
        else:
            subject_name_map = {"chinese": "语文", "math": "数学", "english": "英语"}
            subject_name = subject_name_map.get(subject, "")
            if subject_name:
                full_message = f"批改{subject_name}作业：\n{message}"
            else:
                full_message = message

        generator = stream_agent_chat(full_message, thread_id, open_id)
    else:
        # ERNIE 直连模式
        generator = stream_ernie_chat(message, model, subject)

    def generate():
        """将 generator 包装为 SSE 格式输出"""
        for chunk_json in generator:
            yield f"data: {chunk_json}\n\n"
        # SSE 结束标记
        yield "data: [DONE]\n\n"

    response = Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
    response.set_cookie("open_id", open_id, max_age=86400 * 30)
    return response


# ============================================================
# 文件上传
# ============================================================
@app.route("/api/upload", methods=["POST"])
def upload_file():
    """
    文件上传 + 文本提取。
    支持 .txt / .docx / .pdf
    返回提取的文本内容。
    """
    if "file" not in request.files:
        return jsonify({"error": True, "message": "未选择文件"}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": True, "message": "未选择文件"}), 400

    # 检查扩展名
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({
            "error": True,
            "message": f"不支持的文件格式 {ext}，请上传 .txt / .docx / .pdf 文件",
        }), 400

    result = extract_text_from_file(file)

    if "error" in result:
        return jsonify({"error": True, "message": result["error"]}), 400

    return jsonify({
        "text": result["text"],
        "filename": result["filename"],
        "char_count": len(result["text"]),
    })


# ============================================================
# 配置接口
# ============================================================
@app.route("/api/models", methods=["GET"])
def get_models():
    """返回可用模型列表"""
    return jsonify(MODELS)


@app.route("/api/subjects", methods=["GET"])
def get_subjects():
    """返回学科列表"""
    return jsonify(SUBJECTS)


# ============================================================
# 启动
# ============================================================
if __name__ == "__main__":
    print("=" * 50)
    print("  🎓 教师作业批改助手")
    print("  📍 打开浏览器访问: http://localhost:5000")
    print("=" * 50)
    app.run(host="0.0.0.0", port=5000, debug=True)
