from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import router as auth
import schedule
import rooms
import bookings
import announcements
import lost_found

app = FastAPI(title="1151 軟體工程學期專案 - 管院空間與排課系統")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(schedule.router)
app.include_router(rooms.router)
app.include_router(bookings.router)
app.include_router(announcements.router)
app.include_router(lost_found.router)

# 靜態檔案（360 全景照片等）
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def serve_frontend():
    return FileResponse(
        "schedule.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )

@app.get("/rooms")
def serve_rooms_page():
    # 模組一：管院空間查詢（不須登入即可瀏覽）
    # 不讓瀏覽器快取，頁面更新後（例如登出改回主頁面）使用者馬上拿到新版
    return FileResponse(
        "rooms.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )

@app.get("/bookings")
def serve_bookings_page():
    # 模組二：空間/物品預約借用（需登入）
    return FileResponse(
        "bookings.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )

@app.get("/account-review")
def serve_account_review_page():
    # 不讓瀏覽器快取，頁面改版後使用者馬上拿到新版（和其他頁面一致）
    return FileResponse(
        "account-review.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )

@app.get("/announcements")
def serve_announcements_page():
    return FileResponse(
        "announcements.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )

@app.get("/account")
def serve_account_page():
    return FileResponse(
        "account.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )

@app.get("/lost-found")
def serve_lost_found_page():
    return FileResponse(
        "lost-found.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )
