# UF05 — Ejercicios 15 y 16: Funciones UDF y Stored Procedures

> Nota: Las rutinas sobre `jardineria` utilizan el esquema oficial de `jardineria.sql` (`pk_*` y `fk_*`). Los 6 procedimientos de estructuras de control (`IF`, `CASE`, `REPEAT`, `WHILE`, `LOOP`) de `ejercicio16.pdf` se encuentran en [`UF05_ejercicio16_estructuras_control.sql`](UF05_ejercicio16_estructuras_control.sql).

---

## Ejercicio 15: Funciones UDF y Stored Procedures (`nomina` y `jardineria`)

### 1. Función UDF `nombre_resumido` (`nomina`)

```sql
USE nomina;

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

-- Prueba de la función en consulta ordenada por apellido
SELECT
    pk_empleado,
    nombre_resumido(nombre, apellido) AS nombre_resumido,
    nombre,
    apellido
FROM empleado
ORDER BY apellido ASC;
```

### 2. Función UDF `fx_bonos_mes` y vista `vista_bonos_del_mes` (`nomina`)

```sql
USE nomina;

DROP FUNCTION IF EXISTS fx_bonos_mes;

DELIMITER $$
CREATE FUNCTION fx_bonos_mes(
    p_mes INT,
    p_fecha_nacimiento DATE,
    p_fecha_contratacion DATE,
    p_sueldo DECIMAL(10,2)
)
RETURNS DECIMAL(10,2)
DETERMINISTIC
NO SQL
BEGIN
    DECLARE v_bono DECIMAL(10,2) DEFAULT 0.00;

    IF p_mes < 1 OR p_mes > 12 THEN
        RETURN 0.00;
    END IF;

    -- Bono de 500€ si cumple años ese mes
    IF MONTH(p_fecha_nacimiento) = p_mes THEN
        SET v_bono = v_bono + 500.00;
    END IF;

    -- Bono del 10% del sueldo si cumple aniversario en la empresa ese mes
    IF MONTH(p_fecha_contratacion) = p_mes THEN
        SET v_bono = v_bono + ROUND(p_sueldo * 0.10, 2);
    END IF;

    RETURN v_bono;
END$$
DELIMITER ;

-- Consulta de prueba guardada como vista vista_bonos_del_mes
CREATE OR REPLACE VIEW vista_bonos_del_mes AS
SELECT
    pk_empleado AS codigo_empleado,
    CONCAT(nombre, ' ', apellido) AS nombre_completo,
    MONTH(CURDATE()) AS mes_actual,
    sueldo,
    fecha_contrato,
    fecha_nacimiento,
    fx_bonos_mes(MONTH(CURDATE()), fecha_nacimiento, fecha_contrato, sueldo) AS bono
FROM empleado
ORDER BY bono DESC;

SELECT * FROM vista_bonos_del_mes;
```

### 3. Stored Procedure `sp_mayor_limite_credito(IN lc)` (`jardineria`)

```sql
USE jardineria;

DROP PROCEDURE IF EXISTS sp_mayor_limite_credito;

DELIMITER $$
CREATE PROCEDURE sp_mayor_limite_credito(IN lc DECIMAL(15,2))
READS SQL DATA
BEGIN
    SELECT nombre_cliente, limite_credito
    FROM cliente
    WHERE limite_credito > lc
    ORDER BY limite_credito DESC;
END$$
DELIMITER ;

-- Prueba
CALL sp_mayor_limite_credito(50000);
```

---

## Ejercicio 16 (DOCX): Stored Procedures (`jardineria` y `nomina`)

### 1. Stored Procedure `sp_mayor_lc` (`jardineria`)

```sql
USE jardineria;

DROP PROCEDURE IF EXISTS sp_mayor_lc;

DELIMITER $$
CREATE PROCEDURE sp_mayor_lc()
READS SQL DATA
BEGIN
    SELECT nombre_cliente, limite_credito
    FROM cliente
    WHERE limite_credito = (SELECT MAX(limite_credito) FROM cliente);
END$$
DELIMITER ;

-- Prueba
CALL sp_mayor_lc();
```

### 2. Campo `bono`, Stored Procedure `sp_actualizar_bonos_mes` y vista `vista_bonos_del_mes` (`nomina`)

```sql
USE nomina;

-- Añadir el campo bono a la tabla empleado (ejecutar una sola vez)
ALTER TABLE empleado
ADD COLUMN bono DECIMAL(10,2) DEFAULT 0.00;

DROP PROCEDURE IF EXISTS sp_actualizar_bonos_mes;

DELIMITER $$
CREATE PROCEDURE sp_actualizar_bonos_mes(IN p_mes INT)
MODIFIES SQL DATA
BEGIN
    IF p_mes < 1 OR p_mes > 12 THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'El mes debe estar comprendido entre 1 y 12.';
    END IF;

    UPDATE empleado
    SET bono = fx_bonos_mes(p_mes, fecha_nacimiento, fecha_contrato, sueldo)
    WHERE pk_empleado > 0;
END$$
DELIMITER ;

-- Ejecutar actualización para el mes actual
CALL sp_actualizar_bonos_mes(MONTH(CURDATE()));

-- Vista de verificación basada en el campo bono actualizado
CREATE OR REPLACE VIEW vista_bonos_del_mes AS
SELECT
    pk_empleado AS codigo_empleado,
    CONCAT(nombre, ' ', apellido) AS nombre_completo,
    MONTH(CURDATE()) AS mes_actual,
    sueldo,
    fecha_contrato,
    fecha_nacimiento,
    bono
FROM empleado
ORDER BY bono DESC;

SELECT * FROM vista_bonos_del_mes;
```
