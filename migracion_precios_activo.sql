-- Migración para agregar columna `activo` y triggers anti-traslape en `precio_producto`
-- Ejecutar en la base de datos `faair_alfa_gas`

USE `faair_alfa_gas`;

ALTER TABLE `precio_producto`
  ADD COLUMN `activo` tinyint(1) NOT NULL DEFAULT 1 COMMENT '1 = activo en línea de tiempo, 0 = inactivo' AFTER `fecha_fin`,
  ADD KEY `idx_precio_producto_activo` (`id_producto`, `activo`, `fecha_inicio`, `fecha_fin`);

-- Marcar como inactivos los precios históricos que ya terminaron antes de hoy
UPDATE `precio_producto`
SET `activo` = 0
WHERE `fecha_fin` IS NOT NULL AND `fecha_fin` < CURDATE();

DROP TRIGGER IF EXISTS `trg_precio_producto_bi`;
DROP TRIGGER IF EXISTS `trg_precio_producto_bu`;

DELIMITER $$
CREATE TRIGGER `trg_precio_producto_bi` BEFORE INSERT ON `precio_producto` FOR EACH ROW
BEGIN
  IF NEW.fecha_fin IS NOT NULL AND NEW.fecha_fin < NEW.fecha_inicio THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'La fecha de fin no puede ser menor que la fecha de inicio.';
  END IF;

  IF NEW.activo = 1 AND EXISTS (
    SELECT 1
    FROM precio_producto pp
    WHERE pp.id_producto = NEW.id_producto
      AND pp.activo = 1
      AND pp.fecha_inicio <= COALESCE(NEW.fecha_fin, '9999-12-31')
      AND COALESCE(pp.fecha_fin, '9999-12-31') >= NEW.fecha_inicio
  ) THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'El rango de fechas se entrelaza con otro precio activo para este producto.';
  END IF;
END$$

CREATE TRIGGER `trg_precio_producto_bu` BEFORE UPDATE ON `precio_producto` FOR EACH ROW
BEGIN
  IF NEW.fecha_fin IS NOT NULL AND NEW.fecha_fin < NEW.fecha_inicio THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'La fecha de fin no puede ser menor que la fecha de inicio.';
  END IF;

  IF NEW.activo = 1 AND EXISTS (
    SELECT 1
    FROM precio_producto pp
    WHERE pp.id_producto = NEW.id_producto
      AND pp.activo = 1
      AND pp.id_precio <> OLD.id_precio
      AND pp.fecha_inicio <= COALESCE(NEW.fecha_fin, '9999-12-31')
      AND COALESCE(pp.fecha_fin, '9999-12-31') >= NEW.fecha_inicio
  ) THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'El rango de fechas se entrelaza con otro precio activo para este producto.';
  END IF;
END$$
DELIMITER ;

CREATE OR REPLACE ALGORITHM=UNDEFINED DEFINER=`root`@`localhost` SQL SECURITY DEFINER VIEW `vw_productos_precios` AS
SELECT
  `pr`.`id_producto` AS `id_producto`,
  `pr`.`codigo_producto` AS `codigo_producto`,
  `pr`.`nombre_producto` AS `nombre_producto`,
  `pr`.`tipo_producto` AS `tipo_producto`,
  `pr`.`capacidad_kg` AS `capacidad_kg`,
  `pr`.`activo_producto` AS `activo_producto`,
  `pp`.`id_precio` AS `id_precio`,
  `pp`.`precio_producto` AS `precio_producto`,
  `pp`.`fecha_inicio` AS `fecha_inicio`,
  `pp`.`fecha_fin` AS `fecha_fin`,
  `pp`.`activo` AS `activo`,
  CASE
    WHEN `pp`.`activo` = 1
     AND `pp`.`precio_producto` IS NOT NULL
     AND `pp`.`fecha_inicio` <= CURDATE()
     AND (`pp`.`fecha_fin` IS NULL OR `pp`.`fecha_fin` >= CURDATE())
    THEN 1
    ELSE 0
  END AS `es_vigente`,
  `adm`.`id_adm` AS `id_adm`,
  `adm`.`nombre_adm` AS `nombre_adm`
FROM `producto` `pr`
LEFT JOIN `precio_producto` `pp` ON `pp`.`id_producto` = `pr`.`id_producto`
LEFT JOIN `administrador` `adm` ON `adm`.`id_adm` = `pp`.`id_adm`;
