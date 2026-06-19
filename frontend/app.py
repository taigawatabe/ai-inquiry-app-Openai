import os
from datetime import datetime

import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="AI問い合わせ管理", page_icon="💬", layout="wide")
st.title("💬 AI問い合わせ管理アプリ")


def format_datetime(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return value


with st.sidebar:
    st.header("メニュー")
    page = st.radio("表示", ["問い合わせ登録", "問い合わせ一覧"], label_visibility="collapsed")
    
if page == "問い合わせ登録":
    st.subheader("問い合わせ入力")
    content = st.text_area("総務への問い合わせ内容", height=180, placeholder="例：有給休暇の申請方法を教えてください。")

    if st.button("AIで解析して登録", type="primary"):
        if not content.strip():
            st.warning("問い合わせ内容を入力してください。")
        else:
            try:
                response = requests.post(
                    f"{BACKEND_URL}/inquiries",
                    json={"content": content},
                    timeout=60,
                )
                response.raise_for_status()
                inquiry = response.json()
                st.success("問い合わせを登録しました。")

                col1, col2 = st.columns(2)
                col1.metric("カテゴリ", inquiry["category"])
                col2.metric("緊急度", inquiry["urgency"])
                st.write("回答案")
                st.info(inquiry["answer"])
            except requests.RequestException as exc:
                detail = ""
                if getattr(exc, "response", None) is not None:
                    try:
                        detail = exc.response.json().get("detail", "")
                    except Exception:
                        detail = exc.response.text
                st.error(f"登録に失敗しました。{detail or exc}")

else:
    st.subheader("問い合わせ一覧")
    try:
        response = requests.get(f"{BACKEND_URL}/inquiries", timeout=10)
        response.raise_for_status()
        inquiries = response.json()
    except requests.RequestException as exc:
        st.error(f"一覧取得に失敗しました: {exc}")
        inquiries = []

    if not inquiries:
        st.info("問い合わせはまだ登録されていません。")
    else:
        for inquiry in inquiries:
            with st.expander(f"[{inquiry['urgency']}] {inquiry['category']} / {format_datetime(inquiry['created_at'])}"):
                st.write("問い合わせ内容")
                st.write(inquiry["content"])
                st.write("回答案")
                st.info(inquiry["answer"])
                st.caption(f"ID: {inquiry['id']}")
