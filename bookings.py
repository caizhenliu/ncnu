import re
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional, Tuple
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from database import get_db_connection
from sessions import get_session

router = APIRouter(prefix="/api/bookings", tags=["Bookings 空間/物品預約借用模組"])

TAIWAN_TZ = timezone(timedelta(hours=8))


def now_taiwan() -> datetime:
    
    """取得台灣時區 (UTC+8) 的無時區 naive datetime，確保寫入 TIMESTAMP 欄位時為台灣本地時間"""
    return datetime.now(TAIWAN_TZ).replace(tzinfo=None)

from datetime import timedelta

def validate_not_past_datetime(booking_date: date, start_time_str: str):
    """禁止預約過去的日期，以及距離現在不足 30 分鐘的時段（台灣時區 UTC+8）"""
    tw_now = now_taiwan()
    today = tw_now.date()
    if booking_date < today:
        raise HTTPException(status_code=400, detail="時間錯誤：無法預約過去的日期！")

    hh_mm = start_time_str.strip()[:5]
    start_dt = datetime.strptime(f"{booking_date} {hh_mm}", "%Y-%m-%d %H:%M")
    # 讓 start_dt 帶上與 tw_now 相同的時區資訊（若 tw_now 是 naive 則直接比較）
    if tw_now.tzinfo is not None:
        start_dt = start_dt.replace(tzinfo=tw_now.tzinfo)

    min_allowed_dt = tw_now + timedelta(minutes=30)
    if start_dt < min_allowed_dt:
        raise HTTPException(
            status_code=400,
            detail=f"時間錯誤：須至少提前 30 分鐘預約（目前最早可預約 {min_allowed_dt.strftime('%Y-%m-%d %H:%M')} 之後的時段）！",
        )

DEFAULT_ITEM_INVENTORY = {
    "鑰匙": 5,
    "投影筆": 5,
    "筆電": 3,
    "無線麥克風": 4,
    "延長線": 6,
    "HDMI轉接頭": 5,
}
DEFAULT_BORROW_ITEMS = list(DEFAULT_ITEM_INVENTORY.keys())


class BookingCreate(BaseModel):
    room_id: Optional[int] = None
    booking_date: date
    start_time: str
    end_time: str
    borrowed_items: List[str] = Field(default_factory=list)
    purpose: str = Field(..., min_length=1, max_length=255)


class BookingTimeUpdate(BaseModel):
    booking_date: date
    start_time: str
    end_time: str
    borrowed_items: Optional[List[str]] = None


class BookingReview(BaseModel):
    review_status: str  # 'approved' 或 'rejected'
    review_comment: Optional[str] = None


class BookingPickupUpdate(BaseModel):
    pickup_status: str  # 'picked_up' 或 'returned'


def parse_item_qty(raw_item: str) -> Tuple[str, int]:
    """解析物品名稱與數量，例如 '筆電 x2' -> ('筆電', 2)，'鑰匙' -> ('鑰匙', 1)"""
    text = (raw_item or "").strip()
    match = re.match(r"^(.+?)\s*[xX×*]\s*(\d+)$", text)
    if match:
        name = match.group(1).strip()
        qty = max(1, int(match.group(2)))
        return name, qty
    return text, 1


def normalize_borrowed_items(items: List[str]) -> List[str]:
    """合併相同物品的借用數量，數量為 1 維持原名，大於 1 格式化為 '名稱 x數量'"""
    merged = {}
    order = []
    for raw in items or []:
        name, qty = parse_item_qty(raw)
        if not name:
            continue
        if name not in merged:
            merged[name] = 0
            order.append(name)
        merged[name] += qty

    result = []
    for name in order:
        qty = merged[name]
        result.append(f"{name} x{qty}" if qty > 1 else name)
    return result


def get_current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="請先登入才能使用預約借用功能")
    user = get_session(authorization[7:])
    if not user:
        raise HTTPException(status_code=401, detail="登入工作階段已失效，請重新登入")
    return user


def require_admin(user: dict):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="此操作僅限系統管理員執行")


def ensure_course_equipment_requests_table(cur):
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS schedule_equipment_requests (
            request_id SERIAL PRIMARY KEY,
            course_id INT NOT NULL,
            teacher_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            course_name VARCHAR(100) NOT NULL,
            room_code VARCHAR(20) NOT NULL,
            booking_date DATE NOT NULL,
            start_time TIME NOT NULL,
            end_time TIME NOT NULL,
            borrowed_items TEXT[] NOT NULL,
            purpose VARCHAR(255) NOT NULL,
            review_status VARCHAR(20) NOT NULL DEFAULT 'pending',
            review_comment TEXT,
            reviewed_by INT REFERENCES users(user_id),
            reviewed_at TIMESTAMP,
            pickup_status VARCHAR(20) NOT NULL DEFAULT 'not_picked',
            picked_up_at TIMESTAMP,
            returned_at TIMESTAMP,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def get_used_item_counts(
    cur,
    target_date: date,
    start_time: str,
    end_time: str,
    exclude_booking_id: Optional[int] = None,
    room_id: Optional[int] = None,
) -> dict:
    used_counts = {name: 0 for name in DEFAULT_ITEM_INVENTORY}
    target_room_code = None
    if room_id is not None:
        cur.execute("SELECT room_code FROM rooms WHERE room_id = %s", (room_id,))
        room_row = cur.fetchone()
        target_room_code = room_row["room_code"] if room_row else None

    params = [target_date, end_time, start_time]
    exclude_sql = ""
    if exclude_booking_id is not None:
        exclude_sql = "AND booking_id <> %s"
        params.append(exclude_booking_id)

    cur.execute(
        f"""
        SELECT room_id, borrowed_items
        FROM bookings
        WHERE booking_date = %s
          AND review_status IN ('pending', 'approved')
          AND pickup_status <> 'returned'
          AND start_time < %s::time
          AND end_time > %s::time
          {exclude_sql}
        """,
        params,
    )
    for row in cur.fetchall():
        for raw_item in (row["borrowed_items"] or []):
            name, qty = parse_item_qty(raw_item)
            if name not in used_counts:
                continue
            if name == "鑰匙":
                if room_id is not None and row["room_id"] == room_id:
                    used_counts[name] += qty
            else:
                used_counts[name] += qty

    ensure_course_equipment_requests_table(cur)
    cur.execute(
        """
        SELECT room_code, borrowed_items
        FROM schedule_equipment_requests
        WHERE booking_date = %s
          AND review_status IN ('pending', 'approved')
          AND pickup_status <> 'returned'
          AND start_time < %s::time
          AND end_time > %s::time
        """,
        (target_date, end_time, start_time),
    )
    for row in cur.fetchall():
        for raw_item in (row["borrowed_items"] or []):
            name, qty = parse_item_qty(raw_item)
            if name not in used_counts:
                continue
            if name == "鑰匙":
                if target_room_code is not None and row["room_code"] == target_room_code:
                    used_counts[name] += qty
            else:
                used_counts[name] += qty

    return used_counts


def _find_matching_parity_course(course_rows: list, target_date: date):
    for row in course_rows:
        parity = row.get("week_parity") or "all"
        if parity == "all":
            return row
        course_start = row["start_date"]
        week_num = ((target_date - course_start).days // 7) + 1
        if (parity == "odd" and week_num % 2 == 1) or (parity == "even" and week_num % 2 == 0):
            return row
    return None


def check_time_conflict(
    cur,
    room_id: int,
    target_date: date,
    start_time: str,
    end_time: str,
    exclude_booking_id: Optional[int] = None,
    own_teacher_id: Optional[int] = None,
):
    # 1. 檢查是否與「已核准」的其他借用衝堂
    params = [room_id, target_date, end_time, start_time]
    exclude_sql = ""
    if exclude_booking_id is not None:
        exclude_sql = "AND booking_id <> %s"
        params.append(exclude_booking_id)

    cur.execute(
        f"""
        SELECT booking_id, TO_CHAR(start_time, 'HH24:MI') AS s, TO_CHAR(end_time, 'HH24:MI') AS e
        FROM bookings
        WHERE room_id = %s
          AND booking_date = %s
          AND review_status = 'approved'
          AND start_time < %s::time
          AND end_time > %s::time
          {exclude_sql}
        """,
        params,
    )
    conflict_booking = cur.fetchone()
    if conflict_booking:
        raise HTTPException(
            status_code=409,
            detail=f"時段衝突：該教室於 {target_date} {conflict_booking['s']}~{conflict_booking['e']} 已有核准借用！",
        )

    # 2. 檢查是否與「學期固定排課 (assigned)」衝堂（Python isoweekday: 1=週一 ~ 7=週日）
    day_of_week = target_date.isoweekday()
    cur.execute(
        """
        SELECT course_name, TO_CHAR(start_time, 'HH24:MI') AS s, TO_CHAR(end_time, 'HH24:MI') AS e,
               COALESCE(start_date, '2026-09-07') AS start_date,
               COALESCE(week_parity, 'all') AS week_parity
        FROM courses
        WHERE room_id = %s
          AND day_of_week = %s
          AND schedule_status = 'assigned'
          AND start_time < %s::time
          AND end_time > %s::time
          AND COALESCE(start_date, '2026-09-07') <= %s
          AND COALESCE(end_date, '2026-12-25') >= %s
        """,
        (room_id, day_of_week, end_time, start_time, target_date, target_date),
    )
    conflict_course = _find_matching_parity_course(cur.fetchall(), target_date)
    if conflict_course:
        raise HTTPException(
            status_code=409,
            detail=f"時段衝突：該教室該時段有固定課程「{conflict_course['course_name']}」({conflict_course['s']}~{conflict_course['e']})！",
        )

    # 3. 檢查教師本人於該時段是否已有其他教室的固定課程
    if own_teacher_id is not None:
        cur.execute(
            """
            SELECT course_name, TO_CHAR(start_time, 'HH24:MI') AS s, TO_CHAR(end_time, 'HH24:MI') AS e,
                   COALESCE(start_date, '2026-09-07') AS start_date,
                   COALESCE(week_parity, 'all') AS week_parity
            FROM courses
            WHERE teacher_id = %s
              AND day_of_week = %s
              AND schedule_status = 'assigned'
              AND start_time < %s::time
              AND end_time > %s::time
              AND COALESCE(start_date, '2026-09-07') <= %s
              AND COALESCE(end_date, '2026-12-25') >= %s
            """,
            (own_teacher_id, day_of_week, end_time, start_time, target_date, target_date),
        )
        teacher_conflict = _find_matching_parity_course(cur.fetchall(), target_date)
        if teacher_conflict:
            raise HTTPException(
                status_code=409,
                detail=f"時段衝突：您在 {target_date} {teacher_conflict['s']}~{teacher_conflict['e']} 已有固定課程「{teacher_conflict['course_name']}」，同一時段不可再借用教室！",
            )


@router.get("/options")
def get_booking_options(
    booking_date: Optional[date] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    room_id: Optional[int] = None,
    current_user: dict = Depends(get_current_user),
):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT room_id, room_code, room_name, floor, capacity
                FROM rooms
                WHERE is_active = TRUE
                ORDER BY floor, room_code
                """
            )
            rooms = cur.fetchall()

            used_counts = {name: 0 for name in DEFAULT_ITEM_INVENTORY}
            if booking_date and start_time and end_time:
                used_counts = get_used_item_counts(
                    cur,
                    booking_date,
                    start_time,
                    end_time,
                    room_id=room_id,
                )

    items_with_stock = []
    for name, total in DEFAULT_ITEM_INVENTORY.items():
        remaining = max(0, total - used_counts.get(name, 0))
        items_with_stock.append({
            "name": name,
            "total": total,
            "available": remaining,
        })

    return {
        "rooms": rooms,
        "items": DEFAULT_BORROW_ITEMS,
        "items_stock": items_with_stock,
    }


@router.get("/weekly")
def get_weekly_schedule(
    room_id: int,
    week_start: date,
    current_user: dict = Depends(get_current_user),
):
    week_end = week_start + timedelta(days=6)
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    b.booking_id,
                    b.room_id,
                    b.user_id,
                    u.full_name AS borrower_name,
                    u.role AS borrower_role,
                    b.booking_date,
                    TO_CHAR(b.start_time, 'HH24:MI:SS') AS start_time,
                    TO_CHAR(b.end_time, 'HH24:MI:SS') AS end_time,
                    b.borrowed_items,
                    b.purpose,
                    b.review_status,
                    b.pickup_status
                FROM bookings b
                JOIN users u ON b.user_id = u.user_id
                WHERE b.room_id = %s
                  AND b.booking_date BETWEEN %s AND %s
                  AND b.review_status IN ('pending', 'approved')
                ORDER BY b.booking_date, b.start_time
                """,
                (room_id, week_start, week_end),
            )
            bookings = cur.fetchall()

            cur.execute(
                """
                SELECT
                    c.course_id,
                    c.teacher_id,
                    c.course_name,
                    u.full_name AS teacher_name,
                    c.day_of_week,
                    TO_CHAR(c.start_time, 'HH24:MI:SS') AS start_time,
                    TO_CHAR(c.end_time, 'HH24:MI:SS') AS end_time,
                    TO_CHAR(COALESCE(c.start_date, '2026-09-07'), 'YYYY-MM-DD') AS start_date,
                    TO_CHAR(COALESCE(c.end_date, '2026-12-25'), 'YYYY-MM-DD') AS end_date,
                    COALESCE(c.week_parity, 'all') AS week_parity,
                    c.schedule_status
                FROM courses c
                JOIN users u ON c.teacher_id = u.user_id
                WHERE c.room_id = %s
                  AND c.schedule_status = 'assigned'
                  AND COALESCE(c.start_date, '2026-09-07') <= %s
                  AND COALESCE(c.end_date, '2026-12-25') >= %s
                """,
                (room_id, week_end, week_start),
            )
            courses = cur.fetchall()

    return {"bookings": bookings, "courses": courses}


@router.get("/notifications")
def get_my_booking_notifications(current_user: dict = Depends(get_current_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    b.booking_id,
                    b.booking_date,
                    TO_CHAR(b.start_time, 'HH24:MI') AS start_time,
                    TO_CHAR(b.end_time, 'HH24:MI') AS end_time,
                    b.review_status,
                    b.review_comment,
                    b.created_at,
                    r.room_code,
                    r.room_name
                FROM bookings b
                LEFT JOIN rooms r ON r.room_id = b.room_id
                WHERE b.user_id = %s
                  AND b.review_status IN ('approved', 'rejected')
                ORDER BY b.booking_id DESC
                LIMIT 30
                """,
                (current_user["user_id"],),
            )
            rows = cur.fetchall()

    notifications = []
    for row in rows:
        is_approved = row["review_status"] == "approved"
        target_label = (
            f"{row['room_code']} {row['room_name']}"
            if row.get("room_code")
            else "物品借用"
        )
        time_label = f"{row['booking_date']} {row['start_time']}~{row['end_time']}"
        comment = (row.get("review_comment") or "").strip()
        comment_suffix = f"（備註：{comment}）" if comment else ""
        notifications.append({
            "id": row["booking_id"],
            "review_status": row["review_status"],
            "title": "借用審核已通過" if is_approved else "借用申請未通過",
            "message": f"{target_label}（{time_label}）{'已通過審核' if is_approved else '未通過審核'}{comment_suffix}",
            "created_at": row["created_at"],
        })

    return {"notifications": notifications}


@router.get("/records")
def get_booking_records(current_user: dict = Depends(get_current_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_course_equipment_requests_table(cur)
            base_sql = """
                SELECT
                    b.booking_id,
                    b.room_id,
                    r.room_code,
                    r.room_name,
                    b.user_id,
                    u.full_name AS borrower_name,
                    u.role AS borrower_role,
                    b.booking_date,
                    TO_CHAR(b.start_time, 'HH24:MI') AS start_time,
                    TO_CHAR(b.end_time, 'HH24:MI') AS end_time,
                    b.borrowed_items,
                    b.purpose,
                    b.review_status,
                    b.review_comment,
                    rev.full_name AS reviewer_name,
                    b.pickup_status,
                    TO_CHAR(b.picked_up_at, 'YYYY-MM-DD HH24:MI') AS picked_up_at,
                    TO_CHAR(b.returned_at, 'YYYY-MM-DD HH24:MI') AS returned_at,
                    TO_CHAR(b.created_at, 'YYYY-MM-DD HH24:MI') AS created_at
                FROM bookings b
                LEFT JOIN rooms r ON b.room_id = r.room_id
                JOIN users u ON b.user_id = u.user_id
                LEFT JOIN users rev ON b.reviewed_by = rev.user_id
            """
            if current_user["role"] == "admin":
                cur.execute(f"{base_sql} ORDER BY b.booking_date DESC, b.start_time ASC, b.booking_id DESC")
            else:
                cur.execute(
                    f"{base_sql} WHERE b.user_id = %s ORDER BY b.booking_date DESC, b.start_time ASC, b.booking_id DESC",
                    (current_user["user_id"],),
                )
            records = cur.fetchall()

            course_sql = """
                SELECT
                    e.request_id AS booking_id,
                    e.course_name,
                    r.room_id,
                    e.room_code,
                    r.room_name,
                    e.teacher_id AS user_id,
                    u.full_name AS borrower_name,
                    u.role AS borrower_role,
                    e.booking_date,
                    TO_CHAR(e.start_time, 'HH24:MI') AS start_time,
                    TO_CHAR(e.end_time, 'HH24:MI') AS end_time,
                    e.borrowed_items,
                    e.purpose,
                    e.review_status,
                    e.review_comment,
                    rev.full_name AS reviewer_name,
                    e.pickup_status,
                    TO_CHAR(e.picked_up_at, 'YYYY-MM-DD HH24:MI') AS picked_up_at,
                    TO_CHAR(e.returned_at, 'YYYY-MM-DD HH24:MI') AS returned_at,
                    TO_CHAR(e.created_at, 'YYYY-MM-DD HH24:MI') AS created_at
                FROM schedule_equipment_requests e
                JOIN users u ON u.user_id = e.teacher_id
                JOIN rooms r ON r.room_code = e.room_code
                LEFT JOIN users rev ON rev.user_id = e.reviewed_by
            """
            if current_user["role"] == "admin":
                cur.execute(f"{course_sql} ORDER BY e.booking_date DESC, e.start_time ASC, e.request_id DESC")
            else:
                cur.execute(
                    f"{course_sql} WHERE e.teacher_id = %s ORDER BY e.booking_date DESC, e.start_time ASC, e.request_id DESC",
                    (current_user["user_id"],),
                )
            course_records = cur.fetchall()

            for record in course_records:
                record["booking_type"] = "course_item"
                record["course_name"] = record.get("course_name")
            conn.commit()
            return records + course_records


@router.get("/today-borrowed-rooms")
def get_today_borrowed_rooms(current_user: dict = Depends(get_current_user)):
    """取得今日目前「借出中」（已核准且已領用未歸還）的教室清單，供首頁顯示"""
    today = now_taiwan().date()
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    b.booking_id,
                    b.room_id,
                    r.room_code,
                    r.room_name,
                    TO_CHAR(b.booking_date, 'YYYY-MM-DD') AS booking_date,
                    TO_CHAR(b.start_time, 'HH24:MI') AS start_time,
                    TO_CHAR(b.end_time, 'HH24:MI') AS end_time,
                    b.purpose,
                    b.review_status,
                    b.pickup_status
                FROM bookings b
                JOIN rooms r ON b.room_id = r.room_id
                WHERE b.room_id IS NOT NULL
                  AND b.review_status = 'approved'
                  AND b.pickup_status = 'picked_up'
                  AND b.booking_date = %s
                ORDER BY b.start_time ASC, b.booking_id ASC
                """,
                (today,),
            )
            return cur.fetchall()


@router.post("", status_code=201)
@router.post("/", status_code=201, include_in_schema=False)
def create_booking(data: BookingCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] == "admin":
        raise HTTPException(status_code=403, detail="管理員帳號僅負責審核與領用管理，不需自行填寫預約申請")
    if data.start_time >= data.end_time:
        raise HTTPException(status_code=400, detail="時間錯誤：結束時間必須晚於開始時間")
    if data.start_time >= data.end_time:
        raise HTTPException(status_code=400, detail="時間錯誤：結束時間必須晚於開始時間")
    validate_not_past_datetime(data.booking_date, data.start_time)

    items = normalize_borrowed_items(data.borrowed_items)
    if data.room_id is None and not items:
        raise HTTPException(status_code=400, detail="借物品時請至少選擇一項物品")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if data.room_id is not None:
                cur.execute(
                    "SELECT room_id FROM rooms WHERE room_id = %s AND is_active = TRUE",
                    (data.room_id,),
                )
                if not cur.fetchone():
                    raise HTTPException(status_code=404, detail="找不到指定的空間或該教室未開放")

                check_time_conflict(
                    cur,
                    data.room_id,
                    data.booking_date,
                    data.start_time,
                    data.end_time,
                    own_teacher_id=current_user["user_id"],
                )

            if items:
                used_counts = get_used_item_counts(
                    cur,
                    data.booking_date,
                    data.start_time,
                    data.end_time,
                    room_id=data.room_id,
                )
                for raw_item in items:
                    req_name, req_qty = parse_item_qty(raw_item)
                    if req_name in DEFAULT_ITEM_INVENTORY:
                        remaining = max(0, DEFAULT_ITEM_INVENTORY[req_name] - used_counts[req_name])
                        if remaining <= 0:
                            raise HTTPException(
                                status_code=409,
                                detail=f"無法借用：「{req_name}」在該時段剩餘數量為 0！",
                            )
                        if req_qty > remaining:
                            raise HTTPException(
                                status_code=409,
                                detail=f"庫存不足：「{req_name}」在該時段僅剩 {remaining} 個，無法借用 {req_qty} 個！",
                            )

            cur.execute(
                """
                INSERT INTO bookings (
                    room_id, user_id, booking_date, start_time, end_time,
                    borrowed_items, purpose, review_status, pickup_status, created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending', 'not_picked', %s)
                RETURNING booking_id
                """,
                (
                    data.room_id,
                    current_user["user_id"],
                    data.booking_date,
                    data.start_time,
                    data.end_time,
                    items,
                    data.purpose.strip(),
                    now_taiwan(),
                ),
            )
            new_booking = cur.fetchone()
        conn.commit()

    return {
        "message": "預約申請已送出！目前狀態為「待審核」，請等待管理員審核。",
        "booking_id": new_booking["booking_id"],
    }


@router.put("/{booking_id}")
def update_booking_time(
    
    booking_id: int,
    data: BookingTimeUpdate,
    current_user: dict = Depends(get_current_user),
):
    if data.start_time >= data.end_time:
        raise HTTPException(status_code=400, detail="時間錯誤：結束時間必須晚於開始時間")
    validate_not_past_datetime(data.booking_date, data.start_time)

    is_admin = current_user.get("role") == "admin"
    user_id = current_user.get("user_id")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT booking_id, room_id, user_id, borrowed_items, review_status, pickup_status
                FROM bookings
                WHERE booking_id = %s
                FOR UPDATE
                """,
                (booking_id,),
            )
            booking = cur.fetchone()
            if not booking:
                raise HTTPException(status_code=404, detail="找不到該筆預約紀錄")

            if not is_admin and booking["user_id"] != user_id:
                raise HTTPException(status_code=403, detail="權限不足：只能修改自己的預約借用內容")
            if booking["review_status"] == "cancelled":
                raise HTTPException(status_code=400, detail="此筆預約已取消，無法修改")
            if booking["pickup_status"] in ("picked_up", "returned"):
                raise HTTPException(status_code=400, detail="無法修改：該筆預約物品已領用或已歸還，無法修改")

            target_items = (
                normalize_borrowed_items(data.borrowed_items)
                if data.borrowed_items is not None
                else (booking["borrowed_items"] or [])
            )
            if booking["room_id"] is None and not target_items:
                raise HTTPException(status_code=400, detail="借物品時請至少選擇一項物品")

            # 檢查新時段教室是否衝堂
            if booking["room_id"] is not None:
                check_time_conflict(
                    cur,
                    booking["room_id"],
                    data.booking_date,
                    data.start_time,
                    data.end_time,
                    exclude_booking_id=booking_id,
                    own_teacher_id=booking["user_id"],
                )

            # 檢查新時段物品庫存是否足夠（排除本筆預約本身）
            if target_items:
                used_counts = get_used_item_counts(
                    cur,
                    data.booking_date,
                    data.start_time,
                    data.end_time,
                    exclude_booking_id=booking_id,
                    room_id=booking["room_id"],
                )
                for raw_item in target_items:
                    req_name, req_qty = parse_item_qty(raw_item)
                    if req_name in DEFAULT_ITEM_INVENTORY:
                        remaining = max(0, DEFAULT_ITEM_INVENTORY[req_name] - used_counts[req_name])
                        if remaining <= 0:
                            raise HTTPException(
                                status_code=409,
                                detail=f"無法借用：「{req_name}」在修改後的時段已無庫存！",
                            )
                        if req_qty > remaining:
                            raise HTTPException(
                                status_code=409,
                                detail=f"庫存不足：「{req_name}」在修改後的時段僅剩 {remaining} 個，無法借用 {req_qty} 個！",
                            )

            next_review_status = booking["review_status"] if is_admin else "pending"
            cur.execute(
                """
                UPDATE bookings
                SET booking_date = %s,
                    start_time = %s,
                    end_time = %s,
                    borrowed_items = %s,
                    review_status = %s
                WHERE booking_id = %s
                """,
                (
                    data.booking_date,
                    data.start_time,
                    data.end_time,
                    target_items,
                    next_review_status,
                    booking_id,
                ),
            )
            conn.commit()

    msg = "修改成功：預約時段與借用物品已更新" if is_admin else "修改成功：預約內容已更新，請等待管理員重新審核"
    return {"message": msg, "booking_id": booking_id}


@router.put("/{booking_id}/review")
def review_booking(
    booking_id: int,
    data: BookingReview,
    booking_type: str = "space",
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)
    if data.review_status not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="審核狀態僅限 approved 或 rejected")

    tw_now = now_taiwan()

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if booking_type == "course_item":
                ensure_course_equipment_requests_table(cur)
                cur.execute(
                    """
                    UPDATE schedule_equipment_requests
                    SET review_status = %s,
                        review_comment = %s,
                        reviewed_by = %s,
                        reviewed_at = %s
                    WHERE request_id = %s
                    RETURNING request_id
                    """,
                    (
                        data.review_status,
                        (data.review_comment or "").strip() or None,
                        current_user["user_id"],
                        tw_now,
                        booking_id,
                    ),
                )
                updated = cur.fetchone()
                conn.commit()
                if not updated:
                    raise HTTPException(status_code=404, detail="找不到該筆課程物品申請")
                return {"message": "審核結果已更新", "booking_id": booking_id}

            cur.execute(
                """
                SELECT room_id, user_id, booking_date, review_status,
                       TO_CHAR(start_time, 'HH24:MI:SS') AS start_time,
                       TO_CHAR(end_time, 'HH24:MI:SS') AS end_time
                FROM bookings
                WHERE booking_id = %s
                """,
                (booking_id,),
            )
            target = cur.fetchone()
            if not target:
                raise HTTPException(status_code=404, detail="找不到該筆預約紀錄")
            if target["review_status"] == "cancelled":
                raise HTTPException(status_code=400, detail="此筆預約已取消，無法審核")

            if data.review_status == "approved":
                check_time_conflict(
                    cur,
                    target["room_id"],
                    target["booking_date"],
                    target["start_time"],
                    target["end_time"],
                    exclude_booking_id=booking_id,
                    own_teacher_id=target["user_id"],
                )

            cur.execute(
                """
                UPDATE bookings
                SET review_status = %s,
                    review_comment = %s,
                    reviewed_by = %s
                WHERE booking_id = %s
                RETURNING booking_id
                """,
                (data.review_status, (data.review_comment or "").strip() or None, current_user["user_id"], booking_id),
            )
            conn.commit()

    return {"message": "審核結果已更新", "booking_id": booking_id}


@router.put("/{booking_id}/pickup")
def update_pickup_status(
    booking_id: int,
    data: BookingPickupUpdate,
    booking_type: str = "space",
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)
    if data.pickup_status not in ("picked_up", "returned"):
        raise HTTPException(status_code=400, detail="領用狀態僅限 picked_up 或 returned")

    tw_now = now_taiwan()

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if booking_type == "course_item":
                ensure_course_equipment_requests_table(cur)
                cur.execute(
                    "SELECT review_status, pickup_status FROM schedule_equipment_requests WHERE request_id = %s",
                    (booking_id,),
                )
                booking = cur.fetchone()
                if not booking:
                    raise HTTPException(status_code=404, detail="找不到該筆課程物品申請")
                if booking["review_status"] != "approved":
                    raise HTTPException(status_code=400, detail="只有「已通過審核」的申請才能進行領用或歸還登記")

                if data.pickup_status == "picked_up":
                    if booking["pickup_status"] != "not_picked":
                        raise HTTPException(status_code=400, detail="此申請已登記領用過了")
                    cur.execute(
                        "UPDATE schedule_equipment_requests SET pickup_status = 'picked_up', picked_up_at = %s WHERE request_id = %s",
                        (tw_now, booking_id),
                    )
                else:
                    if booking["pickup_status"] != "picked_up":
                        raise HTTPException(status_code=400, detail="必須先登記「領用借出」後才能註記歸還")
                    cur.execute(
                        "UPDATE schedule_equipment_requests SET pickup_status = 'returned', returned_at = %s WHERE request_id = %s",
                        (tw_now, booking_id),
                    )
                conn.commit()
                return {"message": "領用/歸還狀態已更新", "booking_id": booking_id}

            cur.execute(
                "SELECT review_status, pickup_status FROM bookings WHERE booking_id = %s",
                (booking_id,),
            )
            booking = cur.fetchone()
            if not booking:
                raise HTTPException(status_code=404, detail="找不到該筆預約紀錄")
            if booking["review_status"] != "approved":
                raise HTTPException(status_code=400, detail="只有「已通過審核」的預約才能進行領用或歸還登記")

            if data.pickup_status == "picked_up":
                if booking["pickup_status"] != "not_picked":
                    raise HTTPException(status_code=400, detail="此預約已登記領用過了")
                cur.execute(
                    """
                    UPDATE bookings
                    SET pickup_status = 'picked_up', picked_up_at = %s
                    WHERE booking_id = %s
                    """,
                    (tw_now, booking_id),
                )
            else:
                if booking["pickup_status"] != "picked_up":
                    raise HTTPException(status_code=400, detail="必須先登記「領用借出」後才能註記歸還")
                cur.execute(
                    """
                    UPDATE bookings
                    SET pickup_status = 'returned', returned_at = %s
                    WHERE booking_id = %s
                    """,
                    (tw_now, booking_id),
                )
            conn.commit()

    return {"message": "領用/歸還狀態已更新", "booking_id": booking_id}


@router.delete("/{booking_id}")
def delete_booking(
    booking_id: int,
    booking_type: str = "space",
    current_user: dict = Depends(get_current_user),
):
    is_admin = current_user.get("role") == "admin"
    user_id = current_user.get("user_id")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if booking_type == "course_item":
                ensure_course_equipment_requests_table(cur)
                cur.execute(
                    "SELECT teacher_id, review_status, pickup_status FROM schedule_equipment_requests WHERE request_id = %s",
                    (booking_id,),
                )
                booking = cur.fetchone()
                if not booking:
                    raise HTTPException(status_code=404, detail="找不到該筆課程物品申請")
                if not is_admin:
                    if booking["teacher_id"] != user_id:
                        raise HTTPException(status_code=403, detail="只能取消自己的課程物品申請")
                    if booking["pickup_status"] in ("picked_up", "returned"):
                        raise HTTPException(status_code=400, detail="物品已領用或已歸還，無法取消申請")
                if booking["review_status"] in ("cancelled", "rejected"):
                    raise HTTPException(status_code=400, detail="此筆課程物品申請已取消或已退件，無法再次取消")
                cur.execute(
                    "UPDATE schedule_equipment_requests SET review_status = 'cancelled' WHERE request_id = %s",
                    (booking_id,),
                )
                conn.commit()
                return {"message": "已成功取消該筆課程物品申請"}

            cur.execute(
                """
                SELECT booking_id, user_id, review_status, pickup_status
                FROM bookings
                WHERE booking_id = %s
                """,
                (booking_id,),
            )
            booking = cur.fetchone()
            if not booking:
                raise HTTPException(status_code=404, detail="找不到該筆預約紀錄")

            if not is_admin:
                if booking["user_id"] != user_id:
                    raise HTTPException(status_code=403, detail="只能取消自己的預約紀錄")
                if booking["pickup_status"] in ("picked_up", "returned"):
                    raise HTTPException(status_code=400, detail="物品已領用或已歸還，無法取消紀錄")
            if booking["review_status"] in ("cancelled", "rejected"):
                raise HTTPException(status_code=400, detail="此筆預約已取消或已退件，無法再次取消")

            cur.execute("UPDATE bookings SET review_status = 'cancelled' WHERE booking_id = %s", (booking_id,))
        conn.commit()

    return {"message": "已成功取消該筆預約"}