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
