-- ============================================================================
-- UF05 - EJERCICIO 19: GESTIÓN DE USUARIOS (MySQL 8.x)
-- Base de datos: jardineria
-- ============================================================================

-- 1. Usuario lector (solo SELECT en toda la BD jardineria)
CREATE USER IF NOT EXISTS 'lector_jardineria'@'localhost' IDENTIFIED BY 'Lector1234!';
GRANT SELECT ON jardineria.* TO 'lector_jardineria'@'localhost';

-- 2. Usuario gestor de pedidos y pagos
CREATE USER IF NOT EXISTS 'gestor_ventas_jardineria'@'localhost' IDENTIFIED BY 'Gestor1234!';
GRANT SELECT ON jardineria.* TO 'gestor_ventas_jardineria'@'localhost';
GRANT INSERT, UPDATE ON jardineria.pedido TO 'gestor_ventas_jardineria'@'localhost';
GRANT INSERT, UPDATE ON jardineria.pago TO 'gestor_ventas_jardineria'@'localhost';

-- Aplicar privilegios
FLUSH PRIVILEGES;

-- 3. Verificación de permisos
SHOW GRANTS FOR 'lector_jardineria'@'localhost';
SHOW GRANTS FOR 'gestor_ventas_jardineria'@'localhost';

-- 4. Conexión en MySQL Workbench:
-- Crear dos nuevas conexiones (+) desde la pantalla de inicio de Workbench:
--   - Usuario: lector_jardineria       | Hostname: localhost | Port: 3306 | Schema: jardineria
--   - Usuario: gestor_ventas_jardineria | Hostname: localhost | Port: 3306 | Schema: jardineria
