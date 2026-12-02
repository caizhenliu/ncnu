-- 移除預設教師測試帳號；依 schema 設定，也會連帶移除其課程與借用資料。
DELETE FROM users
WHERE username IN ('prof_wang', 'prof_lin')
  AND role = 'teacher';
