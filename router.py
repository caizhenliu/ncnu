from typing import Optional
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from database import get_db_connection
from sessions import create_session, revoke_session

router = APIRouter(prefix="/api/auth", tags=["Auth 共用帳號"])

class LoginRequest(BaseModel):
    username: str
    password: str

class RegisterRequest(BaseModel):
    username: str
    password_hash: str
    confirm_password: Optional[str] = None
    full_name: str
    email: str
    role: str = "student"

class ReviewUserRequest(BaseModel):
    account_status: str  # 'approved' 或 'rejected'

@router.post("/login")
def login(data: LoginRequest):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, username, full_name, email, role, account_status
                FROM users
                WHERE username = %s AND password_hash = %s
                """,
                (data.username, data.password)
            )
            user = cur.fetchone()

    if not user:
        raise HTTPException(status_code=401, detail="帳號或密碼錯誤！")
    if user["account_status"] == "pending":
        raise HTTPException(status_code=403, detail="您的帳號尚在「待管理員審核」中，請通過後再登入！")
    if user["account_status"] == "rejected":
        raise HTTPException(status_code=403, detail="您的帳號申請已被退件，請聯繫系統管理員。")

    return {"user": user, "token": create_session(user)}

@router.post("/logout")
def logout(authorization: Optional[str] = Header(default=None)):
    if authorization and authorization.startswith("Bearer "):
        revoke_session(authorization[7:])
    return {"message": "已登出"}

@router.post("/register")
def register(data: RegisterRequest):
    if not data.password_hash:
        raise HTTPException(status_code=400, detail="密碼不可為空")
    if data.confirm_password is not None and data.password_hash != data.confirm_password:
        raise HTTPException(status_code=400, detail="兩次輸入的密碼不一致")
    if data.role not in ("teacher", "student"):
        raise HTTPException(status_code=400, detail="註冊身分僅限 teacher 或 student")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT user_id FROM users WHERE username = %s OR email = %s",
                (data.username, data.email)
            )
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="此帳號或 Email 已被註冊！")

            cur.execute(
                """
                INSERT INTO users (username, password_hash, full_name, email, role, account_status)
                VALUES (%s, %s, %s, %s, %s, 'pending')
                RETURNING user_id, username, full_name, role, account_status
                """,
                (data.username, data.password_hash, data.full_name, data.email, data.role)
            )
            new_user = cur.fetchone()
            conn.commit()

    return new_user

@router.get("/pending-users")
def get_pending_users():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, username, full_name, email, role, account_status
                FROM users
                WHERE account_status = 'pending'
                ORDER BY created_at ASC
                """
            )
            return cur.fetchall()

@router.put("/users/{user_id}/review")
def review_user(user_id: int, data: ReviewUserRequest):
    if data.account_status not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="審核狀態無效")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE users
                SET account_status = %s
                WHERE user_id = %s
                RETURNING user_id, username, full_name, role, account_status
                """,
                (data.account_status, user_id)
            )
            updated = cur.fetchone()
            if (
                updated
                and data.account_status == "approved"
                and updated["role"] == "teacher"
            ):
                cur.execute("ALTER TABLE courses ADD COLUMN IF NOT EXISTS teacher_name VARCHAR(100)")
                cur.execute("ALTER TABLE courses ALTER COLUMN teacher_id DROP NOT NULL")
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS schedule_notifications (
                        notification_id SERIAL PRIMARY KEY,
                        teacher_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                        course_id INT NOT NULL,
                        course_name VARCHAR(100) NOT NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        read_at TIMESTAMP
                    )
                    """
                )
                cur.execute(
                    """
                    UPDATE courses
                    SET teacher_id = %s
                    WHERE LOWER(TRIM(COALESCE(teacher_name, ''))) = LOWER(TRIM(%s))
                    """,
                    (updated["user_id"], updated["full_name"])
                )
                cur.execute(
                    """
                    INSERT INTO schedule_notifications (teacher_id, course_id, course_name)
                    SELECT c.teacher_id, c.course_id, c.course_name
                    FROM courses c
                    WHERE c.teacher_id = %s
                      AND c.schedule_status = 'assigned'
                      AND NOT EXISTS (
                          SELECT 1
                          FROM schedule_notifications n
                          WHERE n.teacher_id = c.teacher_id
                            AND n.course_id = c.course_id
                      )
                    """,
                    (updated["user_id"],)
                )
            conn.commit()

    if not updated:
        raise HTTPException(status_code=404, detail="找不到該使用者")
    return updated