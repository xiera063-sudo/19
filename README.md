# 晴朗家事 ClearHome — 居家清潔預約網站（Flask + Neon PostgreSQL + Vercel）

以 Python **Flask + Jinja2** 打造的居家清潔品牌官網與線上預約系統，採用「專業明亮商務風」（純白底、深海藍 `#0F2A4A`、潔淨青綠 `#0D9488`）。本地開發自動使用 SQLite，部署至 **Vercel** 後無縫切換至 **Neon PostgreSQL**。

---

## 主要功能

- **品牌形象首頁（`/`）**：核心服務方案、信任徽章、預約 4 步驟、精選 FAQ
- **價目表與即時估價試算器（`/pricing`）**：`方案基礎價 + 坪數級距 + 加購項目 + 地區車馬費`，由後端 `/api/estimate` 權威計算，可一鍵帶入預約表單
- **服務地區與車馬費查詢（`/areas`）**：支援縣市篩選與行政區搜尋（免車馬費 / 交通補貼 / 暫未開放）
- **常見問題 FAQ（`/faq`）**：分類頁籤與摺疊展開
- **免註冊線上預約（`/booking`）**：CSRF 防護、隱藏 Honeypot 防機器人、台灣手機格式驗證、日期防呆、金額快照鎖定
- **免登入查詢訂單（`/lookup`）**：輸入「預約編號 + 手機末 4 碼」查詢進度時間軸（個資自動遮罩）
- **簡易管理後台（`/admin`）**：環境變數雜湊密碼登入、統計儀表板、依狀態/日期/關鍵字篩選、更新狀態與內部備註
- **可插拔通知模組（`app/services/notifications.py`）**：預留 Email（Resend）與 LINE Messaging API 介面，通知失敗不影響訂單寫入

---

## 一、本地開發啟動（Windows PowerShell）

```powershell
# 1. 啟用虛擬環境並安裝依賴（首次）
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# 2. 複製環境變數範本（本地可不填 DATABASE_URL，會自動建立 instance/clearhome.db）
Copy-Item .env.example .env

# 3. 產生管理後台密碼雜湊，並貼入 .env 的 ADMIN_PASSWORD_HASH
.\.venv\Scripts\python.exe scripts\make_admin_hash.py

# 4. 初始化資料表與示範資料（或直接啟動 run.py 也會自動執行）
.\.venv\Scripts\python.exe scripts\init_db.py

# 5. 啟動本地網站
.\.venv\Scripts\python.exe run.py
```

打開瀏覽器前往 `http://127.0.0.1:5000`，後台位於 `http://127.0.0.1:5000/admin`。

### 執行自動化測試

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 二、上傳至 GitHub

> **重要提醒**：上傳前請先確認 `.env`、`*.db`、`instance/`、`.venv/` 已被 `.gitignore` 排除，切勿提交任何密碼或連線字串。

```powershell
git init
git add .
git status   # 確認沒有 .env 或 .db 檔案
git commit -m "feat: initial ClearHome Flask booking site"
git branch -M main
git remote add origin https://github.com/<你的帳號>/<你的repo名稱>.git
git push -u origin main
```

---

## 三、建立 Neon PostgreSQL 資料庫

1. 前往 [Neon](https://neon.tech/) 建立免費專案，複製 **Connection String**（格式如 `postgresql://user:password@ep-xxxx.aws.neon.tech/neondb?sslmode=require`）。
   - 若取得的是 `postgres://` 開頭，`app/config.py` 會自動轉換為 SQLAlchemy 2.x 相容的 `postgresql://`。
2. 在本地終端機對 Neon 執行一次建表與示範資料初始化：

```powershell
$env:DATABASE_URL="你的 Neon Connection String"
.\.venv\Scripts\python.exe scripts\init_db.py
```

---

## 四、部署至 Vercel

1. 登入 [Vercel](https://vercel.com/) → **Add New Project** → 匯入剛剛上傳的 GitHub Repository。
2. 在 **Environment Variables** 設定以下必填項目：

| 變數名稱 | 說明 | 產生方式 |
| --- | --- | --- |
| `SECRET_KEY` | Flask Session 簽章金鑰 | `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | Neon PostgreSQL 連線字串 | 從 Neon Dashboard 複製（含 `sslmode=require`） |
| `ADMIN_PASSWORD_HASH` | 管理後台密碼雜湊 | `python scripts/make_admin_hash.py` 產生 |

3. 點擊 **Deploy**（專案已內建 `vercel.json` 與 `api/index.py`）。
4. **上線後驗收清單**：
   - 瀏覽 `/health` 確認回傳 `{"status": "ok"}`
   - 在 `/pricing` 試算並前往 `/booking` 送出一筆測試預約
   - 到 `/lookup` 以預約編號 + 手機末 4 碼查詢，確認地址與手機有遮罩
   - 到 `/admin` 登入並更新該筆訂單狀態
   - 在 Vercel 觸發一次重新部署（Redeploy），確認該筆測試訂單依然存在於 Neon DB

---

## 專案結構

```text
├── api/index.py              # Vercel Serverless Python 進入點
├── app/
│   ├── __init__.py           # Flask app factory、安全標頭、CLI 指令
│   ├── config.py             # SQLite(本地) / Neon Postgres(正式) 設定
│   ├── extensions.py         # SQLAlchemy 與 CSRFProtect
│   ├── models.py             # 資料表模型與金額快照
│   ├── seed.py               # 擬真示範資料
│   ├── services/
│   │   ├── pricing.py        # 伺服器端權威計價邏輯
│   │   └── notifications.py  # Email / LINE 通知預留接口
│   └── routes/               # main / booking / admin Blueprints
├── templates/                # Jinja2 網頁範本
├── static/                   # CSS / JS / SVG Logo
├── scripts/
│   ├── init_db.py            # 安全建表與 seed
│   └── make_admin_hash.py    # 產生後台密碼雜湊
├── tests/test_app.py         # pytest 自動化測試
├── requirements.txt          # 正式環境套件
├── requirements-dev.txt      # 開發與測試套件
├── .env.example              # 環境變數範本
└── vercel.json               # Vercel 路由設定
```
