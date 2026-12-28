-- ============================================================================
-- migration_innovation_3.sql
-- 创新点 3 / E1：RAG 知识切片表（知识库检索层）
-- 幂等：CREATE TABLE IF NOT EXISTS，可重复执行不报错。
-- ============================================================================

CREATE TABLE IF NOT EXISTS `knowledge_chunks` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `title` varchar(160) NOT NULL,
  `content` text NOT NULL,
  `chunk_type` varchar(24) NOT NULL,
  `species_id` bigint NULL,
  `source_label` varchar(120) NOT NULL,
  `source_url` varchar(512) NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_kc_title_type` (`title`,`chunk_type`),
  KEY `idx_kc_species` (`species_id`),
  KEY `idx_kc_type` (`chunk_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- E2：知识来源持久化——给 ai_conversation_messages 加 sources_json（幂等）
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

CALL pm_add_column_if_not_exists('ai_conversation_messages', 'sources_json', "json NULL COMMENT '助手回答的检索知识来源（JSON 数组：title/snippet/score/chunk_type/source_label）' AFTER `source`");

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;

-- ============================================================================
-- E4：多模态诊断——diagnosis_jobs 加 recognition_job_id、user_plant_id 改可空（幂等）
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

DROP PROCEDURE IF EXISTS `pm_make_diagnosis_plant_nullable`$$

CREATE PROCEDURE `pm_make_diagnosis_plant_nullable`()
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'diagnosis_jobs'
          AND COLUMN_NAME = 'user_plant_id'
          AND IS_NULLABLE = 'NO'
    ) THEN
        ALTER TABLE `diagnosis_jobs` MODIFY COLUMN `user_plant_id` bigint NULL COMMENT '关联用户植物（可空）';
    END IF;
END$$

DELIMITER ;

CALL pm_add_column_if_not_exists('diagnosis_jobs', 'recognition_job_id', "bigint NULL COMMENT '关联识别任务 recognition_jobs.id' AFTER `user_plant_id`");
CALL pm_make_diagnosis_plant_nullable();

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;
DROP PROCEDURE IF EXISTS `pm_make_diagnosis_plant_nullable`;

-- ============================================================================
-- E5：诊断复查任务闭环——diagnosis_jobs 加 followup_task_id（幂等）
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

CALL pm_add_column_if_not_exists('diagnosis_jobs', 'followup_task_id', "bigint NULL COMMENT '该诊断生成的复查任务 care_tasks.id' AFTER `recognition_job_id`");

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;

-- ============================================================================
-- E6：管理端人工复核——diagnosis_jobs 加 review_note/reviewed_by/reviewed_at（幂等）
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

CALL pm_add_column_if_not_exists('diagnosis_jobs', 'review_note', "varchar(255) NULL COMMENT '管理员复核备注' AFTER `review_status`");
CALL pm_add_column_if_not_exists('diagnosis_jobs', 'reviewed_by', "bigint NULL COMMENT '复核管理员 admin_users.id' AFTER `review_note`");
CALL pm_add_column_if_not_exists('diagnosis_jobs', 'reviewed_at', "datetime NULL COMMENT '复核时间' AFTER `reviewed_by`");

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;
