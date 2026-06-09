/**
 * 教师作业批改助手 - 前端交互逻辑
 * 核心功能: SSE 流式读取 / Markdown 渲染 / 文件上传 / 学科切换
 */

// ============================================================
// 全局状态
// ============================================================
const state = {
    subject: "chinese",       // 当前学科
    model: "agent",           // 当前模型
    autoDetect: true,         // 是否自动识别学科（智能体模式强制开启）
    threadId: "",             // 会话ID（维持上下文）
    isLoading: false,         // 是否正在加载
    uploadedFileName: "",     // 已上传文件名
};

// 学科主题色映射
const SUBJECT_THEMES = {
    chinese: {
        bg: "bg-red-50",
        border: "border-red-300",
        text: "text-red-700",
        hoverBg: "hover:bg-red-50",
        hoverBorder: "hover:border-red-200",
        accent: "#ef4444",
    },
    math: {
        bg: "bg-green-50",
        border: "border-green-300",
        text: "text-green-700",
        hoverBg: "hover:bg-green-50",
        hoverBorder: "hover:border-green-200",
        accent: "#22c55e",
    },
    english: {
        bg: "bg-blue-50",
        border: "border-blue-300",
        text: "text-blue-700",
        hoverBg: "hover:bg-blue-50",
        hoverBorder: "hover:border-blue-200",
        accent: "#3b82f6",
    },
};

// 模型描述
const MODEL_DESCS = {
    "agent": "使用已配置的教师批改助手智能体，内置专业批改提示词",
    "ernie-4.0-8k-latest": "百度最强旗舰模型，批改最细致，响应稍慢",
    "ernie-3.5-8k": "百度高性能模型，效果与速度均衡",
    "ernie-speed-128k": "百度快速模型，响应最快，适合简单批改",
};

// ============================================================
// 学科选择
// ============================================================
function selectSubject(subjectId) {
    state.subject = subjectId;
    const theme = SUBJECT_THEMES[subjectId];

    document.querySelectorAll(".subject-btn").forEach((btn) => {
        const sid = btn.dataset.subject;
        const t = SUBJECT_THEMES[sid];
        if (sid === subjectId) {
            btn.className = `subject-btn w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition-all duration-200 ${t.bg} border-2 ${t.border} ${t.text}`;
        } else {
            btn.className = `subject-btn w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition-all duration-200 bg-gray-50 border-2 border-transparent text-gray-600 ${t.hoverBg} ${t.hoverBorder}`;
        }
    });
}

// ============================================================
// 自动识别开关
// ============================================================
function toggleAutoDetect() {
    const checked = document.getElementById("autoDetectToggle").checked;
    state.autoDetect = checked;

    const subjectList = document.getElementById("subjectList");
    const hint = document.getElementById("autoDetectHint");

    if (checked) {
        subjectList.classList.add("opacity-40", "pointer-events-none");
        hint.classList.remove("hidden");
    } else {
        subjectList.classList.remove("opacity-40", "pointer-events-none");
        hint.classList.add("hidden");
    }
}

// ============================================================
// 模型选择
// ============================================================
function onModelChange() {
    const select = document.getElementById("modelSelect");
    state.model = select.value;
    document.getElementById("modelDesc").textContent = MODEL_DESCS[state.model] || "";

    // 智能体模式强制使用自动识别
    const toggle = document.getElementById("autoDetectToggle");
    if (state.model === "agent") {
        toggle.checked = true;
        toggle.disabled = true;
        state.autoDetect = true;
        document.getElementById("subjectList").classList.add("opacity-40", "pointer-events-none");
        document.getElementById("autoDetectHint").classList.remove("hidden");
        document.getElementById("autoDetectHint").innerHTML = '<p class="text-xs text-blue-600">智能体模式已强制开启自动识别学科</p>';
    } else {
        toggle.disabled = false;
        toggleAutoDetect(); // 恢复用户上次的开关状态
    }
}

// ============================================================
// 发送消息
// ============================================================
async function sendMessage() {
    const input = document.getElementById("messageInput");
    const message = input.value.trim();

    if (!message || state.isLoading) return;

    // 禁用输入
    state.isLoading = true;
    updateSendButton();
    input.value = "";
    autoResize(input);

    // 添加用户消息气泡
    appendUserMessage(message);

    // 添加 AI 加载气泡
    const aiBubble = appendAiLoadingBubble();

    try {
        // 发送请求
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                message: message,
                subject: state.subject,
                model: state.model,
                auto_detect: state.autoDetect,
                thread_id: state.threadId,
            }),
        });

        if (!response.ok) {
            const err = await response.json().catch(() => ({}));
            throw new Error(err.message || `HTTP ${response.status}`);
        }

        // 读取 SSE 流
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullText = "";
        let buffer = "";
        let isJsonMode = false;   // 是否检测到 JSON 响应

        // 替换加载动画为内容区域
        const contentEl = aiBubble.querySelector(".ai-content");
        contentEl.innerHTML = "";
        contentEl.classList.add("typing-cursor");

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split("\n");
            buffer = lines.pop() || "";

            for (const line of lines) {
                if (!line.startsWith("data: ")) continue;
                const dataStr = line.slice(6).trim();
                if (dataStr === "[DONE]") break;

                try {
                    const chunk = JSON.parse(dataStr);

                    if (chunk.error) {
                        contentEl.classList.remove("typing-cursor");
                        contentEl.innerHTML = `<p class="text-red-500">⚠️ ${escapeHtml(chunk.message)}</p>`;
                        break;
                    }

                    if (chunk.text) {
                        fullText += chunk.text;

                        // 检测是否进入 JSON 模式
                        if (!isJsonMode && fullText.length > 5) {
                            const trimmed = fullText.trimStart();
                            if (trimmed.startsWith("{") || trimmed.startsWith("```json") || trimmed.startsWith("```")) {
                                isJsonMode = true;
                                contentEl.classList.remove("typing-cursor");
                                showJsonProcessingAnimation(contentEl);
                                // 给气泡打上标记，方便展开按钮读取
                                aiBubble.classList.add("ai-bubble");
                            }
                        }

                        // JSON 模式下不实时渲染原始文本，但更新缓存供展开查看
                        if (isJsonMode) {
                            aiBubble.dataset.fullText = fullText;
                            const rawEl = contentEl.querySelector(".json-raw-content");
                            if (rawEl && !rawEl.classList.contains("hidden")) {
                                rawEl.textContent = fullText;
                            }
                        } else {
                            contentEl.innerHTML = renderMarkdown(fullText);
                        }
                        scrollToBottom();
                    }

                    if (chunk.thread_id) {
                        state.threadId = chunk.thread_id;
                    }

                    if (chunk.end_turn) {
                        contentEl.classList.remove("typing-cursor");
                    }
                } catch (e) {
                    // 忽略 JSON 解析错误
                }
            }
        }

        // 确保移除光标
        contentEl.classList.remove("typing-cursor");

        // JSON 模式：解析并渲染结构化结果
        if (isJsonMode && fullText) {
            try {
                const parsed = extractJSON(fullText);
                console.log("[批改助手] JSON 模式 - fullText 前200字符:", fullText.substring(0, 200));
                console.log("[批改助手] 提取到的 JSON:", parsed);

                if (parsed && parsed.error === true) {
                    // 智能体返回错误提示（如非学习内容）
                    fadeSwap(contentEl, renderErrorMessage(parsed.message || "请求处理失败"));
                } else if (parsed && !parsed.error) {
                    // 用渐隐动画替换过场，显示结构化结果
                    fadeSwap(contentEl, renderCorrection(parsed));
                    contentEl.classList.add("structured-result");
                } else {
                    // JSON 解析失败 → 显示原始文本
                    fadeSwap(contentEl, renderMarkdown(fullText));
                    console.log("[批改助手] JSON 提取失败，显示原始文本");
                }
            } catch (e) {
                console.warn("[批改助手] JSON 结构化渲染失败：", e);
                fadeSwap(contentEl, renderMarkdown(fullText));
            }
        }

        // 如果没有任何内容
        if (!fullText && !contentEl.querySelector(".text-red-500")) {
            contentEl.innerHTML = '<p class="text-gray-400">批改完成，但未获取到结果内容。请重试。</p>';
        }
    } catch (error) {
        const contentEl = aiBubble.querySelector(".ai-content");
        contentEl.classList.remove("typing-cursor");
        contentEl.innerHTML = `<p class="text-red-500">⚠️ 网络错误: ${escapeHtml(error.message)}<br><span class="text-xs text-gray-400">请检查网络连接后重试</span></p>`;
    } finally {
        state.isLoading = false;
        updateSendButton();
        scrollToBottom();
    }
}

// ============================================================
// 消息气泡
// ============================================================
function appendUserMessage(text) {
    const list = document.getElementById("messageList");
    const div = document.createElement("div");
    div.className = "flex gap-3 justify-end animate-fade-in";
    div.innerHTML = `
        <div class="max-w-[80%]">
            <div class="bg-gradient-to-r from-blue-500 to-indigo-600 rounded-2xl rounded-tr-md px-4 py-3 text-white shadow-sm">
                <p class="text-sm whitespace-pre-wrap break-words">${escapeHtml(text)}</p>
            </div>
        </div>
        <div class="shrink-0 w-8 h-8 rounded-full bg-gray-200 flex items-center justify-center text-sm">
            👤
        </div>
    `;
    list.appendChild(div);
    scrollToBottom();
}

function appendAiLoadingBubble() {
    const list = document.getElementById("messageList");
    const div = document.createElement("div");
    div.className = "flex gap-3 animate-slide-up";
    div.innerHTML = `
        <div class="shrink-0 w-8 h-8 rounded-full bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center text-white text-sm shadow-sm">
            🤖
        </div>
        <div class="flex-1 max-w-[85%]">
            <div class="bg-white rounded-2xl rounded-tl-md px-4 py-3 shadow-sm border border-gray-100">
                <div class="ai-content prose prose-sm max-w-none">
                    <div class="loading-dots">
                        <span></span><span></span><span></span>
                    </div>
                    <span class="text-xs text-gray-400 ml-2">正在批改中...</span>
                </div>
            </div>
        </div>
    `;
    list.appendChild(div);
    scrollToBottom();
    return div;
}

// ============================================================
// 文件上传
// ============================================================
async function handleFileUpload(input) {
    const file = input.files[0];
    if (!file) return;

    // 显示加载遮罩
    document.getElementById("uploadOverlay").classList.remove("hidden");

    const formData = new FormData();
    formData.append("file", file);

    try {
        const resp = await fetch("/api/upload", { method: "POST", body: formData });
        const data = await resp.json();

        if (data.error) {
            alert(data.message);
            return;
        }

        // 填入输入框
        const textarea = document.getElementById("messageInput");
        textarea.value = data.text;
        autoResize(textarea);

        // 显示文件信息
        state.uploadedFileName = data.filename;
        const infoBar = document.getElementById("fileInfoBar");
        infoBar.classList.remove("hidden");
        document.getElementById("fileInfoText").textContent =
            `📄 ${data.filename} (${data.char_count} 字)`;
    } catch (e) {
        alert("文件上传失败: " + e.message);
    } finally {
        document.getElementById("uploadOverlay").classList.add("hidden");
        input.value = ""; // 重置 input
    }
}

function clearFile() {
    state.uploadedFileName = "";
    document.getElementById("fileInfoBar").classList.add("hidden");
    document.getElementById("fileInfoText").textContent = "";
}

// ============================================================
// Markdown + LaTeX 渲染
// ============================================================

/**
 * 预处理文本中的 LaTeX 公式，用 KaTeX 渲染后替换为占位符
 * 返回 { text, blockMath, inlineMath } 供后续还原
 */
function renderMathInText(text) {
    if (typeof katex === "undefined") return { text, blockMath: {}, inlineMath: {} };

    const blockMath = {};
    const inlineMath = {};
    let blockCount = 0;
    let inlineCount = 0;

    // 1. 块级公式 $$...$$ — 优先处理
    text = text.replace(/\$\$([\s\S]+?)\$\$/g, (match, latex) => {
        const id = blockCount++;
        try {
            blockMath[id] = katex.renderToString(latex.trim(), {
                displayMode: true,
                throwOnError: false,
                trust: true,
            });
        } catch (e) {
            blockMath[id] = `<pre style="color:#e11d48;background:#fef2f2;padding:0.5em;border-radius:0.5em;overflow-x:auto">${escapeHtml(latex)}</pre>`;
        }
        return `%%BLOCKMATH${id}%%`;
    });

    // 2. 行内公式 $...$ — 排除连续 $$ 和空格包围的 $
    text = text.replace(/(?<!\$)\$(?!\$)([^\$\n]+?)\$(?!\$)/g, (match, latex) => {
        const id = inlineCount++;
        try {
            inlineMath[id] = katex.renderToString(latex.trim(), {
                displayMode: false,
                throwOnError: false,
                trust: true,
            });
        } catch (e) {
            inlineMath[id] = escapeHtml(match); // KaTeX 解析失败则保留原文
        }
        return `%%INLINEMATH${id}%%`;
    });

    return { text, blockMath, inlineMath };
}

/**
 * 主渲染函数：先处理 LaTeX → 再处理 Markdown → 最后还原公式 HTML
 */
function renderMarkdown(text) {
    // 第一步：提取并渲染所有数学公式
    const { text: processedText, blockMath, inlineMath } = renderMathInText(text);

    // 第二步：Markdown 渲染
    let html;
    if (typeof marked !== "undefined") {
        marked.setOptions({ breaks: true, gfm: true });
        html = marked.parse(processedText);
    } else {
        html = `<p>${escapeHtml(processedText).replace(/\n/g, "<br>")}</p>`;
    }

    // 第三步：将占位符替换为 KaTeX 渲染后的 HTML
    for (const [id, rendered] of Object.entries(blockMath)) {
        html = html.split(`%%BLOCKMATH${id}%%`).join(rendered);
    }
    for (const [id, rendered] of Object.entries(inlineMath)) {
        html = html.split(`%%INLINEMATH${id}%%`).join(rendered);
    }

    return html;
}

// ============================================================
// JSON 提取与结构化渲染
// ============================================================

/**
 * 从 AI 回复文本中提取 JSON 对象
 * 支持 ```json...``` 代码块、裸 ```...``` 代码块、纯 JSON 文本
 */
/**
 * 修复 LLM 输出的常见 JSON 问题（字符串内未转义换行、LaTeX 反斜杠等）
 *
 * 核心策略：JSON 字符串内的 \ 后面只信任 \\、\"、\uXXXX 三种转义，
 * 其余一律双写为 \\。这样 JSON.parse 后还原为字面量 \，
 * LaTeX 命令（\int \frac \begin \right \text 等）完整保留。
 *
 * 副作用：JSON 原文中的 \n（换行）、\r、\t 也被双写，
 * JSON.parse 后变成字面量 "\n" 两个字符而非真实换行符。
 * 需要在解析后通过 postProcessDisplayField 还原。
 */
function fixLLMJson(text) {
    let out = "";
    let inStr = false;
    let esc = false;
    // 只信任这 3 种不会与 LaTeX 命令冲突的 JSON 转义
    const TRUST_ESC = new Set(['"', "\\", "u"]);

    for (let i = 0; i < text.length; i++) {
        const c = text[i];

        if (esc) {
            out += c;
            esc = false;
            continue;
        }

        if (c === "\\") {
            if (inStr) {
                const next = text[i + 1];

                if (next === undefined) {
                    // 末尾孤立 \，双写
                    out += "\\\\";
                    continue;
                }

                if (next.charCodeAt(0) < 0x20) {
                    // \ 后跟真实控制字符（换行等）— 不是合法转义
                    // \ 当普通字符输出，控制字符交给下一次迭代处理
                    out += c;
                    continue;
                }

                if (!TRUST_ESC.has(next)) {
                    // 非信任转义字符，双写 \
                    // 覆盖: \n \r \t (防 LaTeX \newline \right \text)
                    //       \f \b    (防 LaTeX \frac \begin)
                    //       \i \s \l (JSON 中本就不合法)
                    out += "\\\\";
                    continue;
                }

                // \\, \", \uXXXX → 正常透传
                esc = true;
            }
            out += c;
            continue;
        }

        if (c === '"') {
            inStr = !inStr;
            out += c;
            continue;
        }

        // 字符串内的控制字符必须转义
        if (inStr) {
            switch (c) {
                case "\n": out += "\\n"; break;
                case "\r": out += "\\r"; break;
                case "\t": out += "\\t"; break;
                default:
                    const code = c.charCodeAt(0);
                    if (code < 0x20) {
                        out += "\\u" + code.toString(16).padStart(4, "0");
                    } else {
                        out += c;
                    }
            }
        } else {
            out += c;
        }
    }
    return out;
}

/**
 * fixLLMJson 会将 JSON 中的 \n、\r、\t 也双写为 \\n、\\r、\\t，
 * 导致 JSON.parse 后变成字面量两字符 "\n" 而非真实换行符。
 * 此函数递归遍历解析后的对象，将 display 字段中的字面量还原为真实控制字符。
 * LaTeX 字段（correct_solution, cot_analysis 等）不受影响，
 * 其中的 \n 保持为字面量（LaTeX 换行命令）。
 */
function postProcessDisplayField(obj) {
    if (!obj || typeof obj !== "object") return obj;
    if (typeof obj.display === "string") {
        obj.display = obj.display
            .replace(/\\n/g, "\n")
            .replace(/\\r/g, "\r")
            .replace(/\\t/g, "\t");
    }
    for (const key of Object.keys(obj)) {
        if (key === "display") continue;
        const val = obj[key];
        if (Array.isArray(val)) {
            val.forEach(item => postProcessDisplayField(item));
        } else if (val && typeof val === "object") {
            postProcessDisplayField(val);
        }
    }
    return obj;
}

/**
 * 从 AI 回复文本中提取 JSON 对象
 * 支持 ```json...``` 代码块、裸 ```...``` 代码块、纯 JSON 文本
 * 自动修复 LLM 常见的 JSON 格式问题（未转义换行等）
 */
function extractJSON(text) {
    // 1. 匹配 ```json ... ```
    let m = text.match(/```json\s*([\s\S]*?)```/);
    if (m) {
        try { return postProcessDisplayField(JSON.parse(m[1].trim())); } catch(e) {
            try { return postProcessDisplayField(JSON.parse(fixLLMJson(m[1].trim()))); } catch(e2) {
                console.warn("[extractJSON] ```json``` 块解析失败:", e.message);
            }
        }
    }
    // 2. 匹配 ``` ... ``` (内容以 { 开头)
    m = text.match(/```\s*(\{[\s\S]*?\})\s*```/);
    if (m) {
        try { return postProcessDisplayField(JSON.parse(m[1].trim())); } catch(e) {
            try { return postProcessDisplayField(JSON.parse(fixLLMJson(m[1].trim()))); } catch(e2) {}
        }
    }
    // 3. 找第一个 { 到最后一个 }，通过括号匹配找到完整 JSON 边界
    const s = text.indexOf("{");
    if (s !== -1) {
        // 括号匹配找到 JSON 结束位置
        let depth = 0;
        let inStr = false;
        let esc = false;
        let end = -1;
        for (let i = s; i < text.length; i++) {
            const c = text[i];
            if (esc) { esc = false; continue; }
            if (c === "\\") { if (inStr) esc = true; continue; }
            if (c === '"') { inStr = !inStr; continue; }
            if (!inStr) {
                if (c === "{" || c === "[") depth++;
                if (c === "}" || c === "]") { depth--; if (depth === 0) { end = i; break; } }
            }
        }

        const jsonText = end > s ? text.slice(s, end + 1) : text.slice(s, text.lastIndexOf("}") + 1);
        if (jsonText) {
            try { return postProcessDisplayField(JSON.parse(jsonText)); } catch(e) {
                try { return postProcessDisplayField(JSON.parse(fixLLMJson(jsonText))); } catch(e2) {
                    console.warn("[extractJSON] 裸 JSON 解析失败:", e2.message);
                }
            }
        }
    }
    console.log("[extractJSON] 未找到有效 JSON, text前100字符:", text.substring(0, 100));
    return null;
}

/**
 * 行内渲染：处理 $...$ 公式 + 转义 HTML，不包裹 <p> 标签
 * 适用于表格单元格、CoT 步骤等行内上下文
 */
function inlineContent(text) {
    if (!text) return "";
    const s = String(text);
    const { text: processed, inlineMath } = renderMathInText(s);
    let html = escapeHtml(processed);
    for (const [id, rendered] of Object.entries(inlineMath)) {
        html = html.split(`%%INLINEMATH${id}%%`).join(rendered);
    }
    return html;
}

/**
 * 主渲染入口：将批改 JSON 转为可视化 HTML 卡片
 */
function renderCorrection(d) {
    console.log("[renderCorrection] 输入数据:", JSON.stringify(d, null, 2).substring(0, 500));
    const p = [];

    // 标题
    const subj = d.subject || "";
    const subjIcon = { "语文": "📖", "数学": "🔢", "英语": "🌍", "物理": "⚡", "化学": "🧪", "生物": "🧬", "历史": "📜", "地理": "🌏", "政治": "⚖️" }[subj] || "📝";
    if (subj) {
        p.push(`<div class="rc-header"><span class="rc-icon">${subjIcon}</span>${escapeHtml(subj)}作业批改</div>`);
    }

    // 总分卡片
    const scores = d.scores || {};
    const total = scores.total ?? scores.Total ?? "?";
    const grade = scores.grade ?? scores.Grade ?? "?";
    const gradeColor = getGradeColor(grade);
    p.push(`<div class="rc-score-row">
        <div class="rc-score-box">
            <div class="rc-score-num" style="color:${gradeColor}">${total}</div>
            <div class="rc-score-label">总分 / 100</div>
        </div>
        <div class="rc-score-box">
            <div class="rc-score-num rc-grade" style="background:${gradeColor}">${escapeHtml(String(grade))}</div>
            <div class="rc-score-label">等级</div>
        </div>
    </div>`);

    // 评分维度（数组形式）
    const dims = scores.dimensions;
    if (Array.isArray(dims) && dims.length) {
        p.push(`<div class="rc-section"><div class="rc-title">📊 评分详情</div>`);
        dims.forEach(dim => {
            const name = dim.name || dim.name_zh || "";
            const max = dim.max ?? dim.fullScore ?? 0;
            const sc = dim.score ?? 0;
            const pct = max > 0 ? (sc / max * 100) : 0;
            const barColor = pct >= 90 ? "#22c55e" : pct >= 70 ? "#3b82f6" : pct >= 50 ? "#f59e0b" : "#ef4444";
            p.push(`<div class="rc-dim">
                <div class="rc-dim-head">
                    <span class="rc-dim-name">${escapeHtml(name)}</span>
                    <span class="rc-dim-score">${sc}/${max}</span>
                </div>
                <div class="rc-dim-bar"><div class="rc-dim-fill" style="width:${pct}%;background:${barColor}"></div></div>
                ${dim.comment ? `<div class="rc-dim-comment">${inlineContent(dim.comment)}</div>` : ""}
            </div>`);
        });
        p.push("</div>");
    }
    // 评分维度（扁平键值对，兼容英语模板测试输出）
    else if (typeof scores === "object") {
        const flatDims = [];
        const KNOWN_KEYS = new Set(["dimensions", "total", "Total", "grade", "Grade"]);
        for (const [k, v] of Object.entries(scores)) {
            if (!KNOWN_KEYS.has(k) && typeof v === "number") {
                flatDims.push({ name: k, score: v });
            }
        }
        if (flatDims.length) {
            p.push(`<div class="rc-section"><div class="rc-title">📊 评分详情</div>`);
            flatDims.forEach(dim => {
                p.push(`<div class="rc-dim"><div class="rc-dim-head">
                    <span class="rc-dim-name">${escapeHtml(dim.name)}</span>
                    <span class="rc-dim-score">${dim.score}分</span>
                </div></div>`);
            });
            p.push("</div>");
        }
    }

    // 逐题批改（数学/全科）
    const questions = d.questions;
    if (Array.isArray(questions) && questions.length) {
        p.push(`<div class="rc-section"><div class="rc-title">📋 逐题分析</div>`);
        questions.forEach(q => {
            const correct = q.is_correct !== false && (q.score ?? 0) > 0;
            const badge = correct
                ? `<span class="rc-q-badge rc-q-ok">✓</span>`
                : `<span class="rc-q-badge rc-q-err">${escapeHtml(String(q.error_type || "✗"))}</span>`;
            p.push(`<div class="rc-q">
                <div class="rc-q-head"><span class="rc-q-id">第${q.id}题</span>${badge}</div>
                ${q.topic ? `<div class="rc-q-topic">${inlineContent(q.topic)}</div>` : ""}`);

            // CoT 思维链
            const cot = q.cot_analysis;
            if (cot && typeof cot === "object") {
                p.push(`<div class="rc-cot">`);
                const steps = [
                    ["step1_understanding", "step1", "🔍 审题"],
                    ["step2_approach", "step2", "💡 思路"],
                    ["step3_calculation", "step3", "🧮 计算"],
                    ["step4_answer", "step4", "✅ 验证"],
                ];
                steps.forEach(([k1, k2, label]) => {
                    const val = cot[k1] || cot[k2];
                    if (val) {
                        p.push(`<div class="rc-cot-step"><span class="rc-cot-label">${label}</span><span>${inlineContent(val)}</span></div>`);
                    }
                });
                p.push("</div>");
            }

            if (q.error_detail && q.error_detail !== "无") {
                p.push(`<div class="rc-q-err">⚠️ ${inlineContent(q.error_detail)}</div>`);
            }
            if (q.correct_solution || q.correct_answer) {
                p.push(`<div class="rc-q-ans">✅ ${inlineContent(q.correct_solution || q.correct_answer)}</div>`);
            }
            p.push("</div>");
        });
        p.push("</div>");
    }

    // 错误列表（语文/英语）
    const errors = d.errors;
    if (Array.isArray(errors) && errors.length) {
        p.push(`<div class="rc-section"><div class="rc-title">❌ 错误标注</div>`);
        errors.forEach(err => {
            const cat = err.category ? `<span class="rc-err-tag">${escapeHtml(err.category)}</span>` : "";
            p.push(`<div class="rc-err">${cat}
                <div class="rc-err-row"><span class="rc-err-label">原文</span><span class="rc-err-orig">${escapeHtml(err.original || "")}</span></div>
                <div class="rc-err-row"><span class="rc-err-label">修正</span><span class="rc-err-fix">${inlineContent(err.corrected || err.correction || "")}</span></div>
                ${err.reason || err.explanation ? `<div class="rc-err-row"><span class="rc-err-label">原因</span><span>${inlineContent(err.reason || err.explanation)}</span></div>` : ""}
            </div>`);
        });
        p.push("</div>");
    }

    // 分层评语
    const comments = d.comments;
    if (comments && typeof comments === "object") {
        p.push(`<div class="rc-section"><div class="rc-title">💬 分层评语</div>`);
        const layers = [
            { keys: ["knowledge", "知识层", "Knowledge"], label: "📚 知识层", color: "#3b82f6" },
            { keys: ["ability", "能力层", "Ability"], label: "🎯 能力层", color: "#8b5cf6" },
            { keys: ["literacy", "素养层", "Literacy"], label: "🌟 素养层", color: "#f59e0b" },
        ];
        layers.forEach(l => {
            const text = l.keys.map(k => comments[k]).find(v => v);
            if (text) {
                p.push(`<div class="rc-comment"><span class="rc-comment-tag" style="background:${l.color}">${l.label}</span><span>${inlineContent(text)}</span></div>`);
            }
        });
        if (comments.recurring_errors && comments.recurring_errors !== "无") {
            p.push(`<div class="rc-comment"><span class="rc-comment-tag" style="background:#ef4444">⚠️ 反复错误</span><span>${inlineContent(comments.recurring_errors)}</span></div>`);
        }
        p.push("</div>");
    }

    // 亮点肯定
    const hl = d.highlights;
    if (hl) {
        const items = Array.isArray(hl) ? hl : (typeof hl === "object" ? Object.values(hl) : [hl]);
        if (items.some(i => i && i !== "无")) {
            p.push(`<div class="rc-section"><div class="rc-title">🌟 亮点</div><div class="rc-hl-list">`);
            items.forEach(i => { if (i && i !== "无") p.push(`<div class="rc-hl-item">✨ ${escapeHtml(String(i))}</div>`); });
            p.push("</div></div>");
        }
    }

    // 改进建议
    const imp = d.improvements;
    if (imp) {
        p.push(`<div class="rc-section"><div class="rc-title">💡 改进建议</div>`);
        if (Array.isArray(imp)) {
            p.push(`<ol class="rc-imp-list">`);
            imp.forEach(i => p.push(`<li>${escapeHtml(String(i))}</li>`));
            p.push("</ol>");
        } else if (typeof imp === "object") {
            if (Array.isArray(imp.error_tracing)) {
                p.push(`<div class="rc-imp-sub">🔍 错误溯源</div><ol class="rc-imp-list">`);
                imp.error_tracing.forEach(i => p.push(`<li>${escapeHtml(String(i))}</li>`));
                p.push("</ol>");
            }
            if (Array.isArray(imp.thinking_upgrade)) {
                p.push(`<div class="rc-imp-sub">🧠 思维提升</div><ol class="rc-imp-list">`);
                imp.thinking_upgrade.forEach(i => p.push(`<li>${escapeHtml(String(i))}</li>`));
                p.push("</ol>");
            }
        }
        p.push("</div>");
    }

    // 范文参考
    const sample = d.sample || d.revised_sample;
    if (sample) {
        p.push(`<div class="rc-section"><div class="rc-title">📄 ${d.revised_sample ? "修改范文" : "范文参考"}</div>
            <blockquote class="rc-sample">${escapeHtml(sample)}</blockquote></div>`);
    }

    // 完整解答（全科）
    if (d.complete_solution) {
        p.push(`<div class="rc-section"><div class="rc-title">✅ 完整规范解答</div>
            <div class="rc-full-sol">${inlineContent(d.complete_solution)}</div></div>`);
    }

    // 遗漏讨论
    if (d.missed_cases && d.missed_cases !== "无") {
        p.push(`<div class="rc-section rc-warn"><div class="rc-title">⚠️ 遗漏讨论</div><p>${inlineContent(d.missed_cases)}</p></div>`);
    }

    return p.join("\n");
}

/**
 * 渲染智能体返回的错误提示信息（如非学习内容、空输入等）
 */
function renderErrorMessage(message) {
    return `
        <div class="error-notice">
            <div class="error-icon">💡</div>
            <div class="error-body">
                <div class="error-title">温馨提示</div>
                <p class="error-text">${escapeHtml(message)}</p>
            </div>
        </div>
    `;
}

/**
 * 等级 → 颜色映射
 */
function getGradeColor(grade) {
    const g = String(grade).toLowerCase();
    if (g === "优" || g === "a") return "#22c55e";
    if (g === "良" || g === "b") return "#3b82f6";
    if (g === "中" || g === "c") return "#f59e0b";
    return "#ef4444"; // 待提高 / D
}

// ============================================================
// 过场动画 & 渐隐切换
// ============================================================

/**
 * 切换到 JSON 处理中的过场动画
 */
function showJsonProcessingAnimation(contentEl) {
    contentEl.innerHTML = `
        <div class="json-processing">
            <div class="json-processing-animation">
                <div class="json-dots">
                    <span></span><span></span><span></span><span></span><span></span>
                </div>
                <div class="json-label">正在解析批改结果...</div>
            </div>
            <button class="json-raw-toggle" onclick="toggleRawJson(this)">
                <span class="toggle-icon">▶</span> 查看原始数据
            </button>
            <div class="json-raw-content hidden"></div>
        </div>
    `;
}

/**
 * 展开/收起原始 JSON 数据
 */
function toggleRawJson(btn) {
    const rawEl = btn.nextElementSibling;
    const icon = btn.querySelector(".toggle-icon");
    const isHidden = rawEl.classList.contains("hidden");
    const bubble = btn.closest(".ai-bubble");
    const fullText = bubble?.dataset?.fullText || "(无数据)";

    if (isHidden) {
        rawEl.textContent = fullText;
        rawEl.classList.remove("hidden");
        icon.textContent = "▼";
        btn.lastChild.textContent = " 收起原始数据";
    } else {
        rawEl.classList.add("hidden");
        icon.textContent = "▶";
        btn.lastChild.textContent = " 查看原始数据";
    }
}

/**
 * 渐隐切换内容：旧内容淡出 → 替换 → 新内容淡入
 */
function fadeSwap(el, newHtml) {
    el.style.transition = "opacity 0.3s ease";
    el.style.opacity = "0";
    setTimeout(() => {
        el.innerHTML = newHtml;
        el.style.opacity = "0";
        // 强制重排后淡入
        el.offsetHeight;
        el.style.opacity = "1";
    }, 300);
}

// ============================================================
// 工具函数
// ============================================================
function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function scrollToBottom() {
    const container = document.getElementById("chatContainer");
    requestAnimationFrame(() => {
        container.scrollTop = container.scrollHeight;
    });
}

function autoResize(textarea) {
    textarea.style.height = "auto";
    textarea.style.height = Math.min(textarea.scrollHeight, 160) + "px";
}

function updateSendButton() {
    const btn = document.getElementById("sendBtn");
    btn.disabled = state.isLoading;
}

function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

// ============================================================
// 初始化
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
    // 生成随机 threadId
    state.threadId = "";

    // 聚焦输入框
    document.getElementById("messageInput").focus();
});
