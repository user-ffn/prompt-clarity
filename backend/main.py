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
