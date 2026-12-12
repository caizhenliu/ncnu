-- ==========================================
-- 模組一：還沒有自己 360° 實景的教室，先套用管院教室的手機全景照片
-- 圖片：static/pano/classroom_pano.jpg（手機全景模式拍攝，水平約 305°、垂直約 72°）
-- 網址後的 #haov=305 告訴頁面照片的水平角度（沒拍滿一圈，左右轉到邊緣為止）
-- 只更新「沒有實景」或「仍是先前影片拼接版」的教室，其他教室不受影響；可以重複執行
-- 之後拍到各教室自己的實景，管理員可在「修改」中替換
-- ==========================================
UPDATE rooms
SET panorama_url = '/static/pano/classroom_pano.jpg#haov=305', updated_at = CURRENT_TIMESTAMP
WHERE panorama_url IS NULL OR panorama_url = '' OR panorama_url = '/static/pano/classroom_360.jpg';
