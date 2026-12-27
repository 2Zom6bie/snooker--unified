-- =====================================================================
-- 斯诺克数据可视化与智能赛事分析系统  ——  MySQL 8.0 Schema
-- 数据库：snooker
-- 说明：按《系统开发设计方案》第四节实体关系建模；奖金统一保留原币种
--       原始值 + 折算英镑(GDP)双列，消除美元/英镑/欧元歧义。
-- =====================================================================

CREATE DATABASE IF NOT EXISTS snooker
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;
USE snooker;

-- ------------------------- 球员 -------------------------
CREATE TABLE IF NOT EXISTS player (
  player_id           BIGINT       PRIMARY KEY,
  name_en            VARCHAR(128) NOT NULL,
  name_cn            VARCHAR(128),
  nationality        VARCHAR(64),
  born_year          INT,
  century_breaks      INT          DEFAULT 0,
  ranking_titles      INT          DEFAULT 0,   -- 排名赛冠军数
  triple_crown_titles INT          DEFAULT 0,   -- 三大赛(世锦赛/英锦赛/大师赛)冠军数
  profile_summary     TEXT,
  created_at          DATETIME     DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_player_name_en (name_en)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 赛事 -------------------------
CREATE TABLE IF NOT EXISTS event (
  event_id   BIGINT       PRIMARY KEY,
  name       VARCHAR(128) NOT NULL,
  type       VARCHAR(32),                -- 排名赛 / 邀请赛
  level      VARCHAR(32),                -- 三大赛 / 排名赛 / 邀请赛
  description VARCHAR(255),
  UNIQUE KEY uk_event_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 届次 -------------------------
CREATE TABLE IF NOT EXISTS edition (
  edition_id    BIGINT       PRIMARY KEY,
  event_id      BIGINT       NOT NULL,
  year          INT          NOT NULL,
  venue         VARCHAR(128),
  prize_fund    DECIMAL(14,2),           -- 原币种奖金
  currency      VARCHAR(8)   DEFAULT 'GBP',
  prize_fund_gbp DECIMAL(14,2),          -- 折算英镑(统一口径)
  FOREIGN KEY fk_edition_event (event_id) REFERENCES event(event_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 对阵 -------------------------
CREATE TABLE IF NOT EXISTS matches (
  match_id    BIGINT       PRIMARY KEY,
  edition_id  BIGINT       NOT NULL,
  round       VARCHAR(32),              -- Final / SF / QF / R16 / R32 / R64 / R128
  player1_id  BIGINT,
  player2_id  BIGINT,
  winner_id   BIGINT,
  score       VARCHAR(32),              -- 如 18-13
  match_date  DATE,
  FOREIGN KEY fk_match_edition (edition_id) REFERENCES edition(edition_id),
  FOREIGN KEY fk_match_p1 (player1_id) REFERENCES player(player_id),
  FOREIGN KEY fk_match_p2 (player2_id) REFERENCES player(player_id),
  INDEX idx_match_edition_round (edition_id, round),
  INDEX idx_match_players (player1_id, player2_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 排名记录 -------------------------
CREATE TABLE IF NOT EXISTS ranking_record (
  record_id  BIGINT       PRIMARY KEY,
  player_id  BIGINT       NOT NULL,
  season     VARCHAR(16),              -- 如 2023/2024
  rank_pos   INT,
  points     INT,
  FOREIGN KEY fk_rank_player (player_id) REFERENCES player(player_id),
  INDEX idx_rank_player (player_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 生涯事件 -------------------------
CREATE TABLE IF NOT EXISTS career_event (
  career_id   BIGINT       PRIMARY KEY,
  player_id   BIGINT       NOT NULL,
  year        INT,
  type        VARCHAR(32),             -- 夺冠 / 排名新高 / 破百里程碑 / 三大赛
  title       VARCHAR(128),
  description VARCHAR(255),
  FOREIGN KEY fk_career_player (player_id) REFERENCES player(player_id),
  INDEX idx_career_player (player_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 资讯 -------------------------
CREATE TABLE IF NOT EXISTS news (
  news_id      BIGINT       PRIMARY KEY AUTO_INCREMENT,
  title        VARCHAR(255) NOT NULL,
  source       VARCHAR(64),
  url          VARCHAR(512),
  content      TEXT,
  summary      TEXT,                   -- 大模型生成摘要
  tags         VARCHAR(255),           -- 逗号分隔标签
  publish_time DATETIME,
  created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 预测记录 -------------------------
CREATE TABLE IF NOT EXISTS prediction (
  prediction_id BIGINT       PRIMARY KEY AUTO_INCREMENT,
  player_a      VARCHAR(128) NOT NULL,
  player_b      VARCHAR(128) NOT NULL,
  event_context VARCHAR(128),
  win_rate_a    DECIMAL(5,2),
  factors       TEXT,                   -- JSON: 胜负因子
  highlights    TEXT,                   -- 看点文案
  model         VARCHAR(64),
  created_at    DATETIME     DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 角色 / 用户 -------------------------
CREATE TABLE IF NOT EXISTS role (
  role_id     BIGINT       PRIMARY KEY,
  name        VARCHAR(32)  NOT NULL,    -- ADMIN / ANALYST / FAN
  permissions VARCHAR(255),
  UNIQUE KEY uk_role_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS user (
  user_id    BIGINT       PRIMARY KEY AUTO_INCREMENT,
  username   VARCHAR(64)  NOT NULL,
  password   VARCHAR(128) NOT NULL,     -- BCrypt 哈希
  email      VARCHAR(128),
  role_id    BIGINT       NOT NULL DEFAULT 2,
  created_at DATETIME     DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_user_username (username),
  FOREIGN KEY fk_user_role (role_id) REFERENCES role(role_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 交手汇总(由 match 聚合) -------------------------
CREATE TABLE IF NOT EXISTS head_to_head (
  h2h_id       BIGINT       PRIMARY KEY AUTO_INCREMENT,
  player_a_id  BIGINT       NOT NULL,
  player_b_id  BIGINT       NOT NULL,
  matches      INT          DEFAULT 0,
  wins_a       INT          DEFAULT 0,
  wins_b       INT          DEFAULT 0,
  last_event   VARCHAR(128),
  updated_at   DATETIME     DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_h2h_pair (player_a_id, player_b_id),
  FOREIGN KEY fk_h2h_a (player_a_id) REFERENCES player(player_id),
  FOREIGN KEY fk_h2h_b (player_b_id) REFERENCES player(player_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------- 实体对齐字典(球员名归一) -------------------------
CREATE TABLE IF NOT EXISTS player_alias (
  alias_id   BIGINT       PRIMARY KEY AUTO_INCREMENT,
  player_id  BIGINT       NOT NULL,
  alias      VARCHAR(128) NOT NULL,     -- CueTracker / 国内站 / 中文 等不同写法
  source     VARCHAR(64),
  UNIQUE KEY uk_alias (alias),
  FOREIGN KEY fk_alias_player (player_id) REFERENCES player(player_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
