# UF04 — Ejercicios Faltantes (Ejercicios 9 al 14\)

## Ejercicio 9: Consultas Multitabla (JOIN)

### Base de Datos: `nomina`

```sql
USE nomina;

-- 1. Nombre, apellido, sueldo y departamento
SELECT e.nombre, e.apellido, e.sueldo, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento;

-- 2 y 3. Nombre, apellido, fecha_contrato y cargo ordenados por fecha_contrato
SELECT e.nombre, e.apellido, e.fecha_contrato, c.cargo
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
ORDER BY e.fecha_contrato ASC;

-- 4. Empleados que ganen más de 2000€
SELECT e.pk_empleado, e.nombre, e.apellido, d.pk_departamento, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE e.sueldo > 2000;

-- 5. Empleado más joven con su cargo
SELECT e.nombre, e.apellido, c.cargo
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
ORDER BY e.fecha_nacimiento DESC
LIMIT 1;

-- 6. Empleados con hijos y su departamento
SELECT e.nombre, e.apellido, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE e.hijos > 0;

-- 7. Todos los datos de empleados de Contabilidad
SELECT e.*
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE d.departamento = 'Contabilidad';

-- 8. Empleados solteros sin hijos
SELECT e.nombre, e.apellido, c.cargo, d.departamento
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE e.estado_civil = 'Soltero' AND e.hijos = 0;

-- 9. Compras y Ventas sin IN
SELECT e.*, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE d.departamento = 'Compras' OR d.departamento = 'Ventas';

-- 10. Compras y Ventas con IN
SELECT e.*, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE d.departamento IN ('Compras', 'Ventas');

-- 11. Más de 20 años en la empresa
SELECT e.nombre, e.apellido, c.cargo, d.departamento,
       TIMESTAMPDIFF(YEAR, e.fecha_contrato, CURDATE()) AS antiguedad
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE TIMESTAMPDIFF(YEAR, e.fecha_contrato, CURDATE()) > 20
ORDER BY d.departamento ASC, antiguedad DESC;

-- 12. Solteros, Divorciados o Viudos con más de 1 hijo
SELECT e.nombre, e.apellido, TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE()) AS edad,
       c.cargo, d.departamento
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE e.estado_civil IN ('Soltero', 'Divorciado', 'Viudo') AND e.hijos > 1;

-- 13. Todos los departamentos (incluyendo sin empleados)
SELECT d.departamento, e.pk_empleado, e.nombre, e.apellido
FROM departamento d
LEFT JOIN empleado e ON d.pk_departamento = e.fk_departamento;

-- 14. Todos los cargos (incluyendo sin empleados)
SELECT c.cargo, e.nombre, e.apellido, TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE()) AS edad, e.estado_civil
FROM cargo c
LEFT JOIN empleado e ON c.pk_cargo = e.fk_cargo;

-- 15. Departamentos sin empleados
SELECT d.departamento
FROM departamento d
LEFT JOIN empleado e ON d.pk_departamento = e.fk_departamento
WHERE e.pk_empleado IS NULL;

-- 16. ¿Se puede asignar un cargo no registrado?
-- No, debido a la restricción de integridad referencial (FOREIGN KEY) sobre fk_cargo.
```

### Base de Datos: `jardineria`

```sql
USE jardineria;

-- 1. Clientes y su representante de ventas
SELECT c.nombre_cliente, e.nombre, e.apellido1
FROM cliente c
INNER JOIN empleado e ON c.codigo_empleado_rep_ventas = e.codigo_empleado;

-- 2. Clientes que han realizado pagos y su representante
SELECT DISTINCT c.nombre_cliente, e.nombre, e.apellido1
FROM cliente c
INNER JOIN pago p ON c.codigo_cliente = p.codigo_cliente
INNER JOIN empleado e ON c.codigo_empleado_rep_ventas = e.codigo_empleado;

-- 8. Empleados junto con el nombre de sus jefes (Self Join)
SELECT e.nombre AS empleado, j.nombre AS jefe
FROM empleado e
LEFT JOIN empleado j ON e.codigo_jefe = j.codigo_empleado;

-- 11. Clientes sin pagos (LEFT JOIN)
SELECT c.nombre_cliente
FROM cliente c
LEFT JOIN pago p ON c.codigo_cliente = p.codigo_cliente
WHERE p.codigo_cliente IS NULL;
```

---

## Ejercicio 10: Vistas, Creación de Tablas y Variables de Sesión (`jardineria`)

```sql
USE jardineria;

-- 1. Vista pedidos_no_entregados
CREATE OR REPLACE VIEW pedidos_no_entregados AS
SELECT p.codigo_pedido, p.fecha_pedido,
       CONCAT_WS(' ', c.nombre_contacto, c.apellido_contacto) AS nombre_completo,
       p.estado
FROM pedido p
INNER JOIN cliente c ON p.codigo_cliente = c.codigo_cliente
WHERE p.estado <> 'Entregado'
ORDER BY p.estado;

-- 2. Vista listado_pagos_clientes
CREATE OR REPLACE VIEW listado_pagos_clientes AS
SELECT CONCAT_WS(' ', c.nombre_contacto, c.apellido_contacto) AS cliente,
       c.telefono, c.ciudad, c.pais, p.fecha_pago, p.total, p.id_transaccion
FROM cliente c
INNER JOIN pago p ON c.codigo_cliente = p.codigo_cliente;

-- 3. Vista listado_pedidos_clientes
CREATE OR REPLACE VIEW listado_pedidos_clientes AS
SELECT c.codigo_cliente,
       CONCAT_WS(' ', c.nombre_contacto, c.apellido_contacto) AS cliente,
       c.telefono, c.ciudad, c.pais, p.codigo_pedido, p.fecha_pedido,
       p.fecha_esperada, p.fecha_entrega
FROM cliente c
INNER JOIN pedido p ON c.codigo_cliente = p.codigo_cliente;

-- 4 y 5. Variable de sesión @ciudad
SET @ciudad = 'Madrid';
SELECT * FROM listado_pagos_clientes WHERE ciudad = @ciudad;

SET @ciudad = 'Miami';
SELECT * FROM listado_pagos_clientes WHERE ciudad = @ciudad;

-- 7. Eliminar vista
DROP VIEW IF EXISTS listado_pedidos_clientes;

-- 8. Crear tabla física a partir de una vista
CREATE TABLE resumen_pedidos_pendientes AS
SELECT * FROM pedidos_no_entregados;
```

---

## Ejercicio 11: Consultas de Datos Agrupados (`nomina`)

```sql
USE nomina;

-- 1. Total empleados
SELECT COUNT(*) AS total_empleados FROM empleado;

-- 2. Total departamentos
SELECT COUNT(*) AS total_departamentos FROM departamento;

-- 3. Media de sueldo
SELECT ROUND(AVG(sueldo), 2) AS media_sueldo FROM empleado;

-- 6. Total empleados por estado civil
SELECT estado_civil, COUNT(*) AS total FROM empleado GROUP BY estado_civil;

-- 7. Empleados ingresados por año
SELECT YEAR(fecha_contrato) AS anio_ingreso, COUNT(*) AS total
FROM empleado
GROUP BY YEAR(fecha_contrato)
ORDER BY anio_ingreso;

-- 9. Suma de salarios por departamento
SELECT d.departamento, SUM(e.sueldo) AS suma_salarios
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
GROUP BY d.departamento;

-- 15. Estadísticas de sueldo por cargo
SELECT c.cargo, MAX(e.sueldo) AS max_sueldo, MIN(e.sueldo) AS min_sueldo,
       ROUND(AVG(e.sueldo), 2) AS prom_sueldo, COUNT(*) AS total
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
GROUP BY c.cargo;

-- 21. Cargos con 5 o más empleados
SELECT c.cargo, COUNT(*) AS total
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
GROUP BY c.cargo
HAVING COUNT(*) >= 5;

-- 23. Empleados por departamento (incluyendo departamentos con 0)
SELECT d.departamento, COUNT(e.pk_empleado) AS total_empleados
FROM departamento d
LEFT JOIN empleado e ON d.pk_departamento = e.fk_departamento
GROUP BY d.departamento
ORDER BY total_empleados DESC;

-- 24. Diferencia entre WHERE y HAVING:
-- WHERE filtra filas individuales ANTES de agrupar (no admite funciones de agregación).
-- HAVING filtra grupos DESPUÉS de GROUP BY (sí admite COUNT, SUM, AVG, etc.).
```

---

## Ejercicio 12: Operaciones de Conjunto (`jardineria`)

```sql
USE jardineria;

-- 1. Vista vista_contactos con UNION
CREATE OR REPLACE VIEW vista_contactos AS
SELECT LEFT(c.apellido_contacto, 1) AS inicial,
       LPAD(c.codigo_cliente, 3, '0') AS id,
       CONCAT_WS(' ', c.nombre_contacto, c.apellido_contacto) AS contacto,
       'cliente' AS tipo,
       c.telefono,
       c.apellido_contacto AS apellido_orden
FROM cliente c
UNION
SELECT LEFT(e.apellido1, 1) AS inicial,
       LPAD(e.codigo_empleado, 3, '0') AS id,
       CONCAT_WS(' ', e.nombre, e.apellido1, e.apellido2) AS contacto,
       'empleado' AS tipo,
       o.telefono,
       e.apellido1 AS apellido_orden
FROM empleado e
INNER JOIN oficina o ON e.codigo_oficina = o.codigo_oficina
ORDER BY apellido_orden;

-- 2. Clientes con pedidos entregados y sin pagos (EXCEPT)
CREATE OR REPLACE VIEW clientes_morosos AS
SELECT codigo_cliente FROM pedido WHERE estado = 'Entregado'
EXCEPT
SELECT codigo_cliente FROM pago;

-- 3. Datos de clientes morosos
SELECT c.*
FROM cliente c
INNER JOIN clientes_morosos cm ON c.codigo_cliente = cm.codigo_cliente;

-- 4. Clientes con pedidos entregados y CON pagos (INTERSECT)
CREATE OR REPLACE VIEW clientes_pagadores AS
SELECT codigo_cliente FROM pedido WHERE estado = 'Entregado'
INTERSECT
SELECT codigo_cliente FROM pago;

SELECT c.nombre_cliente, p.fecha_pago, p.total
FROM cliente c
INNER JOIN clientes_pagadores cp ON c.codigo_cliente = cp.codigo_cliente
INNER JOIN pago p ON c.codigo_cliente = p.codigo_cliente;
```

---

## Ejercicio 13: Subconsultas y CTE (`jardineria`)

```sql
USE jardineria;

-- 1. Cliente con mayor límite de crédito
SELECT nombre_cliente FROM cliente
WHERE limite_credito = (SELECT MAX(limite_credito) FROM cliente);

-- 2. Producto más caro
SELECT nombre FROM producto
WHERE precio_venta = (SELECT MAX(precio_venta) FROM producto);

-- 8. Cliente con mayor límite de crédito usando ALL
SELECT nombre_cliente FROM cliente
WHERE limite_credito >= ALL (SELECT limite_credito FROM cliente);

-- 12. Clientes sin pagos (NOT IN)
SELECT nombre_cliente FROM cliente
WHERE codigo_cliente NOT IN (SELECT DISTINCT codigo_cliente FROM pago);

-- 18. Clientes sin pagos (NOT EXISTS)
SELECT c.nombre_cliente FROM cliente c
WHERE NOT EXISTS (SELECT 1 FROM pago p WHERE p.codigo_cliente = c.codigo_cliente);

-- 22. Ejemplo con CTE (WITH)
WITH ventas_producto AS (
    SELECT codigo_producto, SUM(cantidad) AS total_vendido
    FROM detalle_pedido
    GROUP BY codigo_producto
)
SELECT p.nombre, vp.total_vendido
FROM producto p
INNER JOIN ventas_producto vp ON p.codigo_producto = vp.codigo_producto
ORDER BY vp.total_vendido DESC
LIMIT 1;
```

---

## Ejercicio 14: Window Functions (Práctica de referencia)

```sql
USE nomina;

-- Ranking de sueldos por departamento
SELECT d.departamento, e.nombre, e.apellido, e.sueldo,
       RANK() OVER (PARTITION BY d.departamento ORDER BY e.sueldo DESC) AS ranking_dpto,
       ROUND(AVG(e.sueldo) OVER (PARTITION BY d.departamento), 2) AS promedio_dpto
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento;
```

