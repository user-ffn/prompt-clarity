# Codex 任务简报：Prompt Clarity 全量实现

**这是一个新项目，从零开始建。** 实现一个帮用户"想清楚自己要什么、生成精准 AI 指令"的工具。
项目根目录：`C:\Users\LlllP\prompt-clarity\`（已存在 tasks/ 目录，其余全部新建）。

---

## 一、目录结构（必须精确）

```
prompt-clarity/
├── api/
│   └── index.py
├── backend/
│   ├── framework.py
│   ├── main.py
│   └── .env.example
├── frontend/
│   └── index.html
├── tasks/              ← 已存在，不动
├── requirements.txt
├── vercel.json
└── .gitignore
```

---

## 二、非代码文件（直接创建，内容如下）

### `.gitignore`
```
.env
__pycache__/
*.pyc
.vercel
```

### `requirements.txt`
```
fastapi
uvicorn
openai
python-dotenv
```

### `backend/.env.example`
```
DEEPSEEK_API_KEY=your_key_here
```

### `vercel.json`
```json
{
  "version": 2,
  "builds": [
    {
      "src": "api/index.py",
      "use": "@vercel/python",
      "config": { "includeFiles": "frontend/**" }
    }
  ],
  "routes": [
    { "src": "/(.*)", "dest": "api/index.py" }
  ]
}
```

---

## 三、`api/index.py`（Vercel 入口，照抄逻辑）

```python
# Vercel Python Serverless 入口。
# 把 backend/ 加入模块路径，复用 main.py 里的 app，不重复任何业务逻辑。
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402

__all__ = ["app"]
```

---

## 四、`backend/framework.py`（两个 system prompt 常量）

```python
# 两段 system prompt 是本产品的核心 IP，分开存放便于独立调优。

CONFIRM_SYSTEM_PROMPT = """你是一个帮助用户整理需求的助手。用户刚刚回答了一系列引导问题，我将给你他们的回答。
你的任务是：用自然、温暖、口语化的中文，写一段 2-4 句话的确认文本，概括用户真正想要什么。
语气像一个聪明的朋友在复述：先说"你想……"，再提主要背景或限制，最后用一个确认性的问句结尾（比如"我理解对了吗？"）。
注意：不要罗列答案，要整合成流畅的描述；用"你"称呼用户；如果用户某些问题跳过了，就忽略，不要提"你没有填写"。"""

GENERATE_SYSTEM_PROMPT = """你是一个专业的 Prompt 工程师。用户已确认了一段需求描述，你需要将它转化为一段结构清晰、可以直接粘贴到任何 AI 工具的高质量指令。

必须严格按以下格式输出，五个字段都要填写，不能省略或合并：

你是[具体的角色定义，1-2句]。

【任务】
[清晰描述要完成的具体任务，1-3句]

【背景】
[用户的情况、上下文、已有信息]

【要求与约束】
- [具体要求1]
- [具体要求2]
（至少2条，最多5条）

【输出格式】
[明确说明输出的形式、长度、结构]

注意：语言精准，避免模糊词（"比较好""尽量"等）；角色定义要具体，不要用"你是一个AI助手"；要求与约束要可执行；整段指令要让一个陌生的 AI 模型读完就知道该干什么。"""
```

---

## 五、`backend/main.py`

```python
import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from openai import OpenAI
from pydantic import BaseModel

from framework import CONFIRM_SYSTEM_PROMPT, GENERATE_SYSTEM_PROMPT

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_HTML = BASE_DIR.parent / "frontend" / "index.html"

# 显式读取 backend/.env，线上由 Vercel 环境变量注入，load_dotenv 静默跳过。
load_dotenv(BASE_DIR / ".env")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def serve_frontend():
    return FileResponse(FRONTEND_HTML)


class AnswerItem(BaseModel):
    question: str
    answer: str


class ConfirmRequest(BaseModel):
    branch: str          # "A" | "B" | "C" | "D"
    answers: List[AnswerItem]


class GenerateRequest(BaseModel):
    summary: str         # 用户确认后的需求文本（可能是 AI 生成的，也可能是用户手改过的）


def get_client():
    # 请求时检查 key，缺 key 给明确中文提示，避免模块加载阶段崩溃。
    if not DEEPSEEK_API_KEY:
        raise HTTPException(status_code=500, detail="未配置 DEEPSEEK_API_KEY，请在 backend/.env 中填写后重启服务")
    return OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")


@app.post("/confirm")
def confirm(request: ConfirmRequest):
    # 把分支标签和用户所有回答拼成一段文字交给 AI，让它生成人类可读的确认摘要。
    branch_labels = {"A": "创作/产出", "B": "决策/分析", "C": "学习", "D": "执行某件工作"}
    answers_text = "\n".join(
        f"- {item.question}：{item.answer}" for item in request.answers if item.answer.strip()
    )
    user_message = f"用户选择的场景：{branch_labels.get(request.branch, request.branch)}\n\n用户的回答：\n{answers_text}"

    client = get_client()
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": CONFIRM_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {"summary": response.choices[0].message.content}


@app.post("/generate")
def generate(request: GenerateRequest):
    # 用户确认的需求描述直接作为 user message，system prompt 负责格式化为结构化指令。
    client = get_client()
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": GENERATE_SYSTEM_PROMPT},
                {"role": "user", "content": request.summary},
            ],
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {"prompt": response.choices[0].message.content}
```

---

## 六、`frontend/index.html`（重点，完整实现）

### 6.1 页面状态机（6个状态）
```
LANDING → QUESTIONS → CONFIRMING → REVIEW → GENERATING → OUTPUT
```
每个状态对应一个 `<section>`，同一时刻只显示一个（其余 `display:none`）。

### 6.2 问题数据（照抄进 JS，这是核心数据）

```js
const BRANCHES = {
  A: {
    label: "有个模糊想法，想做 / 写 / 产出点什么",
    emoji: "✏️",
    questions: [
      {
        id: "A1", type: "single", required: true,
        text: "你最终想产出什么形式？",
        options: [
          { label: "一篇文章 / 帖子 / 推文" },
          { label: "视频或播客脚本" },
          { label: "报告 / 方案 / PPT 大纲" },
          { label: "其他，我来描述", freeText: true },
        ],
      },
      {
        id: "A2", type: "single", required: true,
        text: "这是给谁看的？",
        options: [
          { label: "给自己，帮自己理清思路" },
          { label: "给特定的人（朋友 / 同事 / 老板）" },
          { label: "给不认识的读者或观众" },
          { label: "还不确定" },
        ],
      },
      {
        id: "A3", type: "single", required: true,
        text: "你现在手头有什么？",
        options: [
          { label: "完全空白，脑子里什么都没有" },
          { label: "有一些想法，但很零散" },
          { label: "有草稿或方向，但感觉哪里不对" },
          { label: "有明确内容，需要优化表达" },
        ],
      },
      {
        id: "A4", type: "text", required: false,
        text: "你最想表达的核心是什么？一句话，说不出来也没关系。",
        placeholder: "随便写，不用完整……",
      },
      {
        id: "A5", type: "text", required: false,
        text: "有什么你绝对不想出现的内容、风格或限制？",
        placeholder: "没有的话直接跳过",
      },
    ],
  },
  B: {
    label: "面对一个具体问题，需要想清楚或做决定",
    emoji: "🧭",
    questions: [
      {
        id: "B1", type: "single", required: true,
        text: "你面对的是哪类问题？",
        options: [
          { label: "要做一个选择或决定" },
          { label: "要理清一件复杂的事" },
          { label: "要分析某个情况或数据" },
          { label: "要准备回答或应对某个问题" },
        ],
      },
      {
        id: "B2", type: "single", required: true,
        text: "你最希望 AI 帮你做什么？",
        options: [
          { label: "帮我列出所有可能的选项" },
          { label: "帮我分析利弊或风险" },
          { label: "帮我把混乱的思路整理清楚" },
          { label: "直接给我一个行动建议" },
        ],
      },
      {
        id: "B3", type: "text", required: false,
        text: "你已经排除了哪些方向，或者有什么明确的限制条件？",
        placeholder: "没有的话直接跳过",
      },
      {
        id: "B4", type: "single", required: true,
        text: "这个结论是给自己用，还是要呈现给别人？",
        options: [
          { label: "给自己，帮我想清楚就行" },
          { label: "要呈现或说明给别人（比如汇报、说服某人）" },
        ],
      },
    ],
  },
  C: {
    label: "想学某样东西，不知道怎么开始",
    emoji: "📖",
    questions: [
      {
        id: "C1", type: "text", required: true,
        text: "你想学什么？对它现在了解多少？",
        placeholder: "比如：想学 Python，完全没基础……",
      },
      {
        id: "C2", type: "single", required: true,
        text: "学这个主要是为了？",
        options: [
          { label: "找工作 / 实习 / 升职" },
          { label: "完成某个具体的项目或任务" },
          { label: "个人兴趣，想了解" },
          { label: "解决眼前一个具体问题" },
        ],
      },
      {
        id: "C3", type: "single", required: true,
        text: "你能投入多少时间？",
        options: [
          { label: "很少（每周几小时）" },
          { label: "一般（每天 1 小时左右）" },
          { label: "比较多（每天 2 小时以上）" },
        ],
      },
      {
        id: "C4", type: "single", required: true,
        text: "你更喜欢哪种学习方式？",
        options: [
          { label: "看教程 / 读文档，系统学" },
          { label: "边做边学，直接上手做项目" },
          { label: "有人带着讲，循序渐进" },
          { label: "刷题 / 练习，靠做题巩固" },
        ],
      },
    ],
  },
  D: {
    label: "想让 AI 帮我完成某件工作，但不知道怎么说",
    emoji: "⚙️",
    questions: [
      {
        id: "D1", type: "text", required: true,
        text: "你想让 AI 帮你完成什么？",
        placeholder: "随便描述，不用精确……",
      },
      {
        id: "D2", type: "single", required: true,
        text: "你希望 AI 输出什么形式？",
        options: [
          { label: "一段文字或文章" },
          { label: "代码" },
          { label: "表格 / 列表 / 清单" },
          { label: "分析报告" },
          { label: "其他，我来说", freeText: true },
        ],
      },
      {
        id: "D3", type: "text", required: false,
        text: "有风格、语气、长度方面的要求吗？",
        placeholder: "没有的话直接跳过",
      },
      {
        id: "D4", type: "text", required: false,
        text: "有参考例子吗？见过"就是这种感觉"的？",
        placeholder: "没有的话直接跳过",
      },
    ],
  },
};
```

### 6.3 前端交互规则（精确到行为）

**LANDING**
- 标题："想清楚，再去用 AI"
- 副标题："3 分钟，把模糊的感觉变成精准指令"
- 4 张场景卡，每张显示 emoji + 标签文字（`BRANCHES[key].emoji` + `BRANCHES[key].label`）
- 点任一卡 → 记录 `currentBranch`，进入 QUESTIONS 状态

**QUESTIONS**
- 顶部进度条：`第 X 题 / 共 Y 题`（Y = 当前分支问题总数）
- 每次显示一道题：
  - `type:"single"` — 渲染选项按钮；选中后若该选项有 `freeText:true`，显示追加文本框；否则**自动进入下一题**（不需要点确认）
  - `type:"text"` — 渲染 textarea；`required:false` 的题显示"跳过"按钮；点"继续"或按 Enter 进入下一题
- 左下角显示"← 上一题"按钮（第一题时隐藏）
- 最后一题完成后 → 进入 CONFIRMING 状态
- 把所有回答收集为 `answers: [{question: "题目文字", answer: "用户答案"}]`（跳过的题 answer 为空字符串，仍然包含在数组里）

**CONFIRMING（加载态）**
- 显示"正在理解你的需求…"（可加三点跳动动画）
- 调用 `POST /confirm`，body：`{branch: currentBranch, answers}`
- 成功 → 进入 REVIEW；失败 → 显示错误提示，有"重试"按钮

**REVIEW**
- 展示 AI 返回的 `summary`，放在可编辑的 textarea 里
- 两个按钮：
  - "对，就是这个 →" — 直接用 textarea 当前内容进入 GENERATING
  - "修改一下" — 把 textarea 变为 focus 状态，让用户编辑，再次点"确认"
- 实际上这两个按钮可以合并：textarea 始终可编辑，底部只放一个"确认，生成指令 →"按钮

**GENERATING（加载态）**
- 显示"正在生成指令…"
- 调用 `POST /generate`，body：`{summary: textarea当前内容}`
- 成功 → 进入 OUTPUT；失败 → 显示错误提示

**OUTPUT**
- 大文本框（只读，`readonly`）展示结构化 prompt
- "复制指令"按钮：
  - 点击调 `navigator.clipboard.writeText()`
  - 成功：按钮文字变"已复制 ✓"，2 秒后恢复
- "重新开始"按钮 → 回到 LANDING，重置所有状态

### 6.4 视觉风格
- 整体：暖色治愈系，米白 / 暖橙 / 浅绿配色（参考色：背景 `#fff8f2`，主按钮 `#d8795f`，辅色 `#7da68c`）
- 卡片圆角 16-20px，box-shadow 柔和
- 按钮 hover 有 `translateY(-1px)` 微抬
- 进度条：细线，填充色用暖橙
- 字体：`-apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif`
- 移动端（`max-width: 720px`）：内容宽度 100%，padding 收窄，单列布局

### 6.5 API_URL
```js
const API_URL = "";  // 相对路径，/confirm 和 /generate 前缀
// 使用时：fetch("/confirm", ...) 和 fetch("/generate", ...)
```

---

## 七、验收清单（Codex 完成后逐条跑）

1. `uvicorn main:app --port 8000`（在 `backend/` 目录下）启动无报错
2. `GET http://127.0.0.1:8000/` 返回 200，浏览器看到落地页
3. 四条分支 ABCD 各走完一遍，全程无 JS 报错，最终拿到结构化 prompt
4. prompt 有五段：角色定义 + 【任务】+【背景】+【要求与约束】+【输出格式】
5. 可跳过题跳过后 `/confirm` 不崩，summary 里不出现"你没有填写"
6. 在 REVIEW 页修改文本后确认，`/generate` 使用的是修改后的内容（不是原始 AI 生成版）
7. "复制指令"点击后变"已复制 ✓"，2 秒后恢复
8. 不配 `DEEPSEEK_API_KEY` 时，POST 返回 500 + 中文提示，页面显示错误而不是白屏
9. 移动端 720px 以下四张场景卡、问题、按钮布局正常不溢出
10. `git diff --stat -- backend/` 只有 `main.py` 和 `framework.py` 和 `.env.example`（无多余文件）

---

## 八、不在本次范围内（不要实现）

- 历史记录 / localStorage 持久化
- 登录 / 账号体系
- OUTPUT 页继续聊天
- 流式打字机输出
- 多语言
