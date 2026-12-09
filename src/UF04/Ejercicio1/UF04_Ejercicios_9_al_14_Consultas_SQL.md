# UF04 — Ejercicios 9 al 14: Consultas SQL Avanzadas

> Nota: Las consultas sobre `jardineria` utilizan los nombres de columna oficiales del script `jardineria.sql` (`pk_*` y `fk_*`).

---

## Ejercicio 9: Consultas Multitabla (JOIN)

### Base de Datos: `nomina`

```sql
USE nomina;

-- 1. Nombre y apellido de los empleados, sueldo y departamento
SELECT e.nombre, e.apellido, e.sueldo, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento;

-- 2 y 3. Nombre y apellido, fecha de contrato y cargo, ordenados por fecha_contrato
SELECT e.nombre, e.apellido, e.fecha_contrato, c.cargo
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
ORDER BY e.fecha_contrato ASC;

-- 4. Código de empleado, nombre, apellido, código y nombre de departamento (sueldo > 2000€)
SELECT e.pk_empleado, e.nombre, e.apellido, d.pk_departamento, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE e.sueldo > 2000;

-- 5. Nombre, apellido y cargo del empleado más joven
SELECT e.nombre, e.apellido, c.cargo
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
ORDER BY e.fecha_nacimiento DESC
LIMIT 1;

-- 6. Nombre, apellido y departamento de los empleados que tengan hijos
SELECT e.nombre, e.apellido, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE e.hijos > 0;

-- 7. Todos los datos de los empleados de Contabilidad
SELECT e.*
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE d.departamento = 'Contabilidad';

-- 8. Nombre y apellido, cargo y departamento de empleados solteros sin hijos
SELECT e.nombre, e.apellido, c.cargo, d.departamento
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE e.estado_civil = 'Soltero' AND e.hijos = 0;

-- 9. Empleados de Compras y Ventas sin utilizar IN
SELECT e.*, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE d.departamento = 'Compras' OR d.departamento = 'Ventas';

-- 10. Empleados de Compras y Ventas utilizando IN
SELECT e.*, d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE d.departamento IN ('Compras', 'Ventas');

-- 11. Nombre, apellido, cargo y departamento con más de 20 años en la empresa
-- Ordenado por departamento ASC y antigüedad DESC
SELECT
    e.nombre,
    e.apellido,
    c.cargo,
    d.departamento,
    TIMESTAMPDIFF(YEAR, e.fecha_contrato, CURDATE()) AS antiguedad
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE TIMESTAMPDIFF(YEAR, e.fecha_contrato, CURDATE()) > 20
ORDER BY d.departamento ASC, antiguedad DESC;

-- 12. Nombre, apellido, edad, cargo y departamento de Solteros, Divorciados o Viudos con más de 1 hijo
SELECT
    e.nombre,
    e.apellido,
    TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE()) AS edad,
    c.cargo,
    d.departamento
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE e.estado_civil IN ('Soltero', 'Divorciado', 'Viudo')
  AND e.hijos > 1;

-- 13. Todos los departamentos (incluyendo sin empleados) junto con código, nombre y apellido del empleado
SELECT d.departamento, e.pk_empleado, e.nombre, e.apellido
FROM departamento d
LEFT JOIN empleado e ON d.pk_departamento = e.fk_departamento;

-- 14. Todos los cargos (incluyendo sin empleados) junto con nombre, apellido, edad y estado civil
SELECT
    c.cargo,
    e.nombre,
    e.apellido,
    TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE()) AS edad,
    e.estado_civil
FROM cargo c
LEFT JOIN empleado e ON c.pk_cargo = e.fk_cargo;

-- 15. Departamentos sin empleados asociados
SELECT d.departamento
FROM departamento d
LEFT JOIN empleado e ON d.pk_departamento = e.fk_departamento
WHERE e.pk_empleado IS NULL;

-- 16. ¿Se puede asignar a un empleado un cargo que no esté registrado en la tabla de cargos?
-- No. La clave foránea fk_cargo referenciando a cargo(pk_cargo) impide insertar o actualizar
-- un valor inexistente en cargo, garantizando la integridad referencial.
```

### Base de Datos: `jardineria`

```sql
USE jardineria;

-- 1. Nombre de cada cliente y nombre y apellidos de su representante de ventas
SELECT c.nombre_cliente, e.nombre, e.apellido1, e.apellido2
FROM cliente c
INNER JOIN empleado e ON c.fk_representante_ventas = e.pk_empleado;

-- 2. Clientes que hayan realizado pagos junto con el nombre de su representante
SELECT DISTINCT c.nombre_cliente, e.nombre, e.apellido1, e.apellido2
FROM cliente c
INNER JOIN pago p ON c.pk_cliente = p.fk_cliente
INNER JOIN empleado e ON c.fk_representante_ventas = e.pk_empleado;

-- 3. Clientes que NO hayan realizado pagos junto con el nombre de su representante
SELECT DISTINCT c.nombre_cliente, e.nombre, e.apellido1, e.apellido2
FROM cliente c
LEFT JOIN pago p ON c.pk_cliente = p.fk_cliente
INNER JOIN empleado e ON c.fk_representante_ventas = e.pk_empleado
WHERE p.fk_cliente IS NULL;

-- 4. Clientes que han hecho pagos, nombre de su representante y ciudad de la oficina
SELECT DISTINCT c.nombre_cliente, e.nombre, e.apellido1, o.ciudad AS ciudad_oficina
FROM cliente c
INNER JOIN pago p ON c.pk_cliente = p.fk_cliente
INNER JOIN empleado e ON c.fk_representante_ventas = e.pk_empleado
INNER JOIN oficina o ON e.fk_oficina = o.pk_oficina;

-- 5. Clientes que NO han hecho pagos, nombre de su representante y ciudad de la oficina
SELECT DISTINCT c.nombre_cliente, e.nombre, e.apellido1, o.ciudad AS ciudad_oficina
FROM cliente c
LEFT JOIN pago p ON c.pk_cliente = p.fk_cliente
INNER JOIN empleado e ON c.fk_representante_ventas = e.pk_empleado
INNER JOIN oficina o ON e.fk_oficina = o.pk_oficina
WHERE p.fk_cliente IS NULL;

-- 6. Dirección de las oficinas que tengan clientes en Fuenlabrada
SELECT DISTINCT o.pk_oficina, o.linea_direccion1, o.linea_direccion2, o.ciudad, o.codigo_postal
FROM oficina o
INNER JOIN empleado e ON o.pk_oficina = e.fk_oficina
INNER JOIN cliente c ON e.pk_empleado = c.fk_representante_ventas
WHERE c.ciudad = 'Fuenlabrada';

-- 7. Nombre de los clientes y de sus representantes junto con la ciudad de la oficina
SELECT c.nombre_cliente, e.nombre, e.apellido1, o.ciudad AS ciudad_oficina
FROM cliente c
INNER JOIN empleado e ON c.fk_representante_ventas = e.pk_empleado
INNER JOIN oficina o ON e.fk_oficina = o.pk_oficina;

-- 8. Empleados junto con el nombre de sus jefes (Self Join)
SELECT
    CONCAT_WS(' ', e.nombre, e.apellido1, e.apellido2) AS empleado,
    CONCAT_WS(' ', j.nombre, j.apellido1, j.apellido2) AS jefe
FROM empleado e
LEFT JOIN empleado j ON e.fk_jefe = j.pk_empleado;

-- 9. Clientes a los que no se les ha entregado a tiempo un pedido
SELECT DISTINCT c.nombre_cliente
FROM cliente c
INNER JOIN pedido p ON c.pk_cliente = p.fk_cliente
WHERE p.fecha_entrega > p.fecha_esperada;

-- 10. Diferentes gamas de producto que ha comprado cada cliente
SELECT DISTINCT c.nombre_cliente, gp.gama
FROM cliente c
INNER JOIN pedido pe ON c.pk_cliente = pe.fk_cliente
INNER JOIN detalle_pedido dp ON pe.pk_pedido = dp.fk_pedido
INNER JOIN producto pr ON dp.fk_producto = pr.pk_producto
INNER JOIN gama_producto gp ON pr.fk_gama = gp.pk_gama
ORDER BY c.nombre_cliente, gp.gama;

-- 11. Clientes que no han realizado ningún pago
SELECT c.*
FROM cliente c
LEFT JOIN pago p ON c.pk_cliente = p.fk_cliente
WHERE p.fk_cliente IS NULL;

-- 12. Clientes que no han realizado ningún pedido
SELECT c.*
FROM cliente c
LEFT JOIN pedido p ON c.pk_cliente = p.fk_cliente
WHERE p.fk_cliente IS NULL;

-- 13. Clientes que no han realizado ningún pago y los que no han realizado ningún pedido
SELECT DISTINCT c.*
FROM cliente c
LEFT JOIN pago pa ON c.pk_cliente = pa.fk_cliente
LEFT JOIN pedido pe ON c.pk_cliente = pe.fk_cliente
WHERE pa.fk_cliente IS NULL OR pe.fk_cliente IS NULL;

-- 14. Empleados que no tienen una oficina asociada
SELECT e.*
FROM empleado e
LEFT JOIN oficina o ON e.fk_oficina = o.pk_oficina
WHERE e.fk_oficina IS NULL OR o.pk_oficina IS NULL;

-- 15. Empleados que no tienen un cliente asociado
SELECT e.*
FROM empleado e
LEFT JOIN cliente c ON e.pk_empleado = c.fk_representante_ventas
WHERE c.fk_representante_ventas IS NULL;

-- 16. Empleados que no tienen un cliente asociado junto con los datos de la oficina donde trabajan
SELECT e.*, o.*
FROM empleado e
LEFT JOIN cliente c ON e.pk_empleado = c.fk_representante_ventas
INNER JOIN oficina o ON e.fk_oficina = o.pk_oficina
WHERE c.fk_representante_ventas IS NULL;

-- 17. Empleados que no tienen una oficina asociada y los que no tienen un cliente asociado
SELECT e.*
FROM empleado e
LEFT JOIN oficina o ON e.fk_oficina = o.pk_oficina
LEFT JOIN cliente c ON e.pk_empleado = c.fk_representante_ventas
WHERE o.pk_oficina IS NULL OR c.fk_representante_ventas IS NULL;

-- 18. Productos que nunca han aparecido en un pedido
SELECT p.*
FROM producto p
LEFT JOIN detalle_pedido dp ON p.pk_producto = dp.fk_producto
WHERE dp.fk_producto IS NULL;

-- 19. Productos que nunca han aparecido en un pedido (nombre, descripción e imagen/dimensión)
-- Nota: en jardineria.sql no existe columna 'imagen'; se muestra descripcion y dimensiones como referencia equivalente
SELECT p.nombre, p.descripcion, p.dimensiones
FROM producto p
LEFT JOIN detalle_pedido dp ON p.pk_producto = dp.fk_producto
WHERE dp.fk_producto IS NULL;

-- 20. Oficinas donde no trabajan empleados que hayan sido representantes de ventas
-- de clientes que compraron algún producto de la gama Frutales
SELECT o.*
FROM oficina o
WHERE o.pk_oficina NOT IN (
    SELECT DISTINCT e.fk_oficina
    FROM empleado e
    INNER JOIN cliente c ON e.pk_empleado = c.fk_representante_ventas
    INNER JOIN pedido pe ON c.pk_cliente = pe.fk_cliente
    INNER JOIN detalle_pedido dp ON pe.pk_pedido = dp.fk_pedido
    INNER JOIN producto pr ON dp.fk_producto = pr.pk_producto
    INNER JOIN gama_producto gp ON pr.fk_gama = gp.pk_gama
    WHERE gp.gama = 'Frutales'
      AND e.fk_oficina IS NOT NULL
);

-- 21. Clientes que han realizado algún pedido pero no han realizado ningún pago
SELECT DISTINCT c.*
FROM cliente c
INNER JOIN pedido pe ON c.pk_cliente = pe.fk_cliente
LEFT JOIN pago pa ON c.pk_cliente = pa.fk_cliente
WHERE pa.fk_cliente IS NULL;

-- 22. Datos de los empleados que no tienen clientes asociados y el nombre de su jefe asociado
SELECT
    e.*,
    CONCAT_WS(' ', j.nombre, j.apellido1, j.apellido2) AS nombre_jefe
FROM empleado e
LEFT JOIN cliente c ON e.pk_empleado = c.fk_representante_ventas
LEFT JOIN empleado j ON e.fk_jefe = j.pk_empleado
WHERE c.fk_representante_ventas IS NULL;
```

---

## Ejercicio 10: Vistas, Creación de Tablas y Variables de Sesión

```sql
USE jardineria;

-- 1. Vista pedidos_no_entregados
CREATE OR REPLACE VIEW pedidos_no_entregados AS
SELECT
    p.pk_pedido,
    p.fecha_pedido,
    CONCAT_WS(' ', c.nombre_contacto, c.apellido_contacto) AS nombre_completo,
    p.estado
FROM pedido p
INNER JOIN cliente c ON p.fk_cliente = c.pk_cliente
WHERE p.estado <> 'Entregado'
ORDER BY p.estado;

-- 2. Vista listado_pagos_clientes
CREATE OR REPLACE VIEW listado_pagos_clientes AS
SELECT
    CONCAT_WS(' ', c.nombre_contacto, c.apellido_contacto) AS cliente,
    c.telefono,
    c.ciudad,
    c.pais,
    p.fecha_pago,
    p.total,
    p.id_transaccion
FROM cliente c
LEFT JOIN pago p ON c.pk_cliente = p.fk_cliente;

-- 3. Vista listado_pedidos_clientes
CREATE OR REPLACE VIEW listado_pedidos_clientes AS
SELECT
    c.pk_cliente,
    CONCAT_WS(' ', c.nombre_contacto, c.apellido_contacto) AS cliente,
    c.telefono,
    c.ciudad,
    c.pais,
    p.pk_pedido,
    p.fecha_pedido,
    p.fecha_esperada,
    p.fecha_entrega
FROM cliente c
LEFT JOIN pedido p ON c.pk_cliente = p.fk_cliente;

-- 4 y 5. Variable de sesión @ciudad con Madrid y Miami
SET @ciudad = 'Madrid';
SELECT * FROM listado_pagos_clientes WHERE ciudad = @ciudad AND total IS NOT NULL;

SET @ciudad = 'Miami';
SELECT * FROM listado_pagos_clientes WHERE ciudad = @ciudad AND total IS NOT NULL;

-- 6. Ocho vistas basadas en consultas del Ejercicio 9 (4 de nomina y 4 de jardineria)
USE nomina;

CREATE OR REPLACE VIEW vista_nomina_dificil_1 AS
SELECT
    e.nombre,
    e.apellido,
    c.cargo,
    d.departamento,
    TIMESTAMPDIFF(YEAR, e.fecha_contrato, CURDATE()) AS antiguedad
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE TIMESTAMPDIFF(YEAR, e.fecha_contrato, CURDATE()) > 20
ORDER BY d.departamento ASC, antiguedad DESC;

CREATE OR REPLACE VIEW vista_nomina_dificil_2 AS
SELECT
    e.nombre,
    e.apellido,
    TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE()) AS edad,
    c.cargo,
    d.departamento
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
WHERE e.estado_civil IN ('Soltero', 'Divorciado', 'Viudo')
  AND e.hijos > 1;

CREATE OR REPLACE VIEW vista_nomina_dificil_3 AS
SELECT d.departamento, e.pk_empleado, e.nombre, e.apellido
FROM departamento d
LEFT JOIN empleado e ON d.pk_departamento = e.fk_departamento;

CREATE OR REPLACE VIEW vista_nomina_dificil_4 AS
SELECT c.cargo, e.nombre, e.apellido, TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE()) AS edad, e.estado_civil
FROM cargo c
LEFT JOIN empleado e ON c.pk_cargo = e.fk_cargo;

USE jardineria;

CREATE OR REPLACE VIEW vista_jardineria_dificil_1 AS
SELECT DISTINCT c.nombre_cliente, gp.gama
FROM cliente c
INNER JOIN pedido pe ON c.pk_cliente = pe.fk_cliente
INNER JOIN detalle_pedido dp ON pe.pk_pedido = dp.fk_pedido
INNER JOIN producto pr ON dp.fk_producto = pr.pk_producto
INNER JOIN gama_producto gp ON pr.fk_gama = gp.pk_gama;

CREATE OR REPLACE VIEW vista_jardineria_dificil_2 AS
SELECT DISTINCT c.*
FROM cliente c
LEFT JOIN pago pa ON c.pk_cliente = pa.fk_cliente
LEFT JOIN pedido pe ON c.pk_cliente = pe.fk_cliente
WHERE pa.fk_cliente IS NULL OR pe.fk_cliente IS NULL;

CREATE OR REPLACE VIEW vista_jardineria_dificil_3 AS
SELECT o.*
FROM oficina o
WHERE o.pk_oficina NOT IN (
    SELECT DISTINCT e.fk_oficina
    FROM empleado e
    INNER JOIN cliente c ON e.pk_empleado = c.fk_representante_ventas
    INNER JOIN pedido pe ON c.pk_cliente = pe.fk_cliente
    INNER JOIN detalle_pedido dp ON pe.pk_pedido = dp.fk_pedido
    INNER JOIN producto pr ON dp.fk_producto = pr.pk_producto
    INNER JOIN gama_producto gp ON pr.fk_gama = gp.pk_gama
    WHERE gp.gama = 'Frutales'
      AND e.fk_oficina IS NOT NULL
);

CREATE OR REPLACE VIEW vista_jardineria_dificil_4 AS
SELECT
    e.*,
    CONCAT_WS(' ', j.nombre, j.apellido1, j.apellido2) AS nombre_jefe
FROM empleado e
LEFT JOIN cliente c ON e.pk_empleado = c.fk_representante_ventas
LEFT JOIN empleado j ON e.fk_jefe = j.pk_empleado
WHERE c.fk_representante_ventas IS NULL;

-- 7. Eliminar la vista listado_pedidos_clientes
DROP VIEW IF EXISTS listado_pedidos_clientes;

-- 8. Crear tabla física a partir de una vista sencilla del Ejercicio 9
DROP TABLE IF EXISTS tabla_clientes_representantes;
CREATE TABLE tabla_clientes_representantes AS
SELECT c.nombre_cliente, e.nombre, e.apellido1, e.apellido2
FROM cliente c
INNER JOIN empleado e ON c.fk_representante_ventas = e.pk_empleado;
```

---

## Ejercicio 11: Consultas de Datos Agrupados

```sql
USE nomina;

-- 1. Número total de empleados
SELECT COUNT(*) AS total_empleados FROM empleado;

-- 2. Número total de departamentos
SELECT COUNT(*) AS total_departamentos FROM departamento;

-- 3. Media de sueldo de todos los empleados
SELECT ROUND(AVG(sueldo), 2) AS media_sueldo FROM empleado;

-- 4. Empleado más joven
SELECT pk_empleado, nombre, apellido, fecha_nacimiento
FROM empleado
ORDER BY fecha_nacimiento DESC
LIMIT 1;

-- 5. Empleado menos joven
SELECT pk_empleado, nombre, apellido, fecha_nacimiento
FROM empleado
ORDER BY fecha_nacimiento ASC
LIMIT 1;

-- 6. Número total de empleados por estado civil
SELECT estado_civil, COUNT(*) AS total_empleados
FROM empleado
GROUP BY estado_civil;

-- 7. Número de empleados que han ingresado cada año
SELECT YEAR(fecha_contrato) AS anio_ingreso, COUNT(*) AS total_empleados
FROM empleado
GROUP BY YEAR(fecha_contrato)
ORDER BY anio_ingreso;

-- 8. Nombre y precio del producto más caro (en jardineria)
USE jardineria;
SELECT nombre, precio_venta
FROM producto
WHERE precio_venta = (SELECT MAX(precio_venta) FROM producto);

USE nomina;

-- 9. Suma de los salarios por departamento
SELECT d.departamento, SUM(e.sueldo) AS suma_salarios
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
GROUP BY d.departamento;

-- 10. Suma de los salarios por sexo
SELECT sexo, SUM(sueldo) AS suma_salarios
FROM empleado
GROUP BY sexo;

-- 11. Número de empleados que son Asistentes
SELECT COUNT(*) AS total_asistentes
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
WHERE c.cargo = 'Asistente';

-- 12. Media de hijos por sexo y estado civil
SELECT sexo, estado_civil, ROUND(AVG(hijos), 2) AS media_hijos
FROM empleado
GROUP BY sexo, estado_civil;

-- 13. Sueldo más bajo de los Analistas
SELECT MIN(e.sueldo) AS sueldo_min_analista
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
WHERE c.cargo = 'Analista';

-- 14. Sueldo más alto de los Analistas
SELECT MAX(e.sueldo) AS sueldo_max_analista
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
WHERE c.cargo = 'Analista';

-- 15. Sueldo máximo, mínimo, promedio y número total de empleados por cargo
SELECT
    c.cargo,
    MAX(e.sueldo) AS sueldo_maximo,
    MIN(e.sueldo) AS sueldo_minimo,
    ROUND(AVG(e.sueldo), 2) AS sueldo_promedio,
    COUNT(*) AS total_empleados
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
GROUP BY c.cargo;

-- 16. Sueldo máximo, mínimo, promedio y total de empleados por departamento
-- Ordenado descendentemente por sueldo promedio
SELECT
    d.departamento,
    MAX(e.sueldo) AS sueldo_maximo,
    MIN(e.sueldo) AS sueldo_minimo,
    ROUND(AVG(e.sueldo), 2) AS sueldo_promedio,
    COUNT(*) AS total_empleados
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
GROUP BY d.departamento
ORDER BY sueldo_promedio DESC;

-- 17. Edad máxima, mínima, promedio y total de empleados de departamentos con edad promedio > 45 años
SELECT
    d.departamento,
    MAX(TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE())) AS edad_maxima,
    MIN(TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE())) AS edad_minima,
    ROUND(AVG(TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE())), 2) AS edad_promedio,
    COUNT(*) AS total_empleados
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
GROUP BY d.departamento
HAVING AVG(TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE())) > 45;

-- 18. Número de empleados con sueldo >= 1800€
SELECT COUNT(*) AS total_empleados
FROM empleado
WHERE sueldo >= 1800;

-- 19. Número de empleados con edad <= 28 años
SELECT COUNT(*) AS total_empleados
FROM empleado
WHERE TIMESTAMPDIFF(YEAR, fecha_nacimiento, CURDATE()) <= 28;

-- 20. Nombres de departamentos con edad promedio >= 35 años
SELECT d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
GROUP BY d.departamento
HAVING AVG(TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE())) >= 35;

-- 21. Nombres de cargos con 5 o más empleados
SELECT c.cargo
FROM empleado e
INNER JOIN cargo c ON e.fk_cargo = c.pk_cargo
GROUP BY c.cargo
HAVING COUNT(*) >= 5;

-- 22. Nombres de departamentos donde el promedio de edad sea superior a 40 años
SELECT d.departamento
FROM empleado e
INNER JOIN departamento d ON e.fk_departamento = d.pk_departamento
GROUP BY d.departamento
HAVING AVG(TIMESTAMPDIFF(YEAR, e.fecha_nacimiento, CURDATE())) > 40;

-- 23. Número total de empleados por departamento (incluyendo departamentos sin empleados)
-- Ordenado descendentemente por número de empleados
SELECT d.departamento, COUNT(e.pk_empleado) AS total_empleados
FROM departamento d
LEFT JOIN empleado e ON d.pk_departamento = e.fk_departamento
GROUP BY d.departamento
ORDER BY total_empleados DESC;

-- 24. Diferencias entre WHERE y HAVING:
-- WHERE filtra filas individuales ANTES de formar los grupos y de evaluar funciones de agregación.
-- HAVING filtra los grupos resultantes DESPUÉS de aplicar GROUP BY y permite usar funciones de agregación (COUNT, SUM, AVG, MIN, MAX).
```

---

## Ejercicio 12: Operaciones de Conjunto

```sql
USE jardineria;

-- 1. Vista vista_contactos con 5 columnas (inicial, id, contacto, tipo, telefono)
CREATE OR REPLACE VIEW vista_contactos AS
SELECT
    LEFT(c.apellido_contacto, 1) AS inicial,
    LPAD(c.pk_cliente, 3, '0') AS id,
    CONCAT_WS(' ', c.nombre_contacto, c.apellido_contacto) AS contacto,
    'cliente' AS tipo,
    c.telefono
FROM cliente c
UNION
SELECT
    LEFT(e.apellido1, 1) AS inicial,
    LPAD(e.pk_empleado, 3, '0') AS id,
    CONCAT_WS(' ', e.nombre, e.apellido1, e.apellido2) AS contacto,
    'empleado' AS tipo,
    o.telefono
FROM empleado e
INNER JOIN oficina o ON e.fk_oficina = o.pk_oficina
ORDER BY contacto;

SELECT * FROM vista_contactos;

-- 2. Vista clientes_morosos (pedidos entregados sin pagos) con EXCEPT
CREATE OR REPLACE VIEW clientes_morosos AS
SELECT fk_cliente FROM pedido WHERE estado = 'Entregado'
EXCEPT
SELECT fk_cliente FROM pago;

-- 3. Datos de los clientes sin pagos usando clientes_morosos + INNER JOIN
SELECT c.*
FROM cliente c
INNER JOIN clientes_morosos cm ON c.pk_cliente = cm.fk_cliente;

-- 4. Lista de clientes con pagos (INTERSECT + JOIN con pago indicando fecha_pago y total)
CREATE OR REPLACE VIEW clientes_con_pagos AS
SELECT fk_cliente FROM pedido WHERE estado = 'Entregado'
INTERSECT
SELECT fk_cliente FROM pago;

SELECT
    c.pk_cliente,
    c.nombre_cliente,
    p.fecha_pago,
    p.total
FROM cliente c
INNER JOIN clientes_con_pagos cp ON c.pk_cliente = cp.fk_cliente
INNER JOIN pago p ON c.pk_cliente = p.fk_cliente
ORDER BY c.pk_cliente, p.fecha_pago;
```

---

## Ejercicio 13: Subconsultas y CTE

```sql
USE jardineria;

-- 1. Cliente con mayor límite de crédito
SELECT nombre_cliente
FROM cliente
WHERE limite_credito = (SELECT MAX(limite_credito) FROM cliente);

-- 2. Producto con precio de venta más caro
SELECT nombre
FROM producto
WHERE precio_venta = (SELECT MAX(precio_venta) FROM producto);

-- 3. Producto del que se han vendido más unidades (a partir de detalle_pedido)
SELECT nombre
FROM producto
WHERE pk_producto = (
    SELECT fk_producto
    FROM detalle_pedido
    GROUP BY fk_producto
    ORDER BY SUM(cantidad) DESC
    LIMIT 1
);

-- 4. Clientes cuyo límite de crédito sea mayor que los pagos realizados (sin INNER JOIN)
SELECT c.nombre_cliente
FROM cliente c
WHERE c.limite_credito > (
    SELECT COALESCE(SUM(p.total), 0)
    FROM pago p
    WHERE p.fk_cliente = c.pk_cliente
);

-- 5. Producto que más unidades tiene en stock
SELECT nombre
FROM producto
WHERE cantidad_en_stock = (SELECT MAX(cantidad_en_stock) FROM producto);

-- 6. Producto que menos unidades tiene en stock
SELECT nombre
FROM producto
WHERE cantidad_en_stock = (SELECT MIN(cantidad_en_stock) FROM producto);

-- 7. Nombre, apellidos y email de los empleados a cargo de Alberto Soria
SELECT nombre, apellido1, apellido2, email
FROM empleado
WHERE fk_jefe = (
    SELECT pk_empleado
    FROM empleado
    WHERE nombre = 'Alberto' AND apellido1 = 'Soria'
);

-- 8. Mayor límite de crédito con ALL
SELECT nombre_cliente
FROM cliente
WHERE limite_credito >= ALL (
    SELECT limite_credito FROM cliente WHERE limite_credito IS NOT NULL
);

-- 9. Producto más caro con ALL
SELECT nombre
FROM producto
WHERE precio_venta >= ALL (
    SELECT precio_venta FROM producto WHERE precio_venta IS NOT NULL
);

-- 10. Producto con menos stock con ALL
SELECT nombre
FROM producto
WHERE cantidad_en_stock <= ALL (
    SELECT cantidad_en_stock FROM producto WHERE cantidad_en_stock IS NOT NULL
);

-- 11. Nombre, apellido1 y puesto/cargo de empleados que no representan a ningún cliente (NOT IN)
SELECT nombre, apellido1, puesto
FROM empleado
WHERE pk_empleado NOT IN (
    SELECT DISTINCT fk_representante_ventas
    FROM cliente
    WHERE fk_representante_ventas IS NOT NULL
);

-- 12. Clientes que no han realizado ningún pago (NOT IN)
SELECT nombre_cliente
FROM cliente
WHERE pk_cliente NOT IN (
    SELECT DISTINCT fk_cliente FROM pago WHERE fk_cliente IS NOT NULL
);

-- 13. Clientes que sí han realizado algún pago (IN)
SELECT nombre_cliente
FROM cliente
WHERE pk_cliente IN (
    SELECT DISTINCT fk_cliente FROM pago WHERE fk_cliente IS NOT NULL
);

-- 14. Productos que nunca han aparecido en un pedido (NOT IN)
SELECT nombre
FROM producto
WHERE pk_producto NOT IN (
    SELECT DISTINCT fk_producto FROM detalle_pedido WHERE fk_producto IS NOT NULL
);

-- 15. Nombre, apellidos, puesto y teléfono de oficina de empleados que no representan clientes
SELECT e.nombre, e.apellido1, e.apellido2, e.puesto, o.telefono
FROM empleado e
INNER JOIN oficina o ON e.fk_oficina = o.pk_oficina
WHERE e.pk_empleado NOT IN (
    SELECT DISTINCT fk_representante_ventas
    FROM cliente
    WHERE fk_representante_ventas IS NOT NULL
);

-- 16. Oficinas donde no trabajan empleados representantes de clientes que compraron Frutales
SELECT o.*
FROM oficina o
WHERE o.pk_oficina NOT IN (
    SELECT DISTINCT e.fk_oficina
    FROM empleado e
    WHERE e.fk_oficina IS NOT NULL
      AND e.pk_empleado IN (
          SELECT DISTINCT c.fk_representante_ventas
          FROM cliente c
          WHERE c.fk_representante_ventas IS NOT NULL
            AND c.pk_cliente IN (
                SELECT DISTINCT pe.fk_cliente
                FROM pedido pe
                WHERE pe.pk_pedido IN (
                    SELECT DISTINCT dp.fk_pedido
                    FROM detalle_pedido dp
                    WHERE dp.fk_producto IN (
                        SELECT pr.pk_producto
                        FROM producto pr
                        WHERE pr.fk_gama = (
                            SELECT gp.pk_gama FROM gama_producto gp WHERE gp.gama = 'Frutales'
                        )
                    )
                )
            )
      )
);

-- 17. Clientes que han realizado algún pedido pero no han realizado ningún pago
SELECT nombre_cliente
FROM cliente
WHERE pk_cliente IN (SELECT DISTINCT fk_cliente FROM pedido)
  AND pk_cliente NOT IN (SELECT DISTINCT fk_cliente FROM pago);

-- 18. Clientes que no han realizado ningún pago (NOT EXISTS)
SELECT c.nombre_cliente
FROM cliente c
WHERE NOT EXISTS (
    SELECT 1 FROM pago p WHERE p.fk_cliente = c.pk_cliente
);

-- 19. Clientes que sí han realizado algún pago (EXISTS)
SELECT c.nombre_cliente
FROM cliente c
WHERE EXISTS (
    SELECT 1 FROM pago p WHERE p.fk_cliente = c.pk_cliente
);

-- 20. Productos que nunca han aparecido en un pedido (NOT EXISTS)
SELECT p.nombre
FROM producto p
WHERE NOT EXISTS (
    SELECT 1 FROM detalle_pedido dp WHERE dp.fk_producto = p.pk_producto
);

-- 21. Productos que han aparecido en un pedido alguna vez (EXISTS)
SELECT p.nombre
FROM producto p
WHERE EXISTS (
    SELECT 1 FROM detalle_pedido dp WHERE dp.fk_producto = p.pk_producto
);

-- 22. Dos subconsultas en FROM reescritas con CTE (WITH)
-- CTE 1: Unidades vendidas por producto
WITH unidades_por_producto AS (
    SELECT fk_producto, SUM(cantidad) AS total_unidades
    FROM detalle_pedido
    GROUP BY fk_producto
)
SELECT ROUND(AVG(total_unidades), 2) AS media_unidades_vendidas
FROM unidades_por_producto;

-- CTE 2: Pagos acumulados por cliente
WITH pagos_cliente AS (
    SELECT fk_cliente, SUM(total) AS total_pagado
    FROM pago
    GROUP BY fk_cliente
)
SELECT ROUND(AVG(total_pagado), 2) AS media_pagos_cliente
FROM pagos_cliente;
```

---

## Ejercicio 14: Window Functions (`jardineria`)

```sql
USE jardineria;

-- Ejercicio 1: Promedio por partición sin colapsar filas (PARTITION BY)
SELECT
    id_transaccion,
    fk_cliente,
    fecha_pago,
    total,
    AVG(total) OVER (PARTITION BY fk_cliente) AS promedio_cliente
FROM pago;

-- Ejercicio 2: Acumulado secuencial usando ROWS
SELECT
    id_transaccion,
    fk_cliente,
    fecha_pago,
    total,
    SUM(total) OVER (
        PARTITION BY fk_cliente
        ORDER BY fecha_pago, id_transaccion
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS acumulado_rows
FROM pago;

-- Ejercicio 3: Efecto de RANGE ante empates en el orden
SELECT
    id_transaccion,
    fk_cliente,
    fecha_pago,
    total,
    SUM(total) OVER (
        PARTITION BY fk_cliente
        ORDER BY fecha_pago
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS acumulado_range
FROM pago;

-- Explicación Ejercicio 3:
-- Al ordenar únicamente por fecha_pago y usar RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW,
-- todas las filas del mismo cliente con la misma fecha_pago comparten el mismo rango lógico y muestran
-- la misma suma acumulada conjunta de esa fecha. En cambio, en el Ejercicio 2 (ROWS), al desempatar
-- por id_transaccion y usar un marco físico fila a fila, el acumulado crece progresivamente en cada pago.

-- Ejercicio 4: Promedio móvil global con ROWS
SELECT
    id_transaccion,
    fk_cliente,
    fecha_pago,
    total,
    AVG(total) OVER (
        ORDER BY fecha_pago, id_transaccion
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS promedio_movil_3
FROM pago
ORDER BY fecha_pago, id_transaccion;

-- Ejercicio 5: Vista view_producto_gama y suma deslizante por grupo (N PRECEDING)
CREATE OR REPLACE VIEW view_producto_gama AS
SELECT
    pr.pk_producto,
    pr.nombre,
    gp.gama,
    pr.precio_venta
FROM producto pr
INNER JOIN gama_producto gp ON pr.fk_gama = gp.pk_gama;

SELECT
    pk_producto,
    nombre,
    gama,
    precio_venta,
    SUM(precio_venta) OVER (
        PARTITION BY gama
        ORDER BY precio_venta ASC, pk_producto ASC
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS suma_3_gama
FROM view_producto_gama;

-- Ejercicio 6: Ranking dentro de una partición (DENSE_RANK sin saltos)
SELECT
    pk_producto,
    nombre,
    gama,
    precio_venta,
    DENSE_RANK() OVER (
        PARTITION BY gama
        ORDER BY precio_venta DESC
    ) AS ranking_precio_gama
FROM view_producto_gama;
```
