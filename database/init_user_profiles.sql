-- V3 Memory Architecture: user_profiles table
-- Core user profile for Layer 1 fixed injection
-- Stored in MySQL, cached in Redis (24h TTL)

DROP TABLE IF EXISTS user_profiles;

CREATE TABLE user_profiles (
    user_id VARCHAR(32) PRIMARY KEY COMMENT '用户ID，与users表关联',
    district VARCHAR(64) DEFAULT '' COMMENT '所在行政区',
    age_group VARCHAR(16) DEFAULT '' COMMENT '年龄层: 青年/中年/老年',
    prefer_channel VARCHAR(32) DEFAULT '' COMMENT '偏好办理渠道: 线上/线下',
    need_simple_explain TINYINT DEFAULT 0 COMMENT '是否需要通俗解释 0=否 1=是',
    history_matters TEXT COMMENT '历史办件摘要 JSON: [{matter_name, event_type, timestamp}]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_district (district),
    INDEX idx_age_group (age_group)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户核心画像表 - V3记忆架构Layer1';

-- Insert sample profiles for existing test users
INSERT INTO user_profiles (user_id, district, age_group, prefer_channel, need_simple_explain) VALUES
('user_1001', '吴江区', '青年', '线上', 0),
('user_1002', '工业园区', '中年', '线上', 0),
('user_1003', '姑苏区', '老年', '线下', 1),
('user_1004', '吴中区', '青年', '线上', 0),
('user_1005', '相城区', '中年', '线上', 0);
