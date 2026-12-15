/*
 Navicat Premium Data Transfer

 Source Server         : 植物项目数据库
 Source Server Type    : MySQL
 Source Server Version : 90700
 Source Host           : localhost:3306
 Source Schema         : plantmate

 Target Server Type    : MySQL
 Target Server Version : 90700
 File Encoding         : 65001

 Date: 22/08/2026 22:33:21
*/

CREATE DATABASE IF NOT EXISTS `plantmate`
DEFAULT CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;

USE `plantmate`;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- Table structure for admin_users
-- ----------------------------
DROP TABLE IF EXISTS `admin_users`;
CREATE TABLE `admin_users`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `username` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `password_hash` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `display_name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `role_code` varchar(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'super_admin',
  `status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'active',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `username`(`username`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of admin_users
-- ----------------------------
INSERT INTO `admin_users` VALUES (1, 'admin', '$2b$12$Z8D8//K.QxIpj/o.V028xOxFGg1vnzNgQ5qiesyVPIsB/6QNmd1kG', '超级管理员', 'super_admin', 'active');

-- ----------------------------
-- Table structure for ai_conversation_messages
-- ----------------------------
DROP TABLE IF EXISTS `ai_conversation_messages`;
CREATE TABLE `ai_conversation_messages`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `conversation_id` bigint NOT NULL,
  `role` varchar(16) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `content` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `source` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ix_ai_conversation_messages_conversation_id`(`conversation_id`) USING BTREE,
  CONSTRAINT `ai_conversation_messages_ibfk_1` FOREIGN KEY (`conversation_id`) REFERENCES `ai_conversations` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 2 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ai_conversation_messages
-- ----------------------------
INSERT INTO `ai_conversation_messages` VALUES (1, 1, 'user', '绿萝黄了怎么办', NULL, '2026-08-18 15:02:21');
INSERT INTO `ai_conversation_messages` VALUES (2, 1, 'assistant', '绿萝叶子发黄，常见原因有这几个，你可以对照检查一下：\n\n🌿 **1. 浇水过多（最常见）**  \n绿萝喜润但怕涝。如果盆土长期潮湿、排水不畅，根部易闷烂，导致黄叶（尤其老叶先黄、发软）。  \n✅ 建议：暂停浇水，用手指或竹签插入土中约3–4cm，确认干燥后再浇；确保花盆有底孔，托盘不积水。\n\n☀️ **2. 光照不当**  \n虽耐阴，但长期放在极暗处（如无窗内室），会因缺光黄叶、徒长；突然暴晒也可能灼伤发黄。  \n✅ 建议：保持「明亮散射光」——比如离东/北窗1–2米，或有遮挡的南窗边。\n\n💧 **3. 干燥或冷风刺激**  \n空调直吹、暖气旁、或空气特别干燥（尤其冬季），易致叶尖/边缘发黄干枯。  \n✅ 建议：远离出风口；可定期向周围喷雾（避开叶心），或放个加湿器。\n\n⚠️ 小提醒：  \n- 黄叶不会转绿，可轻柔剪掉（剪口靠近茎基，别伤主茎）；  \n- 暂停施肥，等新叶稳定长出再考虑薄施观叶肥；  \n- 若黄叶伴随黑斑、腐烂味或拔动时松动，可能是烂根，需脱盆检查修剪。\n\n需要我帮你判断具体是哪种情况？可以告诉我：  \n🔹 最近浇水频率和土壤手感（湿/潮/干）  \n🔹 它摆放的位置（比如“卧室衣柜旁”“办公室隔断后”）  \n🔹 黄叶是从尖端、边缘还是整片均匀变黄？是否掉落？\n\n随时帮你一起看 🌱', 'qwen', '2026-08-18 15:02:21');
INSERT INTO `ai_conversation_messages` VALUES (3, 2, 'user', '叶子黄了怎么办', NULL, '2026-08-22 16:20:41');
INSERT INTO `ai_conversation_messages` VALUES (4, 2, 'assistant', '叶片发黄常见原因：浇水过多导致烂根、光照不足、缺肥或正常老叶代谢。建议先检查盆土是否长期潮湿，调整浇水频率，并挪到光照更好的位置观察 1-2 周。', 'faq', '2026-08-22 16:20:41');

-- ----------------------------
-- Table structure for ai_conversations
-- ----------------------------
DROP TABLE IF EXISTS `ai_conversations`;
CREATE TABLE `ai_conversations`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `title` varchar(120) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ix_ai_conversations_user_id`(`user_id`) USING BTREE,
  CONSTRAINT `ai_conversations_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ai_conversations
-- ----------------------------
INSERT INTO `ai_conversations` VALUES (1, 2, '绿萝黄了怎么办', '2026-08-18 15:02:08', '2026-08-18 15:02:22');
INSERT INTO `ai_conversations` VALUES (2, 2, '叶子黄了怎么办', '2026-08-22 16:20:32', '2026-08-22 16:20:42');

-- ----------------------------
-- Table structure for audit_logs
-- ----------------------------
DROP TABLE IF EXISTS `audit_logs`;
CREATE TABLE `audit_logs`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `admin_user_id` bigint NULL DEFAULT NULL,
  `action` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `object_type` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `object_id` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `before_data` json NULL,
  `after_data` json NULL,
  `ip` varchar(45) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `request_id` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_audit_admin_time`(`admin_user_id`, `created_at`) USING BTREE,
  CONSTRAINT `fk_audit_admin` FOREIGN KEY (`admin_user_id`) REFERENCES `admin_users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of audit_logs
-- ----------------------------

-- ----------------------------
-- Table structure for care_tasks
-- ----------------------------
DROP TABLE IF EXISTS `care_tasks`;
CREATE TABLE `care_tasks`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_plant_id` bigint NOT NULL,
  `care_type` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `scheduled_at` datetime NOT NULL,
  `status` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'pending',
  `note` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `completed_at` datetime NULL DEFAULT NULL,
  `reminder_sent_at` datetime NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_tasks_plant_status_date`(`user_plant_id`, `status`, `scheduled_at`) USING BTREE,
  INDEX `idx_tasks_pending_date`(`status`, `scheduled_at`) USING BTREE,
  CONSTRAINT `fk_tasks_user_plant` FOREIGN KEY (`user_plant_id`) REFERENCES `user_plants` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 46 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of care_tasks
-- ----------------------------
INSERT INTO `care_tasks` VALUES (1, 1, 'watering', '2026-08-15 11:09:00', 'completed', '先检查表层 2cm 盆土', '2026-08-14 15:55:26', NULL);
INSERT INTO `care_tasks` VALUES (2, 2, 'follow_up', '2026-08-17 11:09:00', 'completed', '观察黄叶是否继续扩大', '2026-08-14 15:55:27', NULL);
INSERT INTO `care_tasks` VALUES (3, 1, 'fertilizing', '2026-08-12 11:09:00', 'completed', '生长期薄肥', NULL, NULL);
INSERT INTO `care_tasks` VALUES (4, 3, 'watering', '2026-08-26 09:00:00', 'completed', NULL, '2026-08-15 14:17:23', NULL);
INSERT INTO `care_tasks` VALUES (5, 3, 'watering', '2026-09-06 09:00:00', 'completed', NULL, '2026-08-15 14:24:03', NULL);
INSERT INTO `care_tasks` VALUES (6, 4, 'watering', '2026-08-26 09:00:00', 'skipped', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (7, 4, 'watering', '2026-09-06 09:00:00', 'completed', NULL, '2026-08-15 14:24:04', NULL);
INSERT INTO `care_tasks` VALUES (8, 5, 'watering', '2026-08-26 09:00:00', 'skipped', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (9, 5, 'watering', '2026-09-06 09:00:00', 'skipped', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (10, 6, 'watering', '2026-08-26 09:00:00', 'cancelled', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (11, 6, 'watering', '2026-09-06 09:00:00', 'cancelled', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (12, 7, 'watering', '2026-09-03 09:00:00', 'cancelled', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (13, 8, 'watering', '2026-08-24 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (14, 8, 'watering', '2026-09-02 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (15, 8, 'watering', '2026-09-11 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (16, 9, 'setup', '2026-08-15 09:00:00', 'completed', '刚添加了铁线蕨，看看摆放位置的光照和通风是否合适', '2026-08-15 17:12:03', NULL);
INSERT INTO `care_tasks` VALUES (17, 9, 'watering', '2026-08-18 09:00:00', 'completed', NULL, '2026-08-18 14:36:22', NULL);
INSERT INTO `care_tasks` VALUES (18, 9, 'watering', '2026-08-21 09:00:00', 'completed', NULL, '2026-08-22 16:20:08', NULL);
INSERT INTO `care_tasks` VALUES (19, 9, 'watering', '2026-08-24 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (20, 9, 'watering', '2026-08-27 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (21, 9, 'watering', '2026-08-30 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (22, 9, 'watering', '2026-09-02 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (23, 9, 'watering', '2026-09-05 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (24, 9, 'watering', '2026-09-08 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (25, 9, 'watering', '2026-09-11 09:00:00', 'pending', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (26, 10, 'setup', '2026-08-16 09:00:00', 'cancelled', '刚添加了阳台的虎皮兰，记得按它的实际习性判断养护节奏', NULL, NULL);
INSERT INTO `care_tasks` VALUES (27, 10, 'watering', '2026-08-26 09:00:00', 'cancelled', '暂无标准浇水周期，建议按盆土干湿手动判断', NULL, NULL);
INSERT INTO `care_tasks` VALUES (28, 10, 'watering', '2026-09-05 09:00:00', 'cancelled', '暂无标准浇水周期，建议按盆土干湿手动判断', NULL, NULL);
INSERT INTO `care_tasks` VALUES (30, 11, 'watering', '2026-09-04 09:00:00', 'cancelled', NULL, NULL, NULL);
INSERT INTO `care_tasks` VALUES (31, 11, 'watering', '2026-08-26 09:00:00', 'cancelled', '个性化计划：每 10 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (32, 11, 'watering', '2026-09-05 09:00:00', 'cancelled', '个性化计划：每 10 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (33, 11, 'watering', '2026-09-15 09:00:00', 'cancelled', '个性化计划：每 10 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (34, 11, 'watering', '2026-09-25 09:00:00', 'cancelled', '个性化计划：每 10 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (35, 11, 'fertilizing', '2026-10-15 09:00:00', 'cancelled', '个性化计划：每 60 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (36, 11, 'fertilizing', '2026-12-14 09:00:00', 'cancelled', '个性化计划：每 60 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (37, 11, 'fertilizing', '2027-02-12 09:00:00', 'cancelled', '个性化计划：每 60 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (38, 11, 'fertilizing', '2027-04-13 09:00:00', 'cancelled', '个性化计划：每 60 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (39, 11, 'pruning', '2026-09-15 09:00:00', 'cancelled', '个性化计划：每 30 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (40, 11, 'pruning', '2026-10-15 09:00:00', 'cancelled', '个性化计划：每 30 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (41, 11, 'pruning', '2026-11-14 09:00:00', 'cancelled', '个性化计划：每 30 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (42, 11, 'pruning', '2026-12-14 09:00:00', 'cancelled', '个性化计划：每 30 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (43, 11, 'repotting', '2027-02-12 09:00:00', 'cancelled', '个性化计划：每 180 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (44, 11, 'repotting', '2027-08-11 09:00:00', 'cancelled', '个性化计划：每 180 天进行一次', NULL, NULL);
INSERT INTO `care_tasks` VALUES (45, 11, 'setup', '2026-08-16 09:00:00', 'completed', '刚添加了虎尾兰，看看摆放位置的光照和通风是否合适', '2026-08-16 16:02:04', NULL);

-- ----------------------------
-- Table structure for diagnosis_jobs
-- ----------------------------
DROP TABLE IF EXISTS `diagnosis_jobs`;
CREATE TABLE `diagnosis_jobs`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `user_plant_id` bigint NOT NULL,
  `status` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `symptoms` json NOT NULL,
  `result` json NULL,
  `confidence` decimal(5, 4) NULL DEFAULT NULL,
  `severity` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `review_status` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'not_required',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_diagnosis_review`(`review_status`, `created_at`) USING BTREE,
  INDEX `fk_diagnosis_user`(`user_id`) USING BTREE,
  INDEX `fk_diagnosis_plant`(`user_plant_id`) USING BTREE,
  CONSTRAINT `fk_diagnosis_plant` FOREIGN KEY (`user_plant_id`) REFERENCES `user_plants` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_diagnosis_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of diagnosis_jobs
-- ----------------------------
INSERT INTO `diagnosis_jobs` VALUES (1, 1, 2, 'succeeded', '{\"yellow_leaf\": true, \"duration_days\": 4}', '{\"actions\": [\"暂停浇水\", \"加强通风\", \"检查排水孔\"], \"possible_cause\": \"浇水偏多\"}', 0.7200, 'attention', 'not_required', '2026-08-13 16:46:53');

-- ----------------------------
-- Table structure for environment_profiles
-- ----------------------------
DROP TABLE IF EXISTS `environment_profiles`;
CREATE TABLE `environment_profiles`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `name` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `room_type` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `light_level` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `direct_sun_hours` decimal(3, 1) NULL DEFAULT NULL,
  `ventilation` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `has_pet` tinyint(1) NOT NULL DEFAULT 0,
  `is_default` tinyint(1) NOT NULL DEFAULT 1,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `fk_environment_user`(`user_id`) USING BTREE,
  CONSTRAINT `fk_environment_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of environment_profiles
-- ----------------------------
INSERT INTO `environment_profiles` VALUES (1, 1, '我的客厅', 'living_room', 'medium_indirect', 2.0, 'normal', 1, 1, '2026-08-13 16:46:53');

-- ----------------------------
-- Table structure for feedback_tickets
-- ----------------------------
DROP TABLE IF EXISTS `feedback_tickets`;
CREATE TABLE `feedback_tickets`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `category` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `title` varchar(120) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `content` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `status` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'new',
  `assignee_admin_id` bigint NULL DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `fk_ticket_user`(`user_id`) USING BTREE,
  INDEX `fk_ticket_admin`(`assignee_admin_id`) USING BTREE,
  CONSTRAINT `fk_ticket_admin` FOREIGN KEY (`assignee_admin_id`) REFERENCES `admin_users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_ticket_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of feedback_tickets
-- ----------------------------
INSERT INTO `feedback_tickets` VALUES (1, 1, 'suggestion', '希望增加批量完成任务', '演示用反馈工单。', 'new', NULL, '2026-08-13 16:46:53', '2026-08-13 16:46:53');

-- ----------------------------
-- Table structure for notification_settings
-- ----------------------------
DROP TABLE IF EXISTS `notification_settings`;
CREATE TABLE `notification_settings`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `enabled` tinyint(1) NOT NULL,
  `subscribed` tinyint(1) NOT NULL,
  `start_time` varchar(5) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `end_time` varchar(5) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `advance_minutes` int NOT NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `ix_notification_settings_user_id`(`user_id`) USING BTREE,
  CONSTRAINT `notification_settings_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of notification_settings
-- ----------------------------
INSERT INTO `notification_settings` VALUES (1, 2, 1, 1, '09:00', '21:00', 1440, '2026-08-16 15:26:04');

-- ----------------------------
-- Table structure for personalized_care_plans
-- ----------------------------
DROP TABLE IF EXISTS `personalized_care_plans`;
CREATE TABLE `personalized_care_plans`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_plant_id` bigint NOT NULL,
  `watering_days` int NULL DEFAULT NULL,
  `fertilizing_days` int NULL DEFAULT NULL,
  `pruning_days` int NULL DEFAULT NULL,
  `repotting_days` int NULL DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `ix_personalized_care_plans_user_plant_id`(`user_plant_id`) USING BTREE,
  CONSTRAINT `personalized_care_plans_ibfk_1` FOREIGN KEY (`user_plant_id`) REFERENCES `user_plants` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of personalized_care_plans
-- ----------------------------

-- ----------------------------
-- Table structure for plant_recommendation_cards
-- ----------------------------
DROP TABLE IF EXISTS `plant_recommendation_cards`;
CREATE TABLE `plant_recommendation_cards`  (
  `species_id` bigint NOT NULL,
  `subtitle` varchar(120) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `badge` varchar(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `intro` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `light_care` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `water_care` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `temperature_care` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `fertilizer_care` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `pruning_care` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `tip` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `image_key` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'plant-default',
  `theme_code` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'forest',
  `recommendation_stars` tinyint NOT NULL DEFAULT 4,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`species_id`) USING BTREE,
  CONSTRAINT `fk_recommendation_card_species` FOREIGN KEY (`species_id`) REFERENCES `plant_species` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of plant_recommendation_cards
-- ----------------------------
INSERT INTO `plant_recommendation_cards` VALUES (1, '清新垂蔓，给房间加一层绿色滤镜', '新手友好', '绿萝（Epipremnum aureum）散射光下生长稳定；表层土干后浇透并倒掉托盘积水。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 7–12 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。含不溶性草酸钙，避免宠物和儿童误食', 'plant-01', 'forest', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (2, '轻盈舒展，新手也能养出满盆生机', '萌宠家庭优选', '吊兰（Chlorophytum comosum）耐受范围较广；保持排水，生长期表层土干后浇水。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 6–10 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 10–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-02', 'sunshine', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (3, '挺拔利落，耐旱省心的空间线条', '新手友好', '虎尾兰（Dracaena trifasciata）耐旱，盆土大部分干燥后再浇水，冬季减少。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 14–24 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 12–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。误食可能引起宠物胃肠不适', 'plant-03', 'ocean', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (4, '洁白花序，为安静角落添一份雅致', '精细养护', '白掌（Spathiphyllum wallisii）喜欢明亮散射光和较高湿度；保持微湿但不可积水。', '适合柔和散射光，距离明亮窗户约 1–2 米；定期转盆使受光均匀。', '浇水前先检查盆土，通常每 5–9 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 16–29℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时清理黄叶和枯叶，藤蔓过长时在节位上方修剪；工具使用前后做好清洁。', '家有宠物或儿童时请放在接触不到的位置。含草酸钙，避免误食', 'plant-04', 'peach', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (5, '热带阔叶，打造会呼吸的绿意角落', '新手友好', '龟背竹（Monstera deliciosa）散射光、疏松基质；表层干后浇透，提供攀爬支撑。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 7–12 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 16–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。含草酸钙，对宠物和儿童有刺激性', 'plant-05', 'lavender', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (6, '油亮厚叶，自带沉稳高级感', '新手友好', '橡皮树（Ficus elastica）明亮散射光；避免频繁移动，盆土上层干后浇水。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 8–14 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。乳汁有刺激性，宠物误食不安全', 'plant-06', 'forest', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (7, '雕塑般大叶，客厅里的视觉主角', '进阶玩家', '琴叶榕（Ficus lyrata）需要稳定明亮光线；避免积水、冷风和频繁换位。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 7–12 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 16–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '生长期每 3–4 周施一次四分之一浓度的均衡液肥，先浇水再施肥，避免肥伤。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。乳汁可能刺激皮肤，宠物误食不安全', 'plant-07', 'sunshine', 3, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (8, '蓬勃向上，寓意与生机兼备', '萌宠家庭优选', '发财树（Pachira aquatica）明亮散射光；盆土部分干后浇透，严防根部长时间积水。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 9–15 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-08', 'ocean', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (9, '低调耐阴，忙碌生活的省心搭子', '新手友好', '金钱树（Zamioculcas zamiifolia）极耐旱；基质完全或大部分干燥后再浇水。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 14–25 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。全株含刺激性汁液，避免误食', 'plant-09', 'peach', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (10, '羽叶轻摆，把热带清风带回家', '萌宠家庭优选', '散尾葵（Dypsis lutescens）需要明亮散射光和较高湿度；保持均匀微湿且通风。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 5–9 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 16–29℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-10', 'lavender', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (11, '小巧优雅，柔化桌边与阅读角', '萌宠家庭优选', '袖珍椰子（Chamaedorea elegans）耐较低光；盆土表层干后浇水，避免烈日直晒。', '适合柔和散射光，距离明亮窗户约 1–2 米；定期转盆使受光均匀。', '浇水前先检查盆土，通常每 7–12 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时清理黄叶和枯叶，藤蔓过长时在节位上方修剪；工具使用前后做好清洁。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-11', 'forest', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (12, '层叠羽叶，营造湿润森林气息', '萌宠家庭优选', '波士顿蕨（Nephrolepis exaltata）需要持续湿润基质、高湿度和通风，避免干透。', '适合柔和散射光，距离明亮窗户约 1–2 米；定期转盆使受光均匀。', '浇水前先检查盆土，通常每 3–6 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–26℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时清理黄叶和枯叶，藤蔓过长时在节位上方修剪；工具使用前后做好清洁。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-12', 'sunshine', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (13, '细腻轻盈，为高湿角落添灵动感', '萌宠家庭优选', '铁线蕨（Adiantum raddianum）保持均匀湿润与高湿度，对干燥和忽冷忽热敏感。', '适合柔和散射光，距离明亮窗户约 1–2 米；定期转盆使受光均匀。', '浇水前先检查盆土，通常每 2–5 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–26℃；避免空调直吹、冷风和短时间内剧烈温差。', '生长期每 3–4 周施一次四分之一浓度的均衡液肥，先浇水再施肥，避免肥伤。', '及时清理黄叶和枯叶，藤蔓过长时在节位上方修剪；工具使用前后做好清洁。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-13', 'ocean', 3, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (14, '叶色如画，安静空间里的纹理艺术', '萌宠家庭优选', '竹芋（Goeppertia makoyana）喜温暖、高湿和柔和散射光；用水避免盐分过高。', '适合柔和散射光，距离明亮窗户约 1–2 米；定期转盆使受光均匀。', '浇水前先检查盆土，通常每 4–7 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 18–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '生长期每 3–4 周施一次四分之一浓度的均衡液肥，先浇水再施肥，避免肥伤。', '及时清理黄叶和枯叶，藤蔓过长时在节位上方修剪；工具使用前后做好清洁。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-14', 'peach', 3, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (15, '孔雀羽纹，把自然图案铺进室内', '萌宠家庭优选', '孔雀竹芋（Goeppertia makoyana）保持基质微湿但不积水，避免直晒与冷风。', '适合柔和散射光，距离明亮窗户约 1–2 米；定期转盆使受光均匀。', '浇水前先检查盆土，通常每 4–7 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 18–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '生长期每 3–4 周施一次四分之一浓度的均衡液肥，先浇水再施肥，避免肥伤。', '及时清理黄叶和枯叶，藤蔓过长时在节位上方修剪；工具使用前后做好清洁。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-15', 'lavender', 3, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (16, '红绿相映，四季都有明快焦点', '精细养护', '红掌（Anthurium andraeanum）明亮散射光、高湿和透气基质；花期薄肥。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 5–9 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 18–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。含草酸钙，避免误食', 'plant-16', 'forest', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (17, '常青垂蔓，适合层架与悬挂空间', '精细养护', '常春藤（Hedera helix）喜欢凉爽明亮和通风；盆土微湿，注意红蜘蛛。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 5–9 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 10–24℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。叶果误食对宠物不安全', 'plant-17', 'sunshine', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (18, '圆润厚叶，小空间的治愈系绿意', '萌宠家庭优选', '豆瓣绿（Peperomia obtusifolia）肉质叶耐短期干旱；表层明显干后再浇水。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 8–14 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-18', 'ocean', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (19, '彩色叶脉，给桌面加一点精致感', '萌宠家庭优选', '网纹草（Fittonia albivenis）需要较高湿度和稳定微湿基质，避免烈日。', '适合柔和散射光，距离明亮窗户约 1–2 米；定期转盆使受光均匀。', '浇水前先检查盆土，通常每 3–6 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 18–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时清理黄叶和枯叶，藤蔓过长时在节位上方修剪；工具使用前后做好清洁。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-19', 'peach', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (20, '简洁多汁，阳光窗边的实用植物', '新手友好', '芦荟（Aloe vera）充足光照；浇透后让基质完全干燥，冬季显著减少。', '放在日照充足的位置，逐步增加直射时间；盛夏正午注意观察叶片灼伤。', '浇水前先检查盆土，通常每 14–25 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 13–27℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏每 4–6 周施一次低浓度多肉专用肥；高温、低温和休眠期停止施肥。', '用消毒工具清除枯叶和受损组织，一般不需频繁修剪；伤口保持干燥。', '家有宠物或儿童时请放在接触不到的位置。对猫狗误食不安全', 'plant-20', 'lavender', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (21, '圆叶饱满，慢生长也有好状态', '新手友好', '玉树（Crassula ovata）需要充足光线与排水良好的多肉基质；干透再浇。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 14–28 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 10–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏每 4–6 周施一次低浓度多肉专用肥；高温、低温和休眠期停止施肥。', '用消毒工具清除枯叶和受损组织，一般不需频繁修剪；伤口保持干燥。', '家有宠物或儿童时请放在接触不到的位置。对宠物误食不安全', 'plant-21', 'forest', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (22, '耐旱强健，把沙漠生命力带回家', '萌宠家庭优选', '仙人球（Echinopsis oxygona）日照充足；基质干透后浇水，冬季保持偏干。', '放在日照充足的位置，逐步增加直射时间；盛夏正午注意观察叶片灼伤。', '浇水前先检查盆土，通常每 18–30 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 8–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏每 4–6 周施一次低浓度多肉专用肥；高温、低温和休眠期停止施肥。', '用消毒工具清除枯叶和受损组织，一般不需频繁修剪；伤口保持干燥。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-22', 'sunshine', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (23, '冬日开花，让节日窗台更有温度', '萌宠家庭优选', '蟹爪兰（Schlumbergera truncata）不同于沙漠仙人掌，生长期保持适度湿润；花芽期避免移动。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 7–12 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 12–26℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏每 4–6 周施一次低浓度多肉专用肥；高温、低温和休眠期停止施肥。', '用消毒工具清除枯叶和受损组织，一般不需频繁修剪；伤口保持干燥。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-23', 'ocean', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (24, '花期明亮，小盆也能点亮空间', '新手友好', '长寿花（Kalanchoe blossfeldiana）明亮光照，干透后浇水；花后修剪并控制浇水。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 10–18 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 12–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏每 4–6 周施一次低浓度多肉专用肥；高温、低温和休眠期停止施肥。', '用消毒工具清除枯叶和受损组织，一般不需频繁修剪；伤口保持干燥。', '家有宠物或儿童时请放在接触不到的位置。对宠物有毒，避免误食', 'plant-24', 'peach', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (25, '优雅花姿，用耐心换一季盛放', '萌宠家庭优选', '蝴蝶兰（Phalaenopsis aphrodite）透明透气盆与树皮基质；根转银灰后浸透沥干，叶心勿积水。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 7–12 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 18–29℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-25', 'lavender', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (26, '云雾般枝叶，书桌旁的轻盈陪伴', '精细养护', '文竹（Asparagus setaceus）柔和散射光、较高湿度；避免长期干燥和烈日。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 5–9 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 12–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。浆果可能对宠物有害', 'plant-26', 'forest', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (27, '清雅挺拔，水培土培都容易布置', '新手友好', '富贵竹（Dracaena sanderiana）水培需定期换水并清洁容器；土培保持微湿，避免直晒。', '适合柔和散射光，距离明亮窗户约 1–2 米；定期转盆使受光均匀。', '浇水前先检查盆土，通常每 7–12 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时清理黄叶和枯叶，藤蔓过长时在节位上方修剪；工具使用前后做好清洁。', '家有宠物或儿童时请放在接触不到的位置。对猫狗误食不安全', 'plant-27', 'sunshine', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (28, '宽叶舒展，稳定耐看的大型绿植', '新手友好', '龙血树（Dracaena fragrans）耐较低光；表层干后浇水，对积水和含氟水较敏感。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 9–16 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 15–30℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。对猫狗误食不安全', 'plant-28', 'ocean', 5, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (29, '绚丽叶色，观叶也能像赏花一样', '精细养护', '秋海棠（Begonia rex）明亮散射光和较高湿度；避免叶面长期积水。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 5–9 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 16–28℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '家有宠物或儿童时请放在接触不到的位置。根茎等部分对宠物不安全', 'plant-29', 'peach', 4, '2026-08-14 11:51:05');
INSERT INTO `plant_recommendation_cards` VALUES (30, '小巧花簇，窗边四季都有温柔色彩', '萌宠家庭优选', '非洲堇（Streptocarpus ionanthus）柔和明亮光；温水从盆边或底部浇，避免叶面留水斑。', '以明亮散射光为主，靠窗摆放但避免盛夏正午强光长时间直射。', '浇水前先检查盆土，通常每 5–9 天检查一次；需要浇水时一次浇透，并及时倒掉托盘积水。', '适宜生长温度为 18–27℃；避免空调直吹、冷风和短时间内剧烈温差。', '春夏生长期每 3–4 周施一次稀薄通用液肥，秋冬生长减慢后减少或暂停。', '及时剪除黄叶、枯叶与病弱枝；生长旺盛时可轻剪整形，并定期擦拭叶面。', '对猫狗相对友好，但仍应避免宠物大量啃食，并把肥料和药剂妥善收纳。', 'plant-30', 'lavender', 4, '2026-08-14 11:51:05');

-- ----------------------------
-- Table structure for plant_species
-- ----------------------------
DROP TABLE IF EXISTS `plant_species`;
CREATE TABLE `plant_species`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `common_name` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `scientific_name` varchar(160) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `family_name` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `difficulty` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `light_level` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `water_interval_min_days` int NOT NULL,
  `water_interval_max_days` int NOT NULL,
  `temperature_min` int NOT NULL,
  `temperature_max` int NOT NULL,
  `pet_safe` tinyint(1) NOT NULL DEFAULT 0,
  `toxicity_note` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `care_summary` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `source_url` varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'published',
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_species_status_name`(`status`, `common_name`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 30 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of plant_species
-- ----------------------------
INSERT INTO `plant_species` VALUES (1, '绿萝', 'Epipremnum aureum', 'Araceae', 'easy', 'low_to_bright_indirect', 7, 12, 15, 30, 0, '含不溶性草酸钙，避免宠物和儿童误食', '散射光下生长稳定；表层土干后浇透并倒掉托盘积水。', 'https://powo.science.kew.org/taxon/87014-1', 'published');
INSERT INTO `plant_species` VALUES (2, '吊兰', 'Chlorophytum comosum', 'Asparagaceae', 'easy', 'low_to_bright_indirect', 6, 10, 10, 28, 1, '通常视为宠物友好，仍应避免大量啃食', '耐受范围较广；保持排水，生长期表层土干后浇水。', 'https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:532810-1', 'published');
INSERT INTO `plant_species` VALUES (3, '虎尾兰', 'Dracaena trifasciata', 'Asparagaceae', 'easy', 'low_to_bright_indirect', 14, 24, 12, 30, 0, '误食可能引起宠物胃肠不适', '耐旱，盆土大部分干燥后再浇水，冬季减少。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (4, '白掌', 'Spathiphyllum wallisii', 'Araceae', 'medium', 'medium_indirect', 5, 9, 16, 29, 0, '含草酸钙，避免误食', '喜欢明亮散射光和较高湿度；保持微湿但不可积水。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (5, '龟背竹', 'Monstera deliciosa', 'Araceae', 'easy', 'medium_to_bright_indirect', 7, 12, 16, 30, 0, '含草酸钙，对宠物和儿童有刺激性', '散射光、疏松基质；表层干后浇透，提供攀爬支撑。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (6, '橡皮树', 'Ficus elastica', 'Moraceae', 'easy', 'bright_indirect', 8, 14, 15, 30, 0, '乳汁有刺激性，宠物误食不安全', '明亮散射光；避免频繁移动，盆土上层干后浇水。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (7, '琴叶榕', 'Ficus lyrata', 'Moraceae', 'hard', 'bright_indirect', 7, 12, 16, 30, 0, '乳汁可能刺激皮肤，宠物误食不安全', '需要稳定明亮光线；避免积水、冷风和频繁换位。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (8, '发财树', 'Pachira aquatica', 'Malvaceae', 'easy', 'medium_to_bright_indirect', 9, 15, 15, 30, 1, '通常认为对猫狗风险较低', '明亮散射光；盆土部分干后浇透，严防根部长时间积水。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (9, '金钱树', 'Zamioculcas zamiifolia', 'Araceae', 'easy', 'low_to_bright_indirect', 14, 25, 15, 30, 0, '全株含刺激性汁液，避免误食', '极耐旱；基质完全或大部分干燥后再浇水。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (10, '散尾葵', 'Dypsis lutescens', 'Arecaceae', 'medium', 'bright_indirect', 5, 9, 16, 29, 1, '通常认为对猫狗无毒', '需要明亮散射光和较高湿度；保持均匀微湿且通风。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (11, '袖珍椰子', 'Chamaedorea elegans', 'Arecaceae', 'easy', 'low_to_medium_indirect', 7, 12, 15, 28, 1, '通常认为对猫狗无毒', '耐较低光；盆土表层干后浇水，避免烈日直晒。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (12, '波士顿蕨', 'Nephrolepis exaltata', 'Nephrolepidaceae', 'medium', 'medium_indirect', 3, 6, 15, 26, 1, '通常认为对猫狗无毒', '需要持续湿润基质、高湿度和通风，避免干透。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (13, '铁线蕨', 'Adiantum raddianum', 'Pteridaceae', 'hard', 'medium_indirect', 2, 5, 15, 26, 1, '通常认为对猫狗风险较低', '保持均匀湿润与高湿度，对干燥和忽冷忽热敏感。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (14, '竹芋', 'Goeppertia makoyana', 'Marantaceae', 'hard', 'medium_indirect', 4, 7, 18, 28, 1, '通常认为对猫狗无毒', '喜温暖、高湿和柔和散射光；用水避免盐分过高。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (15, '孔雀竹芋', 'Goeppertia makoyana', 'Marantaceae', 'hard', 'medium_indirect', 4, 7, 18, 28, 1, '通常认为对猫狗无毒', '保持基质微湿但不积水，避免直晒与冷风。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (16, '红掌', 'Anthurium andraeanum', 'Araceae', 'medium', 'bright_indirect', 5, 9, 18, 30, 0, '含草酸钙，避免误食', '明亮散射光、高湿和透气基质；花期薄肥。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (17, '常春藤', 'Hedera helix', 'Araliaceae', 'medium', 'medium_to_bright_indirect', 5, 9, 10, 24, 0, '叶果误食对宠物不安全', '喜欢凉爽明亮和通风；盆土微湿，注意红蜘蛛。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (18, '豆瓣绿', 'Peperomia obtusifolia', 'Piperaceae', 'easy', 'medium_to_bright_indirect', 8, 14, 15, 28, 1, '通常认为对猫狗无毒', '肉质叶耐短期干旱；表层明显干后再浇水。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (19, '网纹草', 'Fittonia albivenis', 'Acanthaceae', 'medium', 'low_to_medium_indirect', 3, 6, 18, 28, 1, '通常认为对猫狗无毒', '需要较高湿度和稳定微湿基质，避免烈日。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (20, '芦荟', 'Aloe vera', 'Asphodelaceae', 'easy', 'bright_indirect_to_sun', 14, 25, 13, 27, 0, '对猫狗误食不安全', '充足光照；浇透后让基质完全干燥，冬季显著减少。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (21, '玉树', 'Crassula ovata', 'Crassulaceae', 'easy', 'bright_light', 14, 28, 10, 28, 0, '对宠物误食不安全', '需要充足光线与排水良好的多肉基质；干透再浇。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (22, '仙人球', 'Echinopsis oxygona', 'Cactaceae', 'easy', 'bright_light_to_sun', 18, 30, 8, 30, 1, '通常无毒，但刺可能造成物理伤害', '日照充足；基质干透后浇水，冬季保持偏干。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (23, '蟹爪兰', 'Schlumbergera truncata', 'Cactaceae', 'medium', 'bright_indirect', 7, 12, 12, 26, 1, '通常认为对猫狗风险较低', '不同于沙漠仙人掌，生长期保持适度湿润；花芽期避免移动。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (24, '长寿花', 'Kalanchoe blossfeldiana', 'Crassulaceae', 'easy', 'bright_light', 10, 18, 12, 28, 0, '对宠物有毒，避免误食', '明亮光照，干透后浇水；花后修剪并控制浇水。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (25, '蝴蝶兰', 'Phalaenopsis aphrodite', 'Orchidaceae', 'medium', 'bright_indirect', 7, 12, 18, 29, 1, '通常认为对猫狗无毒', '透明透气盆与树皮基质；根转银灰后浸透沥干，叶心勿积水。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (26, '文竹', 'Asparagus setaceus', 'Asparagaceae', 'medium', 'medium_to_bright_indirect', 5, 9, 12, 28, 0, '浆果可能对宠物有害', '柔和散射光、较高湿度；避免长期干燥和烈日。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (27, '富贵竹', 'Dracaena sanderiana', 'Asparagaceae', 'easy', 'low_to_medium_indirect', 7, 12, 15, 30, 0, '对猫狗误食不安全', '水培需定期换水并清洁容器；土培保持微湿，避免直晒。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (28, '龙血树', 'Dracaena fragrans', 'Asparagaceae', 'easy', 'low_to_bright_indirect', 9, 16, 15, 30, 0, '对猫狗误食不安全', '耐较低光；表层干后浇水，对积水和含氟水较敏感。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (29, '秋海棠', 'Begonia rex', 'Begoniaceae', 'medium', 'medium_to_bright_indirect', 5, 9, 16, 28, 0, '根茎等部分对宠物不安全', '明亮散射光和较高湿度；避免叶面长期积水。', 'https://powo.science.kew.org/', 'published');
INSERT INTO `plant_species` VALUES (30, '非洲堇', 'Streptocarpus ionanthus', 'Gesneriaceae', 'medium', 'bright_indirect', 5, 9, 18, 27, 1, '通常认为对猫狗无毒', '柔和明亮光；温水从盆边或底部浇，避免叶面留水斑。', 'https://powo.science.kew.org/', 'published');

-- ----------------------------
-- Table structure for questionnaire_options
-- ----------------------------
DROP TABLE IF EXISTS `questionnaire_options`;
CREATE TABLE `questionnaire_options`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `question_id` bigint NOT NULL,
  `code` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `label` varchar(120) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `sort_order` int NOT NULL,
  `plant_scores` json NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ix_questionnaire_options_question_id`(`question_id`) USING BTREE,
  CONSTRAINT `questionnaire_options_ibfk_1` FOREIGN KEY (`question_id`) REFERENCES `questionnaire_questions` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 32 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of questionnaire_options
-- ----------------------------
INSERT INTO `questionnaire_options` VALUES (1, 1, 'living', '客厅', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (2, 1, 'bedroom', '卧室', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (3, 1, 'balcony', '阳台', 3, '{}');
INSERT INTO `questionnaire_options` VALUES (4, 1, 'desk', '书桌', 4, '{}');
INSERT INTO `questionnaire_options` VALUES (5, 2, 'low', '偏暗', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (6, 2, 'medium', '明亮散射光', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (7, 2, 'bright', '光线充足', 3, '{}');
INSERT INTO `questionnaire_options` VALUES (8, 3, 'none', '几乎没有', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (9, 3, 'short', '1–3 小时', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (10, 3, 'long', '4 小时以上', 3, '{}');
INSERT INTO `questionnaire_options` VALUES (11, 4, 'weak', '较封闭', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (12, 4, 'normal', '一般', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (13, 4, 'good', '经常通风', 3, '{}');
INSERT INTO `questionnaire_options` VALUES (14, 5, 'beginner', '第一次养', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (15, 5, 'some', '养过几盆', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (16, 5, 'expert', '经验丰富', 3, '{}');
INSERT INTO `questionnaire_options` VALUES (17, 6, 'little', '10 分钟以内', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (18, 6, 'medium', '10–30 分钟', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (19, 6, 'much', '30 分钟以上', 3, '{}');
INSERT INTO `questionnaire_options` VALUES (20, 7, 'forget', '经常忘记', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (21, 7, 'regular', '会定期检查', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (22, 7, 'frequent', '忍不住常浇', 3, '{}');
INSERT INTO `questionnaire_options` VALUES (23, 8, 'yes', '有宠物', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (24, 8, 'no', '没有宠物', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (25, 9, 'cool', '低于 12℃', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (26, 9, 'normal', '12–18℃', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (27, 9, 'warm', '18℃以上', 3, '{}');
INSERT INTO `questionnaire_options` VALUES (28, 10, 'foliage', '清新观叶', 1, '{}');
INSERT INTO `questionnaire_options` VALUES (29, 10, 'flower', '精致开花', 2, '{}');
INSERT INTO `questionnaire_options` VALUES (30, 10, 'succulent', '可爱多肉', 3, '{}');
INSERT INTO `questionnaire_options` VALUES (31, 10, 'any', '都可以', 4, '{}');

-- ----------------------------
-- Table structure for questionnaire_questions
-- ----------------------------
DROP TABLE IF EXISTS `questionnaire_questions`;
CREATE TABLE `questionnaire_questions`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `code` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `title` varchar(160) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `description` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `icon` varchar(16) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `weight` decimal(6, 4) NOT NULL,
  `sort_order` int NOT NULL,
  `enabled` tinyint(1) NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `ix_questionnaire_questions_code`(`code`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 11 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of questionnaire_questions
-- ----------------------------
INSERT INTO `questionnaire_questions` VALUES (1, 'room', '你想把植物放在哪里？', '不同空间的光照与空气流动不一样', '🏡', 0.1000, 1, 1);
INSERT INTO `questionnaire_questions` VALUES (2, 'light', '这个位置的自然光如何？', '白天不开灯时观察最准确', '☀️', 0.1000, 2, 1);
INSERT INTO `questionnaire_questions` VALUES (3, 'direct_sun', '每天能晒到多久太阳？', '指阳光直接照在叶片上的时间', '🌤️', 0.1000, 3, 1);
INSERT INTO `questionnaire_questions` VALUES (4, 'ventilation', '空间通风情况怎么样？', '空气流通能减少病虫害', '💨', 0.1000, 4, 1);
INSERT INTO `questionnaire_questions` VALUES (5, 'experience', '你的养植物经验？', '我们会调整推荐难度', '🌱', 0.1000, 5, 1);
INSERT INTO `questionnaire_questions` VALUES (6, 'care_time', '每周愿意花多少时间养护？', '诚实回答，植物才能陪你更久', '⏰', 0.1000, 6, 1);
INSERT INTO `questionnaire_questions` VALUES (7, 'watering', '你通常会怎样浇水？', '没有好坏，匹配植物习性最重要', '💧', 0.1000, 7, 1);
INSERT INTO `questionnaire_questions` VALUES (8, 'has_pet', '家里有猫或狗吗？', '有宠物时优先筛选相对安全的植物', '🐾', 0.1000, 8, 1);
INSERT INTO `questionnaire_questions` VALUES (9, 'temperature', '室内冬季通常多暖？', '低温环境需要选择更耐寒的品种', '🌡️', 0.1000, 9, 1);
INSERT INTO `questionnaire_questions` VALUES (10, 'preference', '你更喜欢哪类植物？', '最后一点，选最让你心动的类型', '🎨', 0.1000, 10, 1);

-- ----------------------------
-- Table structure for recognition_jobs
-- ----------------------------
DROP TABLE IF EXISTS `recognition_jobs`;
CREATE TABLE `recognition_jobs`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `image_path` varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `status` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `candidates` json NULL,
  `confidence` decimal(5, 4) NULL DEFAULT NULL,
  `selected_species_id` bigint NULL DEFAULT NULL,
  `error_code` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `fk_recognition_user`(`user_id`) USING BTREE,
  INDEX `fk_recognition_species`(`selected_species_id`) USING BTREE,
  CONSTRAINT `fk_recognition_species` FOREIGN KEY (`selected_species_id`) REFERENCES `plant_species` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_recognition_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of recognition_jobs
-- ----------------------------
INSERT INTO `recognition_jobs` VALUES (1, 1, 'demo/recognition/pothos.jpg', 'succeeded', '[{\"name\": \"绿萝\", \"score\": 0.91, \"species_id\": 1}, {\"name\": \"龟背竹\", \"score\": 0.05, \"species_id\": 5}]', 0.9100, 1, NULL, '2026-08-13 16:46:53');

-- ----------------------------
-- Table structure for recommendation_algorithm_config
-- ----------------------------
DROP TABLE IF EXISTS `recommendation_algorithm_config`;
CREATE TABLE `recommendation_algorithm_config`  (
  `id` int NOT NULL,
  `parameters` json NOT NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of recommendation_algorithm_config
-- ----------------------------
INSERT INTO `recommendation_algorithm_config` VALUES (1, '{\"base_score\": 40, \"light_near\": 6, \"light_exact\": 20, \"result_count\": 5, \"maximum_score\": 99, \"minimum_score\": 10, \"light_mismatch\": -10, \"preference_any\": 3, \"experience_matrix\": {\"some\": {\"easy\": 8, \"hard\": 6, \"medium\": 13}, \"expert\": {\"easy\": 3, \"hard\": 16, \"medium\": 9}, \"beginner\": {\"easy\": 16, \"hard\": -6, \"medium\": 5}}, \"temperature_match\": 6, \"direct_none_strong\": -10, \"direct_long_suitable\": 8, \"temperature_mismatch\": -4, \"ventilation_good_humid\": 8, \"ventilation_weak_humid\": -8, \"preference_flower_match\": 18, \"watering_forget_drought\": 10, \"watering_forget_thirsty\": -12, \"care_much_high_frequency\": 6, \"preference_foliage_match\": 12, \"care_little_low_frequency\": 10, \"watering_frequent_drought\": -12, \"watering_frequent_thirsty\": 8, \"preference_flower_mismatch\": -6, \"preference_succulent_match\": 20, \"preference_foliage_mismatch\": -5, \"preference_succulent_mismatch\": -8}', '2026-08-22 20:07:29');

-- ----------------------------
-- Table structure for recommendation_profiles
-- ----------------------------
DROP TABLE IF EXISTS `recommendation_profiles`;
CREATE TABLE `recommendation_profiles`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `answers` json NOT NULL,
  `result_species_ids` json NOT NULL,
  `completed_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `ix_recommendation_profiles_user_id`(`user_id`) USING BTREE,
  CONSTRAINT `recommendation_profiles_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 5 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of recommendation_profiles
-- ----------------------------
INSERT INTO `recommendation_profiles` VALUES (4, 1, '{\"room\": \"living\", \"light\": \"low\", \"has_pet\": true, \"watering\": \"little\", \"care_time\": \"little\", \"direct_sun\": \"low\", \"experience\": \"beginner\", \"preference\": \"foliage\", \"temperature\": \"yes\", \"ventilation\": \"none\"}', '[11, 2, 8]', '2026-08-14 15:49:24');
INSERT INTO `recommendation_profiles` VALUES (5, 2, '{\"room\": \"living\", \"light\": \"low\", \"has_pet\": true, \"watering\": \"forget\", \"care_time\": \"little\", \"direct_sun\": \"low\", \"experience\": \"beginner\", \"preference\": \"foliage\", \"temperature\": \"cool\", \"ventilation\": \"weak\"}', '[2, 11, 8, 18, 19, 14, 15, 12, 13, 22]', '2026-08-22 19:43:48');

-- ----------------------------
-- Table structure for saved_recommendations
-- ----------------------------
DROP TABLE IF EXISTS `saved_recommendations`;
CREATE TABLE `saved_recommendations`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `species_id` bigint NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `species_id`(`species_id`) USING BTREE,
  INDEX `ix_saved_recommendations_user_id`(`user_id`) USING BTREE,
  CONSTRAINT `saved_recommendations_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `saved_recommendations_ibfk_2` FOREIGN KEY (`species_id`) REFERENCES `plant_species` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 18 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of saved_recommendations
-- ----------------------------
INSERT INTO `saved_recommendations` VALUES (2, 1, 1, '2026-08-14 11:38:55');
INSERT INTO `saved_recommendations` VALUES (4, 1, 9, '2026-08-14 11:39:06');
INSERT INTO `saved_recommendations` VALUES (5, 1, 11, '2026-08-14 15:49:37');
INSERT INTO `saved_recommendations` VALUES (6, 1, 2, '2026-08-14 15:56:28');
INSERT INTO `saved_recommendations` VALUES (7, 1, 8, '2026-08-14 15:56:29');
INSERT INTO `saved_recommendations` VALUES (8, 2, 1, '2026-08-14 16:34:21');
INSERT INTO `saved_recommendations` VALUES (9, 2, 2, '2026-08-14 16:34:31');
INSERT INTO `saved_recommendations` VALUES (10, 2, 3, '2026-08-14 16:34:34');
INSERT INTO `saved_recommendations` VALUES (14, 2, 20, '2026-08-15 17:11:16');
INSERT INTO `saved_recommendations` VALUES (15, 2, 21, '2026-08-15 17:11:17');
INSERT INTO `saved_recommendations` VALUES (16, 2, 24, '2026-08-15 17:11:23');
INSERT INTO `saved_recommendations` VALUES (17, 2, 23, '2026-08-15 17:11:25');
INSERT INTO `saved_recommendations` VALUES (18, 2, 13, '2026-08-15 17:11:27');

-- ----------------------------
-- Table structure for user_environment_answers
-- ----------------------------
DROP TABLE IF EXISTS `user_environment_answers`;
CREATE TABLE `user_environment_answers`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `room` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `light` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `direct_sun` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `ventilation` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `experience` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `care_time` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `watering` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `has_pet` tinyint(1) NOT NULL,
  `temperature` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `preference` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `ix_user_environment_answers_user_id`(`user_id`) USING BTREE,
  CONSTRAINT `user_environment_answers_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of user_environment_answers
-- ----------------------------
INSERT INTO `user_environment_answers` VALUES (1, 2, 'living', 'low', 'low', 'weak', 'beginner', 'little', 'forget', 1, 'cool', 'foliage', '2026-08-22 19:43:48');

-- ----------------------------
-- Table structure for user_plants
-- ----------------------------
DROP TABLE IF EXISTS `user_plants`;
CREATE TABLE `user_plants`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `species_id` bigint NULL DEFAULT NULL,
  `custom_species_name` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `nickname` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `location_name` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `acquired_on` date NULL DEFAULT NULL,
  `health_status` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'healthy',
  `photo_url` varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `archived` tinyint(1) NOT NULL DEFAULT 0,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `reminder_enabled` tinyint(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_user_plants_owner`(`user_id`, `archived`, `created_at`) USING BTREE,
  INDEX `fk_user_plants_species`(`species_id`) USING BTREE,
  CONSTRAINT `fk_user_plants_species` FOREIGN KEY (`species_id`) REFERENCES `plant_species` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_user_plants_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 11 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of user_plants
-- ----------------------------
INSERT INTO `user_plants` VALUES (1, 1, 1, NULL, '小绿', '客厅书架', '2026-07-20', 'healthy', NULL, 0, '2026-08-13 16:46:53', 1);
INSERT INTO `user_plants` VALUES (2, 1, 5, NULL, '大叶', '阳台内侧', '2026-06-15', 'attention', NULL, 0, '2026-08-13 16:46:53', 1);
INSERT INTO `user_plants` VALUES (3, 2, 18, NULL, '豆瓣绿', '未命名位置', NULL, 'healthy', NULL, 1, '2026-08-15 14:10:28', 1);
INSERT INTO `user_plants` VALUES (4, 2, 18, NULL, '豆瓣绿', '未命名位置', NULL, 'healthy', NULL, 1, '2026-08-15 14:13:46', 1);
INSERT INTO `user_plants` VALUES (5, 2, 18, NULL, '豆瓣绿', '未命名位置', NULL, 'healthy', NULL, 1, '2026-08-15 14:13:48', 1);
INSERT INTO `user_plants` VALUES (6, 2, 18, NULL, '豆瓣绿', '未命名位置', NULL, 'healthy', NULL, 1, '2026-08-15 14:27:35', 1);
INSERT INTO `user_plants` VALUES (7, 2, 3, NULL, '虎尾兰', '未命名位置', NULL, 'healthy', NULL, 1, '2026-08-15 15:59:33', 1);
INSERT INTO `user_plants` VALUES (8, 2, 1, NULL, '绿萝', '未命名位置', NULL, 'healthy', NULL, 0, '2026-08-15 15:59:45', 1);
INSERT INTO `user_plants` VALUES (9, 2, 13, NULL, '铁线蕨', '未命名位置', NULL, 'healthy', NULL, 0, '2026-08-15 17:11:53', 1);
INSERT INTO `user_plants` VALUES (10, 2, NULL, '小兰', '阳台的虎皮兰', '阳台', NULL, 'healthy', NULL, 1, '2026-08-16 15:31:42', 1);
INSERT INTO `user_plants` VALUES (11, 2, 3, NULL, '虎尾兰', '未命名位置', NULL, 'healthy', NULL, 1, '2026-08-16 15:55:41', 1);

-- ----------------------------
-- Table structure for users
-- ----------------------------
DROP TABLE IF EXISTS `users`;
CREATE TABLE `users`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `openid` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `nickname` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT '微信用户',
  `avatar_url` varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL,
  `status` varchar(24) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'active',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `openid`(`openid`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 2 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of users
-- ----------------------------
INSERT INTO `users` VALUES (1, 'dev-openid-001', '演示用户', NULL, 'active', '2026-08-13 16:46:53');
INSERT INTO `users` VALUES (2, 'oCYUE5G1eCiDcBghfu6O2z7ciVgM', 'LUCKY GIRL', '/uploads/avatars/avatar_2_1787406804.jpg', 'active', '2026-08-14 16:34:09');

SET FOREIGN_KEY_CHECKS = 1;
