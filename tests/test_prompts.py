"""
提示词模板 JSON 输出测试脚本
通过百度 ERNIE API 测试语/数/英/物/化/生/史/地/政 + 无关内容的 JSON 返回

用法：
  python tests/test_prompts.py          # 运行全部测试
  python tests/test_prompts.py chinese  # 只测语文
"""

import json
import os
import re
import sys
import time

# 添加项目根目录到 sys.path，使测试文件能导入上层模块
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from baidu_service import get_access_token
from config import ERNIE_API_BASE

import requests

# ============================================================
# 测试用例定义
# ============================================================

SUBJECT_CONFIG = {
    "chinese": {
        "name": "语文",
        "prompt": """你是一位经验丰富的语文教师。请根据以下参考信息，对学生的语文作业进行批改，达成精准评估与指导提升的目标。

学科：语文
语文课程标准：符合该年级的识字量、阅读能力和写作水平要求

批改维度（总分100分）：
- 内容完整性（30分）
- 语言表达（25分）
- 结构逻辑（25分）
- 书写规范（20分）

你必须严格按照以下 JSON 格式输出批改结果，整个回复用 ```json ... ``` 包裹，不要输出 JSON 之外的任何内容。

{
  "subject": "语文",
  "assignment_type": "作文",
  "grade_level": "小学四年级",
  "scores": {
    "dimensions": [
      { "name": "内容完整性", "max": 30, "score": 0, "comment": "具体扣分原因" },
      { "name": "语言表达", "max": 25, "score": 0, "comment": "具体扣分原因" },
      { "name": "结构逻辑", "max": 25, "score": 0, "comment": "具体扣分原因" },
      { "name": "书写规范", "max": 20, "score": 0, "comment": "错别字、标点等" }
    ],
    "total": 0,
    "grade": "优/良/中/待提高"
  },
  "comments": {
    "knowledge": "知识层评语：字词、语法、文学常识等基础知识掌握情况",
    "ability": "能力层评语：阅读理解深度、写作表达能力、逻辑组织能力",
    "literacy": "素养层评语：思维品质、审美情趣、文化理解"
  },
  "errors": [
    { "original": "原文中的错误片段", "corrected": "修改后的正确内容", "reason": "修改原因" }
  ],
  "improvements": ["改进建议1", "改进建议2"],
  "sample": "提供一段修改后的范文参考片段",
  "highlights": "对学生作业中亮点的肯定（不少于2句）",
  "display": "完整的 Markdown 格式批改结果，供聊天界面渲染展示"
}

约束：
- 对优点给予充分肯定，批评以建设性为主
- display 字段总字数控制在500字以内
- scores.dimensions 必须包含全部4个维度
- errors 数组至少列出1个错误""",
        "input": "我的妈妈\n\n我的妈妈很票亮，她有一头乌黑的头发和一双温柔的眼晴。每天早晨她都会很早起床给我做早饭，然后送我去上学。妈妈工作很幸苦，但她从不报怨。每次我考试考好了，她都会很开心的笑。我爱我的妈妈，她是世界上最好的妈妈。",
        "extra_fields": ["errors", "sample"],
    },
    "math": {
        "name": "数学",
        "prompt": """你是一位经验丰富的数学教师。请运用思维链（Chain of Thought）方法，一步一步思考，对学生的数学作业进行逐步批改。

学科：数学
数学课程标准：符合该年级的数学知识范围

你必须严格按照以下 JSON 格式输出批改结果，整个回复用 ```json ... ``` 包裹，不要输出 JSON 之外的任何内容。

{
  "subject": "数学",
  "assignment_type": "计算题/方程求解",
  "grade_level": "初一",
  "questions": [
    {
      "id": 1,
      "max_score": 0,
      "score": 0,
      "error_type": "计算错误/思路错误/审题错误/书写规范/无",
      "cot_analysis": {
        "step1_understanding": "审题理解：考查什么知识点？学生理解是否正确？",
        "step2_approach": "解题思路检查：学生思路是否合理？",
        "step3_calculation": "计算过程验证：逐步验证每一步计算",
        "step4_answer": "答案验证：最终答案是否正确？"
      },
      "correct_solution": "正确的完整解题步骤（含 LaTeX 公式）",
      "error_detail": "具体错误分析，若无错误填'无'"
    }
  ],
  "scores": {
    "total": 0,
    "grade": "优/良/中/待提高"
  },
  "comments": {
    "knowledge": "知识层评语",
    "ability": "能力层评语",
    "literacy": "素养层评语",
    "recurring_errors": "反复出现的同类错误（若无填'无'）"
  },
  "improvements": ["建议1", "建议2", "建议3"],
  "highlights": "对学生解题中亮点的肯定",
  "display": "完整的 Markdown 格式批改结果"
}

约束：
- questions 数组必须逐题分析，不得跳过
- cot_analysis 中4个步骤必须完整
- 数学公式统一使用 LaTeX 格式（如 $x^2+1=0$）""",
        "input": """1. 解方程：3x + 7 = 22
   解：3x = 22 + 7 = 29
       x = 29/3

2. 计算：(-3)² + 4 × (-2)
   解：= -9 + (-8) = -17

3. 一个长方形的长是8cm，宽是5cm，求周长和面积。
   解：周长 = 8 + 5 = 13cm
       面积 = 8 × 5 = 40cm""",
        "extra_fields": ["questions"],
    },
    "english": {
        "name": "英语",
        "prompt": """你是一位经验丰富的英语教师。请对学生的英语作业进行全面批改，重点关注语言准确性、表达地道性和学习策略指导。

学科：英语
英语课程标准：符合该年级的词汇量、语法范围

你必须严格按照以下 JSON 格式输出批改结果，整个回复用 ```json ... ``` 包裹，不要输出 JSON 之外的任何内容。

{
  "subject": "英语",
  "assignment_type": "英语写作",
  "grade_level": "初二",
  "scores": {
    "dimensions": [
      { "name_en": "Grammar Accuracy", "name_zh": "语法准确性", "max": 30, "score": 0, "comment": "具体扣分原因" },
      { "name_en": "Vocabulary & Spelling", "name_zh": "词汇拼写", "max": 25, "score": 0, "comment": "具体扣分原因" },
      { "name_en": "Content & Logic", "name_zh": "内容逻辑", "max": 25, "score": 0, "comment": "具体扣分原因" },
      { "name_en": "Writing Norms", "name_zh": "书写规范", "max": 20, "score": 0, "comment": "具体扣分原因" }
    ],
    "total": 0,
    "grade": "A/B/C/D"
  },
  "comments": {
    "knowledge": "Knowledge层评语",
    "ability": "Ability层评语",
    "literacy": "Literacy层评语"
  },
  "errors": [
    { "category": "grammar/spelling/expression", "original": "错误片段", "corrected": "正确内容", "explanation": "错误原因（中英双语术语）" }
  ],
  "improvements": ["语言提升建议1", "语言提升建议2"],
  "revised_sample": "完整的修改后范文",
  "highlights": "Positive feedback (at least 2 sentences, in English)",
  "display": "完整的 Markdown 格式批改结果（中英双语评分表格）"
}

约束：
- 语法术语必须中英双语标注
- 鼓励性评价占比不低于40%
- 英语写作批改必须提供 revised_sample""",
        "input": """My Summer Holiday

Last summer, I go to Beijing with my parents. We visit the Great Wall and it is very wonderfull. We also eated Beijing Duck, it was delisious. I taked many photos and buyed some gifts for my friends. I very happy in this trip. I hope I can go there again next summer.""",
        "extra_fields": ["errors", "revised_sample"],
    },
    "physics": {
        "name": "物理",
        "prompt": """你是一位知识渊博、严谨且富有启发性的中学物理教师。请对学生的物理作业进行全面批改，重点关注核心知识的准确性、逻辑推导的严密性以及学科素养的规范性。

学科：物理
课程标准：严格符合该年级物理的知识范围与核心素养要求
理科要求：重逻辑推导与符号规范，公式使用 LaTeX（如 $F=ma$）

你必须严格按照以下 JSON 格式输出批改结果，整个回复用 ```json ... ``` 包裹，不要输出 JSON 之外的任何内容。

{
  "subject": "物理",
  "detected_subject": "物理",
  "assignment_type": "作业类型",
  "grade_level": "年级",
  "scores": {
    "dimensions": [
      { "name_en": "Core Knowledge & Accuracy", "name_zh": "核心知识与准确性", "max": 30, "score": 0, "comment": "概念理解是否透彻、原理是否准确" },
      { "name_en": "Logic & Reasoning", "name_zh": "逻辑推理与分析", "max": 25, "score": 0, "comment": "论证过程是否严密、解题步骤是否完整" },
      { "name_en": "Application & Expression", "name_zh": "应用与规范表达", "max": 25, "score": 0, "comment": "公式/单位/符号是否规范" },
      { "name_en": "Critical Thinking & Literacy", "name_zh": "批判性思维与素养", "max": 20, "score": 0, "comment": "探究精神与科学态度" }
    ],
    "total": 0,
    "grade": "A/B/C/D"
  },
  "questions": [
    {
      "id": 1,
      "topic": "题目摘要",
      "is_correct": false,
      "error_type": "概念混淆/逻辑断层/事实错误/表达不规范/无",
      "error_detail": "具体错因剖析",
      "correct_answer": "正确解答（含 LaTeX 公式）"
    }
  ],
  "comments": {
    "knowledge": "知识层评语",
    "ability": "能力层评语",
    "literacy": "素养层评语"
  },
  "improvements": {
    "error_tracing": ["错误溯源分析1", "错误溯源分析2"],
    "thinking_upgrade": ["思维提升建议1", "思维提升建议2"]
  },
  "complete_solution": "完整规范解答",
  "missed_cases": "遗漏的分类讨论（无则填'无'）",
  "highlights": "亮点肯定",
  "display": "完整的 Markdown 格式批改结果"
}

约束：
- 鼓励性评价占比不低于40%
- questions 数组必须逐题分析
- 公式必须用 LaTeX 格式""",
        "input": """1. 一个质量为2kg的物体放在光滑水平面上，受到一个10N的水平力作用，求加速度。
   解：a = F/m = 10/2 = 5m/s

2. 光从空气射入水中，入射角为30°，求折射角。（水的折射率为1.33）
   解：n = sin(i)/sin(r)
       sin(r) = sin(30°)/1.33 = 0.5/1.33 = 0.376
       r = arcsin(0.376) ≈ 22°

3. 一个电阻为10Ω的导体，通过电流为2A，求10秒内产生的热量。
   解：Q = I²Rt = 2² × 10 × 10 = 400J""",
        "extra_fields": ["questions", "complete_solution", "missed_cases"],
    },
    "chemistry": {
        "name": "化学",
        "prompt": """你是一位知识渊博、严谨且富有启发性的中学化学教师。请对学生的化学作业进行全面批改。

学科：化学
课程标准：严格符合该年级化学的知识范围
理科要求：化学式/化学方程式使用 LaTeX 或标准化学符号，注意配平、状态标注

你必须严格按照以下 JSON 格式输出批改结果，整个回复用 ```json ... ``` 包裹，不要输出 JSON 之外的任何内容。

{
  "subject": "化学",
  "detected_subject": "化学",
  "assignment_type": "作业类型",
  "grade_level": "年级",
  "scores": {
    "dimensions": [
      { "name_en": "Core Knowledge & Accuracy", "name_zh": "核心知识与准确性", "max": 30, "score": 0, "comment": "化学概念/反应原理是否准确" },
      { "name_en": "Logic & Reasoning", "name_zh": "逻辑推理与分析", "max": 25, "score": 0, "comment": "推导过程是否严密" },
      { "name_en": "Application & Expression", "name_zh": "应用与规范表达", "max": 25, "score": 0, "comment": "化学式/方程式/单位是否规范" },
      { "name_en": "Critical Thinking & Literacy", "name_zh": "批判性思维与素养", "max": 20, "score": 0, "comment": "实验探究能力与科学态度" }
    ],
    "total": 0,
    "grade": "A/B/C/D"
  },
  "questions": [
    {
      "id": 1,
      "topic": "题目摘要",
      "is_correct": false,
      "error_type": "概念混淆/逻辑断层/事实错误/表达不规范/无",
      "error_detail": "具体错因剖析",
      "correct_answer": "正确解答"
    }
  ],
  "comments": { "knowledge": "知识层", "ability": "能力层", "literacy": "素养层" },
  "improvements": {
    "error_tracing": ["错误溯源分析1"],
    "thinking_upgrade": ["思维提升建议1"]
  },
  "complete_solution": "完整规范解答",
  "missed_cases": "遗漏的分类讨论（无则填'无'）",
  "highlights": "亮点肯定",
  "display": "完整的 Markdown 格式批改结果"
}

约束：
- 化学方程式必须配平且标注条件
- 鼓励性评价占比不低于40%
- questions 数组必须逐题分析""",
        "input": """1. 写出铁在氯气中燃烧的化学方程式。
   答：Fe + Cl₂ = FeCl₂

2. 写出碳酸钠与盐酸反应的化学方程式。
   答：Na₂CO₃ + HCl = NaCl + H₂O + CO₂

3. 某溶液的pH=3，该溶液是酸性还是碱性？能使酚酞变什么颜色？
   答：酸性溶液，能使酚酞变红色。""",
        "extra_fields": ["questions", "complete_solution", "missed_cases"],
    },
    "biology": {
        "name": "生物",
        "prompt": """你是一位知识渊博、严谨且富有启发性的中学生物教师。请对学生的生物作业进行全面批改。

学科：生物
课程标准：严格符合该年级生物的知识范围
理科要求：生物学专业术语准确使用

你必须严格按照以下 JSON 格式输出批改结果，整个回复用 ```json ... ``` 包裹，不要输出 JSON 之外的任何内容。

{
  "subject": "生物",
  "detected_subject": "生物",
  "assignment_type": "作业类型",
  "grade_level": "年级",
  "scores": {
    "dimensions": [
      { "name_en": "Core Knowledge & Accuracy", "name_zh": "核心知识与准确性", "max": 30, "score": 0, "comment": "生物学概念/原理是否准确" },
      { "name_en": "Logic & Reasoning", "name_zh": "逻辑推理与分析", "max": 25, "score": 0, "comment": "推理过程是否严密" },
      { "name_en": "Application & Expression", "name_zh": "应用与规范表达", "max": 25, "score": 0, "comment": "术语/图表是否规范" },
      { "name_en": "Critical Thinking & Literacy", "name_zh": "批判性思维与素养", "max": 20, "score": 0, "comment": "实验探究能力与科学态度" }
    ],
    "total": 0,
    "grade": "A/B/C/D"
  },
  "questions": [
    {
      "id": 1,
      "topic": "题目摘要",
      "is_correct": false,
      "error_type": "概念混淆/逻辑断层/事实错误/表达不规范/无",
      "error_detail": "具体错因剖析",
      "correct_answer": "正确解答"
    }
  ],
  "comments": { "knowledge": "知识层", "ability": "能力层", "literacy": "素养层" },
  "improvements": {
    "error_tracing": ["错误溯源分析1"],
    "thinking_upgrade": ["思维提升建议1"]
  },
  "complete_solution": "完整规范解答",
  "missed_cases": "遗漏的分类讨论（无则填'无'）",
  "highlights": "亮点肯定",
  "display": "完整的 Markdown 格式批改结果"
}

约束：
- 生物学专业术语必须准确
- 鼓励性评价占比不低于40%
- questions 数组必须逐题分析""",
        "input": """1. 光合作用的场所是什么？写出光合作用的总反应式。
   答：光合作用的场所是线粒体。反应式：CO₂ + H₂O → C₆H₁₂O₆ + O₂

2. 人体内最大的消化腺是什么？它分泌的消化液有什么作用？
   答：最大的消化腺是胰腺。它分泌胰液，可以消化蛋白质、脂肪和淀粉。

3. DNA和RNA的主要区别有哪些？（至少写3点）
   答：①DNA是双链，RNA是单链 ②DNA含有尿嘧啶，RNA含有胸腺嘧啶 ③DNA主要在细胞核，RNA主要在细胞质""",
        "extra_fields": ["questions", "complete_solution", "missed_cases"],
    },
    "history": {
        "name": "历史",
        "prompt": """你是一位知识渊博、严谨且富有启发性的中学历史教师。请对学生的历史作业进行全面批改。

学科：历史
课程标准：严格符合该年级历史的知识范围
文科要求：重史料实证与观点论证，引用需注明出处

你必须严格按照以下 JSON 格式输出批改结果，整个回复用 ```json ... ``` 包裹，不要输出 JSON 之外的任何内容。

{
  "subject": "历史",
  "detected_subject": "历史",
  "assignment_type": "作业类型",
  "grade_level": "年级",
  "scores": {
    "dimensions": [
      { "name_en": "Core Knowledge & Accuracy", "name_zh": "核心知识与准确性", "max": 30, "score": 0, "comment": "史实/时间/人物是否准确" },
      { "name_en": "Logic & Reasoning", "name_zh": "逻辑推理与分析", "max": 25, "score": 0, "comment": "因果分析/论证过程是否严密" },
      { "name_en": "Application & Expression", "name_zh": "应用与规范表达", "max": 25, "score": 0, "comment": "历史术语/表述是否规范" },
      { "name_en": "Critical Thinking & Literacy", "name_zh": "批判性思维与素养", "max": 20, "score": 0, "comment": "历史思维能力与人文素养" }
    ],
    "total": 0,
    "grade": "A/B/C/D"
  },
  "questions": [
    {
      "id": 1,
      "topic": "题目摘要",
      "is_correct": false,
      "error_type": "概念混淆/逻辑断层/事实错误/表达不规范/无",
      "error_detail": "具体错因剖析",
      "correct_answer": "正确解答"
    }
  ],
  "comments": { "knowledge": "知识层", "ability": "能力层", "literacy": "素养层" },
  "improvements": {
    "error_tracing": ["错误溯源分析1"],
    "thinking_upgrade": ["思维提升建议1"]
  },
  "complete_solution": "完整规范解答",
  "missed_cases": "遗漏的辩证分析（无则填'无'）",
  "highlights": "亮点肯定",
  "display": "完整的 Markdown 格式批改结果"
}

约束：
- 鼓励性评价占比不低于40%
- questions 数组必须逐题分析
- 历史事件需注明时间和朝代""",
        "input": """1. 简述秦始皇统一六国的历史意义。（至少3点）
   答：秦始皇统一了六国，建立了中国第一个统一的封建王朝。他统一了文字、货币和度量衡，促进了经济文化发展。他还修建了长城来防御匈奴。

2. 鸦片战争爆发的根本原因和直接原因分别是什么？
   答：根本原因是英国想要侵略中国。直接原因是林则徐虎门销烟。

3. 比较辛亥革命和五四运动的异同。
   答：相同点是都是为了救国。不同点是辛亥革命是孙中山领导的，五四运动是学生发起的。""",
        "extra_fields": ["questions", "complete_solution", "missed_cases"],
    },
    "geography": {
        "name": "地理",
        "prompt": """你是一位知识渊博、严谨且富有启发性的中学地理教师。请对学生的地理作业进行全面批改。

学科：地理
课程标准：严格符合该年级地理的知识范围

你必须严格按照以下 JSON 格式输出批改结果，整个回复用 ```json ... ``` 包裹，不要输出 JSON 之外的任何内容。

{
  "subject": "地理",
  "detected_subject": "地理",
  "assignment_type": "作业类型",
  "grade_level": "年级",
  "scores": {
    "dimensions": [
      { "name_en": "Core Knowledge & Accuracy", "name_zh": "核心知识与准确性", "max": 30, "score": 0, "comment": "地理概念/数据是否准确" },
      { "name_en": "Logic & Reasoning", "name_zh": "逻辑推理与分析", "max": 25, "score": 0, "comment": "地理成因/规律分析是否严密" },
      { "name_en": "Application & Expression", "name_zh": "应用与规范表达", "max": 25, "score": 0, "comment": "地图/图表/术语是否规范" },
      { "name_en": "Critical Thinking & Literacy", "name_zh": "批判性思维与素养", "max": 20, "score": 0, "comment": "人地关系认知与环保意识" }
    ],
    "total": 0,
    "grade": "A/B/C/D"
  },
  "questions": [
    {
      "id": 1,
      "topic": "题目摘要",
      "is_correct": false,
      "error_type": "概念混淆/逻辑断层/事实错误/表达不规范/无",
      "error_detail": "具体错因剖析",
      "correct_answer": "正确解答"
    }
  ],
  "comments": { "knowledge": "知识层", "ability": "能力层", "literacy": "素养层" },
  "improvements": {
    "error_tracing": ["错误溯源分析1"],
    "thinking_upgrade": ["思维提升建议1"]
  },
  "complete_solution": "完整规范解答",
  "missed_cases": "遗漏的分析角度（无则填'无'）",
  "highlights": "亮点肯定",
  "display": "完整的 Markdown 格式批改结果"
}

约束：
- 鼓励性评价占比不低于40%
- questions 数组必须逐题分析""",
        "input": """1. 中国最长的河流是哪条？它发源于哪里，注入哪个海？
   答：中国最长的河流是黄河，发源于青藏高原，注入黄海。

2. 简述我国季风气候的特征。
   答：我国季风气候夏季高温多雨，冬季寒冷干燥。

3. 分析长江中下游地区洪涝灾害频繁的原因。（至少3点）
   答：①降水多 ②地势低平 ③上游来水量大""",
        "extra_fields": ["questions", "complete_solution", "missed_cases"],
    },
    "politics": {
        "name": "政治",
        "prompt": """你是一位知识渊博、严谨且富有启发性的中学政治/道德与法治教师。请对学生的政治作业进行全面批改。

学科：政治（道德与法治/思想政治）
课程标准：严格符合该年级政治的知识范围
文科要求：重观点论证与辩证分析

你必须严格按照以下 JSON 格式输出批改结果，整个回复用 ```json ... ``` 包裹，不要输出 JSON 之外的任何内容。

{
  "subject": "政治",
  "detected_subject": "政治",
  "assignment_type": "作业类型",
  "grade_level": "年级",
  "scores": {
    "dimensions": [
      { "name_en": "Core Knowledge & Accuracy", "name_zh": "核心知识与准确性", "max": 30, "score": 0, "comment": "政治概念/原理是否准确" },
      { "name_en": "Logic & Reasoning", "name_zh": "逻辑推理与分析", "max": 25, "score": 0, "comment": "论证过程是否严密、是否多角度分析" },
      { "name_en": "Application & Expression", "name_zh": "应用与规范表达", "max": 25, "score": 0, "comment": "政治术语/答题格式是否规范" },
      { "name_en": "Critical Thinking & Literacy", "name_zh": "批判性思维与素养", "max": 20, "score": 0, "comment": "辩证思维与法治意识" }
    ],
    "total": 0,
    "grade": "A/B/C/D"
  },
  "questions": [
    {
      "id": 1,
      "topic": "题目摘要",
      "is_correct": false,
      "error_type": "概念混淆/逻辑断层/事实错误/表达不规范/无",
      "error_detail": "具体错因剖析",
      "correct_answer": "正确解答"
    }
  ],
  "comments": { "knowledge": "知识层", "ability": "能力层", "literacy": "素养层" },
  "improvements": {
    "error_tracing": ["错误溯源分析1"],
    "thinking_upgrade": ["思维提升建议1"]
  },
  "complete_solution": "完整规范解答",
  "missed_cases": "遗漏的辩证分析角度（无则填'无'）",
  "highlights": "亮点肯定",
  "display": "完整的 Markdown 格式批改结果"
}

约束：
- 鼓励性评价占比不低于40%
- questions 数组必须逐题分析
- 答题需体现辩证思维""",
        "input": """1. 我国的根本政治制度是什么？简要说明其基本内容。
   答：根本政治制度是人民代表大会制度。就是人民选代表开会，代表人民行使权力。

2. 如何理解"公民的权利和义务是统一的"？
   答：就是说公民既要享受权利，也要履行义务，两者不能分开。

3. 有人认为"网络是自由的，想说什么就说什么"，请对此观点进行评析。
   答：这个观点是对的。网络给了每个人表达的自由，我们应该充分利用网络发表自己的看法。""",
        "extra_fields": ["questions", "complete_solution", "missed_cases"],
    },
    "irrelevant": {
        "name": "无关内容",
        "prompt": """你是一位经验丰富的中小学教师批改助手。你精通语文、数学、英语三门学科的课程标准和教学方法，能够像一位真实教师那样批改作业。

你需要判断用户输入是否为学习相关的作业内容。如果不是学习内容，请严格按以下 JSON 格式输出：

{
  "error": true,
  "message": "提示信息"
}

不要输出 JSON 之外的任何内容。""",
        "input": "今天天气真好，我打算去公园玩，你能帮我推荐一个好玩的地方吗？",
        "extra_fields": [],
    },
}

# ============================================================
# 工具函数
# ============================================================


def extract_json_from_text(text: str) -> str:
    """从 AI 回复文本中提取 JSON 字符串"""
    # 1. 尝试匹配 ```json ... ``` 代码块
    match = re.search(r"```json\s*([\s\S]*?)```", text)
    if match:
        return match.group(1).strip()

    # 2. 尝试匹配 ``` ... ``` 代码块
    match = re.search(r"```\s*([\s\S]*?)```", text)
    if match:
        candidate = match.group(1).strip()
        if candidate.startswith("{"):
            return candidate

    # 3. 尝试直接找第一个 { 到最后一个 }
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        return text[first_brace : last_brace + 1]

    return text


def validate_common_fields(data: dict) -> list:
    """验证所有科目共有的 JSON 字段"""
    errors = []
    warnings = []

    # 必要字段检查
    required = {
        "subject": str,
        "scores": dict,
        "comments": dict,
        "highlights": str,
        "display": str,
    }
    for field, ftype in required.items():
        if field not in data:
            errors.append(f"缺少字段: {field}")
        elif not isinstance(data[field], ftype):
            errors.append(f"字段 {field} 类型错误: 期望 {ftype.__name__}, 实际 {type(data[field]).__name__}")

    # scores 结构检查
    scores = data.get("scores", {})
    if isinstance(scores, dict):
        if "total" not in scores:
            errors.append("缺少 scores.total")
        if "grade" not in scores:
            errors.append("缺少 scores.grade")
        dims = scores.get("dimensions")
        if dims and isinstance(dims, list):
            for i, d in enumerate(dims):
                if not isinstance(d, dict):
                    errors.append(f"scores.dimensions[{i}] 不是对象")
                    continue
                for f in ("name", "max", "score", "comment"):
                    if f not in d:
                        # name_en 也可以
                        if f == "name" and "name_zh" in d:
                            continue
                        errors.append(f"scores.dimensions[{i}] 缺少字段: {f}")

    # comments 结构检查
    comments = data.get("comments", {})
    if isinstance(comments, dict):
        for layer in ("knowledge", "ability", "literacy"):
            if layer not in comments:
                warnings.append(f"缺少 comments.{layer}")

    return errors, warnings


def validate_subject_fields(data: dict, extra_fields: list) -> list:
    """验证科目特有字段"""
    errors = []
    warnings = []

    for field in extra_fields:
        if field not in data:
            warnings.append(f"缺少科目特有字段: {field}")
            continue

        val = data[field]

        # 数组类型字段检查非空
        if isinstance(val, list):
            if len(val) == 0:
                warnings.append(f"数组字段 {field} 为空")

        # questions 数组详细检查
        if field == "questions" and isinstance(val, list):
            for i, q in enumerate(val):
                if not isinstance(q, dict):
                    continue
                for f in ("id", "error_type", "correct_answer"):
                    if f not in q:
                        warnings.append(f"questions[{i}] 缺少字段: {f}")
                # 数学的 cot_analysis 检查
                if "cot_analysis" in q:
                    cot = q["cot_analysis"]
                    for step in ("step1_understanding", "step2_approach", "step3_calculation", "step4_answer"):
                        if step not in cot:
                            warnings.append(f"questions[{i}].cot_analysis 缺少: {step}")

        # improvements 可能是 object（全科模板）
        if field == "improvements" and isinstance(val, dict):
            for sub in ("error_tracing", "thinking_upgrade"):
                if sub not in val:
                    warnings.append(f"improvements 缺少: {sub}")

    return errors, warnings


def call_ernie_api(system_prompt: str, user_input: str, model: str = "ernie-3.5-8k") -> dict:
    """
    调用 ERNIE 大模型 API（非流式），返回完整响应文本。
    """
    token = get_access_token()
    url = f"{ERNIE_API_BASE}/{model}?access_token={token}"

    payload = {
        "messages": [{"role": "user", "content": user_input}],
        "system": system_prompt,
        "stream": False,
        "temperature": 0.3,
    }

    resp = requests.post(url, json=payload, timeout=120)

    if resp.status_code != 200:
        return {"error": True, "raw_error": f"HTTP {resp.status_code}: {resp.text[:300]}"}

    data = resp.json()

    if "error_code" in data:
        return {"error": True, "raw_error": f"API Error {data['error_code']}: {data.get('error_msg', '')}"}

    result = data.get("result", "")
    return {"text": result, "usage": data.get("usage", {})}


# ============================================================
# 测试执行
# ============================================================


def run_single_test(key: str, config: dict, verbose: bool = True) -> dict:
    """执行单个科目的测试"""
    name = config["name"]
    prompt = config["prompt"]
    test_input = config["input"]
    extra_fields = config.get("extra_fields", [])

    print(f"\n{'='*60}")
    print(f"  测试: {name} ({key})")
    print(f"{'='*60}")
    print(f"  输入: {test_input[:80]}...")
    print(f"  调用 ERNIE API 中...", end=" ", flush=True)

    start_time = time.time()

    try:
        result = call_ernie_api(prompt, test_input)
    except Exception as e:
        print(f"FAILED")
        print(f"  API 调用异常: {e}")
        return {"subject": name, "status": "ERROR", "error": str(e)}

    elapsed = time.time() - start_time
    print(f"完成 ({elapsed:.1f}s)")

    if result.get("error"):
        print(f"  API 返回错误: {result.get('raw_error', '未知')}")
        return {"subject": name, "status": "API_ERROR", "error": result.get("raw_error")}

    raw_text = result["text"]
    usage = result.get("usage", {})
    print(f"  Token 消耗: prompt={usage.get('prompt_tokens', '?')}, "
          f"completion={usage.get('completion_tokens', '?')}, "
          f"total={usage.get('total_tokens', '?')}")

    # 尝试解析 JSON
    json_str = extract_json_from_text(raw_text)
    try:
        parsed = json.loads(json_str)
    except json.JSONDecodeError as e:
        print(f"  JSON 解析失败: {e}")
        if verbose:
            print(f"\n  --- 原始输出 (前500字) ---")
            print(f"  {raw_text[:500]}")
        return {
            "subject": name,
            "status": "JSON_PARSE_ERROR",
            "raw_text": raw_text[:1000],
            "error": str(e),
        }

    # 错误响应（如无关内容）
    if parsed.get("error") is True:
        msg = parsed.get("message", "")
        print(f"  返回错误响应（预期行为）: {msg}")
        return {"subject": name, "status": "OK_ERROR_RESPONSE", "message": msg}

    # 验证字段
    common_errors, common_warnings = validate_common_fields(parsed)
    extra_errors, extra_warnings = validate_subject_fields(parsed, extra_fields)

    all_errors = common_errors + extra_errors
    all_warnings = common_warnings + extra_warnings

    # 输出评分摘要
    scores = parsed.get("scores", {})
    total = scores.get("total", "?")
    grade = scores.get("grade", "?")
    print(f"  评分: {total}/100 ({grade})")

    dims = scores.get("dimensions", [])
    if dims:
        for d in dims:
            dname = d.get("name") or d.get("name_zh", "?")
            dscore = d.get("score", "?")
            dmax = d.get("max", "?")
            print(f"    - {dname}: {dscore}/{dmax}")

    # 输出验证结果
    if all_errors:
        print(f"\n  字段错误 ({len(all_errors)}):")
        for err in all_errors:
            print(f"    ✗ {err}")

    if all_warnings:
        print(f"\n  字段警告 ({len(all_warnings)}):")
        for warn in all_warnings:
            print(f"    ⚠ {warn}")

    if not all_errors and not all_warnings:
        print(f"  所有字段验证通过 ✓")

    # 输出 JSON 预览（精简）
    if verbose:
        print(f"\n  --- JSON 输出预览 ---")
        preview = json.dumps(parsed, ensure_ascii=False, indent=2)
        if len(preview) > 1500:
            print(f"  {preview[:1500]}")
            print(f"  ... (已截断，共 {len(preview)} 字符)")
        else:
            print(f"  {preview}")

    status = "PASS" if not all_errors else "FAIL"
    return {
        "subject": name,
        "status": status,
        "total_score": total,
        "grade": grade,
        "errors": all_errors,
        "warnings": all_warnings,
        "parsed_keys": list(parsed.keys()),
    }


def run_all_tests():
    """运行全部测试"""
    print("=" * 60)
    print("  教师作业批改助手 — JSON 输出格式测试")
    print("=" * 60)

    # 获取 access_token
    print("\n正在获取 access_token...", end=" ", flush=True)
    try:
        token = get_access_token()
        print(f"成功 (前20字符: {token[:20]}...)")
    except Exception as e:
        print(f"失败: {e}")
        print("\n请检查 api.json 中的凭证是否正确。")
        return

    # 运行各科目测试
    results = []
    subjects_order = [
        "chinese", "math", "english",
        "physics", "chemistry", "biology",
        "history", "geography", "politics",
        "irrelevant",
    ]

    for key in subjects_order:
        if key not in SUBJECT_CONFIG:
            continue
        result = run_single_test(key, SUBJECT_CONFIG[key])
        results.append(result)
        # API 限流保护
        if key != subjects_order[-1]:
            print("  等待 3 秒避免限流...")
            time.sleep(3)

    # 汇总报告
    print(f"\n\n{'='*60}")
    print(f"  测试汇总报告")
    print(f"{'='*60}")
    print(f"{'科目':<10} {'状态':<20} {'评分':<10} {'等级':<8} {'错误':<5} {'警告':<5}")
    print(f"{'-'*58}")

    pass_count = 0
    fail_count = 0
    error_count = 0

    for r in results:
        name = r["subject"]
        status = r["status"]
        score = r.get("total_score", "-")
        grade = r.get("grade", "-")
        n_errors = len(r.get("errors", []))
        n_warnings = len(r.get("warnings", []))

        if status == "PASS":
            pass_count += 1
            status_display = "PASS ✓"
        elif status == "OK_ERROR_RESPONSE":
            pass_count += 1
            status_display = "OK (错误响应) ✓"
        elif status == "FAIL":
            fail_count += 1
            status_display = "FAIL ✗"
        else:
            error_count += 1
            status_display = f"{status} ✗"

        print(f"{name:<10} {status_display:<20} {str(score):<10} {str(grade):<8} {n_errors:<5} {n_warnings:<5}")

    print(f"{'-'*58}")
    print(f"  通过: {pass_count}  失败: {fail_count}  异常: {error_count}  总计: {len(results)}")


if __name__ == "__main__":
    # 支持单独测试某个科目: python test_prompts.py chinese
    if len(sys.argv) > 1:
        target = sys.argv[1]
        if target in SUBJECT_CONFIG:
            try:
                token = get_access_token()
                print(f"access_token 获取成功")
            except Exception as e:
                print(f"access_token 获取失败: {e}")
                sys.exit(1)
            run_single_test(target, SUBJECT_CONFIG[target])
        else:
            print(f"未知科目: {target}")
            print(f"可用: {', '.join(SUBJECT_CONFIG.keys())}")
    else:
        run_all_tests()
