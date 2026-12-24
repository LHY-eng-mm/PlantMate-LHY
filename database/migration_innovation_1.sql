-- ============================================================================
-- migration_innovation_1.sql
-- 「住宅环境 + 植物生长特征 + 种植安全」精准选配数据字段
-- 幂等：MySQL 8.0 不支持 ADD COLUMN IF NOT EXISTS，改用 information_schema 判定 +
--       预处理语句（存储过程临时辅助，执行完即删除），可重复执行不报错。
-- 旧表列只增不改：不修改 plant_species 现有 14 个字段语义；环境画像旧数据不回填。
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
-- 1) plant_species：植物生长特征 + 种植安全
-- ----------------------------------------------------------------------------
CALL pm_add_column_if_not_exists('plant_species', 'wind_resistance', "varchar(20) NOT NULL DEFAULT 'medium' COMMENT '抗风等级 weak/medium/strong'");
CALL pm_add_column_if_not_exists('plant_species', 'growth_form', "varchar(20) NOT NULL DEFAULT 'herb' COMMENT '株型 herb/shrub/tree/vine/succulent'");
CALL pm_add_column_if_not_exists('plant_species', 'mature_height_cm', "int NOT NULL DEFAULT 0 COMMENT '成熟株高(cm)'");
CALL pm_add_column_if_not_exists('plant_species', 'root_type', "varchar(20) NOT NULL DEFAULT 'medium' COMMENT '根系 shallow/medium/deep'");
CALL pm_add_column_if_not_exists('plant_species', 'container_weight_kg', "int NOT NULL DEFAULT 0 COMMENT '含盆土估重(kg)'");
CALL pm_add_column_if_not_exists('plant_species', 'safety_level', "varchar(20) NOT NULL DEFAULT 'caution' COMMENT '种植安全等级 safe/caution/restricted'");
CALL pm_add_column_if_not_exists('plant_species', 'suitable_orientation', "varchar(64) NOT NULL DEFAULT '' COMMENT '适宜朝向，逗号分隔 east/south/west/north'");
CALL pm_add_column_if_not_exists('plant_species', 'max_floor_level', "int NOT NULL DEFAULT 3 COMMENT '可承受最高楼层风环境等级 1-5'");

-- ----------------------------------------------------------------------------
-- 2) user_environment_answers：住宅环境补充字段（均可空，旧数据不回填）
-- ----------------------------------------------------------------------------
CALL pm_add_column_if_not_exists('user_environment_answers', 'floor_level', "varchar(10) NULL DEFAULT NULL COMMENT '楼层档 low/mid/high'");
CALL pm_add_column_if_not_exists('user_environment_answers', 'orientation', "varchar(20) NULL DEFAULT NULL COMMENT '朝向'");
CALL pm_add_column_if_not_exists('user_environment_answers', 'wind_exposure', "varchar(10) NULL DEFAULT NULL COMMENT '风况 weak/normal/strong'");
CALL pm_add_column_if_not_exists('user_environment_answers', 'railing_safety', "varchar(10) NULL DEFAULT NULL COMMENT '护栏/承重 fixed/normal/open'");
CALL pm_add_column_if_not_exists('user_environment_answers', 'garden_area_sqm', "int NULL DEFAULT NULL COMMENT '空中花园可用面积(m²)'");

-- 清理临时辅助存储过程
DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;

-- ----------------------------------------------------------------------------
-- 3) 回填现有 30 种植物（UPDATE 天然幂等）
--    多肉/仙人掌类：wind_resistance=strong、safety_level=safe
--    高大乔木类：container_weight_kg 较大值、safety_level=caution
-- ----------------------------------------------------------------------------
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='vine',      mature_height_cm=200, root_type='shallow', container_weight_kg=3,  safety_level='caution', suitable_orientation='east,north', max_floor_level=5 WHERE id=1;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=40,  root_type='medium',  container_weight_kg=3,  safety_level='safe',    suitable_orientation='east,north', max_floor_level=5 WHERE id=2;
UPDATE `plant_species` SET wind_resistance='strong', growth_form='herb',      mature_height_cm=90,  root_type='shallow', container_weight_kg=6,  safety_level='caution', suitable_orientation='south,west', max_floor_level=5 WHERE id=3;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=60,  root_type='medium',  container_weight_kg=4,  safety_level='caution', suitable_orientation='east,north', max_floor_level=5 WHERE id=4;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='vine',      mature_height_cm=300, root_type='medium',  container_weight_kg=12, safety_level='caution', suitable_orientation='east,south', max_floor_level=4 WHERE id=5;
UPDATE `plant_species` SET wind_resistance='strong', growth_form='tree',      mature_height_cm=300, root_type='medium',  container_weight_kg=30, safety_level='caution', suitable_orientation='south,west', max_floor_level=3 WHERE id=6;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='tree',      mature_height_cm=400, root_type='deep',    container_weight_kg=45, safety_level='caution', suitable_orientation='south,west', max_floor_level=3 WHERE id=7;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='tree',      mature_height_cm=350, root_type='medium',  container_weight_kg=40, safety_level='caution', suitable_orientation='east,south', max_floor_level=3 WHERE id=8;
UPDATE `plant_species` SET wind_resistance='strong', growth_form='herb',      mature_height_cm=80,  root_type='medium',  container_weight_kg=7,  safety_level='caution', suitable_orientation='east,north', max_floor_level=5 WHERE id=9;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='tree',      mature_height_cm=250, root_type='medium',  container_weight_kg=25, safety_level='caution', suitable_orientation='east,south', max_floor_level=3 WHERE id=10;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='shrub',     mature_height_cm=150, root_type='medium',  container_weight_kg=12, safety_level='safe',    suitable_orientation='east,north', max_floor_level=4 WHERE id=11;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=60,  root_type='shallow', container_weight_kg=5,  safety_level='safe',    suitable_orientation='east,north', max_floor_level=5 WHERE id=12;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=40,  root_type='shallow', container_weight_kg=3,  safety_level='safe',    suitable_orientation='east,north', max_floor_level=5 WHERE id=13;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=80,  root_type='medium',  container_weight_kg=5,  safety_level='safe',    suitable_orientation='east,north', max_floor_level=5 WHERE id=14;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=60,  root_type='medium',  container_weight_kg=5,  safety_level='safe',    suitable_orientation='east,north', max_floor_level=5 WHERE id=15;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=50,  root_type='medium',  container_weight_kg=4,  safety_level='caution', suitable_orientation='east,south', max_floor_level=5 WHERE id=16;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='vine',      mature_height_cm=200, root_type='shallow', container_weight_kg=5,  safety_level='caution', suitable_orientation='east,north', max_floor_level=4 WHERE id=17;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='herb',      mature_height_cm=30,  root_type='shallow', container_weight_kg=2,  safety_level='safe',    suitable_orientation='east,north', max_floor_level=5 WHERE id=18;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=25,  root_type='shallow', container_weight_kg=2,  safety_level='safe',    suitable_orientation='east,north', max_floor_level=5 WHERE id=19;
UPDATE `plant_species` SET wind_resistance='strong', growth_form='succulent', mature_height_cm=60,  root_type='shallow', container_weight_kg=4,  safety_level='safe',    suitable_orientation='south,west', max_floor_level=5 WHERE id=20;
UPDATE `plant_species` SET wind_resistance='strong', growth_form='succulent', mature_height_cm=80,  root_type='shallow', container_weight_kg=8,  safety_level='safe',    suitable_orientation='south,west', max_floor_level=5 WHERE id=21;
UPDATE `plant_species` SET wind_resistance='strong', growth_form='succulent', mature_height_cm=30,  root_type='shallow', container_weight_kg=3,  safety_level='safe',    suitable_orientation='south,west', max_floor_level=5 WHERE id=22;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='succulent', mature_height_cm=40,  root_type='shallow', container_weight_kg=3,  safety_level='safe',    suitable_orientation='east,south', max_floor_level=5 WHERE id=23;
UPDATE `plant_species` SET wind_resistance='strong', growth_form='succulent', mature_height_cm=40,  root_type='shallow', container_weight_kg=3,  safety_level='safe',    suitable_orientation='south,west', max_floor_level=5 WHERE id=24;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=60,  root_type='shallow', container_weight_kg=2,  safety_level='safe',    suitable_orientation='east,north', max_floor_level=5 WHERE id=25;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='vine',      mature_height_cm=150, root_type='medium',  container_weight_kg=5,  safety_level='caution', suitable_orientation='east,north', max_floor_level=4 WHERE id=26;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='shrub',     mature_height_cm=120, root_type='medium',  container_weight_kg=6,  safety_level='caution', suitable_orientation='east,north', max_floor_level=5 WHERE id=27;
UPDATE `plant_species` SET wind_resistance='medium', growth_form='tree',      mature_height_cm=250, root_type='medium',  container_weight_kg=20, safety_level='caution', suitable_orientation='south,west', max_floor_level=3 WHERE id=28;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=40,  root_type='shallow', container_weight_kg=3,  safety_level='caution', suitable_orientation='east,north', max_floor_level=5 WHERE id=29;
UPDATE `plant_species` SET wind_resistance='weak',   growth_form='herb',      mature_height_cm=20,  root_type='shallow', container_weight_kg=2,  safety_level='safe',    suitable_orientation='east,north', max_floor_level=5 WHERE id=30;
