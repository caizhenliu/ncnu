from datetime import date, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from database import get_db_connection
from schedule import ensure_course_equipment_requests_table
from sessions import get_session

router = APIRouter(prefix="/api/bookings", tags=["Bookings 空間/物品預約借用模組"])

DEFAULT_BORROW_ITEMS = ["鑰匙", "投影筆", "筆電", "無線麥克風", "延長線", "HDMI轉接頭"]


class BookingCreate(BaseModel):
    room_id: int
    booking_date: date
    start_time: str
    end_time: str
    borrowed_items: List[str] = Field(default_factory=list)
    purpose: str = Field(..., min_length=1, max_length=255)


class BookingReview(BaseModel):
    review_status: str  # 'approved' 或 'rejected'
    review_comment: Optional[str] = None


class BookingPickupUpdate(BaseModel):
    pickup_status: str  # 'picked_up' 或 'returned'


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


def check_time_conflict(cur, room_id: int, target_date: date, start_time: str, end_time: str, exclude_booking_id: Optional[int] = None):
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
        SELECT course_name, TO_CHAR(start_time, 'HH24:MI') AS s, TO_CHAR(end_time, 'HH24:MI') AS e
        FROM courses
        WHERE room_id = %s
          AND day_of_week = %s
          AND schedule_status = 'assigned'
          AND start_time < %s::time
          AND end_time > %s::time
        """,
        (room_id, day_of_week, end_time, start_time),
    )
    conflict_course = cur.fetchone()
    if conflict_course:
        raise HTTPException(
            status_code=409,
            detail=f"時段衝突：該教室該時段有固定課程「{conflict_course['course_name']}」({conflict_course['s']}~{conflict_course['e']})！",
        )

def check_borrowed_item_conflict(
    cur,
    target_date: date,
    start_time: str,
    end_time: str,
    borrowed_items: List[str],
    exclude_booking_id: Optional[int] = None,
    exclude_course_request_id: Optional[int] = None,
):
    items = list(dict.fromkeys(item for item in (borrowed_items or []) if item))
    if not items:
        return

    # Borrowed equipment is shared across rooms, so check both request sources globally.
    booking_query = """
        SELECT booking_id, TO_CHAR(start_time, 'HH24:MI') AS start_time,
               TO_CHAR(end_time, 'HH24:MI') AS end_time, borrowed_items
        FROM bookings
        WHERE booking_date = %s
          AND review_status = 'approved'
          AND start_time < %s::time
          AND end_time > %s::time
          AND borrowed_items && %s::text[]
    """
    booking_values = [target_date, end_time, start_time, items]
    if exclude_booking_id is not None:
        booking_query += " AND booking_id <> %s"
        booking_values.append(exclude_booking_id)
    booking_query += " ORDER BY start_time LIMIT 1"
    cur.execute(booking_query, booking_values)
    conflict = cur.fetchone()
    if conflict:
        conflict_items = [item for item in items if item in (conflict["borrowed_items"] or [])]
        raise HTTPException(
            status_code=409,
            detail=(
                f"物品衝突：{'、'.join(conflict_items)} 已於同日 "
                f"{conflict['start_time']}～{conflict['end_time']} 核准借用"
            ),
        )

    course_query = """
        SELECT request_id, TO_CHAR(start_time, 'HH24:MI') AS start_time,
               TO_CHAR(end_time, 'HH24:MI') AS end_time, borrowed_items
        FROM schedule_equipment_requests
        WHERE booking_date = %s
          AND review_status = 'approved'
          AND start_time < %s::time
          AND end_time > %s::time
          AND borrowed_items && %s::text[]
    """
    course_values = [target_date, end_time, start_time, items]
    if exclude_course_request_id is not None:
        course_query += " AND request_id <> %s"
        course_values.append(exclude_course_request_id)
    course_query += " ORDER BY start_time LIMIT 1"
    cur.execute(course_query, course_values)
    conflict = cur.fetchone()
    if conflict:
        conflict_items = [item for item in items if item in (conflict["borrowed_items"] or [])]
        raise HTTPException(
            status_code=409,
            detail=(
                f"物品衝突：{'、'.join(conflict_items)} 已於同日 "
                f"{conflict['start_time']}～{conflict['end_time']} 核准借用"
            ),
        )


@router.get("/options")
def get_booking_options(current_user: dict = Depends(get_current_user)):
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
    return {"rooms": rooms, "items": DEFAULT_BORROW_ITEMS}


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
                  AND b.review_status <> 'rejected'
                ORDER BY b.booking_date, b.start_time
                """,
                (room_id, week_start, week_end),
            )
            bookings = cur.fetchall()

            cur.execute(
                """
                SELECT
                    c.course_id,
                    c.course_name,
                    c.teacher_id,
                    u.full_name AS teacher_name,
                    c.day_of_week,
                    TO_CHAR(c.start_time, 'HH24:MI:SS') AS start_time,
                    TO_CHAR(c.end_time, 'HH24:MI:SS') AS end_time,
                    c.schedule_status
                FROM courses c
                JOIN users u ON c.teacher_id = u.user_id
                WHERE c.room_id = %s
                  AND c.schedule_status = 'assigned'
                """,
                (room_id,),
            )
            courses = cur.fetchall()

    return {"bookings": bookings, "courses": courses}


@router.get("/records")
def get_booking_records(current_user: dict = Depends(get_current_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_course_equipment_requests_table(cur)
            base_sql = """
                SELECT
                    'booking' AS record_type,
                    b.booking_id,
                    b.booking_id AS record_id,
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
                JOIN rooms r ON b.room_id = r.room_id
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

            if current_user["role"] in ("admin", "teacher"):
                course_query = """
                    SELECT
                        'course_equipment' AS record_type,
                        r.request_id AS record_id,
                        NULL::INT AS booking_id,
                        NULL::INT AS room_id,
                        r.room_code,
                        COALESCE(room.room_name, '固定課程教室') AS room_name,
                        r.teacher_id AS user_id,
                        u.full_name AS borrower_name,
                        u.role AS borrower_role,
                        r.booking_date,
                        TO_CHAR(r.start_time, 'HH24:MI') AS start_time,
                        TO_CHAR(r.end_time, 'HH24:MI') AS end_time,
                        r.borrowed_items,
                        r.purpose,
                        r.review_status,
                        r.review_comment,
                        rev.full_name AS reviewer_name,
                        r.pickup_status,
                        TO_CHAR(r.picked_up_at, 'YYYY-MM-DD HH24:MI') AS picked_up_at,
                        TO_CHAR(r.returned_at, 'YYYY-MM-DD HH24:MI') AS returned_at,
                        TO_CHAR(r.created_at, 'YYYY-MM-DD HH24:MI') AS created_at
                    FROM schedule_equipment_requests r
                    JOIN users u ON r.teacher_id = u.user_id
                    LEFT JOIN rooms room ON room.room_code = r.room_code
                    LEFT JOIN users rev ON r.reviewed_by = rev.user_id
                """
                if current_user["role"] == "admin":
                    cur.execute(
                        f"{course_query} ORDER BY r.booking_date DESC, r.start_time ASC, r.request_id DESC"
                    )
                else:
                    cur.execute(
                        f"{course_query} WHERE r.teacher_id = %s "
                        "ORDER BY r.booking_date DESC, r.start_time ASC, r.request_id DESC",
                        (current_user["user_id"],),
                    )
                records.extend(cur.fetchall())

            records.sort(
                key=lambda record: (
                    -record["booking_date"].toordinal(),
                    record["start_time"],
                    -record["record_id"],
                )
            )
            return records


@router.post("", status_code=201)
def create_booking(data: BookingCreate, current_user: dict = Depends(get_current_user)):
    if data.start_time >= data.end_time:
        raise HTTPException(status_code=400, detail="結束時間必須晚於開始時間")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT is_active FROM rooms WHERE room_id = %s", (data.room_id,))
            room = cur.fetchone()
            if not room or not room["is_active"]:
                raise HTTPException(status_code=400, detail="該教室不存在或目前已停用")

            ensure_course_equipment_requests_table(cur)
            check_time_conflict(cur, data.room_id, data.booking_date, data.start_time, data.end_time)
            check_borrowed_item_conflict(
                cur,
                data.booking_date,
                data.start_time,
                data.end_time,
                data.borrowed_items or [],
            )

            cur.execute(
                """
                INSERT INTO bookings (
                    room_id, user_id, booking_date, start_time, end_time,
                    borrowed_items, purpose, review_status, pickup_status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending', 'not_picked')
                RETURNING booking_id
                """,
                (
                    data.room_id,
                    current_user["user_id"],
                    data.booking_date,
                    data.start_time,
                    data.end_time,
                    data.borrowed_items or [],
                    data.purpose.strip(),
                ),
            )
            new_id = cur.fetchone()["booking_id"]
            conn.commit()

    return {"message": "預約申請已送出，請等待管理員審核", "booking_id": new_id}


@router.put("/{booking_id}/review")
def review_booking(
    booking_id: int,
    data: BookingReview,
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)
    if data.review_status not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="審核狀態僅限 approved 或 rejected")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_course_equipment_requests_table(cur)
            if data.review_status == "approved":
                cur.execute("SELECT pg_advisory_xact_lock(81022, 1)")
            cur.execute(
                """
                SELECT room_id, booking_date,
                       TO_CHAR(start_time, 'HH24:MI:SS') AS start_time,
                       TO_CHAR(end_time, 'HH24:MI:SS') AS end_time,
                       borrowed_items
                FROM bookings
                WHERE booking_id = %s
                """,
                (booking_id,),
            )
            target = cur.fetchone()
            if not target:
                raise HTTPException(status_code=404, detail="找不到該筆預約紀錄")

            if data.review_status == "approved":
                check_time_conflict(
                    cur,
                    target["room_id"],
                    target["booking_date"],
                    target["start_time"],
                    target["end_time"],
                    exclude_booking_id=booking_id,
                )
                check_borrowed_item_conflict(
                    cur,
                    target["booking_date"],
                    target["start_time"],
                    target["end_time"],
                    target["borrowed_items"] or [],
                    exclude_booking_id=booking_id,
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

@router.put("/course-equipment/{request_id}/review")
def review_course_equipment_request(
    request_id: int,
    data: BookingReview,
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)
    if data.review_status not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="審核狀態僅限 approved 或 rejected")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_course_equipment_requests_table(cur)
            if data.review_status == "approved":
                cur.execute("SELECT pg_advisory_xact_lock(81022, 1)")
            cur.execute(
                """
                SELECT booking_date,
                       TO_CHAR(start_time, 'HH24:MI:SS') AS start_time,
                       TO_CHAR(end_time, 'HH24:MI:SS') AS end_time,
                       borrowed_items, review_status
                FROM schedule_equipment_requests
                WHERE request_id = %s
                FOR UPDATE
                """,
                (request_id,),
            )
            request = cur.fetchone()
            if not request:
                raise HTTPException(status_code=404, detail="找不到該筆課程物品申請")
            if request["review_status"] != "pending":
                raise HTTPException(status_code=409, detail="此申請已完成審核")

            if data.review_status == "approved":
                # This request borrows equipment for an assigned class; it does not reserve the room again.
                check_borrowed_item_conflict(
                    cur,
                    request["booking_date"],
                    request["start_time"],
                    request["end_time"],
                    request["borrowed_items"] or [],
                    exclude_course_request_id=request_id,
                )

            cur.execute(
                """
                UPDATE schedule_equipment_requests
                SET review_status = %s,
                    review_comment = %s,
                    reviewed_by = %s,
                    reviewed_at = CURRENT_TIMESTAMP
                WHERE request_id = %s
                """,
                (
                    data.review_status,
                    (data.review_comment or "").strip() or None,
                    current_user["user_id"],
                    request_id,
                ),
            )
            conn.commit()

    return {"message": "課程物品申請審核結果已更新", "request_id": request_id}


@router.put("/{booking_id}/pickup")
def update_pickup_status(
    booking_id: int,
    data: BookingPickupUpdate,
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)
    if data.pickup_status not in ("picked_up", "returned"):
        raise HTTPException(status_code=400, detail="領用狀態僅限 picked_up 或 returned")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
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
                    SET pickup_status = 'picked_up', picked_up_at = CURRENT_TIMESTAMP
                    WHERE booking_id = %s
                    """,
                    (booking_id,),
                )
            else:
                if booking["pickup_status"] != "picked_up":
                    raise HTTPException(status_code=400, detail="必須先登記「領用借出」後才能註記歸還")
                cur.execute(
                    """
                    UPDATE bookings
                    SET pickup_status = 'returned', returned_at = CURRENT_TIMESTAMP
                    WHERE booking_id = %s
                    """,
                    (booking_id,),
                )
            conn.commit()

    return {"message": "領用/歸還狀態已更新", "booking_id": booking_id}

@router.put("/course-equipment/{request_id}/pickup")
def update_course_equipment_pickup_status(
    request_id: int,
    data: BookingPickupUpdate,
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)
    if data.pickup_status not in ("picked_up", "returned"):
        raise HTTPException(status_code=400, detail="領用狀態僅限 picked_up 或 returned")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_course_equipment_requests_table(cur)
            cur.execute(
                """
                SELECT review_status, pickup_status
                FROM schedule_equipment_requests
                WHERE request_id = %s
                FOR UPDATE
                """,
                (request_id,),
            )
            request = cur.fetchone()
            if not request:
                raise HTTPException(status_code=404, detail="找不到該筆課程物品申請")
            if request["review_status"] != "approved":
                raise HTTPException(status_code=400, detail="只有已核准的申請才能進行領用或歸還登記")

            if data.pickup_status == "picked_up":
                if request["pickup_status"] != "not_picked":
                    raise HTTPException(status_code=400, detail="此申請已登記領用過了")
                cur.execute(
                    """
                    UPDATE schedule_equipment_requests
                    SET pickup_status = 'picked_up', picked_up_at = CURRENT_TIMESTAMP
                    WHERE request_id = %s
                    """,
                    (request_id,),
                )
            else:
                if request["pickup_status"] != "picked_up":
                    raise HTTPException(status_code=400, detail="必須先登記領用後才能註記歸還")
                cur.execute(
                    """
                    UPDATE schedule_equipment_requests
                    SET pickup_status = 'returned', returned_at = CURRENT_TIMESTAMP
                    WHERE request_id = %s
                    """,
                    (request_id,),
                )
            conn.commit()

    return {"message": "課程物品領用/歸還狀態已更新", "request_id": request_id}