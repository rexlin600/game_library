-- Game Library MySQL 初始化脚本
-- 由 backup.sh 根据当前数据库自动生成（可重复执行）
-- 生成时间: 2026-09-03 11:02:32
-- 数据库: game_library
-- 用法：mysql -u root -p --default-character-set=utf8mb4 < sql/schema.sql

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS `game_library`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `game_library`;

--
-- ------------------------------------------------------

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `game_guide_item`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE IF NOT EXISTS `game_guide_item` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `game_repo_id` int(11) NOT NULL,
  `item_type` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `category` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `source` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `source_id` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `title` varchar(500) COLLATE utf8mb4_unicode_ci NOT NULL,
  `author` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `canonical_url` varchar(800) COLLATE utf8mb4_unicode_ci NOT NULL,
  `cover_url` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `cover_local_path` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `duration_sec` int(11) DEFAULT NULL,
  `play_count` bigint(20) NOT NULL,
  `like_count` bigint(20) NOT NULL,
  `share_count` bigint(20) NOT NULL,
  `favorite_count` bigint(20) NOT NULL,
  `is_pinned` int(11) NOT NULL,
  `is_hidden` int(11) NOT NULL,
  `origin` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `fetched_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  `is_deleted` int(11) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_game_guide_item_source` (`game_repo_id`,`source`,`source_id`),
  KEY `ix_game_guide_item_game_repo_id` (`game_repo_id`),
  KEY `ix_game_guide_item_list` (`game_repo_id`,`item_type`,`is_hidden`,`is_deleted`),
  CONSTRAINT `game_guide_item_ibfk_1` FOREIGN KEY (`game_repo_id`) REFERENCES `game_repo` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=38 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `game_hardware`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE IF NOT EXISTS `game_hardware` (
  `id` int(11) NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `source` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'MANUAL' COMMENT '硬件来源（MANUAL / RAWG / OFFICIAL）',
  `source_id` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '硬件来源ID（唯一值）',
  `name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL COMMENT '硬件中文名称（如：PlayStation 5 Pro）',
  `original_name` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '硬件英文名称 / 官方原名（如：Sony PlayStation 5 Pro Console）',
  `category` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '游戏主机' COMMENT '硬件分类（游戏主机, PC/掌机, 手柄, 键鼠, 其他）',
  `model_version` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '硬件型号（如：CFI-7000B, 2TB 光驱版）',
  `color` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '外观颜色（如：极光白, 午夜黑）',
  `brand` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'Sony' COMMENT '品牌厂商（如：Sony, Nintendo, Microsoft, Razer, 8BitDo）',
  `release_date` date DEFAULT NULL COMMENT '官方发售日期',
  `official_price` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '官方发售价格（如：$699.99 / 5,780 HKD）',
  `specs` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '核心特性与规格（如：2TB SSD / PSSR超分 / Wi-Fi 7）',
  `summary` text COLLATE utf8mb4_unicode_ci COMMENT '硬件简介与亮点',
  `cover_url` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '封面 URL',
  `cover_local_path` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '本地缓存封面相对路径',
  `banner_url` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '宽屏网络 URL',
  `banner_local_path` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '本地缓存宽屏相对路径',
  `photos` text COLLATE utf8mb4_unicode_ci COMMENT '实物高清 JSON 图集',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` int(11) NOT NULL DEFAULT '0' COMMENT '逻辑删除标记（0-未删除 1-已删除）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_game_hardware_source_id` (`source_id`),
  KEY `ix_game_hardware_source` (`source`),
  KEY `ix_game_hardware_name` (`name`),
  KEY `ix_game_hardware_category` (`category`),
  KEY `ix_game_hardware_brand` (`brand`),
  KEY `ix_game_hardware_is_deleted` (`is_deleted`)
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='公共硬件设备档案信息表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `game_repo`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE IF NOT EXISTS `game_repo` (
  `id` int(11) NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `source` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'MANUAL' COMMENT '数据来源（IGDB / STEAM / RAWG / PSN / XBOX / NINTENDO / EPIC / MANUAL）',
  `source_id` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '数据来源ID（在 source 内唯一，如 IGDB ID、Steam AppID）',
  `title` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL COMMENT '游戏中文名称 / 显示标题',
  `original_title` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '游戏英文名称 / 原名',
  `age_rating` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '游戏分级（如：ESRB M / PEGI 18 / 全年龄）',
  `release_date` date DEFAULT NULL COMMENT '发售日期',
  `official_price` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '官方发售指导价格（如：$69.99 / ¥298.00）',
  `genres` text COLLATE utf8mb4_unicode_ci COMMENT '游戏类型 JSON 数组或逗号分隔标签',
  `critic_rating` double DEFAULT NULL COMMENT 'MC评分 / 媒体综合评分（0-100）',
  `summary` text COLLATE utf8mb4_unicode_ci COMMENT '游戏剧情介绍与世界观',
  `developer` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '游戏制作厂商',
  `publisher` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '游戏发行厂商',
  `director` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '制作人 / 游戏总监',
  `protagonist` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '核心主角 / 领衔人物',
  `franchise` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '所属系列 / 宇宙',
  `story_duration` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '主线时长（如：约 35 小时）',
  `completion_duration` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '白金/全收集时长（如：约 80 小时）',
  `cover_url` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '竖版海报封面 URL',
  `cover_local_path` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '本地缓存封面相对路径',
  `banner_url` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '16:9 全景横幅网络 URL',
  `banner_local_path` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '本地缓存横幅相对路径',
  `screenshots` text COLLATE utf8mb4_unicode_ci COMMENT '4K 剧照 JSON 列表',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` int(11) NOT NULL DEFAULT '0' COMMENT '逻辑删除标记（0-未删除 1-已删除）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_game_repo_source_source_id` (`source`,`source_id`),
  KEY `ix_game_repo_source` (`source`),
  KEY `ix_game_repo_source_id` (`source_id`),
  KEY `ix_game_repo_title` (`title`),
  KEY `ix_game_repo_is_deleted` (`is_deleted`),
  KEY `ix_game_repo_title_is_deleted` (`title`,`is_deleted`),
  KEY `ix_game_repo_is_deleted_id` (`is_deleted`,`id`)
) ENGINE=InnoDB AUTO_INCREMENT=714 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='公共游戏档案信息表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `game_user_hardware`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE IF NOT EXISTS `game_user_hardware` (
  `id` int(11) NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `game_hardware_id` int(11) NOT NULL COMMENT '关联公共硬件档案 ID（game_hardware.id）',
  `purchase_platform` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '京东自营' COMMENT '入手渠道',
  `purchase_price` double NOT NULL DEFAULT '0' COMMENT '入手价格',
  `purchase_currency` varchar(10) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'CNY' COMMENT '货币单位',
  `purchase_date` date DEFAULT NULL COMMENT '入手日期',
  `condition` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '全新未拆' COMMENT '成色（全新未拆, 99新/仅拆封, 95新, 等）',
  `serial_number` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '序列号 / SN 码',
  `status` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'active' COMMENT '状态（active主力在用, idle闲置吃灰, collected收藏封箱, sold已出售）',
  `storage_location` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '摆放/收纳位置',
  `notes` text COLLATE utf8mb4_unicode_ci COMMENT '体验评语 / 保修备忘',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` int(11) NOT NULL DEFAULT '0' COMMENT '逻辑删除标记（0-未删除 1-已删除）',
  PRIMARY KEY (`id`),
  KEY `ix_game_user_hardware_game_hardware_id` (`game_hardware_id`),
  KEY `ix_game_user_hardware_status` (`status`),
  KEY `ix_game_user_hardware_is_deleted` (`is_deleted`),
  CONSTRAINT `fk_game_user_hardware_hardware_id` FOREIGN KEY (`game_hardware_id`) REFERENCES `game_hardware` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户拥有的硬件资产与设备表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `game_user_repo`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE IF NOT EXISTS `game_user_repo` (
  `id` int(11) NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `game_repo_id` int(11) NOT NULL COMMENT '关联公共游戏档案 ID（game_repo.id）',
  `platform` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'PlayStation 5' COMMENT '所属平台',
  `region` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '港区' COMMENT '发行区服',
  `purchase_date` date DEFAULT NULL COMMENT '入手日期',
  `media_type` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '实体光盘' COMMENT '介质版本',
  `purchase_platform` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '入手渠道',
  `reference_price` double NOT NULL DEFAULT '0' COMMENT '参考价格（由同步源或人工维护，不代表实际支付金额）',
  `purchase_currency` varchar(10) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'CNY' COMMENT '币种',
  `status` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'unplayed' COMMENT '游玩状态（unplayed未开始, playing游玩中, completed已通关, platinum已白金, abandoned已弃坑, sold已出售）',
  `play_hours` double DEFAULT '0' COMMENT '游玩时长（小时）',
  `storage_box` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '实体卡收纳盒位',
  `notes` text COLLATE utf8mb4_unicode_ci COMMENT '评语 / 备忘录',
  `entry_type` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'manual' COMMENT '入库方式（manual: 手动录入, sync: 平台自动同步）',
  `sync_external_id` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL COMMENT '同步平台返回的稳定外部 ID（对账专用，不可借用公共主档来源 ID 或标题）',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` int(11) NOT NULL DEFAULT '0' COMMENT '逻辑删除标记（0-未删除 1-已删除）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_game_user_repo_sync_identity` (`platform`,`sync_external_id`,`entry_type`),
  KEY `ix_game_user_repo_game_repo_id` (`game_repo_id`),
  KEY `ix_game_user_repo_platform` (`platform`),
  KEY `ix_game_user_repo_status` (`status`),
  KEY `ix_game_user_repo_entry_type` (`entry_type`),
  KEY `ix_game_user_repo_sync_external_id` (`sync_external_id`),
  KEY `ix_game_user_repo_is_deleted` (`is_deleted`),
  KEY `ix_game_user_repo_platform_sync_external_id` (`platform`,`sync_external_id`),
  KEY `ix_game_user_repo_game_repo_id_is_deleted` (`game_repo_id`,`is_deleted`),
  CONSTRAINT `fk_game_user_repo_game_repo_id` FOREIGN KEY (`game_repo_id`) REFERENCES `game_repo` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=716 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户的游戏藏品与游玩记录表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping routines for database 'game_library'
--
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

