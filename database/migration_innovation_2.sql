-- 创新点 2 阶段 B1：花园方案后端化（幂等建表，可重复执行）
-- 不改任何旧表。可空性纪律：B1 只写自己能产生的列；
-- zone/grid_x/grid_y/unit_price/subtotal/difficulty_score/adaptation_score/pair_score/score_breakdown/pair_warnings
-- 一律 NULL（留给 B2/B3 回填），不写 NOT NULL、不设默认 0。价款用 DECIMAL(10,2)。

CREATE TABLE IF NOT EXISTS `garden_plan_schemes` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `batch_id` varchar(36) NOT NULL,
  `tier` varchar(16) NOT NULL COMMENT 'economy/comfort/premium',
  `name` varchar(32) DEFAULT NULL,
  `budget_limit` int DEFAULT NULL,
  `landscape_level` tinyint DEFAULT NULL,
  `total_price` decimal(10,2) DEFAULT NULL,
  `landscape_score` decimal(3,1) DEFAULT NULL,
  `difficulty` varchar(8) DEFAULT NULL,
  `difficulty_score` int DEFAULT NULL,
  `adaptation_score` int DEFAULT NULL,
  `pair_score` int DEFAULT NULL,
  `pet_safe` tinyint(1) DEFAULT NULL,
  `budget_breakdown` json DEFAULT NULL,
  `score_breakdown` json DEFAULT NULL,
  `pair_warnings` json DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_garden_plan_schemes_user_created` (`user_id`,`created_at`),
  KEY `idx_garden_plan_schemes_batch` (`batch_id`),
  CONSTRAINT `fk_garden_plan_schemes_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `garden_plan_items` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `scheme_id` bigint NOT NULL,
  `species_id` bigint NOT NULL,
  `layer` varchar(8) DEFAULT NULL,
  `zone` varchar(8) DEFAULT NULL,
  `grid_x` tinyint DEFAULT NULL,
  `grid_y` tinyint DEFAULT NULL,
  `count` int NOT NULL,
  `unit_price` decimal(10,2) DEFAULT NULL,
  `subtotal` decimal(10,2) DEFAULT NULL,
  `pair_note` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_garden_plan_items_scheme` (`scheme_id`),
  CONSTRAINT `fk_garden_plan_items_scheme` FOREIGN KEY (`scheme_id`) REFERENCES `garden_plan_schemes` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_garden_plan_items_species` FOREIGN KEY (`species_id`) REFERENCES `plant_species` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
