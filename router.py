from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from database import get_db_connection
from sessions import create_session, get_session, revoke_session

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
    department: Optional[str] = None

class ReviewUserRequest(BaseModel):
    account_status: str  # 'approved' 或 'rejected'


class ResetPasswordRequest(BaseModel):
    new_password: str


class CreateAdminRequest(BaseModel):
    username: str
    password: str
    confirm_password: Optional[str] = None
    full_name: str
    email: str


class UpdateProfileRequest(BaseModel):
    username: str


class ChangeMyPasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: Optional[str] = None


def require_user(authorization: Optional[str] = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="請先登入系統")
    user = get_session(authorization[7:])
    if not user:
        raise HTTPException(status_code=401, detail="登入工作階段已失效，請重新登入")
    return user


def require_admin(user: dict = Depends(require_user)) -> dict:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="僅限系統管理員操作")
    return user

_user_department_checked = False


def ensure_user_department_column(cur) -> None:
    global _user_department_checked
    if _user_department_checked:
        return
    cur.execute("SET LOCAL lock_timeout = '5s'")
    cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS department VARCHAR(100)")
    _user_department_checked = True


@router.post("/login")
def login(data: LoginRequest):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_user_department_column(cur)
            cur.execute(
                """
                SELECT user_id, username, full_name, email, role, department, account_status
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
    department = (data.department or "").strip() or None
    if data.role == "teacher" and not department:
        raise HTTPException(status_code=400, detail="授課老師註冊請選擇所屬系所")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_user_department_column(cur)
            cur.execute(
                "SELECT user_id FROM users WHERE username = %s OR email = %s",
                (data.username, data.email)
            )
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="此帳號或 Email 已被註冊！")

            cur.execute(
                """
                INSERT INTO users (username, password_hash, full_name, email, role, department, account_status)
                VALUES (%s, %s, %s, %s, %s, %s, 'pending')
                RETURNING user_id, username, full_name, role, department, account_status
                """,
                (data.username, data.password_hash, data.full_name, data.email, data.role, department)
            )
            new_user = cur.fetchone()
            conn.commit()

    return new_user

@router.get("/pending-users")
def get_pending_users(admin: dict = Depends(require_admin)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_user_department_column(cur)
            cur.execute(
                """
                SELECT user_id, username, full_name, email, role, department, account_status
                FROM users
                WHERE account_status = 'pending'
                ORDER BY created_at ASC
                """
            )
            return cur.fetchall()

@router.put("/users/{user_id}/review")
def review_user(user_id: int, data: ReviewUserRequest, admin: dict = Depends(require_admin)):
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


@router.get("/users")
def list_users(admin: dict = Depends(require_admin)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_user_department_column(cur)
            cur.execute(
                """
                SELECT user_id, username, full_name, email, role, department, account_status, created_at
                FROM users
                ORDER BY
                    CASE account_status
                        WHEN 'pending' THEN 0
                        WHEN 'approved' THEN 1
                        ELSE 2
                    END,
                    created_at DESC,
                    user_id DESC
                """
            )
            return cur.fetchall()


@router.put("/users/{user_id}/password")
def admin_reset_password(
    user_id: int,
    data: ResetPasswordRequest,
    admin: dict = Depends(require_admin),
):
    new_password = (data.new_password or "").strip()
    if not new_password:
        raise HTTPException(status_code=400, detail="新密碼不可為空")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE users
                SET password_hash = %s
                WHERE user_id = %s
                RETURNING user_id, username, full_name
                """,
                (new_password, user_id),
            )
            updated = cur.fetchone()
            conn.commit()

    if not updated:
        raise HTTPException(status_code=404, detail="找不到該使用者")
    return {"message": f"已更新「{updated['full_name']}」的密碼", "user": updated}


@router.delete("/users/{user_id}")
def admin_delete_user(
    user_id: int,
    admin: dict = Depends(require_admin),
):
    if user_id == admin.get("user_id"):
        raise HTTPException(status_code=400, detail="不可刪除目前登入的管理員帳號")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE bookings SET reviewed_by = NULL WHERE reviewed_by = %s", (user_id,))
            cur.execute("SELECT to_regclass('public.schedule_equipment_requests') AS tbl")
            tbl_row = cur.fetchone()
            if tbl_row and tbl_row.get("tbl"):
                cur.execute(
                    "UPDATE schedule_equipment_requests SET reviewed_by = NULL WHERE reviewed_by = %s",
                    (user_id,),
                )
            cur.execute(
                """
                DELETE FROM users
                WHERE user_id = %s
                RETURNING user_id, username, full_name
                """,
                (user_id,),
            )
            deleted = cur.fetchone()
            conn.commit()

    if not deleted:
        raise HTTPException(status_code=404, detail="找不到該使用者")
    return {"message": f"已刪除帳號「{deleted['full_name']} ({deleted['username']})」"}


@router.post("/admins", status_code=201)
def create_admin(
    data: CreateAdminRequest,
    admin: dict = Depends(require_admin),
):
    username = (data.username or "").strip()
    full_name = (data.full_name or "").strip()
    email = (data.email or "").strip()
    password = (data.password or "").strip()
    confirm_password = data.confirm_password.strip() if data.confirm_password is not None else None

    if not username or not full_name or not email:
        raise HTTPException(status_code=400, detail="帳號、姓名與 Email 皆不可為空")
    if not password:
        raise HTTPException(status_code=400, detail="密碼不可為空")
    if confirm_password is not None and password != confirm_password:
        raise HTTPException(status_code=400, detail="兩次輸入的密碼不一致")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_user_department_column(cur)
            cur.execute(
                "SELECT user_id FROM users WHERE username = %s OR email = %s",
                (username, email),
            )
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="此帳號或 Email 已被註冊！")

            cur.execute(
                """
                INSERT INTO users (username, password_hash, full_name, email, role, department, account_status)
                VALUES (%s, %s, %s, %s, 'admin', NULL, 'approved')
                RETURNING user_id, username, full_name, email, role, department, account_status, created_at
                """,
                (username, password, full_name, email),
            )
            new_admin = cur.fetchone()
            conn.commit()

    return {
        "message": f"已新增管理員「{new_admin['full_name']} ({new_admin['username']})」",
        "user": new_admin,
    }


@router.get("/me")
def get_my_profile(current_user: dict = Depends(require_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_user_department_column(cur)
            cur.execute(
                """
                SELECT user_id, username, full_name, email, role, department, account_status, created_at
                FROM users
                WHERE user_id = %s
                """,
                (current_user["user_id"],),
            )
            user = cur.fetchone()
    if not user:
        raise HTTPException(status_code=404, detail="找不到使用者資料")
    return user


@router.put("/me")
def update_my_profile(
    data: UpdateProfileRequest,
    current_user: dict = Depends(require_user),
):
    username = (data.username or "").strip()
    if not username:
        raise HTTPException(status_code=400, detail="帳號名稱不可為空")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id FROM users
                WHERE username = %s AND user_id <> %s
                """,
                (username, current_user["user_id"]),
            )
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="此帳號已被其他使用者使用")

            cur.execute(
                """
                UPDATE users
                SET username = %s
                WHERE user_id = %s
                RETURNING user_id, username, full_name, email, role, department, account_status
                """,
                (username, current_user["user_id"]),
            )
            updated = cur.fetchone()
            conn.commit()

    if not updated:
        raise HTTPException(status_code=404, detail="找不到使用者資料")
    return {
        "message": "帳號資料已更新",
        "user": updated,
        "token": create_session(updated),
    }


@router.put("/me/password")
def change_my_password(
    data: ChangeMyPasswordRequest,
    current_user: dict = Depends(require_user),
):
    current_pw = data.current_password or ""
    new_pw = (data.new_password or "").strip()
    if not current_pw or not new_pw:
        raise HTTPException(status_code=400, detail="請輸入目前密碼與新密碼")
    if data.confirm_password is not None and new_pw != data.confirm_password.strip():
        raise HTTPException(status_code=400, detail="兩次輸入的新密碼不一致")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT password_hash FROM users WHERE user_id = %s",
                (current_user["user_id"],),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="找不到使用者資料")
            if row["password_hash"] != current_pw:
                raise HTTPException(status_code=400, detail="目前密碼不正確")

            cur.execute(
                "UPDATE users SET password_hash = %s WHERE user_id = %s",
                (new_pw, current_user["user_id"]),
            )
            conn.commit()

    return {"message": "密碼已更新"}