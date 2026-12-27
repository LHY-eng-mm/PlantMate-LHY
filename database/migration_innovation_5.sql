-- ============================================================================
-- migration_innovation_5.sql
-- 「气象 + 生长需求」动态调度留痕表（D2）
-- 幂等：CREATE TABLE IF NOT EXISTS，可重复执行不报错；不建外键（避免清理历史数据受约束）。
-- ============================================================================

CREATE TABLE IF NOT EXISTS `care_task_adjustments` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint NOT NULL,
  `user_plant_id` bigint NOT NULL,
  `factor_type` varchar(20) NOT NULL,
  `reason` varchar(120) NOT NULL,
  `before_at` datetime NOT NULL,
  `after_at` datetime NOT NULL,
  `adjust_date` date NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `reverted_at` datetime NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_task_factor_date` (`task_id`,`factor_type`,`adjust_date`),
  KEY `idx_task` (`task_id`),
  KEY `idx_plant_created` (`user_plant_id`,`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
