-- ============================================================================
-- migration_innovation_5_risk.sql
-- 「特殊天气主动推送 + 可执行检查任务」（D5）：notification_settings 增加天气风险提醒时间戳
-- 幂等：沿用 pm_add_column_if_not_exists 存储过程，可重复执行不报错。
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

CALL pm_add_column_if_not_exists('notification_settings', 'last_risk_reminder_at', "datetime NULL DEFAULT NULL COMMENT '最近一次天气风险提醒成功发送时间'");

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;
