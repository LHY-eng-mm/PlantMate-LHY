-- ============================================================================
-- migration_innovation_4.sql
-- 「个性化植物档案」升级为带生长阶段的全周期档案（C1）
-- 幂等：仿 migration_innovation_1b.sql 的 information_schema 判定 + 预处理语句，
--       可重复执行不报错；仅追加列 + 回填，不改既有列、不改 source_scheme_id。
-- ============================================================================

DELIMITER $$

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`$$

CREATE PROCEDURE `pm_add_column_if_not_exists`(
    IN p_table VARCHAR(64),
    IN p_column VARCHAR(64),
    IN p_definition VARCHAR(512)
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = p_table
          AND COLUMN_NAME = p_column
    ) THEN
        SET @pm_ddl = CONCAT('ALTER TABLE `', p_table, '` ADD COLUMN `', p_column, '` ', p_definition);
        PREPARE pm_stmt FROM @pm_ddl;
        EXECUTE pm_stmt;
        DEALLOCATE PREPARE pm_stmt;
    END IF;
END$$

DELIMITER ;

-- ----------------------------------------------------------------------------
-- 1) user_plants 追加生长阶段三列
-- ----------------------------------------------------------------------------
CALL pm_add_column_if_not_exists('user_plants', 'growth_stage', "varchar(16) NOT NULL DEFAULT 'settling' COMMENT '生长阶段 settling/growing/dormant/flowering'");
CALL pm_add_column_if_not_exists('user_plants', 'stage_started_at', "datetime NULL DEFAULT NULL COMMENT '当前阶段开始时间'");
CALL pm_add_column_if_not_exists('user_plants', 'last_health_check_at', "datetime NULL DEFAULT NULL COMMENT '最近一次健康检查时间'");

-- ----------------------------------------------------------------------------
-- 1b) care_tasks 追加任务来源与阶段系数三列（C2）
-- ----------------------------------------------------------------------------
CALL pm_add_column_if_not_exists('care_tasks', 'planned_stage', "varchar(16) NULL DEFAULT NULL COMMENT '生成时生长阶段'");
CALL pm_add_column_if_not_exists('care_tasks', 'cycle_factor', "double NULL DEFAULT NULL COMMENT '生成时周期系数'");
CALL pm_add_column_if_not_exists('care_tasks', 'source', "varchar(24) NULL DEFAULT NULL COMMENT '任务来源'");

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;

-- ----------------------------------------------------------------------------
-- 2) 回填（幂等）：growth_stage 空值归一 settling；stage_started_at 回填 created_at
-- ----------------------------------------------------------------------------
UPDATE `user_plants` SET `growth_stage` = 'settling' WHERE `growth_stage` IS NULL OR `growth_stage` = '';
UPDATE `user_plants` SET `stage_started_at` = `created_at` WHERE `stage_started_at` IS NULL;

-- ----------------------------------------------------------------------------
-- 3) 成长相册云端持久化表（C4，幂等）
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `plant_growth_records` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `user_plant_id` bigint NOT NULL,
  `record_date` date NOT NULL,
  `photo_url` varchar(512) DEFAULT NULL,
  `height_cm` double DEFAULT NULL,
  `note` varchar(255) DEFAULT NULL,
  `stage` varchar(16) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_plant_growth_records_user_id` (`user_id`),
  KEY `ix_plant_growth_records_user_plant_id` (`user_plant_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ----------------------------------------------------------------------------
-- 4) 主动式服务：逾期二次提醒 + 生长阶段切换提醒（C6，幂等）
-- ----------------------------------------------------------------------------
DELIMITER $$

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`$$

CREATE PROCEDURE `pm_add_column_if_not_exists`(
    IN p_table VARCHAR(64),
    IN p_column VARCHAR(64),
    IN p_definition VARCHAR(512)
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = p_table
          AND COLUMN_NAME = p_column
    ) THEN
        SET @pm_ddl = CONCAT('ALTER TABLE `', p_table, '` ADD COLUMN `', p_column, '` ', p_definition);
        PREPARE pm_stmt FROM @pm_ddl;
        EXECUTE pm_stmt;
        DEALLOCATE PREPARE pm_stmt;
    END IF;
END$$

DELIMITER ;

CALL pm_add_column_if_not_exists('notification_settings', 'last_overdue_reminder_at', "datetime NULL DEFAULT NULL COMMENT '最近一次逾期二次提醒成功发送时间'");
CALL pm_add_column_if_not_exists('user_plants', 'stage_notified_at', "datetime NULL DEFAULT NULL COMMENT '最近一次阶段切换提醒处理时间'");

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;
