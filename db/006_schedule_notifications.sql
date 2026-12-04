CREATE TABLE IF NOT EXISTS schedule_notifications (
    notification_id SERIAL PRIMARY KEY,
    teacher_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    course_id INT NOT NULL,
    course_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    read_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_schedule_notifications_teacher_created
    ON schedule_notifications (teacher_id, created_at DESC);
