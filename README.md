# ncnu
管院空間與排課系統（1151 軟體工程學期專案）

## 本機啟動
1. 安裝套件：`pip install fastapi uvicorn "psycopg[binary]" python-dotenv`
2. 複製 `.env.example` 為 `.env`，把 `[YOUR-DATABASE-PASSWORD]` 換成組內私下傳的密碼（`.env` 不會被上傳）
3. 啟動：`uvicorn main:app --reload --port 8001`
4. 開啟 http://127.0.0.1:8001

## Vercel 部署
- 將 GitHub 專案匯入 Vercel，Root Directory 設為專案根目錄；Vercel 會從 `main.py` 的 FastAPI `app` 和 `requirements.txt` 自動建立 Python Function。
- 在 Vercel 專案的 **Settings → Environment Variables** 設定 `DATABASE_URL`，值使用 Supabase PostgreSQL 連線字串，並套用到需要的部署環境。
- 設定完成後重新部署。前端會透過同網域的 `/api` 呼叫後端，不需要也不應在網頁程式碼中填入本機 `127.0.0.1` 位址。

## 共用模組切換
- 四個頁面的模組選單共用 `static/module-navigation.js` 與 `static/module-navigation.css`；新增頁面時引用這兩個檔案，避免複製選單程式碼。

## 共用資料庫（Supabase）
- 三個模組都連同一個雲端 PostgreSQL，資料自動同步，不用各自建本機資料庫
- `scheme.sql` 是資料表結構與測試資料，**開頭會 DROP 所有表**，只在第一次建立或要整個重置時執行，執行前先在群組講
- 之後改結構請用 `ALTER TABLE`，不要重跑整份 `scheme.sql`
- 排課通知功能需在既有資料庫執行 `db/006_schedule_notifications.sql`

## 模組一：管院空間查詢（`/rooms`）
- 網址：http://127.0.0.1:8001/rooms ，**不須登入**即可查詢教室、看平面圖與 360° 全景
- 管理員登入後可新增 / 修改 / 刪除教室（仍有排課或借用紀錄的教室只能「停用」，不能刪除）
- 後端：`rooms.py`（`/api/rooms`）；前端：`rooms.html`；全景照片放在 `static/pano/`，樓層平面圖放在 `static/floorplan/`（B1、1F、2F、3F、4F 皆為實際看板照片）
- 教室資料：`db/002_rooms_ibs_seed.sql`（來自管院網站）；教室在平面圖上的位置：`db/008_floorplan_positions_v3.sql`
- 360° 實景：`static/pano/classroom_pano.jpg` 是管院教室的手機全景照片（水平約 305°、垂直約 72°）；還沒有自己實景的教室先套用這張（`db/009_default_classroom_panorama.sql`）。沒拍滿一圈的照片在網址後加 `#haov=角度`，頁面會限制只能轉到照片邊緣

- 管理員帳號admin 123456
