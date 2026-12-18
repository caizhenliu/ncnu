# NCNU 管院空間與排課系統

國立暨南國際大學管理學院空間與排課系統（1151 軟體工程學期專案），整合課程排課、教室空間查詢（含樓層平面圖與 360° 全景）、空間／物品預約借用、公告與失物招領等功能。

---

## 技術架構

- **後端**：Python + FastAPI + Uvicorn
- **資料庫**：PostgreSQL（Supabase 雲端共用資料庫，使用 `psycopg` 連線）
- **認證機制**：HMAC-SHA256 簽章 Token（`sessions.py`，預設有效期 7 天）
- **前端**：原生 HTML / CSS / JavaScript，各頁面透過同網域 `/api/...` 與後端溝通
- **部署平台**：Vercel（透過 `main.py` 中的 FastAPI `app` 與 `requirements.txt` 自動建立 Python Function）

---

## 功能模組與頁面路由

| 模組 | 頁面路由 | 後端路由前綴 | 主要檔案 | 說明 |
| --- | --- | --- | --- | --- |
| 學期課程排課 | `/` | `/api/schedules` | `schedule.py`、`schedule.html` | 依角色提供首頁、教師排課申請／草稿、管理員指派教室、學生個人排課表、設備申請與排課通知 |
| 管院空間查詢 | `/rooms` | `/api/rooms` | `rooms.py`、`rooms.html` | **不須登入**即可查詢教室、樓層平面圖（B1–4F）與 360° 全景；管理員可新增、修改、停用或刪除教室 |
| 空間／物品預約借用 | `/bookings` | `/api/bookings` | `bookings.py`、`bookings.html` | 空間與設備借用申請、週借用表檢視、管理員審核與領用／歸還狀態追蹤 |
| 公告系統 | `/announcements` | `/api/announcements` | `announcements.py`、`announcements.html` | 依對象（全部／教師／學生）檢視與發布系統公告 |
| 失物招領 | `/lost-found` | `/api/lost-found` | `lost_found.py`、`lost-found.html` | 拾獲物品登記、分類查詢與認領狀態更新 |
| 個人帳號管理 | `/account` | `/api/auth` | `router.py`、`account.html` | 登入、註冊、個人資料與密碼修改 |
| 帳號審核管理 | `/account-review` | `/api/auth` | `router.py`、`account-review.html` | 管理員審核待開通帳號、重設密碼與管理使用者 |

> **共用導覽列與樣式**：各頁面共用 `static/module-navigation.js` 與 `static/module-navigation.css`，新增頁面時直接引用這兩個檔案，避免重複撰寫選單程式碼。

---

## 專案目錄結構

```text
ncnu/
├── main.py                 # FastAPI 進入點與前端頁面路由
├── database.py             # PostgreSQL 資料庫連線設定
├── sessions.py             # 簽章 Token 產生與驗證
├── router.py               # 帳號認證與管理員審核 API (/api/auth)
├── schedule.py             # 課程排課 API (/api/schedules)
├── rooms.py                # 教室空間查詢 API (/api/rooms)
├── bookings.py             # 空間與物品借用 API (/api/bookings)
├── announcements.py        # 公告 API (/api/announcements)
├── lost_found.py           # 失物招領 API (/api/lost-found)
├── scheme.sql              # 資料庫初始化結構與預設測試資料
├── requirements.txt        # Python 相依套件清單
├── .env.example            # 環境變數範本
├── db/                     # 資料庫增量更新與種子資料 SQL
│   ├── 002_rooms_ibs_seed.sql
│   ├── 003_remove_test_rooms.sql
│   ├── 004_floorplan_positions.sql
│   ├── 005_remove_default_demo_teachers.sql
│   ├── 006_schedule_notifications.sql
│   ├── 007_floorplan_positions_v2.sql
│   ├── 008_floorplan_positions_v3.sql
│   └── 009_default_classroom_panorama.sql
└── static/                 # 共用靜態資源
    ├── floorplan/          # 管院各樓層平面圖 (B1, 1F~4F)
    ├── pano/               # 360° 教室全景照片
    ├── module-navigation.js
    ├── module-navigation.css
    ├── theme.css
    └── ...
```

---

## 本機啟動

1. **安裝 Python 套件**

   ```bash
   pip install -r requirements.txt
   ```

2. **設定環境變數**

   複製 `.env.example` 為 `.env`，並將 `[YOUR-DATABASE-PASSWORD]` 替換為組內使用的 Supabase 資料庫密碼（`.env` 已被 `.gitignore` 排除，不會上傳至版本庫）：

   ```env
   DATABASE_URL=postgresql://postgres.jpelcpvemlozxefzxfhn:[YOUR-DATABASE-PASSWORD]@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres
   ```

   > 若密碼包含 `@`、`#`、`/`、`:` 等特殊字元，請轉換為 URL 編碼（例如 `@` → `%40`）。  
   > 選用環境變數 `SESSION_SECRET`：用於簽署登入 Token；未設定時會自動依 `DATABASE_URL` 推導固定密鑰。

3. **啟動開發伺服器**

   ```bash
   uvicorn main:app --reload --port 8001
   ```

4. **開啟系統**

   瀏覽器開啟 [http://127.0.0.1:8001](http://127.0.0.1:8001)（或 [http://127.0.0.1:8001/rooms](http://127.0.0.1:8001/rooms) 直接瀏覽空間查詢）。

---

## 資料庫與資料表說明

- 所有模組共用同一個雲端 Supabase PostgreSQL 資料庫，資料即時同步，不需各自建立本機資料庫。
- `scheme.sql` 包含核心資料表（`users`、`rooms`、`bookings`、`courses`、`schedule_notifications`）與預設測試資料。**檔案開頭包含 `DROP TABLE ... CASCADE`，僅在首次建庫或需整庫重置時執行，執行前請先與組員確認。**
- 後續若需調整資料表結構，請使用 `ALTER TABLE` 增量腳本，勿重跑整份 `scheme.sql`：
  - 排課通知功能：`db/006_schedule_notifications.sql`
  - 教室與平面圖座標資料：`db/002_rooms_ibs_seed.sql`、`db/008_floorplan_positions_v3.sql`
  - 預設 360° 全景設定：`db/009_default_classroom_panorama.sql`
- `announcements`（公告）與 `lost_found_items`（失物招領）資料表會在首次呼叫對應 API 時自動建立（`CREATE TABLE IF NOT EXISTS`）。
- **教室刪除限制**：仍有排課或借用紀錄的教室僅能「停用」，不可直接刪除。
- **360° 全景照片**：`static/pano/classroom_pano.jpg` 為手機拍攝之部分全景（水平約 305°、垂直約 72°），尚未拍攝獨立實景的教室會套用此預設圖片；若照片未滿 360°，可在路徑後方加上 `#haov=角度` 限制水平轉動範圍。

---

## 預設測試帳號

（來源：`scheme.sql`，密碼皆為 `123456`）

| 角色 | 帳號 | 狀態 | 說明 |
| --- | --- | --- | --- |
| 管理員 (`admin`) | `admin` | `approved` | 可審核帳號、管理教室、指派課程、審核借用、發布公告 |

---

## Vercel 部署

1. 將 GitHub 專案匯入 Vercel，**Root Directory** 設為專案根目錄。
2. Vercel 會自動偵測 `main.py` 的 FastAPI `app` 與 `requirements.txt` 建立 Python Function。
3. 至 Vercel 專案的 **Settings → Environment Variables** 新增 `DATABASE_URL`（填入 Supabase PostgreSQL 連線字串），並套用至目標環境（Production / Preview）。
4. 建議同時設定 `SESSION_SECRET` 以確保 Token 簽章密鑰獨立管理。
5. 設定完成後重新部署（Redeploy）。前端 API 請求皆使用同網域相對路徑 `/api/...`，請勿在前端程式碼中寫死 `127.0.0.1`。
