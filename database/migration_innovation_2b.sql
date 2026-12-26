-- ============================================================================
-- migration_innovation_2b.sql
-- 「方案落地闭环」：花园方案一键建档 + 养护任务 + 分享 scene 带方案标识（B6）
-- 幂等：沿用 migration_innovation_1.sql 的 information_schema 判定 + 预处理语句，
--       可重复执行不报错；仅追加列/索引，不改旧数据、不改旧字段语义。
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

DROP PROCEDURE IF EXISTS `pm_add_index_if_not_exists`$$

CREATE PROCEDURE `pm_add_index_if_not_exists`(
    IN p_table VARCHAR(64),
    IN p_index VARCHAR(64),
    IN p_columns VARCHAR(128)
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = p_table
          AND INDEX_NAME = p_index
    ) THEN
        SET @pm_idx_ddl = CONCAT('CREATE INDEX `', p_index, '` ON `', p_table, '` (', p_columns, ')');
        PREPARE pm_idx_stmt FROM @pm_idx_ddl;
        EXECUTE pm_idx_stmt;
        DEALLOCATE PREPARE pm_idx_stmt;
    END IF;
END$$

DELIMITER ;

-- ----------------------------------------------------------------------------
-- 1) garden_plan_schemes.applied_at（首次应用时间，旧数据保持 NULL）
-- ----------------------------------------------------------------------------
CALL pm_add_column_if_not_exists('garden_plan_schemes', 'applied_at', "datetime NULL DEFAULT NULL COMMENT '方案首次落档时间'");

-- ----------------------------------------------------------------------------
-- 2) user_plants.source_scheme_id（方案建档来源，可空）
-- ----------------------------------------------------------------------------
CALL pm_add_column_if_not_exists('user_plants', 'source_scheme_id', "bigint NULL DEFAULT NULL COMMENT '来源花园方案 scheme id'");

-- ----------------------------------------------------------------------------
-- 3) 索引 ix_user_plants_source_scheme_id（不存在才建）
-- ----------------------------------------------------------------------------
CALL pm_add_index_if_not_exists('user_plants', 'ix_user_plants_source_scheme_id', 'source_scheme_id');

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;
DROP PROCEDURE IF EXISTS `pm_add_index_if_not_exists`;
