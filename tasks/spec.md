# Prompt Clarity - 产品 Spec

> 版本：v1.0
> 状态：已确认
> 核心定位：帮用户想清楚自己要什么，再生成 AI 能读懂的精准指令。
> 技术栈：FastAPI + DeepSeek + 单页前端

---

## 一、产品定义

用户打开页面，带着一个模糊的需求，通过 3-5 个引导问题，让 AI 先生成一段可核对的确认文本。用户确认或修改后，再生成一段结构化、可直接粘贴到任何 AI 工具的精准指令。

核心价值：
- 不替用户执行最终任务，而是帮助用户想清楚自己要什么。
- 输出物是给 AI 看的高质量指令，用户可以带走使用。
- 全流程聚焦一次需求澄清，不做历史记录、登录或继续聊天。

---

## 二、目录结构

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
├── tasks/
├── requirements.txt
├── vercel.json
└── .gitignore
```

---

## 三、后端功能

### `api/index.py`

Vercel Python Serverless 入口，把 `backend/` 加入模块路径，复用 `backend/main.py` 里的 `app`，不重复业务逻辑。

### `backend/framework.py`

只保存两个 system prompt 常量：
- `CONFIRM_SYSTEM_PROMPT`
- `GENERATE_SYSTEM_PROMPT`

两段 prompt 是产品核心逻辑，分开存放便于独立调优。

### `backend/main.py`

函数与职责：
- `serve_frontend()`：`GET /` 返回 `frontend/index.html`。
- `get_client()`：请求时检查 `DEEPSEEK_API_KEY`，缺 key 返回 500 中文提示；使用 `OpenAI(api_key=..., base_url="https://api.deepseek.com")`。
- `confirm(request: ConfirmRequest)`：`POST /confirm`，接收 `{branch, answers}`，调用 `deepseek-chat` 生成确认摘要，返回 `{summary}`。
- `generate(request: GenerateRequest)`：`POST /generate`，接收 `{summary}`，调用 `deepseek-chat` 生成结构化 prompt，返回 `{prompt}`。

环境变量：
- 本地显式读取 `backend/.env`。
- 线上由 Vercel 环境变量注入。
- 仓库只提交 `backend/.env.example`，不提交 `.env`。

---

## 四、前端功能

`frontend/index.html` 单文件实现 HTML、CSS、JS。

### 状态机

```
LANDING -> QUESTIONS -> CONFIRMING -> REVIEW -> GENERATING -> OUTPUT
```

同一时刻只显示一个 `<section>`，其余隐藏。

### LANDING

- 标题：`想清楚，再去用 AI`
- 副标题：`3 分钟，把模糊的感觉变成精准指令`
- 4 张场景卡，每张显示 `BRANCHES[key].emoji` 和 `BRANCHES[key].label`
- 点击任一卡后记录 `currentBranch`，进入 `QUESTIONS`

### QUESTIONS

- 顶部显示进度：`第 X 题 / 共 Y 题`
- 每次显示一道题。
- `type:"single"`：渲染选项按钮。
- 普通单选项点击后保存答案并自动进入下一题。
- 带 `freeText:true` 的单选项点击后显示追加文本框，用户继续后再进入下一题。
- `type:"text"`：渲染 textarea。
- `required:false` 的题显示“跳过”按钮。
- 文本题点击“继续”或按 Enter 进入下一题。
- 第一题以外显示“上一题”按钮。
- 最后一题完成后进入 `CONFIRMING`。
- 最终 `answers` 必须按完整问题集生成，跳过题也保留 `{question, answer: ""}`。

### CONFIRMING

- 显示 `正在理解你的需求…`
- 调用 `POST /confirm`
- body 为 `{branch: currentBranch, answers}`
- 成功进入 `REVIEW`
- 失败显示错误提示和“重试”按钮

### REVIEW

- 在可编辑 textarea 中展示 AI 返回的 `summary`
- 底部只放一个主按钮：`确认，生成指令 →`
- 点击后使用 textarea 当前内容进入 `GENERATING`

### GENERATING

- 显示 `正在生成指令…`
- 调用 `POST /generate`
- body 为 `{summary: textarea当前内容}`
- 成功进入 `OUTPUT`
- 失败显示错误提示

### OUTPUT

- 只读大文本框展示结构化 prompt。
- `复制指令` 按钮调用 `navigator.clipboard.writeText()`。
- 复制成功后按钮文字变为 `已复制 ✓`，2 秒后恢复。
- `重新开始` 按钮重置状态并回到 `LANDING`。

---

## 五、问题数据

前端内置 ABCD 四个分支：
- A：有个模糊想法，想做 / 写 / 产出点什么
- B：面对一个具体问题，需要想清楚或做决定
- C：想学某样东西，不知道怎么开始
- D：想让 AI 帮我完成某件工作，但不知道怎么说

问题内容、选项、必填状态、自由输入选项以 `tasks/codex-brief.md` 第 6.2 节为准。

---

## 六、视觉风格

- 整体暖色治愈系，使用米白、暖橙、浅绿。
- 参考色：背景 `#fff8f2`，主按钮 `#d8795f`，辅色 `#7da68c`。
- 卡片圆角 16-20px，box-shadow 柔和。
- 按钮 hover 有 `translateY(-1px)` 微抬。
- 进度条为细线，填充色使用暖橙。
- 字体：`-apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif`。
- `max-width: 720px` 下内容宽度 100%，padding 收窄，单列布局。

---

## 七、不在 v1 范围内

- 历史记录 / localStorage 持久化
- 登录 / 账号体系
- OUTPUT 页继续聊天
- 流式打字机输出
- 多语言
- README 或其他说明文档

---

## 八、验收标准

1. `uvicorn main:app --port 8000` 在 `backend/` 目录下启动无报错。
2. `GET http://127.0.0.1:8000/` 返回 200，浏览器可看到落地页。
3. 四条分支 ABCD 各走完一遍，全程无 JS 报错，最终拿到结构化 prompt。
4. prompt 有五段：角色定义、【任务】、【背景】、【要求与约束】、【输出格式】。
5. 可跳过题跳过后 `/confirm` 不崩，summary 里不出现“你没有填写”。
6. REVIEW 页修改文本后确认，`/generate` 使用修改后的内容。
7. “复制指令”点击后变“已复制 ✓”，2 秒后恢复。
8. 不配 `DEEPSEEK_API_KEY` 时，POST 返回 500 中文提示，页面显示错误而不是白屏。
9. 移动端 720px 以下四张场景卡、问题、按钮布局正常不溢出。
10. `git diff --stat -- backend/` 只有 `main.py`、`framework.py`、`.env.example`。
