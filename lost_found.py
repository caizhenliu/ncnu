from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from database import get_db_connection
from sessions import get_session

router = APIRouter(prefix="/api/lost-found", tags=["Lost & Found 失物招領"])

VALID_STATUSES = ("open", "claimed")


def get_current_user(authorization: Optional[str] = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="請先登入")
    user = get_session(authorization[7:])
    if not user:
        raise HTTPException(status_code=401, detail="登入工作階段已失效，請重新登入")
    return user


def ensure_lost_found_table(cur) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS lost_found_items (
            item_id SERIAL PRIMARY KEY,
            item_name VARCHAR(200) NOT NULL,
            category VARCHAR(60) NOT NULL DEFAULT '其他物品',
            found_location VARCHAR(200) NOT NULL DEFAULT '',
            found_date VARCHAR(40) NOT NULL DEFAULT '',
            pickup_location VARCHAR(200) NOT NULL DEFAULT '管理學院辦公室',
            description TEXT NOT NULL DEFAULT '',
            image_url TEXT NOT NULL DEFAULT '',
            status VARCHAR(20) NOT NULL DEFAULT 'open',
            claimed_note VARCHAR(200) NOT NULL DEFAULT '',
            claimer_student_id VARCHAR(60) NOT NULL DEFAULT '',
            claimer_name VARCHAR(100) NOT NULL DEFAULT '',
            created_by INT REFERENCES users(user_id) ON DELETE SET NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            claimed_at TIMESTAMP
        )
        """
    )
    cur.execute("ALTER TABLE lost_found_items ADD COLUMN IF NOT EXISTS category VARCHAR(60) NOT NULL DEFAULT '其他物品'")
    cur.execute("ALTER TABLE lost_found_items ADD COLUMN IF NOT EXISTS image_url TEXT NOT NULL DEFAULT ''")
    cur.execute("ALTER TABLE lost_found_items ADD COLUMN IF NOT EXISTS claimer_student_id VARCHAR(60) NOT NULL DEFAULT ''")
    cur.execute("ALTER TABLE lost_found_items ADD COLUMN IF NOT EXISTS claimer_name VARCHAR(100) NOT NULL DEFAULT ''")


class CreateLostFoundRequest(BaseModel):
    item_name: str
    category: str = "其他物品"
    found_location: str = ""
    found_date: str = ""
    pickup_location: str = "管理學院辦公室"
    description: str = ""
    image_url: str = ""


class UpdateLostFoundStatusRequest(BaseModel):
    status: str
    claimed_note: str = ""
    claimer_student_id: str = ""
    claimer_name: str = ""


@router.get("")
def list_lost_found(current_user: dict = Depends(get_current_user)):
    is_admin = current_user.get("role") == "admin"
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_lost_found_table(cur)
            cur.execute(
                """
                SELECT
                    l.item_id,
                    l.item_name,
                    l.category,
                    l.found_location,
                    l.found_date,
                    l.pickup_location,
                    l.description,
                    l.image_url,
                    l.status,
                    l.claimed_note,
                    l.claimer_student_id,
                    l.claimer_name,
                    COALESCE(u.full_name, '管理員') AS author_name,
                    TO_CHAR(l.created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Taipei', 'MM/DD') AS date_label,
                    TO_CHAR(l.claimed_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Taipei', 'YYYY-MM-DD HH24:MI') AS claimed_at_label,
                    l.created_at,
                    l.claimed_at
                FROM lost_found_items l
                LEFT JOIN users u ON u.user_id = l.created_by
                ORDER BY
                    CASE l.status WHEN 'open' THEN 0 ELSE 1 END,
                    l.created_at DESC,
                    l.item_id DESC
                """
            )
            rows = cur.fetchall()
            conn.commit()
    if not is_admin:
        for row in rows:
            row["claimer_student_id"] = ""
            row["claimer_name"] = ""
            row["claimed_note"] = ""
    return {"items": rows}


@router.post("", status_code=201)
def create_lost_found(
    data: CreateLostFoundRequest,
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="只有管理員可以刊登失物招領")

    item_name = (data.item_name or "").strip()
    category = (data.category or "").strip() or "其他物品"
    found_location = (data.found_location or "").strip()
    found_date = (data.found_date or "").strip()
    pickup_location = (data.pickup_location or "").strip() or "管理學院辦公室"
    description = (data.description or "").strip()
    image_url = (data.image_url or "").strip()

    if not item_name:
        raise HTTPException(status_code=400, detail="請輸入拾獲物品名稱")
    if found_date:
        try:
            parsed_date = date.fromisoformat(found_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="拾獲日期格式不正確")
        if parsed_date > date.today():
            raise HTTPException(status_code=400, detail="拾獲日期不可晚於今日")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_lost_found_table(cur)
            cur.execute(
                """
                INSERT INTO lost_found_items (
                    item_name, category, found_location, found_date, pickup_location, description, image_url, created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING
                    item_id,
                    item_name,
                    category,
                    found_location,
                    found_date,
                    pickup_location,
                    description,
                    image_url,
                    status,
                    claimed_note,
                    claimer_student_id,
                    claimer_name,
                    TO_CHAR(created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Taipei', 'MM/DD') AS date_label,
                    TO_CHAR(claimed_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Taipei', 'YYYY-MM-DD HH24:MI') AS claimed_at_label,
                    created_at,
                    claimed_at
                """,
                (item_name, category, found_location, found_date, pickup_location, description, image_url, current_user["user_id"]),
            )
            created = cur.fetchone()
            conn.commit()

    created["author_name"] = current_user.get("full_name") or "管理員"
    return created


@router.put("/{item_id}/status")
def update_lost_found_status(
    item_id: int,
    data: UpdateLostFoundStatusRequest,
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="只有管理員可以更新失物狀態")
    if data.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="狀態無效")

    if data.status == "claimed":
        claimer_student_id = (data.claimer_student_id or "").strip()
        claimer_name = (data.claimer_name or "").strip()
        if not claimer_student_id or not claimer_name:
            raise HTTPException(status_code=400, detail="請輸入領取人的學號與姓名")
        claimed_note = (data.claimed_note or "").strip() or f"{claimer_student_id} {claimer_name}"
    else:
        claimer_student_id = ""
        claimer_name = ""
        claimed_note = ""

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_lost_found_table(cur)
            cur.execute(
                """
                UPDATE lost_found_items
                SET status = %s,
                    claimed_note = %s,
                    claimer_student_id = %s,
                    claimer_name = %s,
                    claimed_at = CASE WHEN %s = 'claimed' THEN CURRENT_TIMESTAMP ELSE NULL END
                WHERE item_id = %s
                RETURNING
                    item_id,
                    status,
                    claimed_note,
                    claimer_student_id,
                    claimer_name,
                    TO_CHAR(claimed_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Taipei', 'YYYY-MM-DD HH24:MI') AS claimed_at_label,
                    claimed_at
                """,
                (data.status, claimed_note, claimer_student_id, claimer_name, data.status, item_id),
            )
            updated = cur.fetchone()
            conn.commit()

    if not updated:
        raise HTTPException(status_code=404, detail="找不到該筆失物招領")
    return updated


@router.delete("/{item_id}")
def delete_lost_found(
    item_id: int,
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="只有管理員可以刪除失物招領")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_lost_found_table(cur)
            cur.execute(
                "DELETE FROM lost_found_items WHERE item_id = %s RETURNING item_id",
                (item_id,),
            )
            deleted = cur.fetchone()
            conn.commit()

    if not deleted:
        raise HTTPException(status_code=404, detail="找不到該筆失物招領")
    return {"message": "失物招領紀錄已刪除", "item_id": item_id}
