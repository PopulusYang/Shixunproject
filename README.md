# 教师作业批改助手

基于百度文心大模型（ERNIE）的 AI 智能作业批改系统。支持语文、数学、英语及理化生、史地政九科作业批改，提供多维度评分表格、三层递进式评语和针对性修改建议。AI 返回结构化 JSON，前端自动渲染为可视化批改卡片。

## 功能特性

- **九科支持** — 语文、数学、英语、物理、化学、生物、历史、地理、政治
- **学科自动识别** — 智能体模式下强制开启，由工作流自动判断学科
- **结构化输出** — AI 返回 JSON 格式，前端自动渲染为评分卡片、思维链分析、错误标注等
- **JSON 过场动画** — 检测到 JSON 响应时显示加载动画，解析完成后渐隐切换为结构化结果
- **流式输出** — SSE 实时流式响应，打字机效果逐字呈现
- **数学思维链** — 数学批改采用 Chain of Thought 逐步推理分析
- **文件上传** — 支持 `.txt` / `.docx` / `.pdf` 文件上传并自动提取文本
- **多模型切换** — 智能体模式（推荐）及 ERNIE 4.0 / 3.5 / Speed 直连模式
- **KaTeX 公式** — 自动识别并渲染 LaTeX 数学公式

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python + Flask |
| 前端 | Tailwind CSS + 原生 JavaScript |
| AI | 百度灵境矩阵智能体平台 + ERNIE 大模型 |
| 通信 | SSE (Server-Sent Events) 流式传输 |
| 文档解析 | python-docx (Word) + PyPDF2 (PDF) |

## 项目结构

```
Shixunproject/
├── app.py                  # Flask 主应用（路由、SSE 流式对话）
├── config.py               # 配置文件（API 端点、学科、模型、ERNIE 提示词）
├── baidu_service.py        # 百度 API 服务层（智能体对话、ERNIE 直连、鉴权）
├── api.json                # API 凭证（智能体 ID 和 Secret Key，已在 .gitignore 中）
├── requirements.txt        # Python 依赖
├── .gitignore              # Git 忽略规则
├── README.md               # 项目说明
├── templates/
│   └── index.html          # 前端页面（Tailwind CSS + KaTeX CDN）
├── static/
│   ├── css/style.css       # 自定义样式（过场动画、结构化卡片、表格）
│   └── js/app.js           # 前端交互（SSE 读取、JSON 解析、结构化渲染）
├── docs/
│   ├── AI批改助手_完整交付物.md    # 完整产品交付文档
│   ├── 提示词模板_JSON版.md        # 九科提示词模板（JSON 结构化输出版）
│   ├── 百度api文档.txt             # 百度 API 参考文档
│   └── screenshots/                # 界面截图
└── tests/
    ├── test_prompts.py             # 提示词 JSON 输出格式测试
    └── test_ui.py                  # 前端 UI 测试
```

## 快速开始

### 1. 环境要求

- Python 3.10+
- 百度灵境矩阵智能体 API 凭证（[申请地址](https://agents.baidu.com)）

### 2. 安装依赖

```bash
# 创建并激活虚拟环境（推荐）
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置 API 凭证

编辑 `api.json`，填入你的百度智能体凭证：

```json
{
    "ID": "你的智能体ID",
    "key": "你的Secret Key"
}
```

> 获取方式：登录 [灵境矩阵平台](https://agents.baidu.com) → 管理中心 → 智能体 → 部署 → API 调用

### 4. 启动应用

```bash
python app.py
```

启动后在浏览器中打开 **http://localhost:5000**

## 使用方法

1. **选择学科** — 在左侧边栏选择要批改的学科（语文/数学/英语），或打开"自动识别"开关由智能体自动判断学科
2. **选择模型** — 选择批改智能体（推荐）或 ERNIE 直连模型
3. **提交作业** — 粘贴作业文字，或点击回形针图标上传 `.txt` / `.docx` / `.pdf` 文件
4. **查看结果** — AI 将实时输出评分表格、分层评语和修改建议

> **提示**：智能体模式下默认手动选择学科。打开"自动识别"开关后，智能体将根据作业内容自动判断学科（需要在百度灵境矩阵工作流中配置学科判断节点）。ERNIE 直连模式始终使用手动选择的学科。

### 快捷键

| 快捷键 | 功能 |
|--------|------|
| `Enter` | 发送消息 |
| `Shift + Enter` | 输入换行 |

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/` | 主页面 |
| `POST` | `/api/chat` | 流式对话（SSE），接收 JSON 参数 |
| `POST` | `/api/upload` | 文件上传，返回提取的文本 |
| `GET` | `/api/models` | 获取可用模型列表 |
| `GET` | `/api/subjects` | 获取学科列表 |

### 对话接口示例

```bash
# 手动选择学科（auto_detect: false）
curl -X POST http://localhost:5000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "我的妈妈很幸苦，每天都很忙...",
    "subject": "chinese",
    "model": "agent",
    "auto_detect": false,
    "thread_id": ""
  }'

# 自动识别学科（auto_detect: true，仅智能体模式生效）
curl -X POST http://localhost:5000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "解方程: 2x + 5 = 13, x = ?",
    "subject": "",
    "model": "agent",
    "auto_detect": true,
    "thread_id": ""
  }'
```

## 注意事项

- 百度智能体 API 每个 Agent 每日限 **500 次**调用
- `api.json` 包含敏感凭证，请勿提交到公开仓库
- `access_token` 有效期为 1 个月，应用会自动刷新
- 支持的最大文件上传大小为 10MB
- AI 批改结果仅供参考，重要评估建议人工复核
