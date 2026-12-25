-- ============================================================================
-- migration_innovation_1b.sql
-- 「植物标签 + 分类」标签驱动改造（A3）
-- 目标：把 _score_plant 里硬编码的植物 ID 集合（多肉/开花）改为标签判断，
--       同时为后续扩展到 80–100 种植物打基础。
-- 幂等：沿用 migration_innovation_1.sql 的 information_schema 判定 + 预处理语句，
--       可重复执行不报错；回填为 UPDATE / WHERE NOT EXISTS 天然幂等。
-- 约束：原 30 种植物在相同 10 题答案下的 Top5 与分值必须逐条完全一致。
--       因此 succulent / flowering / humid_loving 三个「评分相关」标签必须与
--       旧逻辑（_SUCCULENT_LIKE_IDS / _FLOWERING_IDS / _HUMID_LOVING_FAMILIES）
--       逐字一致；其余标签（fern/drought_tolerant/vine/woody/palm/plant_category）
--       仅作元数据，不参与现有评分。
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
-- 1) plant_species 新增：标签（JSON 数组）与分类
-- ----------------------------------------------------------------------------
CALL pm_add_column_if_not_exists('plant_species', 'plant_tags', "json NOT NULL DEFAULT (JSON_ARRAY()) COMMENT '植物标签数组，如 succulent/flowering/humid_loving/drought_tolerant/fern/vine/woody/palm/toxic'");
CALL pm_add_column_if_not_exists('plant_species', 'plant_category', "varchar(24) NOT NULL DEFAULT 'foliage' COMMENT '植物分类 foliage/flowering/succulent/fern/palm/vine/woody'");

DROP PROCEDURE IF EXISTS `pm_add_column_if_not_exists`;

-- ----------------------------------------------------------------------------
-- 2) 回填原 30 种植物标签（评分相关标签与旧 ID/科属逻辑严格一致）
--    succulent   = {20,21,22,23,24}   （原 _SUCCULENT_LIKE_IDS）
--    flowering   = {16,23,24,25,29,30}（原 _FLOWERING_IDS）
--    humid_loving= 蕨类科 + 竹芋科 {12,13,14,15}（原 _HUMID_LOVING_FAMILIES）
-- ----------------------------------------------------------------------------
-- 观叶类（foliage）
UPDATE `plant_species` SET plant_tags=JSON_ARRAY(), plant_category='foliage' WHERE id IN (1,2,3,4,9,18,19,27);
-- 藤本类（vine）：龟背竹 / 常春藤 / 文竹
UPDATE `plant_species` SET plant_tags=JSON_ARRAY('vine'), plant_category='vine' WHERE id IN (5,17,26);
-- 木本类（woody）：橡皮树 / 琴叶榕 / 发财树 / 散尾葵 / 龙血树
UPDATE `plant_species` SET plant_tags=JSON_ARRAY('woody'), plant_category='woody' WHERE id IN (6,7,8,10,28);
-- 棕榈类（palm）：袖珍椰子
UPDATE `plant_species` SET plant_tags=JSON_ARRAY('palm'), plant_category='palm' WHERE id=11;
-- 蕨类（fern + humid_loving）：波士顿蕨 / 铁线蕨
UPDATE `plant_species` SET plant_tags=JSON_ARRAY('fern','humid_loving'), plant_category='fern' WHERE id IN (12,13);
-- 竹芋科（humid_loving，观叶）：竹芋 / 孔雀竹芋
UPDATE `plant_species` SET plant_tags=JSON_ARRAY('humid_loving'), plant_category='foliage' WHERE id IN (14,15);
-- 开花类（flowering，非多肉）：红掌 / 蝴蝶兰 / 秋海棠 / 非洲堇
UPDATE `plant_species` SET plant_tags=JSON_ARRAY('flowering'), plant_category='flowering' WHERE id IN (16,25,29,30);
-- 多肉类（succulent + drought_tolerant）
UPDATE `plant_species` SET plant_tags=JSON_ARRAY('succulent','drought_tolerant'), plant_category='succulent' WHERE id IN (20,21,22);
-- 多肉且开花（succulent + flowering + drought_tolerant）：蟹爪兰 / 长寿花
UPDATE `plant_species` SET plant_tags=JSON_ARRAY('succulent','flowering','drought_tolerant'), plant_category='succulent' WHERE id IN (23,24);

-- ----------------------------------------------------------------------------
-- 3) 修正学名：id 14 圆叶竹芋（原误写为孔雀竹芋的学名）
-- ----------------------------------------------------------------------------
UPDATE `plant_species` SET scientific_name='Goeppertia orbifolia' WHERE id=14;

-- ----------------------------------------------------------------------------
-- 4) 新增 3 种受限（restricted）演示植物：status=draft、safety_level=restricted、
--    pet_safe=false、含 toxic 标签。draft 状态不会出现在公共 GET /plants 与推荐中。
--    幂等：按 scientific_name 判重，已存在则不重复插入。
-- ----------------------------------------------------------------------------
INSERT INTO `plant_species`
  (common_name, scientific_name, family_name, difficulty, light_level,
   water_interval_min_days, water_interval_max_days, temperature_min, temperature_max,
   pet_safe, toxicity_note, care_summary, source_url, status,
   wind_resistance, growth_form, mature_height_cm, root_type, container_weight_kg,
   safety_level, suitable_orientation, max_floor_level, plant_tags, plant_category)
SELECT '夹竹桃','Nerium oleander','Apocynaceae','medium','bright_light_to_sun',
       5,10,5,35,
       FALSE,'全株剧毒，含强心苷，误食可致心律失常甚至死亡','耐旱耐晒的常绿观花灌木，花色艳丽，但全株有毒，务必远离儿童与宠物',NULL,'draft',
       'strong','shrub',300,'deep',20,'restricted','south,west',3,JSON_ARRAY('flowering','woody','toxic','drought_tolerant'),'woody'
WHERE NOT EXISTS (SELECT 1 FROM `plant_species` WHERE scientific_name='Nerium oleander');

INSERT INTO `plant_species`
  (common_name, scientific_name, family_name, difficulty, light_level,
   water_interval_min_days, water_interval_max_days, temperature_min, temperature_max,
   pet_safe, toxicity_note, care_summary, source_url, status,
   wind_resistance, growth_form, mature_height_cm, root_type, container_weight_kg,
   safety_level, suitable_orientation, max_floor_level, plant_tags, plant_category)
SELECT '曼陀罗','Datura stramonium','Solanaceae','medium','bright_light_to_sun',
       6,12,8,35,
       FALSE,'全株有毒，含托品烷类生物碱，误食可致幻觉、昏迷甚至死亡','生长强健、花大奇特的观花植物，但全株剧毒，仅作危险警示演示',NULL,'draft',
       'medium','herb',120,'medium',8,'restricted','south',4,JSON_ARRAY('flowering','toxic','drought_tolerant'),'flowering'
WHERE NOT EXISTS (SELECT 1 FROM `plant_species` WHERE scientific_name='Datura stramonium');

INSERT INTO `plant_species`
  (common_name, scientific_name, family_name, difficulty, light_level,
   water_interval_min_days, water_interval_max_days, temperature_min, temperature_max,
   pet_safe, toxicity_note, care_summary, source_url, status,
   wind_resistance, growth_form, mature_height_cm, root_type, container_weight_kg,
   safety_level, suitable_orientation, max_floor_level, plant_tags, plant_category)
SELECT '铃兰','Convallaria majalis','Asparagaceae','medium','low_to_medium_indirect',
       5,9,-10,28,
       FALSE,'全株有毒，含强心苷，误食可致恶心、心律不齐','花白芳香、耐阴耐寒的小型观花植物，但全株有毒，需远离儿童与宠物',NULL,'draft',
       'weak','herb',30,'shallow',3,'restricted','east,north',5,JSON_ARRAY('flowering','toxic','humid_loving'),'flowering'
WHERE NOT EXISTS (SELECT 1 FROM `plant_species` WHERE scientific_name='Convallaria majalis');
