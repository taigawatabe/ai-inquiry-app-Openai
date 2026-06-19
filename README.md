# AI問い合わせ管理アプリ（OpenAI版）

FastAPI + Streamlit + JSON保存 + OpenAI API のDocker構成です。

## 起動手順

```bash
cp .env.example .env
```

`.env` にOpenAI APIキーを設定します。

```env
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
```

起動します。

```bash
docker compose up --build
```

ブラウザで以下を開きます。

```text
http://localhost:8501
```

## 構成

```text
ai_inquiry_app_openai_fixed/
├── backend/      # FastAPI
├── frontend/     # Streamlit
├── data/         # inquiries.json 永続化先
├── docker-compose.yml
├── .env.example
└── .gitignore
```

## 注意

`.env` はGit管理対象外です。APIキーをGitHubへコミットしないでください。

APIキーが未設定の場合は、簡易ルールベースのfallback処理でカテゴリ・緊急度・回答案を生成します。
