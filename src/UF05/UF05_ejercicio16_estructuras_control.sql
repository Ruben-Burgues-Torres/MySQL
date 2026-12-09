-- ============================================================================
-- UF05 - EJERCICIO 16 (PDF): ESTRUCTURAS DE CONTROL EN STORED PROCEDURES
-- ============================================================================

-- 1. sp_empleados_departamento (BD: nomina)
USE nomina;

DROP PROCEDURE IF EXISTS sp_empleados_departamento;

DELIMITER $$

CREATE PROCEDURE sp_empleados_departamento(
    IN p_pk_departamento INT
)
BEGIN
    DECLARE v_existe_dept INT DEFAULT 0;
    DECLARE v_total_empleados INT DEFAULT 0;

    SELECT COUNT(*) INTO v_existe_dept
    FROM departamento
    WHERE pk_departamento = p_pk_departamento;

    IF v_existe_dept = 0 THEN
        SELECT 'El departamento no existe' AS mensaje;
    ELSE
        SELECT COUNT(*) INTO v_total_empleados
        FROM empleado
        WHERE fk_departamento = p_pk_departamento;

        IF v_total_empleados = 0 THEN
            SELECT 'El departamento no tiene empleados' AS mensaje;
        ELSE
            SELECT
                e.pk_empleado,
                CONCAT(e.nombre, ' ', e.apellido) AS nombre_completo,
                e.fk_departamento,
                d.departamento AS nombre_departamento
            FROM empleado e
            INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
            WHERE e.fk_departamento = p_pk_departamento
            ORDER BY e.apellido, e.nombre;
        END IF;
    END IF;
END$$

DELIMITER ;

-- 2. sp_clasificar_stock_producto (IF / ELSEIF / ELSE) (BD: jardineria)
USE jardineria;

DROP PROCEDURE IF EXISTS sp_clasificar_stock_producto;

DELIMITER $$

CREATE PROCEDURE sp_clasificar_stock_producto(
    IN  p_codigo_producto VARCHAR(15),
    OUT p_estado_stock    VARCHAR(30)
)
BEGIN
    DECLARE v_stock SMALLINT DEFAULT NULL;

    SELECT cantidad_en_stock INTO v_stock
    FROM producto
    WHERE pk_producto = p_codigo_producto
    LIMIT 1;

    IF v_stock IS NULL THEN
        SET p_estado_stock = 'Producto no encontrado';
    ELSEIF v_stock <= 0 THEN
        SET p_estado_stock = 'Sin stock';
    ELSEIF v_stock <= 15 THEN
        SET p_estado_stock = 'Stock bajo';
    ELSE
        SET p_estado_stock = 'Stock disponible';
    END IF;
END$$

DELIMITER ;

-- 3. sp_evaluar_cliente_pagos (CASE) (BD: jardineria)
DROP PROCEDURE IF EXISTS sp_evaluar_cliente_pagos;

DELIMITER $$

CREATE PROCEDURE sp_evaluar_cliente_pagos(
    IN p_codigo_cliente INT
)
BEGIN
    DECLARE v_nombre_cliente VARCHAR(50) DEFAULT NULL;
    DECLARE v_total_pagado   DECIMAL(15,2) DEFAULT 0.00;
    DECLARE v_categoria      VARCHAR(30);

    SELECT nombre_cliente INTO v_nombre_cliente
    FROM cliente
    WHERE pk_cliente = p_codigo_cliente
    LIMIT 1;

    IF v_nombre_cliente IS NULL THEN
        SELECT 'Cliente no encontrado' AS mensaje;
    ELSE
        SELECT COALESCE(SUM(total), 0.00) INTO v_total_pagado
        FROM pago
        WHERE fk_cliente = p_codigo_cliente;

        SET v_categoria = CASE
            WHEN v_total_pagado < 1000 THEN 'Cliente inicial'
            WHEN v_total_pagado <= 10000 THEN 'Cliente habitual'
            ELSE 'Cliente VIP'
        END;

        SELECT
            v_nombre_cliente AS nombre_cliente,
            v_total_pagado   AS total_acumulado,
            v_categoria      AS categoria;
    END IF;
END$$

DELIMITER ;

-- 4. sp_generar_fechas_sin_pedidos (REPEAT + tabla permanente + temporal)
DROP PROCEDURE IF EXISTS sp_generar_fechas_sin_pedidos;

DELIMITER $$

CREATE PROCEDURE sp_generar_fechas_sin_pedidos(
    IN p_anio INT
)
BEGIN
    DECLARE v_hay_pedidos INT DEFAULT 0;
    DECLARE v_fecha_actual DATE;
    DECLARE v_fecha_fin    DATE;

    CREATE TABLE IF NOT EXISTS calendario_fechas (
        fecha DATE PRIMARY KEY
    );

    SELECT COUNT(*) INTO v_hay_pedidos
    FROM pedido
    WHERE YEAR(fecha_pedido) = p_anio;

    IF v_hay_pedidos = 0 THEN
        SELECT CONCAT('No existen pedidos registrados en el año ', p_anio, '.') AS mensaje;
    ELSE
        SET v_fecha_actual = STR_TO_DATE(CONCAT(p_anio, '-01-01'), '%Y-%m-%d');
        SET v_fecha_fin    = STR_TO_DATE(CONCAT(p_anio, '-12-31'), '%Y-%m-%d');

        REPEAT
            INSERT IGNORE INTO calendario_fechas (fecha) VALUES (v_fecha_actual);
            SET v_fecha_actual = DATE_ADD(v_fecha_actual, INTERVAL 1 DAY);
        UNTIL v_fecha_actual > v_fecha_fin
        END REPEAT;

        DROP TEMPORARY TABLE IF EXISTS fechas_sin_pedidos;
        CREATE TEMPORARY TABLE fechas_sin_pedidos AS
        SELECT
            cf.fecha,
            CASE DAYOFWEEK(cf.fecha)
                WHEN 1 THEN 'domingo'
                WHEN 2 THEN 'lunes'
                WHEN 3 THEN 'martes'
                WHEN 4 THEN 'miércoles'
                WHEN 5 THEN 'jueves'
                WHEN 6 THEN 'viernes'
                WHEN 7 THEN 'sábado'
            END AS dia_semana
        FROM calendario_fechas cf
        LEFT JOIN pedido p ON cf.fecha = p.fecha_pedido
        WHERE YEAR(cf.fecha) = p_anio
          AND p.pk_pedido IS NULL
        ORDER BY cf.fecha;

        SELECT * FROM fechas_sin_pedidos;
    END IF;
END$$

DELIMITER ;

-- 5. sp_generar_fechas_sin_pedidos_while (WHILE ... DO ... END WHILE)
DROP PROCEDURE IF EXISTS sp_generar_fechas_sin_pedidos_while;

DELIMITER $$

CREATE PROCEDURE sp_generar_fechas_sin_pedidos_while(
    IN p_anio INT
)
BEGIN
    DECLARE v_hay_pedidos INT DEFAULT 0;
    DECLARE v_fecha_actual DATE;
    DECLARE v_fecha_fin    DATE;

    CREATE TABLE IF NOT EXISTS calendario_fechas (
        fecha DATE PRIMARY KEY
    );

    SELECT COUNT(*) INTO v_hay_pedidos
    FROM pedido
    WHERE YEAR(fecha_pedido) = p_anio;

    IF v_hay_pedidos = 0 THEN
        SELECT CONCAT('No existen pedidos registrados en el año ', p_anio, '.') AS mensaje;
    ELSE
        SET v_fecha_actual = STR_TO_DATE(CONCAT(p_anio, '-01-01'), '%Y-%m-%d');
        SET v_fecha_fin    = STR_TO_DATE(CONCAT(p_anio, '-12-31'), '%Y-%m-%d');

        WHILE v_fecha_actual <= v_fecha_fin DO
            INSERT IGNORE INTO calendario_fechas (fecha) VALUES (v_fecha_actual);
            SET v_fecha_actual = DATE_ADD(v_fecha_actual, INTERVAL 1 DAY);
        END WHILE;

        DROP TEMPORARY TABLE IF EXISTS fechas_sin_pedidos;
        CREATE TEMPORARY TABLE fechas_sin_pedidos AS
        SELECT
            cf.fecha,
            CASE DAYOFWEEK(cf.fecha)
                WHEN 1 THEN 'domingo'
                WHEN 2 THEN 'lunes'
                WHEN 3 THEN 'martes'
                WHEN 4 THEN 'miércoles'
                WHEN 5 THEN 'jueves'
                WHEN 6 THEN 'viernes'
                WHEN 7 THEN 'sábado'
            END AS dia_semana
        FROM calendario_fechas cf
        LEFT JOIN pedido p ON cf.fecha = p.fecha_pedido
        WHERE YEAR(cf.fecha) = p_anio
          AND p.pk_pedido IS NULL
        ORDER BY cf.fecha;

        SELECT * FROM fechas_sin_pedidos;
    END IF;
END$$

DELIMITER ;

-- 6. sp_generar_fechas_sin_pedidos_loop (LOOP + LEAVE)
DROP PROCEDURE IF EXISTS sp_generar_fechas_sin_pedidos_loop;

DELIMITER $$

CREATE PROCEDURE sp_generar_fechas_sin_pedidos_loop(
    IN p_anio INT
)
BEGIN
    DECLARE v_hay_pedidos INT DEFAULT 0;
    DECLARE v_fecha_actual DATE;
    DECLARE v_fecha_fin    DATE;

    CREATE TABLE IF NOT EXISTS calendario_fechas (
        fecha DATE PRIMARY KEY
    );

    SELECT COUNT(*) INTO v_hay_pedidos
    FROM pedido
    WHERE YEAR(fecha_pedido) = p_anio;

    IF v_hay_pedidos = 0 THEN
        SELECT CONCAT('No existen pedidos registrados en el año ', p_anio, '.') AS mensaje;
    ELSE
        SET v_fecha_actual = STR_TO_DATE(CONCAT(p_anio, '-01-01'), '%Y-%m-%d');
        SET v_fecha_fin    = STR_TO_DATE(CONCAT(p_anio, '-12-31'), '%Y-%m-%d');

        bucle_fechas: LOOP
            IF v_fecha_actual > v_fecha_fin THEN
                LEAVE bucle_fechas;
            END IF;

            INSERT IGNORE INTO calendario_fechas (fecha) VALUES (v_fecha_actual);
            SET v_fecha_actual = DATE_ADD(v_fecha_actual, INTERVAL 1 DAY);
        END LOOP bucle_fechas;

        DROP TEMPORARY TABLE IF EXISTS fechas_sin_pedidos;
        CREATE TEMPORARY TABLE fechas_sin_pedidos AS
        SELECT
            cf.fecha,
            CASE DAYOFWEEK(cf.fecha)
                WHEN 1 THEN 'domingo'
                WHEN 2 THEN 'lunes'
                WHEN 3 THEN 'martes'
                WHEN 4 THEN 'miércoles'
                WHEN 5 THEN 'jueves'
                WHEN 6 THEN 'viernes'
                WHEN 7 THEN 'sábado'
            END AS dia_semana
        FROM calendario_fechas cf
        LEFT JOIN pedido p ON cf.fecha = p.fecha_pedido
        WHERE YEAR(cf.fecha) = p_anio
          AND p.pk_pedido IS NULL
        ORDER BY cf.fecha;

        SELECT * FROM fechas_sin_pedidos;
    END IF;
END$$

DELIMITER ;
