import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import List, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:
    from openai import OpenAI
except Exception:  # pragma: no cover
    OpenAI = None

DATA_FILE = Path("/app/data/inquiries.json")
CATEGORIES = ["勤怠", "休暇", "給与", "経費精算", "社員情報変更", "その他"]
URGENCIES = ["高", "中", "低"]

app = FastAPI(title="AI問い合わせ管理API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class InquiryCreate(BaseModel):
    content: str = Field(..., min_length=1, description="問い合わせ内容")


class Inquiry(BaseModel):
    id: str
    content: str
    category: Literal["勤怠", "休暇", "給与", "経費精算", "社員情報変更", "その他"]
    urgency: Literal["高", "中", "低"]
    answer: str
    created_at: str


def ensure_data_file() -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        DATA_FILE.write_text("[]", encoding="utf-8")


def load_inquiries() -> List[dict]:
    ensure_data_file()
    with DATA_FILE.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_inquiries(inquiries: List[dict]) -> None:
    ensure_data_file()
    with DATA_FILE.open("w", encoding="utf-8") as f:
        json.dump(inquiries, f, ensure_ascii=False, indent=2)


def fallback_analysis(content: str) -> dict:
    category = "その他"
    if any(word in content for word in ["勤怠", "出勤", "退勤", "打刻", "遅刻", "早退"]):
        category = "勤怠"
    elif any(word in content for word in ["休暇", "有給", "欠勤", "休み"]):
        category = "休暇"
    elif any(word in content for word in ["給与", "給料", "賞与", "年末調整"]):
        category = "給与"
    elif any(word in content for word in ["経費", "精算", "交通費", "領収書"]):
        category = "経費精算"
    elif any(word in content for word in ["住所", "氏名", "社員情報", "変更"]):
        category = "社員情報変更"

    urgency = "中"
    if any(word in content for word in ["至急", "緊急", "本日中", "今すぐ"]):
        urgency = "高"
    elif any(word in content for word in ["確認", "教えて", "いつまで"]):
        urgency = "低"

    return {
        "category": category,
        "urgency": urgency,
        "answer": "お問い合わせありがとうございます。内容を確認のうえ、担当部署より案内します。必要に応じて関連資料や申請情報をご準備ください。",
    }


def parse_json_from_text(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("JSON object not found")
    data = json.loads(match.group(0))
    if data.get("category") not in CATEGORIES:
        raise ValueError("invalid category")
    if data.get("urgency") not in URGENCIES:
        raise ValueError("invalid urgency")
    if not isinstance(data.get("answer"), str) or not data["answer"].strip():
        raise ValueError("invalid answer")
    return data


def analyze_with_openai(content: str) -> dict:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or api_key == "your-openai-api-key-here":
        return fallback_analysis(content)
    if OpenAI is None:
        raise RuntimeError("openai package is not available")

    client = OpenAI(api_key=api_key)
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    prompt = f"""
あなたは総務部門の問い合わせ分類AIです。
以下の問い合わせを分析し、必ずJSONのみで返してください。

カテゴリは次のいずれか1つです：勤怠・休暇・給与・経費精算・社員情報変更・その他
緊急度は次のいずれか1つです：高・中・低

出力形式：
{{
  "category": "カテゴリ",
  "urgency": "高|中|低",
  "answer": "社員向けの一次回答案"
}}

問い合わせ：
{content}
""".strip()

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "user", "content": prompt}
        ],
    )

    text = response.choices[0].message.content
    return parse_json_from_text(text)

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/inquiries", response_model=Inquiry)
def create_inquiry(payload: InquiryCreate) -> Inquiry:
    try:
        analysis = analyze_with_openai(payload.content)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI解析に失敗しました: {exc}") from exc

    inquiry = {
        "id": str(uuid4()),
        "content": payload.content,
        "category": analysis["category"],
        "urgency": analysis["urgency"],
        "answer": analysis["answer"],
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }

    inquiries = load_inquiries()
    inquiries.append(inquiry)
    save_inquiries(inquiries)
    return Inquiry(**inquiry)


@app.get("/inquiries", response_model=List[Inquiry])
def list_inquiries() -> List[Inquiry]:
    inquiries = load_inquiries()
    sorted_inquiries = sorted(inquiries, key=lambda item: item["created_at"], reverse=True)
    return [Inquiry(**item) for item in sorted_inquiries]


@app.get("/inquiries/{inquiry_id}", response_model=Inquiry)
def get_inquiry(inquiry_id: str) -> Inquiry:
    for item in load_inquiries():
        if item["id"] == inquiry_id:
            return Inquiry(**item)
    raise HTTPException(status_code=404, detail="問い合わせが見つかりません")
