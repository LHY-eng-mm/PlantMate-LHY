-- ============================================================================
-- migration_weather_city.sql
-- 「和风新版真实天气预报 + 用户级养护城市」：notification_settings 增加用户城市（可空）
-- 幂等：沿用 information_schema 判定 + 预处理语句，可重复执行不报错。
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

CALL pm_add_column_if_not_exists('notification_settings', 'city', "varchar(40) NULL DEFAULT NULL COMMENT '用户级养护城市'");

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;
