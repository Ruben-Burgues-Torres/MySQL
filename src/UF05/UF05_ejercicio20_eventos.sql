-- ============================================================================
-- UF05 - EJERCICIO 20: EVENTOS EN MYSQL
-- Base de datos: tienda_eventos
-- ============================================================================

USE tienda_eventos;

-- Ejercicio 1. Comprobación y activación del planificador
SHOW VARIABLES LIKE 'event_scheduler';
SET GLOBAL event_scheduler = ON;

-- Ejercicio 2. Evento de una sola ejecución (AT y ON COMPLETION PRESERVE)
DROP EVENT IF EXISTS activar_oferta_flash;
CREATE EVENT activar_oferta_flash
ON SCHEDULE AT NOW() + INTERVAL 2 MINUTE
ON COMPLETION PRESERVE
DO
    UPDATE productos
    SET en_oferta = TRUE
    WHERE precio > 50.00;

-- Ejercicio 3. Evento recurrente de limpieza (EVERY e INTERVAL)
DROP EVENT IF EXISTS limpiar_auditoria_antigua;
CREATE EVENT limpiar_auditoria_antigua
ON SCHEDULE EVERY 1 DAY
STARTS TIMESTAMP(CURDATE() + INTERVAL 1 DAY, '02:00:00')
DO
    DELETE FROM registros_auditoria
    WHERE fecha_registro < NOW() - INTERVAL 30 DAY;

-- Ejercicio 4. Evento recurrente acotado en el tiempo (STARTS y ENDS)
DROP EVENT IF EXISTS depurar_carritos_campana;
CREATE EVENT depurar_carritos_campana
ON SCHEDULE EVERY 6 HOUR
STARTS NOW() + INTERVAL 1 HOUR
ENDS NOW() + INTERVAL 1 HOUR + INTERVAL 7 DAY
DO
    DELETE FROM carritos_abandonados
    WHERE fecha_creacion < NOW() - INTERVAL 7 DAY;

-- Ejercicio 5. Consulta y verificación de metadatos
SHOW EVENTS FROM tienda_eventos;

SELECT
    EVENT_NAME,
    STATUS,
    EVENT_TYPE,
    EVENT_DEFINITION,
    STARTS,
    ENDS
FROM INFORMATION_SCHEMA.EVENTS
WHERE EVENT_SCHEMA = 'tienda_eventos';

-- Ejercicio 6. Gestión y ciclo de vida
ALTER EVENT limpiar_auditoria_antigua DISABLE;
DROP EVENT IF EXISTS depurar_carritos_campana;
