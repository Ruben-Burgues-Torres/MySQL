# UF05 — Ejercicios Faltantes (Ejercicios 15 y 16\)

## Ejercicio 15: Funciones UDF y Stored Procedures (`nomina`)

```sql
USE nomina;

-- 1. Función UDF nombre_resumido
DROP FUNCTION IF EXISTS nombre_resumido;
DELIMITER $$
CREATE FUNCTION nombre_resumido(p_nombre VARCHAR(50), p_apellido VARCHAR(50))
RETURNS VARCHAR(60)
DETERMINISTIC
NO SQL
BEGIN
    RETURN CONCAT(UPPER(LEFT(p_nombre, 1)), '. ', UPPER(p_apellido));
END$$
DELIMITER ;

-- Prueba de la función en consulta
SELECT pk_empleado,
       nombre_resumido(nombre, apellido) AS nombre_corto,
       nombre,
       apellido
FROM empleado
ORDER BY apellido ASC;

-- 2. Stored Procedure empleados_departamento
DROP PROCEDURE IF EXISTS empleados_departamento;
DELIMITER $$
CREATE PROCEDURE empleados_departamento(IN p_id_departamento INT)
BEGIN
    DECLARE v_existe_depto INT;
    DECLARE v_num_empleados INT;

    SELECT COUNT(*) INTO v_existe_depto
    FROM departamento
    WHERE pk_departamento = p_id_departamento;

    IF v_existe_depto = 0 THEN
        SELECT 'El departamento no existe' AS mensaje;
    ELSE
        SELECT COUNT(*) INTO v_num_empleados
        FROM empleado
        WHERE fk_departamento = p_id_departamento;

        IF v_num_empleados = 0 THEN
            SELECT 'El departamento no tiene empleados' AS mensaje;
        ELSE
            SELECT pk_empleado, nombre, apellido, sueldo
            FROM empleado
            WHERE fk_departamento = p_id_departamento;
        END IF;
    END IF;
END$$
DELIMITER ;

-- Pruebas del procedimiento
CALL empleados_departamento(1);
CALL empleados_departamento(99);
```

---

## Ejercicio 16: Stored Procedures (`jardineria` y `nomina`)

```sql
-- 1. Usando jardineria: cliente con mayor límite de crédito
USE jardineria;

DROP PROCEDURE IF EXISTS cliente_mayor_credito;
DELIMITER $$
CREATE PROCEDURE cliente_mayor_credito()
BEGIN
    SELECT nombre_cliente, limite_credito
    FROM cliente
    WHERE limite_credito = (SELECT MAX(limite_credito) FROM cliente);
END$$
DELIMITER ;

CALL cliente_mayor_credito();

-- 2. Usando nomina: campo bono, Stored Procedure bono_aniversarios y vista bonos_del_mes
USE nomina;

-- Añadir columna bono si no existe
ALTER TABLE empleado ADD COLUMN bono DECIMAL(10,2) DEFAULT 0.00;

DROP PROCEDURE IF EXISTS bono_aniversarios;
DELIMITER $$
CREATE PROCEDURE bono_aniversarios(
    IN p_mes INT,
    IN p_fecha_nacimiento DATE,
    IN p_fecha_contrato DATE,
    IN p_sueldo DECIMAL(10,2)
)
BEGIN
    DECLARE v_bono DECIMAL(10,2) DEFAULT 0.00;

    IF p_mes < 1 OR p_mes > 12 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El mes debe estar entre 1 y 12';
    END IF;

    IF MONTH(p_fecha_nacimiento) = p_mes THEN
        SET v_bono = v_bono + 500.00;
    END IF;

    IF MONTH(p_fecha_contrato) = p_mes THEN
        SET v_bono = v_bono + (p_sueldo * 0.10);
    END IF;

    UPDATE empleado
    SET bono = v_bono
    WHERE fecha_nacimiento = p_fecha_nacimiento
      AND fecha_contrato = p_fecha_contrato
      AND sueldo = p_sueldo;
END$$
DELIMITER ;

-- Vista bonos_del_mes (consulta ordenada por bono descendente)
CREATE OR REPLACE VIEW bonos_del_mes AS
SELECT pk_empleado,
       nombre,
       apellido,
       MONTH(CURDATE()) AS mes_consulta,
       sueldo,
       fecha_contrato,
       fecha_nacimiento,
       bono
FROM empleado
ORDER BY bono DESC;

SELECT * FROM bonos_del_mes;
```

