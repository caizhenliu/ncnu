from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from database import get_db_connection
from sessions import get_session

router = APIRouter(prefix="/api/schedules", tags=["Schedule 課程排課模組"])

COURSE_EQUIPMENT_ITEMS = ["鑰匙", "投影筆", "筆電", "無線麥克風", "延長線", "HDMI轉接頭"]

TEACHER_DIRECTORY = [
    "王育民",
    "司馬添",
    "白炳豐",
    "余菁蓉",
    "林妙聰",
    "侯宏彬",
    "姜美玲",
    "洪嘉良",
    "高竹諠",
    "陳小芬",
    "陳建宏",
    "陳彥錚",
    "游子宜",
    "黃俊哲",
    "練莊明",
    "鄭育評",
    "戴榮賦",
    "簡宏宇",
    "龔榮發",
]

TOURISM_TEACHER_DIRECTORY = [
    "黃裕智",
    "鄭健雄",
    "戴有德",
    "林士彥",
    "楊明青",
    "丁冰和",
    "曾永平",
    "葉明亮",
    "曾喜鵬",
    "吳淑玲",
    "蔡宗伯",
    "龎鳳嫺",
    "伊香紅実",
    "林國華",
    "潘岱儒",
    "陳國明",
    "陳信村",
    "陳瓊惠",
    "宋承先",
    "陳子洋",
    "莊雅婷",
    "龎龍",
    "江侑姿",
]

DEPARTMENT_TEACHER_DIRECTORY = {
    "經濟學系": [
        "陳建良",
        "欉清全",
        "陳江明",
        "葉家瑜",
        "邱顯鴻",
        "林佑龍",
        "張德存",
        "花國庭",
    ],
    "國際企業學系": [
        "許秋萍",
        "施信佑",
        "王銘杰",
        "胡毓彬",
        "林欣美",
        "駱世民",
        "陳靜怡",
        "莊文彬",
        "吳淑貞",
        "許文忠",
        "張玉芳",
        "佘日新",
        "黃鴻鈞",
        "梅筱珍",
        "余建明",
        "李巧琳",
        "董美戀",
        "康建民",
        "蔣豐維",
    ],
    "財務金融學系": [
        "賴雨聖",
        "柯冠成",
        "洪碧霞",
        "王健安",
        "戴維芯",
        "張榮顯",
        "葉家維",
        "蘇昱翔",
        "廖振傑",
        "郭憲章",
        "蔣淑芬",
        "謝東昇",
        "詹益錦",
        "陳秀椿",
    ],
    "觀光休閒與餐旅管理學系觀光": TOURISM_TEACHER_DIRECTORY,
    "觀光休閒與餐旅管理學系餐旅": TOURISM_TEACHER_DIRECTORY,
}

DEPARTMENTS = [
    "經濟學系",
    "國際企業學系",
    "資訊管理學系",
    "財務金融學系",
    "高階經營管理碩士學位學程",
    "觀光休閒與餐旅管理學系觀光",
    "觀光休閒與餐旅管理學系餐旅",
    "兩岸高階主管經營管理境外碩士在職學位學程",
    "新興產業策略與發展博士學位學程",
    "新興產業策略與發展碩士學位學程",
    "區域發展重點產業碩士專班",
    "管理學院學士班",
    "管理學院商業管理及資訊科技創新應用全英語碩士學位學程",
]

SCHEDULE_ROOM_CODES = {
    "M112",
    "M113",
    "M115",
    "M203",
    "M204",
    "M206",
    "M207",
    "M210",
    "M212",
    "M213",
    "M215",
    "M217",
    "M226",
    "M228",
    "M241",
    "M251",
    "M253",
    "M255",
    "M260",
    "M268",
    "M312",
    "M320",
    "M350",
    "M432",
    "M443",
    "M451",
    "M457",
}

COURSE_STATUSES = {"draft", "requested", "assigned"}
ADMIN_COURSE_STATUSES = COURSE_STATUSES - {"draft"}
LUNCH_BLOCK_START = "12:00:00"
LUNCH_BLOCK_END = "13:30:00"

def _normalize_time_str(value) -> str:
    text = str(value).strip()
    if len(text) == 5:
        return f"{text}:00"
    return text

def validate_course_time_range(start_time, end_time):
    start_str = _normalize_time_str(start_time)
    end_str = _normalize_time_str(end_time)
    if start_str >= end_str:
        raise HTTPException(status_code=400, detail="結束時間必須晚於開始時間")
    if start_str < LUNCH_BLOCK_END and end_str > LUNCH_BLOCK_START:
        raise HTTPException(
            status_code=400,
            detail="12:00–13:30 為午休時段，不能排課（如需使用空間請改用教室借用）"
        )

def _format_conflict_time(value) -> str:
    return str(value)[:5]


def ensure_teacher_time_available(
    cur,
    teacher_id: Optional[int],
    day_of_week: int,
    start_time: str,
    end_time: str,
    start_date: str = "2026-09-07",
    end_date: str = "2026-12-25",
    week_parity: str = "all",
    exclude_course_id: Optional[int] = None
):
    if teacher_id is None:
        return
    cur.execute("SELECT pg_advisory_xact_lock(%s, %s)", (teacher_id, day_of_week))

    query = """
        SELECT course_name, start_time, end_time
        FROM courses
        WHERE teacher_id = %s
          AND schedule_status <> 'draft'
          AND day_of_week = %s
          AND start_time < CAST(%s AS TIME)
          AND end_time > CAST(%s AS TIME)
          AND COALESCE(start_date, '2026-09-07') <= CAST(%s AS DATE)
          AND COALESCE(end_date, '2026-12-25') >= CAST(%s AS DATE)
          AND (%s = 'all' OR COALESCE(week_parity, 'all') = 'all' OR COALESCE(week_parity, 'all') = %s)
    """
    values = [teacher_id, day_of_week, end_time, start_time, end_date, start_date, week_parity, week_parity]
    if exclude_course_id is not None:
        query += " AND course_id <> %s"
        values.append(exclude_course_id)

    cur.execute(query, values)
    conflict = cur.fetchone()
    if conflict:
        conflict_start = _format_conflict_time(conflict["start_time"])
        conflict_end = _format_conflict_time(conflict["end_time"])
        raise HTTPException(
            status_code=409,
            detail=(
                f"授課老師已有課程「{conflict['course_name']}」排在 "
                f"{conflict_start}–{conflict_end}，同一時段不可重複排課"
            )
        )


def ensure_assigned_schedule_available(
    cur,
    teacher_id: Optional[int],
    teacher_name: Optional[str],
    room_id: Optional[int],
    day_of_week: int,
    start_time: str,
    end_time: str,
    start_date: str = "2026-09-07",
    end_date: str = "2026-12-25",
    week_parity: str = "all",
    exclude_course_id: Optional[int] = None
):
    normalized_teacher_name = (teacher_name or "").strip()

    if room_id is not None:
        cur.execute("SELECT pg_advisory_xact_lock(%s, %s)", (1000 + day_of_week, room_id))
    if teacher_id is not None:
        cur.execute("SELECT pg_advisory_xact_lock(%s, %s)", (2000 + day_of_week, teacher_id))
    elif normalized_teacher_name:
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            (f"teacher:{day_of_week}:{normalized_teacher_name}",)
        )

    conflict_reasons = []

    if teacher_id is not None or normalized_teacher_name:
        teacher_conditions = []
        teacher_values = []
        if teacher_id is not None:
            teacher_conditions.append("c.teacher_id = %s")
            teacher_values.append(teacher_id)
        if normalized_teacher_name:
            teacher_conditions.append("TRIM(COALESCE(c.teacher_name, '')) = %s")
            teacher_values.append(normalized_teacher_name)

        teacher_query = f"""
            SELECT c.course_name, c.teacher_name, c.start_time, c.end_time
            FROM courses c
            WHERE c.schedule_status = 'assigned'
              AND c.day_of_week = %s
              AND c.start_time < CAST(%s AS TIME)
              AND c.end_time > CAST(%s AS TIME)
              AND COALESCE(c.start_date, '2026-09-07') <= CAST(%s AS DATE)
              AND COALESCE(c.end_date, '2026-12-25') >= CAST(%s AS DATE)
              AND (%s = 'all' OR COALESCE(c.week_parity, 'all') = 'all' OR COALESCE(c.week_parity, 'all') = %s)
              AND ({' OR '.join(teacher_conditions)})
        """
        query_values = [day_of_week, end_time, start_time, end_date, start_date, week_parity, week_parity, *teacher_values]
        if exclude_course_id is not None:
            teacher_query += " AND c.course_id <> %s"
            query_values.append(exclude_course_id)
        teacher_query += " ORDER BY c.start_time ASC LIMIT 1"

        cur.execute(teacher_query, query_values)
        teacher_conflict = cur.fetchone()
        if teacher_conflict:
            teacher_label = normalized_teacher_name or (teacher_conflict.get("teacher_name") or "").strip() or "該授課教師"
            conflict_reasons.append(
                f"教師「{teacher_label}」與已指派課程「{teacher_conflict['course_name']}」"
                f"（{_format_conflict_time(teacher_conflict['start_time'])}–{_format_conflict_time(teacher_conflict['end_time'])}）時段重疊"
            )

    if room_id is not None:
        room_query = """
            SELECT c.course_name, c.start_time, c.end_time, r.room_code
            FROM courses c
            LEFT JOIN rooms r ON r.room_id = c.room_id
            WHERE c.schedule_status = 'assigned'
              AND c.room_id = %s
              AND c.day_of_week = %s
              AND c.start_time < CAST(%s AS TIME)
              AND c.end_time > CAST(%s AS TIME)
              AND COALESCE(c.start_date, '2026-09-07') <= CAST(%s AS DATE)
              AND COALESCE(c.end_date, '2026-12-25') >= CAST(%s AS DATE)
              AND (%s = 'all' OR COALESCE(c.week_parity, 'all') = 'all' OR COALESCE(c.week_parity, 'all') = %s)
        """
        room_values = [room_id, day_of_week, end_time, start_time, end_date, start_date, week_parity, week_parity]
        if exclude_course_id is not None:
            room_query += " AND c.course_id <> %s"
            room_values.append(exclude_course_id)
        room_query += " ORDER BY c.start_time ASC LIMIT 1"

        cur.execute(room_query, room_values)
        room_conflict = cur.fetchone()
        if room_conflict:
            room_label = room_conflict.get("room_code") or f"ID:{room_id}"
            conflict_reasons.append(
                f"教室「{room_label}」與已指派課程「{room_conflict['course_name']}」"
                f"（{_format_conflict_time(room_conflict['start_time'])}–{_format_conflict_time(room_conflict['end_time'])}）時段重疊"
            )

        cur.execute(
            """
            SELECT b.booking_date,
                   TO_CHAR(b.start_time, 'HH24:MI') AS start_time,
                   TO_CHAR(b.end_time, 'HH24:MI') AS end_time,
                   u.full_name AS borrower_name
            FROM bookings b
            LEFT JOIN users u ON u.user_id = b.user_id
            WHERE b.room_id = %s
              AND b.review_status = 'approved'
              AND EXTRACT(ISODOW FROM b.booking_date)::int = %s
              AND b.booking_date BETWEEN CAST(%s AS DATE) AND CAST(%s AS DATE)
              AND b.start_time < CAST(%s AS TIME)
              AND b.end_time > CAST(%s AS TIME)
            ORDER BY b.booking_date ASC, b.start_time ASC
            """,
            (room_id, day_of_week, start_date, end_date, end_time, start_time),
        )
        course_start_dt = date.fromisoformat(str(start_date)[:10])
        for b_row in cur.fetchall():
            if week_parity in ("odd", "even"):
                week_num = ((b_row["booking_date"] - course_start_dt).days // 7) + 1
                if week_parity == "odd" and week_num % 2 != 1:
                    continue
                if week_parity == "even" and week_num % 2 != 0:
                    continue
            borrower = (b_row.get("borrower_name") or "").strip() or "使用者"
            conflict_reasons.append(
                f"教室於 {b_row['booking_date']} {b_row['start_time']}–{b_row['end_time']} "
                f"已有「{borrower}」核准借用"
            )
            break

    if conflict_reasons:
        raise HTTPException(
            status_code=409,
            detail="因衝突無法排課：\n" + "\n".join(conflict_reasons)
        )

def create_schedule_notification(cur, teacher_id: int, course_id: int, course_name: str):
    cur.execute(
        """
        INSERT INTO schedule_notifications (teacher_id, course_id, course_name)
        VALUES (%s, %s, %s)
        """,
        (teacher_id, course_id, course_name)
    )

# 資料表結構檢查只需要在伺服器啟動後做一次。
# ALTER TABLE 需要整張表的排他鎖：每次讀課表都執行的話，只要有其他連線（組員的伺服器、資料庫工具）
# 正在使用 courses，所有請求都會排隊等鎖，曾經讓「讀取課表」卡了將近一分鐘、週課表一片空白。
_schema_checked: set[str] = set()


def _run_schema_check_once(cur, key: str, statements: list[str]):
    if key in _schema_checked:
        return
    cur.execute("SET LOCAL lock_timeout = '5s'")   # 拿不到鎖就放棄，不要讓請求一直卡住
    for statement in statements:
        cur.execute(statement)
    _schema_checked.add(key)


SEMESTER_OPTIONS = {
    "115-1": {"start_date": "2026-09-07", "end_date": "2026-12-25"},
    "115-2": {"start_date": "2027-02-22", "end_date": "2027-06-11"},
}
VALID_WEEK_PARITIES = {"all", "odd", "even"}


def resolve_semester_and_parity(semester_code: Optional[str], week_parity: Optional[str]):
    code = (semester_code or "115-1").strip()
    if code not in SEMESTER_OPTIONS:
        raise HTTPException(status_code=400, detail="學期僅支援 115-1 或 115-2")
    parity = (week_parity or "all").strip()
    if parity not in VALID_WEEK_PARITIES:
        raise HTTPException(status_code=400, detail="上課週次僅支援每週、單數週或雙數週")
    bounds = SEMESTER_OPTIONS[code]
    return code, bounds["start_date"], bounds["end_date"], parity


def ensure_course_teacher_name_column(cur):
    _run_schema_check_once(cur, "courses.teacher_name", [
        "ALTER TABLE courses ADD COLUMN IF NOT EXISTS teacher_name VARCHAR(100)",
        "ALTER TABLE courses ALTER COLUMN teacher_id DROP NOT NULL",
        "ALTER TABLE courses ADD COLUMN IF NOT EXISTS semester_code VARCHAR(16) DEFAULT '115-1'",
        "ALTER TABLE courses ADD COLUMN IF NOT EXISTS start_date DATE DEFAULT '2026-09-07'",
        "ALTER TABLE courses ADD COLUMN IF NOT EXISTS end_date DATE DEFAULT '2026-12-25'",
        "ALTER TABLE courses ADD COLUMN IF NOT EXISTS week_parity VARCHAR(10) DEFAULT 'all'",
    ])
    cur.execute(
        """
        UPDATE courses
        SET semester_code = COALESCE(semester_code, '115-1'),
            start_date = COALESCE(start_date, '2026-09-07'),
            end_date = COALESCE(end_date, '2026-12-25'),
            week_parity = COALESCE(week_parity, 'all')
        WHERE semester_code IS NULL OR start_date IS NULL OR end_date IS NULL OR week_parity IS NULL
        """
    )
    cur.execute(
        """
        UPDATE courses c
        SET teacher_name = u.full_name
        FROM users u
        WHERE c.teacher_id = u.user_id
          AND c.teacher_name IS NULL
        """
    )

def resolve_teacher_assignment(cur, teacher_id: Optional[int], teacher_name: Optional[str]):
    name = (teacher_name or "").strip()
    if teacher_id:
        cur.execute(
            "SELECT user_id, full_name FROM users WHERE user_id = %s",
            (teacher_id,)
        )
        account = cur.fetchone()
        if account:
            name = name or account["full_name"]
            return account["user_id"], name
    if name:
        cur.execute(
            """
            SELECT user_id, full_name
            FROM users
            WHERE role = 'teacher'
              AND account_status = 'approved'
              AND full_name = %s
            LIMIT 1
            """,
            (name,),
        )
        account = cur.fetchone()
        return (account["user_id"] if account else None), name
    return None, None

class CourseCreate(BaseModel):
    course_name: str
    teacher_id: Optional[int] = None
    teacher_name: Optional[str] = None
    room_id: Optional[int] = None
    day_of_week: int
    start_time: str
    end_time: str
    semester_code: Optional[str] = "115-1"
    week_parity: Optional[str] = "all"
    schedule_status: str = "assigned"

class CourseUpdate(BaseModel):
    course_name: Optional[str] = None
    teacher_id: Optional[int] = None
    teacher_name: Optional[str] = None
    room_id: Optional[int] = None
    day_of_week: Optional[int] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    semester_code: Optional[str] = None
    week_parity: Optional[str] = None
    schedule_status: Optional[str] = None

class CourseEquipmentRequestCreate(BaseModel):
    booking_date: date
    borrowed_items: List[str]
    purpose: str = Field(..., min_length=1, max_length=255)

def get_schedule_session_user(authorization: Optional[str]):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="請先登入")

    user = get_session(authorization[7:])
    if not user:
        raise HTTPException(status_code=401, detail="登入工作階段已失效，請重新登入")
    if not user.get("full_name"):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT user_id, username, full_name, role FROM users WHERE user_id = %s",
                    (user["user_id"],)
                )
                account = cur.fetchone()
        if account:
            user = dict(account)
    return user

def get_current_schedule_user(authorization: Optional[str] = Header(default=None)):
    user = get_schedule_session_user(authorization)
    if user["role"] not in ("admin", "teacher"):
        raise HTTPException(status_code=403, detail="此功能僅限管理員與教師使用")
    return user

def get_current_schedule_viewer(authorization: Optional[str] = Header(default=None)):
    user = get_schedule_session_user(authorization)
    if user["role"] not in ("admin", "teacher", "student"):
        raise HTTPException(status_code=403, detail="此功能僅限管理員、教師與學生使用")
    return user

def ensure_course_equipment_requests_table(cur):
    if "schedule_equipment_requests" in _schema_checked:
        return
    cur.execute("SET LOCAL lock_timeout = '5s'")
    _create_course_equipment_requests_table(cur)
    _schema_checked.add("schedule_equipment_requests")


def _create_course_equipment_requests_table(cur):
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
            review_status VARCHAR(20) NOT NULL DEFAULT 'pending'
                CHECK (review_status IN ('pending', 'approved', 'rejected')),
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
    cur.execute(
        """
        ALTER TABLE schedule_equipment_requests
        ADD COLUMN IF NOT EXISTS pickup_status VARCHAR(20) NOT NULL DEFAULT 'not_picked'
        """
    )
    cur.execute(
        """
        ALTER TABLE schedule_equipment_requests
        ADD COLUMN IF NOT EXISTS picked_up_at TIMESTAMP
        """
    )
    cur.execute(
        """
        ALTER TABLE schedule_equipment_requests
        ADD COLUMN IF NOT EXISTS returned_at TIMESTAMP
        """
    )
    cur.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_schedule_equipment_requests_status_date
        ON schedule_equipment_requests (review_status, booking_date, start_time)
        """
    )
    cur.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_schedule_equipment_requests_teacher_created
        ON schedule_equipment_requests (teacher_id, created_at DESC)
        """
    )

# 取得前端下拉選單需要的教室與已核准老師清單
@router.get("/options")
def get_schedule_options():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            _run_schema_check_once(
                cur,
                "users_department",
                ["ALTER TABLE users ADD COLUMN IF NOT EXISTS department VARCHAR(100)"],
            )
            cur.execute("SELECT room_id, room_code, room_name FROM rooms WHERE is_active = TRUE ORDER BY room_code")
            rooms = cur.fetchall()

            cur.execute(
                """
                SELECT user_id, full_name, department
                FROM users
                WHERE role = 'teacher' AND account_status = 'approved'
                ORDER BY user_id
                """
            )
            teachers = cur.fetchall()

    departments = list(DEPARTMENTS)
    teachers_by_department = {
        department: (
            list(TEACHER_DIRECTORY)
            if department == "資訊管理學系"
            else list(DEPARTMENT_TEACHER_DIRECTORY.get(department, []))
        )
        for department in departments
    }
    known_names = {
        name
        for names in teachers_by_department.values()
        for name in names
    }
    for teacher in teachers:
        name = (teacher.get("full_name") or "").strip()
        if not name:
            continue
        dept = (teacher.get("department") or "").strip()
        if dept and dept != "管理學院":
            if dept not in teachers_by_department:
                teachers_by_department[dept] = []
                departments.append(dept)
            if name not in teachers_by_department[dept]:
                teachers_by_department[dept].append(name)
            known_names.add(name)

    return {
        "rooms": rooms,
        "schedule_rooms": [
            room for room in rooms
            if room["room_code"] in SCHEDULE_ROOM_CODES
        ],
        "teachers": teachers,
        "departments": departments,
        "teachers_by_department": teachers_by_department,
    }

# 取得所有排課清單（同時把時間格式化為 HH:MM:SS 字串給前端 FullCalendar）
@router.get("/courses")
def get_all_courses(
    scope: Optional[str] = None,
    current_user: dict = Depends(get_current_schedule_viewer)
):
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                ensure_course_teacher_name_column(cur)
                query = """
                    SELECT
                        course_id,
                        course_name,
                        teacher_id,
                        teacher_name,
                        room_id,
                        day_of_week,
                        TO_CHAR(start_time, 'HH24:MI:SS') AS start_time,
                        TO_CHAR(end_time, 'HH24:MI:SS') AS end_time,
                        COALESCE(semester_code, '115-1') AS semester_code,
                        TO_CHAR(COALESCE(start_date, '2026-09-07'), 'YYYY-MM-DD') AS start_date,
                        TO_CHAR(COALESCE(end_date, '2026-12-25'), 'YYYY-MM-DD') AS end_date,
                        COALESCE(week_parity, 'all') AS week_parity,
                        schedule_status
                    FROM courses
                """
                if current_user["role"] == "admin":
                    cur.execute(
                        f"{query} WHERE schedule_status <> 'draft' "
                        "ORDER BY day_of_week ASC, start_time ASC"
                    )
                elif current_user["role"] == "student" or (
                    current_user["role"] == "teacher" and scope == "all_assigned"
                ):
                    cur.execute(
                        f"{query} WHERE schedule_status = 'assigned' "
                        "ORDER BY day_of_week ASC, start_time ASC"
                    )
                else:
                    cur.execute(
                        f"{query} WHERE teacher_id = %s OR "
                        "LOWER(TRIM(COALESCE(teacher_name, ''))) = LOWER(TRIM(%s)) "
                        "ORDER BY day_of_week ASC, start_time ASC",
                        (current_user["user_id"], current_user.get("full_name") or "")
                    )
                return cur.fetchall()
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"讀取排課資料失敗：{str(error)}")

@router.get("/equipment-items")
def get_course_equipment_items(current_user: dict = Depends(get_current_schedule_user)):
    return {"items": COURSE_EQUIPMENT_ITEMS}

@router.post("/courses/{course_id}/equipment-requests")
def create_course_equipment_request(
    course_id: int,
    data: CourseEquipmentRequestCreate,
    current_user: dict = Depends(get_current_schedule_user)
):
    if current_user["role"] != "teacher":
        raise HTTPException(status_code=403, detail="只有授課教師可以申請課程物品")

    items = list(dict.fromkeys(item.strip() for item in data.borrowed_items if item.strip()))
    if not items:
        raise HTTPException(status_code=400, detail="請至少選擇一項借用物品")
    if len(items) > 20 or any(len(item) > 100 for item in items):
        raise HTTPException(status_code=400, detail="借用物品最多 20 項，每項不可超過 100 字")
    purpose = data.purpose.strip()
    if not purpose:
        raise HTTPException(status_code=400, detail="請填寫借用事由")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_course_equipment_requests_table(cur)
            cur.execute("SELECT pg_advisory_xact_lock(81023, %s)", (course_id,))
            cur.execute(
                """
                SELECT c.course_name, c.day_of_week, c.start_time, c.end_time,
                       r.room_code
                FROM courses c
                JOIN rooms r ON r.room_id = c.room_id
                WHERE c.course_id = %s
                  AND c.teacher_id = %s
                  AND c.schedule_status = 'assigned'
                """,
                (course_id, current_user["user_id"])
            )
            course = cur.fetchone()
            if not course:
                raise HTTPException(status_code=404, detail="找不到已指派的授課課程")
            if data.booking_date.isoweekday() != course["day_of_week"]:
                raise HTTPException(status_code=400, detail="申請日期與課程星期不符")

            cur.execute(
                """
                SELECT request_id
                FROM schedule_equipment_requests
                WHERE course_id = %s
                  AND booking_date = %s
                  AND review_status IN ('pending', 'approved')
                """,
                (course_id, data.booking_date)
            )
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="此課程日期已有待審或已核准的物品申請")

            cur.execute(
                """
                INSERT INTO schedule_equipment_requests (
                    course_id, teacher_id, course_name, room_code, booking_date,
                    start_time, end_time, borrowed_items, purpose
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING request_id
                """,
                (
                    course_id, current_user["user_id"], course["course_name"],
                    course["room_code"], data.booking_date, course["start_time"],
                    course["end_time"], items, purpose
                )
            )
            request_id = cur.fetchone()["request_id"]
            conn.commit()

    return {
        "message": "課程物品申請已送出，可至「空間／物品預約借用」查看審核狀態。",
        "request_id": request_id,
    }

@router.get("/admin/application-notifications")
def get_admin_application_notifications(current_user: dict = Depends(get_current_schedule_user)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="只有管理員可以查看申請通知")

    items = []
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, full_name, username, role, created_at
                FROM users
                WHERE account_status = 'pending'
                ORDER BY created_at DESC, user_id DESC
                """
            )
            for row in cur.fetchall():
                items.append({
                    "type": "account",
                    "id": row["user_id"],
                    "title": "帳號註冊申請",
                    "message": f"{row['full_name']}（{row['username']}）申請為{ '授課老師' if row['role'] == 'teacher' else '學生' }",
                    "created_at": row["created_at"],
                })

            cur.execute(
                """
                SELECT c.course_id, c.course_name, c.created_at,
                       u.full_name AS teacher_name
                FROM courses c
                JOIN users u ON u.user_id = c.teacher_id
                WHERE c.schedule_status = 'requested'
                ORDER BY c.created_at DESC, c.course_id DESC
                """
            )
            for row in cur.fetchall():
                items.append({
                    "type": "course",
                    "id": row["course_id"],
                    "title": "排課申請",
                    "message": f"{row['teacher_name']}申請排課：「{row['course_name']}」",
                    "created_at": row["created_at"],
                })

            cur.execute(
                """
                SELECT b.booking_id, b.purpose, b.created_at,
                       u.full_name AS borrower_name, r.room_code,
                       TO_CHAR(b.booking_date, 'YYYY-MM-DD') AS booking_date,
                       TO_CHAR(b.start_time, 'HH24:MI') AS start_time,
                       TO_CHAR(b.end_time, 'HH24:MI') AS end_time
                FROM bookings b
                JOIN users u ON u.user_id = b.user_id
                LEFT JOIN rooms r ON r.room_id = b.room_id
                WHERE b.review_status = 'pending'
                ORDER BY b.created_at DESC, b.booking_id DESC
                """
            )
            for row in cur.fetchall():
                location = f"「{row['room_code']}」" if row["room_code"] else "「借物品」"
                items.append({
                    "type": "booking",
                    "id": row["booking_id"],
                    "title": "教室／物品借用申請",
                    "message": f"{row['borrower_name']}申請{location}{row['booking_date']} {row['start_time']}–{row['end_time']}：{row['purpose']}",
                    "created_at": row["created_at"],
                })

            ensure_course_equipment_requests_table(cur)
            cur.execute(
                """
                SELECT e.request_id, e.course_name, e.room_code, e.booking_date,
                       e.start_time, e.end_time, e.borrowed_items, e.purpose, e.created_at,
                       u.full_name AS teacher_name
                FROM schedule_equipment_requests e
                JOIN users u ON u.user_id = e.teacher_id
                WHERE e.review_status = 'pending'
                ORDER BY e.created_at DESC, e.request_id DESC
                """
            )
            for row in cur.fetchall():
                items.append({
                    "type": "equipment",
                    "id": row["request_id"],
                    "title": "課程物品申請",
                    "message": f"{row['teacher_name']}申請「{row['course_name']}」物品：{', '.join(row['borrowed_items'])}",
                    "created_at": row["created_at"],
                })

    def sort_key(item):
        value = item.get("created_at")
        return value.isoformat() if hasattr(value, "isoformat") else str(value or "")

    items.sort(key=sort_key, reverse=True)
    return {"notifications": items, "unread_count": len(items)}

@router.get("/notifications")
def get_schedule_notifications(current_user: dict = Depends(get_current_schedule_user)):
    if current_user["role"] != "teacher":
        raise HTTPException(status_code=403, detail="只有教師可以查看排課通知")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT notification_id, course_name, created_at, read_at
                FROM schedule_notifications
                WHERE teacher_id = %s
                ORDER BY created_at DESC, notification_id DESC
                LIMIT 50
                """,
                (current_user["user_id"],)
            )
            notifications = cur.fetchall()
            cur.execute(
                """
                SELECT COUNT(*) AS unread_count
                FROM schedule_notifications
                WHERE teacher_id = %s AND read_at IS NULL
                """,
                (current_user["user_id"],)
            )
            unread_count = cur.fetchone()["unread_count"]
            return {"notifications": notifications, "unread_count": unread_count}

@router.post("/notifications/read")
def mark_schedule_notifications_read(current_user: dict = Depends(get_current_schedule_user)):
    if current_user["role"] != "teacher":
        raise HTTPException(status_code=403, detail="只有教師可以更新排課通知")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE schedule_notifications
                SET read_at = CURRENT_TIMESTAMP
                WHERE teacher_id = %s AND read_at IS NULL
                """,
                (current_user["user_id"],)
            )
            updated_count = cur.rowcount
            conn.commit()
    return {"updated_count": updated_count}

# 新增排課
@router.post("/courses")
def create_course(data: CourseCreate, current_user: dict = Depends(get_current_schedule_user)):
    if not (1 <= data.day_of_week <= 7):
        raise HTTPException(status_code=400, detail="星期必須介於 1 到 7 之間")
    validate_course_time_range(data.start_time, data.end_time)
    if current_user["role"] != "admin" and data.teacher_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="教師只能新增自己的課程")
    if current_user["role"] == "admin" and data.schedule_status not in ADMIN_COURSE_STATUSES:
        raise HTTPException(status_code=400, detail="管理員新增課程狀態不正確")

    schedule_status = "draft" if current_user["role"] == "teacher" else data.schedule_status
    semester_code, start_date, end_date, week_parity = resolve_semester_and_parity(
        data.semester_code,
        data.week_parity
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_course_teacher_name_column(cur)
            teacher_id = data.teacher_id
            teacher_name = data.teacher_name
            if current_user["role"] == "teacher":
                teacher_id = current_user["user_id"]
                teacher_name = current_user["full_name"]
            elif current_user["role"] == "admin":
                teacher_id, teacher_name = resolve_teacher_assignment(cur, data.teacher_id, data.teacher_name)
            if schedule_status == "assigned":
                ensure_assigned_schedule_available(
                    cur,
                    teacher_id,
                    teacher_name,
                    data.room_id,
                    data.day_of_week,
                    data.start_time,
                    data.end_time,
                    start_date=start_date,
                    end_date=end_date,
                    week_parity=week_parity
                )
            else:
                ensure_teacher_time_available(
                    cur,
                    teacher_id,
                    data.day_of_week,
                    data.start_time,
                    data.end_time,
                    start_date=start_date,
                    end_date=end_date,
                    week_parity=week_parity
                )
            cur.execute(
                """
                INSERT INTO courses (course_name, teacher_id, teacher_name, room_id, day_of_week, start_time, end_time, semester_code, start_date, end_date, week_parity, schedule_status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING course_id
                """,
                (data.course_name, teacher_id, teacher_name, data.room_id, data.day_of_week, data.start_time, data.end_time, semester_code, start_date, end_date, week_parity, schedule_status)
            )
            new_id = cur.fetchone()["course_id"]
            if current_user["role"] == "admin" and schedule_status == "assigned" and teacher_id is not None:
                create_schedule_notification(cur, teacher_id, new_id, data.course_name)
            conn.commit()

    return {"message": "排課新增成功", "course_id": new_id}

@router.post("/courses/{course_id}/submit")
def submit_course_application(
    course_id: int,
    current_user: dict = Depends(get_current_schedule_user)
):
    if current_user["role"] != "teacher":
        raise HTTPException(status_code=403, detail="只有教師可以送出排課申請")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT teacher_id, day_of_week, start_time, end_time, schedule_status
                FROM courses
                WHERE course_id = %s
                FOR UPDATE
                """,
                (course_id,)
            )
            course = cur.fetchone()
            if not course:
                raise HTTPException(status_code=404, detail="找不到該筆課程資料")
            if course["teacher_id"] != current_user["user_id"]:
                raise HTTPException(status_code=403, detail="教師只能送出自己的課程申請")
            if course["schedule_status"] != "draft":
                raise HTTPException(status_code=400, detail="只有預覽中的課程可以送出申請")
            validate_course_time_range(course["start_time"], course["end_time"])
            ensure_teacher_time_available(
                cur,
                course["teacher_id"],
                course["day_of_week"],
                course["start_time"],
                course["end_time"],
                exclude_course_id=course_id
            )

            cur.execute(
                """
                UPDATE courses
                SET schedule_status = 'requested'
                WHERE course_id = %s
                RETURNING course_id
                """,
                (course_id,)
            )
            submitted = cur.fetchone()
            conn.commit()

    if not submitted:
        raise HTTPException(status_code=404, detail="找不到該筆課程資料")
    return {"message": "排課申請已送出", "course_id": course_id}

# 修改排課（支援表單完整修改，也支援管理員滑鼠 Drag & Drop 僅傳送 day_of_week, start_time, end_time）
@router.put("/courses/{course_id}")
def update_course(
    course_id: int,
    data: CourseUpdate,
    current_user: dict = Depends(get_current_schedule_user)
):
    fields = data.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="沒有提供任何需要更新的欄位")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_course_teacher_name_column(cur)
            cur.execute(
                """
                SELECT course_name, teacher_id, teacher_name, room_id, day_of_week, start_time, end_time,
                       COALESCE(semester_code, '115-1') AS semester_code,
                       COALESCE(start_date, '2026-09-07') AS start_date,
                       COALESCE(end_date, '2026-12-25') AS end_date,
                       COALESCE(week_parity, 'all') AS week_parity,
                       schedule_status
                FROM courses
                WHERE course_id = %s
                FOR UPDATE
                """,
                (course_id,)
            )
            course = cur.fetchone()
            if not course:
                raise HTTPException(status_code=404, detail="找不到該筆課程資料")
            if current_user["role"] != "admin":
                if course["teacher_id"] != current_user["user_id"]:
                    raise HTTPException(status_code=403, detail="教師只能修改自己的課程")
                if course["schedule_status"] == "requested":
                    raise HTTPException(status_code=403, detail="待指派申請不可修改，只能取消登記")
                if course["schedule_status"] == "assigned":
                    raise HTTPException(status_code=403, detail="已指派課程不可由教師修改")
                if fields.get("teacher_id", current_user["user_id"]) != current_user["user_id"]:
                    raise HTTPException(status_code=403, detail="教師不能更改課程的授課老師")
                if "schedule_status" in fields:
                    raise HTTPException(status_code=403, detail="教師不可直接變更排課狀態")
            elif "schedule_status" in fields and fields["schedule_status"] not in ADMIN_COURSE_STATUSES:
                raise HTTPException(status_code=400, detail="管理員排課狀態不正確")

            if current_user["role"] == "admin" and "teacher_name" in fields:
                teacher_id, teacher_name = resolve_teacher_assignment(
                    cur,
                    fields.get("teacher_id"),
                    fields["teacher_name"]
                )
                fields["teacher_id"] = teacher_id
                fields["teacher_name"] = teacher_name
            teacher_id = fields.get("teacher_id", course["teacher_id"])
            teacher_name = fields.get("teacher_name", course["teacher_name"])
            room_id = fields.get("room_id", course["room_id"])
            day_of_week = fields.get("day_of_week", course["day_of_week"])
            start_time = fields.get("start_time", str(course["start_time"]))
            end_time = fields.get("end_time", str(course["end_time"]))
            target_status = fields.get("schedule_status", course["schedule_status"])
            if not isinstance(day_of_week, int) or not 1 <= day_of_week <= 7:
                raise HTTPException(status_code=400, detail="星期必須介於 1 到 7 之間")
            if not isinstance(start_time, str) or not isinstance(end_time, str):
                raise HTTPException(status_code=400, detail="課程時間格式不正確")
            validate_course_time_range(start_time, end_time)

            semester_code, start_date, end_date, week_parity = resolve_semester_and_parity(
                fields.get("semester_code", course["semester_code"]),
                fields.get("week_parity", course["week_parity"])
            )
            if "semester_code" in fields:
                fields["semester_code"] = semester_code
                fields["start_date"] = start_date
                fields["end_date"] = end_date
            if "week_parity" in fields:
                fields["week_parity"] = week_parity

            schedule_changed = (
                teacher_id != course["teacher_id"]
                or (teacher_name or "").strip() != (course["teacher_name"] or "").strip()
                or room_id != course["room_id"]
                or day_of_week != course["day_of_week"]
                or start_time != str(course["start_time"])
                or end_time != str(course["end_time"])
                or semester_code != course["semester_code"]
                or week_parity != course["week_parity"]
                or "schedule_status" in fields
            )
            if schedule_changed:
                if target_status == "assigned":
                    ensure_assigned_schedule_available(
                        cur,
                        teacher_id,
                        teacher_name,
                        room_id,
                        day_of_week,
                        start_time,
                        end_time,
                        start_date=start_date,
                        end_date=end_date,
                        week_parity=week_parity,
                        exclude_course_id=course_id
                    )
                else:
                    ensure_teacher_time_available(
                        cur,
                        teacher_id,
                        day_of_week,
                        start_time,
                        end_time,
                        start_date=start_date,
                        end_date=end_date,
                        week_parity=week_parity,
                        exclude_course_id=course_id
                    )

            set_clauses = [f"{col} = %s" for col in fields.keys()]
            values = list(fields.values()) + [course_id]

            cur.execute(
                f"""
                UPDATE courses
                SET {', '.join(set_clauses)}
                WHERE course_id = %s
                RETURNING course_id
                """,
                values
            )
            updated = cur.fetchone()
            content_changed = (
                schedule_changed
                or fields.get("course_name", course["course_name"]) != course["course_name"]
            )
            if (
                current_user["role"] == "admin"
                and teacher_id is not None
                and fields.get("schedule_status", course["schedule_status"]) == "assigned"
                and (
                    course["schedule_status"] != "assigned"
                    or teacher_id != course["teacher_id"]
                    or content_changed
                )
            ):
                create_schedule_notification(
                    cur,
                    teacher_id,
                    course_id,
                    fields.get("course_name", course["course_name"])
                )
            conn.commit()

    if not updated:
        raise HTTPException(status_code=404, detail="找不到該筆課程資料")
    return {"message": "排課更新成功", "course_id": course_id}

# 刪除排課
@router.delete("/courses/{course_id}")
def delete_course(course_id: int, current_user: dict = Depends(get_current_schedule_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT teacher_id, schedule_status FROM courses WHERE course_id = %s",
                (course_id,)
            )
            course = cur.fetchone()
            if not course:
                raise HTTPException(status_code=404, detail="找不到該筆課程資料")
            if current_user["role"] != "admin" and course["teacher_id"] != current_user["user_id"]:
                raise HTTPException(status_code=403, detail="教師只能刪除自己的課程")
            if current_user["role"] != "admin" and course["schedule_status"] == "assigned":
                raise HTTPException(status_code=403, detail="已指派課程不可由教師刪除")

            cur.execute("DELETE FROM courses WHERE course_id = %s RETURNING course_id", (course_id,))
            deleted = cur.fetchone()
            conn.commit()

    if not deleted:
        raise HTTPException(status_code=404, detail="找不到該筆課程資料")
    return {"message": "排課已刪除", "course_id": course_id}


# ==========================================
# 學生個人排課表（僅供學生本人檢視與規劃，不送出任何申請）
# ==========================================
def ensure_student_personal_courses_table(cur):
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS student_personal_courses (
            course_id SERIAL PRIMARY KEY,
            user_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            course_name VARCHAR(120) NOT NULL,
            room_id INT REFERENCES rooms(room_id) ON DELETE SET NULL,
            day_of_week INT NOT NULL,
            start_time TIME NOT NULL,
            end_time TIME NOT NULL,
            semester_code VARCHAR(20) NOT NULL DEFAULT '115-1',
            start_date DATE NOT NULL DEFAULT '2026-09-07',
            end_date DATE NOT NULL DEFAULT '2026-12-25',
            week_parity VARCHAR(10) NOT NULL DEFAULT 'all',
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def require_student_user(current_user: dict = Depends(get_current_schedule_viewer)):
    if current_user["role"] != "student":
        raise HTTPException(status_code=403, detail="此功能僅供學生帳號使用")
    return current_user


class StudentCourseCreate(BaseModel):
    course_name: str
    room_id: Optional[int] = None
    day_of_week: int
    start_time: str
    end_time: str
    semester_code: str = "115-1"
    week_parity: str = "all"


@router.get("/student-courses")
def get_student_personal_courses(current_user: dict = Depends(require_student_user)):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_student_personal_courses_table(cur)
            cur.execute(
                """
                SELECT
                    course_id,
                    course_name,
                    room_id,
                    day_of_week,
                    TO_CHAR(start_time, 'HH24:MI:SS') AS start_time,
                    TO_CHAR(end_time, 'HH24:MI:SS') AS end_time,
                    COALESCE(semester_code, '115-1') AS semester_code,
                    TO_CHAR(COALESCE(start_date, '2026-09-07'), 'YYYY-MM-DD') AS start_date,
                    TO_CHAR(COALESCE(end_date, '2026-12-25'), 'YYYY-MM-DD') AS end_date,
                    COALESCE(week_parity, 'all') AS week_parity,
                    'draft' AS schedule_status
                FROM student_personal_courses
                WHERE user_id = %s
                ORDER BY day_of_week ASC, start_time ASC, course_id ASC
                """,
                (current_user["user_id"],)
            )
            rows = cur.fetchall()
            conn.commit()
    return rows


@router.post("/student-courses")
def create_student_personal_course(
    data: StudentCourseCreate,
    current_user: dict = Depends(require_student_user)
):
    course_name = (data.course_name or "").strip()
    if not course_name:
        raise HTTPException(status_code=400, detail="請輸入課程名稱")
    if not (1 <= data.day_of_week <= 7):
        raise HTTPException(status_code=400, detail="星期必須介於 1 到 7 之間")
    validate_course_time_range(data.start_time, data.end_time)
    semester_code, start_date, end_date, week_parity = resolve_semester_and_parity(
        data.semester_code,
        data.week_parity
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_student_personal_courses_table(cur)
            cur.execute(
                """
                INSERT INTO student_personal_courses (
                    user_id, course_name, room_id, day_of_week,
                    start_time, end_time, semester_code, start_date, end_date, week_parity
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING course_id
                """,
                (
                    current_user["user_id"],
                    course_name,
                    data.room_id,
                    data.day_of_week,
                    data.start_time,
                    data.end_time,
                    semester_code,
                    start_date,
                    end_date,
                    week_parity,
                )
            )
            new_id = cur.fetchone()["course_id"]
            conn.commit()

    return {"message": "已加入個人排課表", "course_id": new_id}


@router.put("/student-courses/{course_id}")
def update_student_personal_course(
    course_id: int,
    data: CourseUpdate,
    current_user: dict = Depends(require_student_user)
):
    fields = data.model_dump(exclude_unset=True)
    allowed_keys = {"course_name", "room_id", "day_of_week", "start_time", "end_time", "semester_code", "week_parity"}
    fields = {k: v for k, v in fields.items() if k in allowed_keys}
    if not fields:
        raise HTTPException(status_code=400, detail="未提供任何要更新的欄位")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_student_personal_courses_table(cur)
            cur.execute(
                """
                SELECT course_id, course_name, room_id, day_of_week,
                       TO_CHAR(start_time, 'HH24:MI:SS') AS start_time,
                       TO_CHAR(end_time, 'HH24:MI:SS') AS end_time,
                       semester_code, week_parity
                FROM student_personal_courses
                WHERE course_id = %s AND user_id = %s
                """,
                (course_id, current_user["user_id"])
            )
            course = cur.fetchone()
            if not course:
                raise HTTPException(status_code=404, detail="找不到該筆個人排課資料")

            if "course_name" in fields:
                fields["course_name"] = str(fields["course_name"] or "").strip()
                if not fields["course_name"]:
                    raise HTTPException(status_code=400, detail="請輸入課程名稱")

            day_of_week = fields.get("day_of_week", course["day_of_week"])
            start_time = fields.get("start_time", course["start_time"])
            end_time = fields.get("end_time", course["end_time"])
            if not isinstance(day_of_week, int) or not 1 <= day_of_week <= 7:
                raise HTTPException(status_code=400, detail="星期必須介於 1 到 7 之間")
            validate_course_time_range(start_time, end_time)

            if "semester_code" in fields or "week_parity" in fields:
                semester_code, start_date, end_date, week_parity = resolve_semester_and_parity(
                    fields.get("semester_code", course["semester_code"]),
                    fields.get("week_parity", course["week_parity"])
                )
                fields["semester_code"] = semester_code
                fields["start_date"] = start_date
                fields["end_date"] = end_date
                fields["week_parity"] = week_parity

            set_clauses = [f"{col} = %s" for col in fields.keys()]
            values = list(fields.values()) + [course_id, current_user["user_id"]]
            cur.execute(
                f"""
                UPDATE student_personal_courses
                SET {', '.join(set_clauses)}
                WHERE course_id = %s AND user_id = %s
                """,
                values
            )
            conn.commit()

    return {"message": "個人排課更新成功", "course_id": course_id}


@router.delete("/student-courses/{course_id}")
def delete_student_personal_course(
    course_id: int,
    current_user: dict = Depends(require_student_user)
):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            ensure_student_personal_courses_table(cur)
            cur.execute(
                "DELETE FROM student_personal_courses WHERE course_id = %s AND user_id = %s RETURNING course_id",
                (course_id, current_user["user_id"])
            )
            deleted = cur.fetchone()
            conn.commit()

    if not deleted:
        raise HTTPException(status_code=404, detail="找不到該筆個人排課資料")
    return {"message": "個人排課刪除成功"}