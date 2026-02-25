# ************************************************************
# Sequel Ace SQL dump
# 版本号： 20096
#
# https://sequel-ace.com/
# https://github.com/Sequel-Ace/Sequel-Ace
#
# 主机: localhost (MySQL 8.0.43)
# 数据库: qinzi
# 生成时间: 2026-02-25 02:54:21 +0000
# ************************************************************


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
SET NAMES utf8mb4;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE='NO_AUTO_VALUE_ON_ZERO', SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;


# 转储表 family_closure
# ------------------------------------------------------------

DROP TABLE IF EXISTS `family_closure`;

CREATE TABLE `family_closure` (
  `ancestor_id` bigint unsigned NOT NULL,
  `descendant_id` bigint unsigned NOT NULL,
  `depth` int NOT NULL COMMENT '代数距离',
  PRIMARY KEY (`ancestor_id`,`descendant_id`),
  KEY `idx_descendant` (`descendant_id`),
  CONSTRAINT `fk_closure_ancestor` FOREIGN KEY (`ancestor_id`) REFERENCES `person` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_closure_descendant` FOREIGN KEY (`descendant_id`) REFERENCES `person` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;



# 转储表 person
# ------------------------------------------------------------

DROP TABLE IF EXISTS `person`;

CREATE TABLE `person` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `gender` enum('MALE','FEMALE','OTHER','UNKNOWN') DEFAULT 'UNKNOWN',
  `birth_date` date DEFAULT NULL,
  `death_date` date DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;



# 转储表 relationship
# ------------------------------------------------------------

DROP TABLE IF EXISTS `relationship`;

CREATE TABLE `relationship` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `from_person_id` bigint unsigned NOT NULL,
  `to_person_id` bigint unsigned NOT NULL,
  `relation_type` enum('SPOUSE','BIO_PARENT','ADOPT_PARENT') NOT NULL,
  `start_date` date DEFAULT NULL,
  `end_date` date DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_from` (`from_person_id`),
  KEY `idx_to` (`to_person_id`),
  CONSTRAINT `fk_from_person` FOREIGN KEY (`from_person_id`) REFERENCES `person` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_to_person` FOREIGN KEY (`to_person_id`) REFERENCES `person` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;




/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;
/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
