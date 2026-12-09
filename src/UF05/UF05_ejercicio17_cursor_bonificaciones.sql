-- ============================================================================
-- UF05 - EJERCICIO 17: CÁLCULO DE BONIFICACIÓN ESCALONADA POR EMPLEADO
-- (CURSOR + NOT FOUND HANDLER) - Base de datos: jardineria
-- ============================================================================

USE jardineria;

DROP PROCEDURE IF EXISTS sp_calcular_bonificaciones_empleados;

DELIMITER $$

CREATE PROCEDURE sp_calcular_bonificaciones_empleados()
BEGIN
    DECLARE v_codigo_empleado INT;
    DECLARE v_nombre_completo VARCHAR(160);
    DECLARE v_total_cobrado DECIMAL(15,2);
    DECLARE v_porcentaje_bono DECIMAL(5,2);
    DECLARE v_importe_bono DECIMAL(15,2);
    DECLARE v_fin INT DEFAULT 0;

    DECLARE cur_empleados CURSOR FOR
        SELECT
            e.pk_empleado,
            TRIM(CONCAT(e.nombre, ' ', e.apellido1, ' ', COALESCE(e.apellido2, ''))) AS nombre_completo,
            COALESCE(SUM(p.total), 0) AS total_cobrado
        FROM empleado e
        INNER JOIN cliente c ON e.pk_empleado = c.fk_representante_ventas
        INNER JOIN pago p ON c.pk_cliente = p.fk_cliente
        GROUP BY e.pk_empleado, e.nombre, e.apellido1, e.apellido2;

    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_fin = 1;

    CREATE TABLE IF NOT EXISTS bonificacion_empleados (
        codigo_empleado INT PRIMARY KEY,
        nombre_completo VARCHAR(160),
        total_cobrado DECIMAL(15,2),
        porcentaje_bono DECIMAL(5,2),
        importe_bono DECIMAL(15,2)
    );

    TRUNCATE TABLE bonificacion_empleados;

    OPEN cur_empleados;

    bucle_empleados: LOOP
        FETCH cur_empleados INTO v_codigo_empleado, v_nombre_completo, v_total_cobrado;

        IF v_fin = 1 THEN
            LEAVE bucle_empleados;
        END IF;

        IF v_total_cobrado > 50000 THEN
            SET v_porcentaje_bono = 5.00;
        ELSEIF v_total_cobrado >= 20000 THEN
            SET v_porcentaje_bono = 3.00;
        ELSE
            SET v_porcentaje_bono = 1.00;
        END IF;

        SET v_importe_bono = ROUND(v_total_cobrado * (v_porcentaje_bono / 100), 2);

        INSERT INTO bonificacion_empleados (
            codigo_empleado, nombre_completo, total_cobrado, porcentaje_bono, importe_bono
        ) VALUES (
            v_codigo_empleado, v_nombre_completo, v_total_cobrado, v_porcentaje_bono, v_importe_bono
        );
    END LOOP bucle_empleados;

    CLOSE cur_empleados;
END$$

DELIMITER ;

CALL sp_calcular_bonificaciones_empleados();
SELECT * FROM bonificacion_empleados ORDER BY total_cobrado DESC;
