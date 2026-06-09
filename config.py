"""
教师作业批改助手 - 配置管理
读取 api.json 凭证，定义 API 端点、学科列表、模型列表
"""

import json
import os

# ============================================================
# 读取 API 凭证
# ============================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
API_JSON_PATH = os.path.join(BASE_DIR, "api.json")

with open(API_JSON_PATH, "r", encoding="utf-8") as f:
    _credentials = json.load(f)

APP_ID = _credentials["ID"]       # 智能体 ID (用于 appId / client_id)
SECRET_KEY = _credentials["key"]  # Secret Key (用于 secretKey / client_secret)

# ============================================================
# API 端点
# ============================================================

# 百度智能体平台 - 流式对话 (SSE)
AGENT_CONVERSATION_URL = "https://agentapi.baidu.com/assistant/conversation"

# 百度智能体平台 - 非流式对话
AGENT_GETANSWER_URL = "https://agentapi.baidu.com/assistant/getAnswer"

# OAuth 2.0 获取 access_token
OAUTH_TOKEN_URL = "https://openapi.baidu.com/oauth/2.0/token"

# ERNIE 大模型直连 API 基础路径
ERNIE_API_BASE = "https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop/chat"

# ============================================================
# 学科配置
# ============================================================
SUBJECTS = [
    {
        "id": "chinese",
        "name": "语文",
        "icon": "📖",
        "keywords": ["语文", "作文", "阅读", "古诗词", "写作"],
        "description": "作文、阅读理解、古诗词默写、基础知识",
    },
    {
        "id": "math",
        "name": "数学",
        "icon": "🔢",
        "keywords": ["数学", "计算", "方程", "几何", "应用题"],
        "description": "计算题、应用题、几何题、方程求解",
    },
    {
        "id": "english",
        "name": "英语",
        "icon": "🌍",
        "keywords": ["英语", "English", "单词", "语法", "翻译"],
        "description": "单词拼写、语法练习、阅读理解、英语写作",
    },
]

# ============================================================
# 模型配置
# ============================================================
MODELS = [
    {
        "id": "agent",
        "name": "批改智能体",
        "desc": "使用已配置的教师批改助手智能体（推荐）",
        "badge": "推荐",
    },
    {
        "id": "ernie-4.0-8k-latest",
        "name": "ERNIE 4.0",
        "desc": "百度最强旗舰模型，批改最细致",
        "badge": "旗舰",
    },
    {
        "id": "ernie-3.5-8k",
        "name": "ERNIE 3.5",
        "desc": "百度高性能模型，效果与速度均衡",
        "badge": "均衡",
    },
    {
        "id": "ernie-speed-128k",
        "name": "ERNIE Speed",
        "desc": "百度快速模型，响应最快",
        "badge": "极速",
    },
]

# ============================================================
# ERNIE 直连模式的学科系统提示词
# ============================================================
ERNIE_SYSTEM_PROMPTS = {
    "chinese": """你是一位经验丰富的语文教师批改助手。请对学生提交的语文作业进行全面批改。

批改维度与评分标准（总分100分）：
- 内容完整性（30分）：主题是否明确、内容是否充实、论点是否有支撑
- 语言表达（25分）：用词是否准确、句式是否多样、是否有修辞手法
- 结构逻辑（25分）：段落划分是否合理、过渡是否自然、首尾是否呼应
- 书写规范（20分）：错别字、标点符号、格式规范

你必须严格按照以下 JSON 格式输出，整个回复用 ```json ... ``` 包裹，不输出其他内容：
{
  "subject": "语文",
  "scores": {
    "dimensions": [
      { "name": "内容完整性", "max": 30, "score": 0, "comment": "" },
      { "name": "语言表达", "max": 25, "score": 0, "comment": "" },
      { "name": "结构逻辑", "max": 25, "score": 0, "comment": "" },
      { "name": "书写规范", "max": 20, "score": 0, "comment": "" }
    ],
    "total": 0,
    "grade": "优/良/中/待提高"
  },
  "comments": {
    "knowledge": "知识层评语",
    "ability": "能力层评语",
    "literacy": "素养层评语"
  },
  "errors": [{ "original": "", "corrected": "", "reason": "" }],
  "improvements": ["建议1", "建议2"],
  "sample": "范文参考片段",
  "highlights": "亮点肯定"
}

请保持鼓励态度，批评以建设性方式呈现。""",

    "math": """你是一位经验丰富的数学教师批改助手。请使用思维链（Chain of Thought）方法，逐步批改学生提交的数学作业。

对每道题按以下步骤分析：
- step1_understanding：考查什么知识点？学生的理解是否正确？
- step2_approach：学生的解题思路是否合理？
- step3_calculation：逐步验证每一步计算是否正确
- step4_answer：最终答案是否正确？

你必须严格按照以下 JSON 格式输出，整个回复用 ```json ... ``` 包裹，不输出其他内容。数学公式使用 LaTeX：
{
  "subject": "数学",
  "questions": [
    {
      "id": 1,
      "score": 0,
      "error_type": "计算错误/思路错误/审题错误/无",
      "cot_analysis": {
        "step1_understanding": "",
        "step2_approach": "",
        "step3_calculation": "",
        "step4_answer": ""
      },
      "correct_solution": ""
    }
  ],
  "scores": { "total": 0, "grade": "优/良/中/待提高" },
  "comments": { "knowledge": "", "ability": "", "literacy": "", "recurring_errors": "" },
  "improvements": ["建议1", "建议2"],
  "highlights": "亮点肯定"
}

必须用思维链方式逐步分析，不能只看最终答案。""",

    "english": """你是一位经验丰富的英语教师批改助手。请对学生提交的英语作业进行全面批改，重点关注语言准确性和表达地道性。

批改维度与评分标准（总分100分）：
- Grammar Accuracy 语法准确性（30分）
- Vocabulary & Spelling 词汇拼写（25分）
- Content & Logic 内容逻辑（25分）
- Writing Norms 书写规范（20分）

你必须严格按照以下 JSON 格式输出，整个回复用 ```json ... ``` 包裹，不输出其他内容：
{
  "subject": "英语",
  "scores": {
    "dimensions": [
      { "name_en": "Grammar Accuracy", "name_zh": "语法准确性", "max": 30, "score": 0, "comment": "" },
      { "name_en": "Vocabulary & Spelling", "name_zh": "词汇拼写", "max": 25, "score": 0, "comment": "" },
      { "name_en": "Content & Logic", "name_zh": "内容逻辑", "max": 25, "score": 0, "comment": "" },
      { "name_en": "Writing Norms", "name_zh": "书写规范", "max": 20, "score": 0, "comment": "" }
    ],
    "total": 0,
    "grade": "A/B/C/D"
  },
  "comments": { "knowledge": "", "ability": "", "literacy": "" },
  "errors": [{ "category": "grammar/spelling/expression", "original": "", "corrected": "", "explanation": "" }],
  "improvements": ["建议1", "建议2"],
  "revised_sample": "完整修改范文",
  "highlights": "Positive feedback"
}

语法术语中英双语标注，鼓励性评价占比不低于40%。""",
}

# ============================================================
# 应用配置
# ============================================================
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
ALLOWED_EXTENSIONS = {".txt", ".docx", ".pdf"}
REQUEST_TIMEOUT = 120  # 秒
