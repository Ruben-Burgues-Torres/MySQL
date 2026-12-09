-- ============================================================================
-- UF05 - EJERCICIO 18: REGISTRAR UN PAGO CON CONTROL DE ERRORES Y ROLLBACK
-- Base de datos: jardineria
-- ============================================================================

USE jardineria;

DROP PROCEDURE IF EXISTS sp_insertar_pago_simple;

DELIMITER $$

CREATE PROCEDURE sp_insertar_pago_simple(
    IN p_codigo_cliente INT,
    IN p_forma_pago VARCHAR(40),
    IN p_id_transaccion VARCHAR(50),
    IN p_fecha_pago DATE,
    IN p_total DECIMAL(15,2)
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SELECT 'Error al insertar el pago. Se ha hecho ROLLBACK.' AS mensaje;
    END;

    IF p_total <= 0 THEN
        SELECT 'El importe debe ser mayor que 0.' AS mensaje;
    ELSE
        START TRANSACTION;

        INSERT INTO pago (fk_cliente, forma_pago, id_transaccion, fecha_pago, total)
        VALUES (p_codigo_cliente, p_forma_pago, p_id_transaccion, p_fecha_pago, p_total);

        COMMIT;
        SELECT 'Pago insertado correctamente.' AS mensaje;
    END IF;
END$$

DELIMITER ;

-- Pruebas:
CALL sp_insertar_pago_simple(1, 'PayPal', 'TEST-1', '2026-12-01', -10);
CALL sp_insertar_pago_simple(999999, 'PayPal', 'TEST-2', '2026-12-01', 150.00);
CALL sp_insertar_pago_simple(1, 'PayPal', 'TEST-OK-2026-01', '2026-12-01', 150.00);
