from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from database import get_db_connection
from sessions import get_session

router = APIRouter(prefix="/api/announcements", tags=["Announcements 公告"])

VALID_TARGETS = ("all", "teacher", "student")


def get_current_user(authorization: Optional[str] = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="請先登入")
    user = get_session(authorization[7:])
    if not user:
        raise HTTPException(status_code=401, detail="登入工作階段已失效，請重新登入")
    return user


def ensure_announcements_table(cur) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS announcements (
            announcement_id SERIAL PRIMARY KEY,
            title VARCHAR(200) NOT NULL,
            content TEXT NOT NULL DEFAULT '',
            target_role VARCHAR(20) NOT NULL DEFAULT 'all',
            created_by INT REFERENCES users(user_id) ON DELETE SET NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


class CreateAnnouncementRequest(BaseModel):
    title: str
    content: str = ""
    target_role: str = "all"


@router.get("")
def list_announcements(current_user: dict = Depends(get_current_user)):
    role = current_user.get("role")
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_announcements_table(cur)
            base_sql = """
                SELECT
                    a.announcement_id,
                    a.title,
                    a.content,
                    a.target_role,
                    COALESCE(u.full_name, '管理員') AS author_name,
                    TO_CHAR(a.created_at, 'MM/DD') AS date_label,
                    a.created_at
                FROM announcements a
                LEFT JOIN users u ON u.user_id = a.created_by
            """
            if role == "admin":
                cur.execute(f"{base_sql} ORDER BY a.created_at DESC, a.announcement_id DESC")
            elif role in ("teacher", "student"):
                cur.execute(
                    f"""
                    {base_sql}
                    WHERE a.target_role IN ('all', %s)
                    ORDER BY a.created_at DESC, a.announcement_id DESC
                    """,
                    (role,),
                )
            else:
                cur.execute(
                    f"""
                    {base_sql}
                    WHERE a.target_role = 'all'
                    ORDER BY a.created_at DESC, a.announcement_id DESC
                    """
                )
            rows = cur.fetchall()
            conn.commit()
    return {"announcements": rows}


@router.post("", status_code=201)
def create_announcement(
    data: CreateAnnouncementRequest,
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="只有管理員可以發布公告")

    title = data.title.strip()
    content = data.content.strip()
    if not title:
        raise HTTPException(status_code=400, detail="公告標題不可為空")
    if data.target_role not in VALID_TARGETS:
        raise HTTPException(status_code=400, detail="公告對象無效")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_announcements_table(cur)
            cur.execute(
                """
                INSERT INTO announcements (title, content, target_role, created_by)
                VALUES (%s, %s, %s, %s)
                RETURNING
                    announcement_id,
                    title,
                    content,
                    target_role,
                    TO_CHAR(created_at, 'MM/DD') AS date_label,
                    created_at
                """,
                (title, content, data.target_role, current_user["user_id"]),
            )
            created = cur.fetchone()
            conn.commit()

    created["author_name"] = current_user.get("full_name") or "管理員"
    return created


@router.delete("/{announcement_id}")
def delete_announcement(
    announcement_id: int,
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="只有管理員可以刪除公告")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_announcements_table(cur)
            cur.execute(
                "DELETE FROM announcements WHERE announcement_id = %s RETURNING announcement_id",
                (announcement_id,),
            )
            deleted = cur.fetchone()
            conn.commit()

    if not deleted:
        raise HTTPException(status_code=404, detail="找不到該筆公告")
    return {"message": "公告已刪除", "announcement_id": announcement_id}
