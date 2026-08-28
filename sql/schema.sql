-- Game Library MySQL 初始化脚本
-- 用途：创建数据库与四张核心表（可重复执行）
-- 用法：mysql -u root -p --default-character-set=utf8mb4 < sql/schema.sql

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS `game_library`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `game_library`;

-- ---------------------------------------------------------------------------
-- 【game_repo】公共游戏档案信息表
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `game_repo` (
  `id` INT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `source` VARCHAR(50) NOT NULL DEFAULT 'MANUAL' COMMENT '数据来源（IGDB / STEAM / RAWG / PSN / XBOX / NINTENDO / EPIC / MANUAL）',
  `source_id` VARCHAR(255) DEFAULT NULL COMMENT '数据来源ID（在 source 内唯一，如 IGDB ID、Steam AppID）',
  `title` VARCHAR(255) NOT NULL COMMENT '游戏中文名称 / 显示标题',
  `original_title` VARCHAR(255) DEFAULT NULL COMMENT '游戏英文名称 / 原名',
  `age_rating` VARCHAR(50) DEFAULT NULL COMMENT '游戏分级（如：ESRB M / PEGI 18 / 全年龄）',
  `release_date` DATE DEFAULT NULL COMMENT '发售日期',
  `official_price` VARCHAR(100) DEFAULT NULL COMMENT '官方发售指导价格（如：$69.99 / ¥298.00）',
  `genres` TEXT DEFAULT NULL COMMENT '游戏类型 JSON 数组或逗号分隔标签',
  `critic_rating` DOUBLE DEFAULT NULL COMMENT 'MC评分 / 媒体综合评分（0-100）',
  `summary` TEXT DEFAULT NULL COMMENT '游戏剧情介绍与世界观',
  `developer` VARCHAR(150) DEFAULT NULL COMMENT '游戏制作厂商',
  `publisher` VARCHAR(150) DEFAULT NULL COMMENT '游戏发行厂商',
  `director` VARCHAR(150) DEFAULT NULL COMMENT '制作人 / 游戏总监',
  `protagonist` VARCHAR(150) DEFAULT NULL COMMENT '核心主角 / 领衔人物',
  `franchise` VARCHAR(150) DEFAULT NULL COMMENT '所属系列 / 宇宙',
  `story_duration` VARCHAR(50) DEFAULT NULL COMMENT '主线时长（如：约 35 小时）',
  `completion_duration` VARCHAR(50) DEFAULT NULL COMMENT '白金/全收集时长（如：约 80 小时）',
  `cover_url` VARCHAR(500) DEFAULT NULL COMMENT '竖版海报封面 URL',
  `cover_local_path` VARCHAR(500) DEFAULT NULL COMMENT '本地缓存封面相对路径',
  `banner_url` VARCHAR(500) DEFAULT NULL COMMENT '16:9 全景横幅网络 URL',
  `banner_local_path` VARCHAR(500) DEFAULT NULL COMMENT '本地缓存横幅相对路径',
  `screenshots` TEXT DEFAULT NULL COMMENT '4K 剧照 JSON 列表',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记（0-未删除 1-已删除）',
  PRIMARY KEY (`id`),
  KEY `ix_game_repo_source` (`source`),
  KEY `ix_game_repo_source_id` (`source_id`),
  KEY `ix_game_repo_title` (`title`),
  KEY `ix_game_repo_is_deleted` (`is_deleted`),
  KEY `ix_game_repo_title_is_deleted` (`title`, `is_deleted`),
  KEY `ix_game_repo_is_deleted_id` (`is_deleted`, `id`),
  UNIQUE KEY `uq_game_repo_source_source_id` (`source`, `source_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='公共游戏档案信息表';

-- ---------------------------------------------------------------------------
-- 【game_user_repo】用户的游戏藏品与游玩记录表
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `game_user_repo` (
  `id` INT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `game_repo_id` INT NOT NULL COMMENT '关联公共游戏档案 ID（game_repo.id）',
  `platform` VARCHAR(50) NOT NULL DEFAULT 'PlayStation 5' COMMENT '所属平台',
  `region` VARCHAR(50) NOT NULL DEFAULT '港区' COMMENT '发行区服',
  `purchase_date` DATE DEFAULT NULL COMMENT '入手日期',
  `media_type` VARCHAR(50) NOT NULL DEFAULT '实体光盘' COMMENT '介质版本',
  `purchase_platform` VARCHAR(100) DEFAULT NULL COMMENT '入手渠道',
  `reference_price` DOUBLE NOT NULL DEFAULT 0 COMMENT '参考价格（由同步源或人工维护，不代表实际支付金额）',
  `purchase_currency` VARCHAR(10) NOT NULL DEFAULT 'CNY' COMMENT '币种',
  `status` VARCHAR(30) NOT NULL DEFAULT 'unplayed' COMMENT '游玩状态（unplayed未开始, playing游玩中, completed已通关, platinum已白金, abandoned已弃坑, sold已出售）',
  `play_hours` DOUBLE DEFAULT 0 COMMENT '游玩时长（小时）',
  `storage_box` VARCHAR(100) DEFAULT NULL COMMENT '实体卡收纳盒位',
  `notes` TEXT DEFAULT NULL COMMENT '评语 / 备忘录',
  `entry_type` VARCHAR(30) NOT NULL DEFAULT 'manual' COMMENT '入库方式（manual: 手动录入, sync: 平台自动同步）',
  `sync_external_id` VARCHAR(255) DEFAULT NULL COMMENT '同步平台返回的稳定外部 ID（对账专用，不可借用公共主档来源 ID 或标题）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记（0-未删除 1-已删除）',
  PRIMARY KEY (`id`),
  KEY `ix_game_user_repo_game_repo_id` (`game_repo_id`),
  KEY `ix_game_user_repo_game_repo_id_is_deleted` (`game_repo_id`, `is_deleted`),
  KEY `ix_game_user_repo_platform` (`platform`),
  KEY `ix_game_user_repo_status` (`status`),
  KEY `ix_game_user_repo_entry_type` (`entry_type`),
  KEY `ix_game_user_repo_sync_external_id` (`sync_external_id`),
  KEY `ix_game_user_repo_is_deleted` (`is_deleted`),
  KEY `ix_game_user_repo_platform_sync_external_id` (`platform`, `sync_external_id`),
  UNIQUE KEY `uq_game_user_repo_sync_identity` (`platform`, `sync_external_id`, `entry_type`),
  CONSTRAINT `fk_game_user_repo_game_repo_id`
    FOREIGN KEY (`game_repo_id`) REFERENCES `game_repo` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户的游戏藏品与游玩记录表';

-- ---------------------------------------------------------------------------
-- 【game_hardware】公共硬件设备档案信息表
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `game_hardware` (
  `id` INT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `source` VARCHAR(50) NOT NULL DEFAULT 'MANUAL' COMMENT '硬件来源（MANUAL / RAWG / OFFICIAL）',
  `source_id` VARCHAR(255) DEFAULT NULL COMMENT '硬件来源ID（唯一值）',
  `name` VARCHAR(255) NOT NULL COMMENT '硬件中文名称（如：PlayStation 5 Pro）',
  `original_name` VARCHAR(255) DEFAULT NULL COMMENT '硬件英文名称 / 官方原名（如：Sony PlayStation 5 Pro Console）',
  `category` VARCHAR(50) NOT NULL DEFAULT '游戏主机' COMMENT '硬件分类（游戏主机, PC/掌机, 手柄, 键鼠, 其他）',
  `model_version` VARCHAR(100) DEFAULT NULL COMMENT '硬件型号（如：CFI-7000B, 2TB 光驱版）',
  `color` VARCHAR(50) DEFAULT NULL COMMENT '外观颜色（如：极光白, 午夜黑）',
  `brand` VARCHAR(100) NOT NULL DEFAULT 'Sony' COMMENT '品牌厂商（如：Sony, Nintendo, Microsoft, Razer, 8BitDo）',
  `release_date` DATE DEFAULT NULL COMMENT '官方发售日期',
  `official_price` VARCHAR(100) DEFAULT NULL COMMENT '官方发售价格（如：$699.99 / 5,780 HKD）',
  `specs` VARCHAR(255) DEFAULT NULL COMMENT '核心特性与规格（如：2TB SSD / PSSR超分 / Wi-Fi 7）',
  `summary` TEXT DEFAULT NULL COMMENT '硬件简介与亮点',
  `cover_url` VARCHAR(500) DEFAULT NULL COMMENT '封面 URL',
  `cover_local_path` VARCHAR(500) DEFAULT NULL COMMENT '本地缓存封面相对路径',
  `banner_url` VARCHAR(500) DEFAULT NULL COMMENT '宽屏网络 URL',
  `banner_local_path` VARCHAR(500) DEFAULT NULL COMMENT '本地缓存宽屏相对路径',
  `photos` TEXT DEFAULT NULL COMMENT '实物高清 JSON 图集',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记（0-未删除 1-已删除）',
  PRIMARY KEY (`id`),
  KEY `ix_game_hardware_source` (`source`),
  UNIQUE KEY `ix_game_hardware_source_id` (`source_id`),
  KEY `ix_game_hardware_name` (`name`),
  KEY `ix_game_hardware_category` (`category`),
  KEY `ix_game_hardware_brand` (`brand`),
  KEY `ix_game_hardware_is_deleted` (`is_deleted`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='公共硬件设备档案信息表';

-- ---------------------------------------------------------------------------
-- 【game_user_hardware】用户拥有的硬件资产与设备表
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `game_user_hardware` (
  `id` INT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `game_hardware_id` INT NOT NULL COMMENT '关联公共硬件档案 ID（game_hardware.id）',
  `purchase_platform` VARCHAR(100) NOT NULL DEFAULT '京东自营' COMMENT '入手渠道',
  `purchase_price` DOUBLE NOT NULL DEFAULT 0 COMMENT '入手价格',
  `purchase_currency` VARCHAR(10) NOT NULL DEFAULT 'CNY' COMMENT '货币单位',
  `purchase_date` DATE DEFAULT NULL COMMENT '入手日期',
  `condition` VARCHAR(50) NOT NULL DEFAULT '全新未拆' COMMENT '成色（全新未拆, 99新/仅拆封, 95新, 等）',
  `serial_number` VARCHAR(100) DEFAULT NULL COMMENT '序列号 / SN 码',
  `status` VARCHAR(50) NOT NULL DEFAULT 'active' COMMENT '状态（active主力在用, idle闲置吃灰, collected收藏封箱, sold已出售）',
  `storage_location` VARCHAR(100) DEFAULT NULL COMMENT '摆放/收纳位置',
  `notes` TEXT DEFAULT NULL COMMENT '体验评语 / 保修备忘',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` INT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记（0-未删除 1-已删除）',
  PRIMARY KEY (`id`),
  KEY `ix_game_user_hardware_game_hardware_id` (`game_hardware_id`),
  KEY `ix_game_user_hardware_status` (`status`),
  KEY `ix_game_user_hardware_is_deleted` (`is_deleted`),
  CONSTRAINT `fk_game_user_hardware_hardware_id`
    FOREIGN KEY (`game_hardware_id`) REFERENCES `game_hardware` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户拥有的硬件资产与设备表';

-- ---------------------------------------------------------------------------
-- 增量索引（已有库升级时执行；索引已存在则跳过对应语句）
-- 用途：加速详情页同标题关联、列表默认排序、游戏批量软删
-- ---------------------------------------------------------------------------
-- ALTER TABLE `game_repo`
--   ADD INDEX `ix_game_repo_title_is_deleted` (`title`, `is_deleted`),
--   ADD INDEX `ix_game_repo_is_deleted_id` (`is_deleted`, `id`);
--
-- ALTER TABLE `game_user_repo`
--   ADD INDEX `ix_game_user_repo_game_repo_id_is_deleted` (`game_repo_id`, `is_deleted`);
