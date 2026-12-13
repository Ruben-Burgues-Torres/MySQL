-- =====================================================================================
-- DATOS DE PRUEBA (INSERTs Y CARGA INICIAL) - PROYECTO sistema_horarios_pro (MySQL 8.4)
-- =====================================================================================
-- Este archivo contiene exclusivamente la población de datos de prueba (INSERTs,
-- ajustes iniciales de rotación, generación de Octubre 2026, fichajes, nóminas y
-- accesos RFID) separados del script principal '03_sistema_horarios_pro.sql'.
--
-- ORDEN DE EJECUCIÓN EN MYSQL WORKBENCH / CONSOLA:
--   1) SOURCE C:/Users/theki/Desktop/proyecto_sql/03_sistema_horarios_pro.sql;
--   2) SOURCE C:/Users/theki/Desktop/proyecto_sql/03b_datos_prueba_inserts.sql;
-- =====================================================================================

SET NAMES utf8mb4;
SET SQL_SAFE_UPDATES = 0;
USE sistema_horarios_pro;

-- =====================================================================================
-- 6. POBLACIÓN DE DATOS DE PRUEBA (MÍNIMO 15 REGISTROS POR CADA UNA DE LAS 17 TABLAS)
-- =====================================================================================
-- Aquí se cargan datos realistas de la fábrica para poder probar y exponer todo el
-- sistema desde el primer minuto: 16 sucursales, 9 sectores principales + filiales,
-- 18 puertas/zonas, 16 turnos, 23 operarios activos + 1 Admin RR.HH. (ID 24).

-- 6.1 Catálogo de 16 sucursales del Grupo Industrial Ibérica (Sucursal 1 = Fábrica Principal Madrid, Sucursal 16 = Sede RR.HH.)
INSERT INTO empresa (id_empresa, nombre, cif) VALUES
(1,  'Grupo Industrial Iberica - Fabrica Principal Madrid',      'A28001001'),
(2,  'Grupo Industrial Iberica - Planta Logistica Barcelona',    'A08002002'),
(3,  'Grupo Industrial Iberica - Factoria Norte Bilbao',         'A48003003'),
(4,  'Grupo Industrial Iberica - Centro Quimico Valencia',       'A46004004'),
(5,  'Grupo Industrial Iberica - Planta Ensamblaje Sevilla',     'A41005005'),
(6,  'Grupo Industrial Iberica - Plataforma Ebro Zaragoza',      'A50006006'),
(7,  'Grupo Industrial Iberica - Factoria Atlantica Vigo',       'A36007007'),
(8,  'Grupo Industrial Iberica - Centro Tecnologico Malaga',     'A29008008'),
(9,  'Grupo Industrial Iberica - Planta Envases Valladolid',     'A47009009'),
(10, 'Grupo Industrial Iberica - Planta Termica Gijon',          'A33010010'),
(11, 'Grupo Industrial Iberica - Centro Distribucion Murcia',    'A30011011'),
(12, 'Grupo Industrial Iberica - Planta Reciclaje Tarragona',    'A43012012'),
(13, 'Grupo Industrial Iberica - Factoria Automocion Pamplona',  'A31013013'),
(14, 'Grupo Industrial Iberica - Centro Calidad Burgos',         'A09014014'),
(15, 'Grupo Industrial Iberica - Planta Insular Las Palmas',     'A35015015'),
(16, 'Grupo Industrial Iberica - Sede Corporativa Toledo',       'A45016016');

-- 6.2 Los 9 sectores de la Fábrica Principal (Sucursal 1) + departamentos de Barcelona (2) y Bilbao (3)
INSERT INTO departamento (id_departamento, id_empresa, nombre, es_rotativo) VALUES
(1,  1, 'Oficinas',                          FALSE),
(2,  1, 'Producción',                        TRUE),
(3,  1, 'Maquinaria',                        TRUE),
(4,  1, 'Almacén materias primas',           TRUE),
(5,  1, 'Almacén producto terminado',        TRUE),
(6,  1, 'Mantenimiento',                     FALSE),
(7,  1, 'Laboratorio de calidad',            TRUE),
(8,  1, 'Residuos',                          TRUE),
(9,  1, 'Sala de calderas / instalaciones',  FALSE),
(10, 2, 'Oficinas',                          FALSE),
(11, 2, 'Producción',                        TRUE),
(12, 2, 'Maquinaria',                        TRUE),
(13, 2, 'Almacén materias primas',           TRUE),
(14, 2, 'Almacén producto terminado',        TRUE),
(15, 2, 'Laboratorio de calidad',            TRUE),
(16, 3, 'Producción',                        TRUE),
(17, 3, 'Maquinaria',                        TRUE),
(18, 3, 'Mantenimiento',                     FALSE);

-- 6.3 Puertas físicas con lector RFID (id_departamento = NULL indica Zona Común de libre paso)
INSERT INTO zona (id_zona, id_empresa, id_departamento, nombre_zona) VALUES
(1,  1, NULL, 'Servicios y vestuarios (Zona Común)'),
(2,  1, NULL, 'Comedor (Zona Común)'),
(3,  1, NULL, 'Entrada principal (Zona Común)'),
(4,  1, 1,    'Oficinas'),
(5,  1, 2,    'Zona de producción'),
(6,  1, 3,    'Zona de maquinaria'),
(7,  1, 4,    'Almacén de materias primas'),
(8,  1, 5,    'Almacén de producto terminado'),
(9,  1, 6,    'Mantenimiento'),
(10, 1, 7,    'Laboratorio de control de calidad'),
(11, 1, 8,    'Área de residuos'),
(12, 1, 9,    'Sala de calderas / instalaciones'),
(13, 1, NULL, 'Entrada de mercancías - Muelle Norte (Zona Común)'),
(14, 1, NULL, 'Salida de producto - Muelle Este (Zona Común)'),
(15, 2, 11,   'Zona de producción Barcelona'),
(16, 2, 12,   'Zona de maquinaria Barcelona'),
(17, 2, 15,   'Laboratorio de control de calidad Barcelona'),
(18, 3, NULL, 'Entrada principal y Comedor Bilbao (Zona Común)');

-- 6.4 Catálogo de 16 turnos de 8 horas (Mañana, Tarde y Noche)
INSERT INTO turno (id_turno, nombre_turno, hora_inicio, hora_fin) VALUES
(1,  'MANANA', '06:00:00', '14:00:00'),
(2,  'TARDE',  '14:00:00', '22:00:00'),
(3,  'NOCHE',  '22:00:00', '06:00:00'),
(4,  'MANANA', '06:30:00', '14:30:00'),
(5,  'TARDE',  '14:30:00', '22:30:00'),
(6,  'NOCHE',  '22:30:00', '06:30:00'),
(7,  'MANANA', '07:00:00', '15:00:00'),
(8,  'TARDE',  '15:00:00', '23:00:00'),
(9,  'NOCHE',  '23:00:00', '07:00:00'),
(10, 'MANANA', '07:30:00', '15:30:00'),
(11, 'TARDE',  '15:30:00', '23:30:00'),
(12, 'NOCHE',  '23:30:00', '07:30:00'),
(13, 'MANANA', '08:00:00', '16:00:00'),
(14, 'TARDE',  '16:00:00', '00:00:00'),
(15, 'NOCHE',  '00:00:00', '08:00:00'),
(16, 'MANANA', '05:30:00', '13:30:00');

-- 6.5 Dotación mínima requerida: 2 operarios por sección y turno en los 9 sectores de Sucursal 1
INSERT INTO necesidad_turno (id_departamento, id_turno, empleados_necesarios) VALUES
(1,  1, 2), (1,  2, 2), (1,  3, 2),
(2,  1, 2), (2,  2, 2), (2,  3, 2),
(3,  1, 2), (3,  2, 2), (3,  3, 2),
(4,  1, 2), (4,  2, 2), (4,  3, 2),
(5,  1, 2), (5,  2, 2), (5,  3, 2),
(6,  1, 2), (6,  2, 2), (6,  3, 2),
(7,  1, 2), (7,  2, 2), (7,  3, 2),
(8,  1, 2), (8,  2, 2), (8,  3, 2),
(9,  1, 2), (9,  2, 2), (9,  3, 2);

-- 6.6 Plantilla de 23 operarios de fábrica (IDs 1..23) + 1 Administrador RR.HH. (ID 24, acceso universal)
INSERT INTO empleado (id_empleado, dni, nombre_completo, vivienda, fecha_registro) VALUES
(1,  '10000001A', 'Carlos Mendoza Rivera',       'C/ Alcala 142, 3º B, 28009 Madrid',            '2019-03-15'),
(2,  '10000002B', 'Laura Gomez Santamaria',      'Av. de America 48, 5º A, 28028 Madrid',        '2020-06-01'),
(3,  '10000003C', 'Miguel Angel Torres Ruiz',    'C/ Bravo Murillo 215, 2º C, 28020 Madrid',     '2021-01-10'),
(4,  '10000004D', 'Elena Navarro Castillo',      'C/ Arturo Soria 89, 1º D, 28027 Madrid',       '2021-05-20'),
(5,  '10000005E', 'David Serrano Molina',        'Paseo de Extremadura 74, 4º A, 28011 Madrid',  '2021-09-12'),
(6,  '10000006F', 'Patricia Morales Ortega',     'C/ Lopez de Hoyos 118, 2º B, 28002 Madrid',    '2022-02-01'),
(7,  '10000007G', 'Javier Dominguez Castro',     'Av. de la Albufera 62, 6º C, 28038 Madrid',    '2022-04-18'),
(8,  '10000008H', 'Sofia Romero Vazquez',        'C/ Fuencarral 95, 3º Izq, 28004 Madrid',       '2022-07-25'),
(9,  '10000009J', 'Alejandro Gil Blanco',        'C/ Doctor Esquerdo 33, 5º D, 28028 Madrid',    '2022-11-03'),
(10, '10000010K', 'Carmen Suarez Delgado',       'Av. Ciudad de Barcelona 29, 1º A, 28007 Madrid','2023-01-15'),
(11, '10000011L', 'Ruben Marin Aguirre',         'C/ Oca 51, 4º B, 28025 Madrid',                '2023-03-22'),
(12, '10000012M', 'Lucia Alonso Cano',           'C/ Marcelo Usera 84, 2º D, 28026 Madrid',      '2023-06-10'),
(13, '10000013N', 'Daniel Prieto Garrido',       'C/ Atocha 67, 3º C, 28012 Madrid',             '2023-09-01'),
(14, '10000014P', 'Paula Calvo Peña',            'C/ Cartagena 105, 5º B, 28002 Madrid',         '2024-01-08'),
(15, '10000015Q', 'Adrian Gallego Soto',         'C/ Aragó 280, 3º 1ª, 08007 Barcelona',         '2024-02-19'),
(16, '10000016R', 'Marta León Pascual',          'Av. Diagonal 412, 4º 2ª, 08037 Barcelona',     '2024-04-05'),
(17, '10000017S', 'Sergio Herrera Campos',       'Gran Via de les Corts 510, 2º, 08015 Barcelona','2024-06-15'),
(18, '10000018T', 'Beatriz Vega Fuentes',        'C/ Velazquez 38, 1º B, 28001 Madrid',          '2024-08-20'),
(19, '10000019V', 'Fernando Reyes Cabrera',      'C/ Princesa 72, 6º A, 28008 Madrid',           '2024-10-01'),
(20, '10000020W', 'Natalia Cortes Nieto',        'C/ Serrano 154, 2º C, 28002 Madrid',           '2025-01-10'),
(21, '10000021X', 'Andres Lozano Vega',          'C/ Goya 81, 4º D, 28001 Madrid',               '2025-03-01'),
(22, '10000022Y', 'Marta Serrano Pardo',         'Av. Reina Victoria 24, 3º A, 28003 Madrid',    '2025-05-15'),
(23, '10000023Z', 'Raul Gimenez Ortiz',          'C/ Embajadores 110, 1º C, 28045 Madrid',       '2025-07-01'),
(24, '00000024A', 'Administrador RR.HH. (Dirección)', 'Sede Corporativa - Dpto. Recursos Humanos, Madrid', '2019-01-01');

-- 6.7 Histórico de contratos y traslados entre sucursales (todos los 23 operarios activos en Sucursal 1; ID 24 en Sucursal 16)
INSERT INTO contrato_empresa (id_contrato, id_empleado, id_empresa, fecha_alta, fecha_baja, motivo_baja) VALUES
(1,  1,  2, '2019-03-15', '2021-06-30', 'TRASLADO_SUCURSAL'),
(2,  1,  1, '2021-07-01', NULL,         'ACTIVO'),
(3,  2,  3, '2020-06-01', '2022-12-31', 'TRASLADO_SUCURSAL'),
(4,  2,  1, '2023-01-01', NULL,         'ACTIVO'),
(5,  3,  1, '2021-01-10', NULL,         'ACTIVO'),
(6,  4,  1, '2021-05-20', NULL,         'ACTIVO'),
(7,  5,  1, '2021-09-12', NULL,         'ACTIVO'),
(8,  6,  1, '2022-02-01', NULL,         'ACTIVO'),
(9,  7,  1, '2022-04-18', NULL,         'ACTIVO'),
(10, 8,  1, '2022-07-25', NULL,         'ACTIVO'),
(11, 9,  1, '2022-11-03', NULL,         'ACTIVO'),
(12, 10, 1, '2023-01-15', NULL,         'ACTIVO'),
(13, 11, 1, '2023-03-22', NULL,         'ACTIVO'),
(14, 12, 1, '2023-06-10', NULL,         'ACTIVO'),
(15, 13, 1, '2023-09-01', NULL,         'ACTIVO'),
(16, 14, 1, '2024-01-08', NULL,         'ACTIVO'),
(17, 15, 2, '2024-02-19', '2025-12-31', 'TRASLADO_SUCURSAL'),
(18, 15, 1, '2026-01-01', NULL,         'ACTIVO'),
(19, 16, 2, '2024-04-05', '2025-12-31', 'TRASLADO_SUCURSAL'),
(20, 16, 1, '2026-01-01', NULL,         'ACTIVO'),
(21, 17, 2, '2024-06-15', '2025-12-31', 'TRASLADO_SUCURSAL'),
(22, 17, 1, '2026-01-01', NULL,         'ACTIVO'),
(23, 18, 1, '2024-08-20', NULL,         'ACTIVO'),
(24, 19, 1, '2024-10-01', NULL,         'ACTIVO'),
(25, 20, 1, '2025-01-10', NULL,         'ACTIVO'),
(26, 21, 1, '2025-03-01', NULL,         'ACTIVO'),
(27, 22, 1, '2025-05-15', NULL,         'ACTIVO'),
(28, 23, 1, '2025-07-01', NULL,         'ACTIVO'),
(29, 24, 16,'2019-01-01', NULL,         'ACTIVO');

-- Matriz completa cíclica de los 9 puestos del plano (1:Oficinas, 2:Producción, 3:Maquinaria,
-- 4:Almacén MP, 5:Almacén PT, 6:Mantenimiento, 7:Laboratorio calidad, 8:Residuos, 9:Sala calderas)
-- Todos los 23 empleados (IDs 1..23) están ACTIVOS por defecto en Sucursal 1 (4 puestos SI / 5 NO).
INSERT INTO permiso_departamento (id_empleado, id_departamento, puede_trabajar) VALUES
(1,  1, TRUE),  (1,  2, TRUE),  (1,  3, TRUE),  (1,  4, TRUE),  (1,  5, FALSE), (1,  6, FALSE), (1,  7, FALSE), (1,  8, FALSE), (1,  9, FALSE),
(21, 1, TRUE),  (21, 2, TRUE),  (21, 3, TRUE),  (21, 4, TRUE),  (21, 5, FALSE), (21, 6, FALSE), (21, 7, FALSE), (21, 8, FALSE), (21, 9, FALSE),
(3,  1, FALSE), (3,  2, TRUE),  (3,  3, TRUE),  (3,  4, TRUE),  (3,  5, TRUE),  (3,  6, FALSE), (3,  7, FALSE), (3,  8, FALSE), (3,  9, FALSE),
(4,  1, FALSE), (4,  2, TRUE),  (4,  3, TRUE),  (4,  4, TRUE),  (4,  5, TRUE),  (4,  6, FALSE), (4,  7, FALSE), (4,  8, FALSE), (4,  9, FALSE),
(5,  1, FALSE), (5,  2, FALSE), (5,  3, TRUE),  (5,  4, TRUE),  (5,  5, TRUE),  (5,  6, TRUE),  (5,  7, FALSE), (5,  8, FALSE), (5,  9, FALSE),
(7,  1, FALSE), (7,  2, FALSE), (7,  3, TRUE),  (7,  4, TRUE),  (7,  5, TRUE),  (7,  6, TRUE),  (7,  7, FALSE), (7,  8, FALSE), (7,  9, FALSE),
(8,  1, FALSE), (8,  2, FALSE), (8,  3, FALSE), (8,  4, TRUE),  (8,  5, TRUE),  (8,  6, TRUE),  (8,  7, TRUE),  (8,  8, FALSE), (8,  9, FALSE),
(10, 1, FALSE), (10, 2, FALSE), (10, 3, FALSE), (10, 4, TRUE),  (10, 5, TRUE),  (10, 6, TRUE),  (10, 7, TRUE),  (10, 8, FALSE), (10, 9, FALSE),
(6,  1, FALSE), (6,  2, FALSE), (6,  3, FALSE), (6,  4, FALSE), (6,  5, TRUE),  (6,  6, TRUE),  (6,  7, TRUE),  (6,  8, TRUE),  (6,  9, FALSE),
(11, 1, FALSE), (11, 2, FALSE), (11, 3, FALSE), (11, 4, FALSE), (11, 5, TRUE),  (11, 6, TRUE),  (11, 7, TRUE),  (11, 8, TRUE),  (11, 9, FALSE),
(2,  1, FALSE), (2,  2, FALSE), (2,  3, FALSE), (2,  4, FALSE), (2,  5, FALSE), (2,  6, TRUE),  (2,  7, TRUE),  (2,  8, TRUE),  (2,  9, TRUE),
(22, 1, FALSE), (22, 2, FALSE), (22, 3, FALSE), (22, 4, FALSE), (22, 5, FALSE), (22, 6, TRUE),  (22, 7, TRUE),  (22, 8, TRUE),  (22, 9, TRUE),
(9,  1, TRUE),  (9,  2, FALSE), (9,  3, FALSE), (9,  4, FALSE), (9,  5, FALSE), (9,  6, FALSE), (9,  7, TRUE),  (9,  8, TRUE),  (9,  9, TRUE),
(12, 1, TRUE),  (12, 2, FALSE), (12, 3, FALSE), (12, 4, FALSE), (12, 5, FALSE), (12, 6, FALSE), (12, 7, TRUE),  (12, 8, TRUE),  (12, 9, TRUE),
(13, 1, TRUE),  (13, 2, TRUE),  (13, 3, FALSE), (13, 4, FALSE), (13, 5, FALSE), (13, 6, FALSE), (13, 7, FALSE), (13, 8, TRUE),  (13, 9, TRUE),
(14, 1, TRUE),  (14, 2, TRUE),  (14, 3, FALSE), (14, 4, FALSE), (14, 5, FALSE), (14, 6, FALSE), (14, 7, FALSE), (14, 8, TRUE),  (14, 9, TRUE),
(20, 1, TRUE),  (20, 2, TRUE),  (20, 3, TRUE),  (20, 4, FALSE), (20, 5, FALSE), (20, 6, FALSE), (20, 7, FALSE), (20, 8, FALSE), (20, 9, TRUE),
(23, 1, TRUE),  (23, 2, TRUE),  (23, 3, TRUE),  (23, 4, FALSE), (23, 5, FALSE), (23, 6, FALSE), (23, 7, FALSE), (23, 8, FALSE), (23, 9, TRUE),
(15, 1, TRUE),  (15, 2, TRUE),  (15, 3, TRUE),  (15, 4, TRUE),  (15, 5, FALSE), (15, 6, FALSE), (15, 7, FALSE), (15, 8, FALSE), (15, 9, FALSE),
(16, 1, FALSE), (16, 2, FALSE), (16, 3, TRUE),  (16, 4, TRUE),  (16, 5, TRUE),  (16, 6, TRUE),  (16, 7, FALSE), (16, 8, FALSE), (16, 9, FALSE),
(17, 1, FALSE), (17, 2, FALSE), (17, 3, FALSE), (17, 4, FALSE), (17, 5, TRUE),  (17, 6, TRUE),  (17, 7, TRUE),  (17, 8, TRUE),  (17, 9, FALSE),
(18, 1, TRUE),  (18, 2, FALSE), (18, 3, FALSE), (18, 4, FALSE), (18, 5, FALSE), (18, 6, FALSE), (18, 7, TRUE),  (18, 8, TRUE),  (18, 9, TRUE),
(19, 1, TRUE),  (19, 2, TRUE),  (19, 3, FALSE), (19, 4, FALSE), (19, 5, TRUE),  (19, 6, FALSE), (19, 7, FALSE), (19, 8, FALSE), (19, 9, TRUE);

-- 6.9 Contadores iniciales de rotación acumulada (los triggers 1 y 2 crearon las filas base al insertar permiso_departamento)
UPDATE contabilizacion_rotacion SET veces_realizadas = 14, completado_en_ciclo = TRUE  WHERE id_empleado = 3  AND id_departamento = 2;
UPDATE contabilizacion_rotacion SET veces_realizadas = 11, completado_en_ciclo = TRUE  WHERE id_empleado = 3  AND id_departamento = 3;
UPDATE contabilizacion_rotacion SET veces_realizadas = 9,  completado_en_ciclo = FALSE WHERE id_empleado = 3  AND id_departamento = 4;
UPDATE contabilizacion_rotacion SET veces_realizadas = 12, completado_en_ciclo = TRUE  WHERE id_empleado = 4  AND id_departamento = 2;
UPDATE contabilizacion_rotacion SET veces_realizadas = 10, completado_en_ciclo = FALSE WHERE id_empleado = 4  AND id_departamento = 4;
UPDATE contabilizacion_rotacion SET veces_realizadas = 8,  completado_en_ciclo = FALSE WHERE id_empleado = 4  AND id_departamento = 5;
UPDATE contabilizacion_rotacion SET veces_realizadas = 15, completado_en_ciclo = TRUE  WHERE id_empleado = 5  AND id_departamento = 3;
UPDATE contabilizacion_rotacion SET veces_realizadas = 13, completado_en_ciclo = FALSE WHERE id_empleado = 5  AND id_departamento = 4;
UPDATE contabilizacion_rotacion SET veces_realizadas = 7,  completado_en_ciclo = FALSE WHERE id_empleado = 5  AND id_departamento = 5;
UPDATE contabilizacion_rotacion SET veces_realizadas = 11, completado_en_ciclo = TRUE  WHERE id_empleado = 6  AND id_departamento = 5;
UPDATE contabilizacion_rotacion SET veces_realizadas = 9,  completado_en_ciclo = TRUE  WHERE id_empleado = 6  AND id_departamento = 7;
UPDATE contabilizacion_rotacion SET veces_realizadas = 6,  completado_en_ciclo = FALSE WHERE id_empleado = 6  AND id_departamento = 8;
UPDATE contabilizacion_rotacion SET veces_realizadas = 10, completado_en_ciclo = TRUE  WHERE id_empleado = 7  AND id_departamento = 3;
UPDATE contabilizacion_rotacion SET veces_realizadas = 8,  completado_en_ciclo = FALSE WHERE id_empleado = 7  AND id_departamento = 4;
UPDATE contabilizacion_rotacion SET veces_realizadas = 5,  completado_en_ciclo = FALSE WHERE id_empleado = 7  AND id_departamento = 5;
UPDATE contabilizacion_rotacion SET veces_realizadas = 9,  completado_en_ciclo = TRUE  WHERE id_empleado = 8  AND id_departamento = 4;
UPDATE contabilizacion_rotacion SET veces_realizadas = 7,  completado_en_ciclo = FALSE WHERE id_empleado = 8  AND id_departamento = 5;
UPDATE contabilizacion_rotacion SET veces_realizadas = 4,  completado_en_ciclo = FALSE WHERE id_empleado = 8  AND id_departamento = 7;

INSERT INTO horario (id_horario, id_empleado, id_departamento, id_departamento_anterior, id_turno, fecha, estado) VALUES
-- Cierre del mes anterior (Miércoles 2026-09-30): los 23 operarios activos comparten el mismo id_horario (20260930)
-- y se diferencian en la PK compuesta (id_horario, id_empleado), enlazando con el 2026-10-01 sin repetir puesto:
--   * Turno 1 MANANA (18 operarios, 2 por cada sección 1..9)
(20260930, 1,  1, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 21, 1, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 4,  2, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 14, 2, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 3,  3, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 23, 3, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 5,  4, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 8,  4, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 7,  5, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 10, 5, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 2,  6, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 11, 6, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 6,  7, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 22, 7, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 12, 8, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 13, 8, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 9,  9, NULL, 1, '2026-09-30', 'ASIGNADO'),
(20260930, 20, 9, NULL, 1, '2026-09-30', 'ASIGNADO'),
--   * Turno 2 TARDE (5 operarios restantes activos)
(20260930, 15, 1, NULL, 2, '2026-09-30', 'ASIGNADO'),
(20260930, 16, 3, NULL, 2, '2026-09-30', 'ASIGNADO'),
(20260930, 17, 5, NULL, 2, '2026-09-30', 'ASIGNADO'),
(20260930, 18, 7, NULL, 2, '2026-09-30', 'ASIGNADO'),
(20260930, 19, 9, NULL, 2, '2026-09-30', 'ASIGNADO'),
-- Históricos con más de 1 año de antigüedad (2025-10-15, los 23 empleados) -> trg_asignar_id_horario_fecha y sp_mantenimiento_anual_y_rotacion los archivan con en_historial = TRUE
(20251015, 1,  1, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 21, 1, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 3,  2, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 4,  2, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 5,  3, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 7,  3, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 8,  4, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 10, 4, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 6,  5, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 11, 5, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 2,  6, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 22, 6, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 9,  7, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 12, 7, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 13, 8, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 14, 8, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 20, 9, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 23, 9, NULL, 1, '2025-10-15', 'ASIGNADO'),
(20251015, 15, 1, NULL, 2, '2025-10-15', 'ASIGNADO'),
(20251015, 16, 3, NULL, 2, '2025-10-15', 'ASIGNADO'),
(20251015, 17, 5, NULL, 2, '2025-10-15', 'ASIGNADO'),
(20251015, 18, 7, NULL, 2, '2025-10-15', 'ASIGNADO'),
(20251015, 19, 9, NULL, 2, '2025-10-15', 'ASIGNADO');

INSERT INTO salario_historico (id_salario, id_empleado, precio_hora, fecha_inicio, fecha_fin) VALUES
(1,  1,  16.00, '2023-01-01', '2023-12-31'),
(2,  1,  16.48, '2024-01-01', '2024-12-31'),
(3,  1,  16.97, '2025-01-01', NULL),
(4,  2,  15.50, '2024-01-01', '2024-12-31'),
(5,  2,  15.97, '2025-01-01', NULL),
(6,  3,  14.00, '2025-01-01', NULL),
(7,  4,  14.20, '2025-01-01', NULL),
(8,  5,  14.50, '2025-01-01', NULL),
(9,  6,  13.80, '2025-01-01', NULL),
(10, 7,  13.90, '2025-01-01', NULL),
(11, 8,  13.60, '2025-01-01', NULL),
(12, 9,  14.10, '2025-01-01', NULL),
(13, 10, 13.50, '2025-01-01', NULL),
(14, 11, 13.40, '2025-01-01', NULL),
(15, 12, 13.75, '2025-01-01', NULL),
(16, 13, 13.25, '2025-01-01', NULL),
(17, 14, 12.80, '2025-01-01', NULL),
(18, 15, 13.00, '2025-01-01', NULL),
(19, 16, 12.90, '2025-01-01', NULL),
(20, 17, 13.10, '2025-01-01', NULL),
(21, 18, 12.50, '2024-08-20', NULL),
(22, 19, 12.20, '2024-10-01', NULL),
(23, 20, 12.00, '2025-01-10', NULL),
(24, 21, 13.50, '2025-03-01', NULL),
(25, 22, 13.80, '2025-05-15', NULL),
(26, 23, 13.40, '2025-07-01', NULL),
(27, 24, 22.00, '2025-01-01', NULL);

-- Nóminas históricas previas (Agosto y Septiembre 2026) para comparar en el Selector de Mes
INSERT INTO nomina (id_nomina, id_empleado, id_empresa, anio, mes, importe_bruto) VALUES
(1,  1,  2, 2021, 6,  2450.00),
(2,  2,  3, 2022, 12, 2380.00),
(3,  1,  1, 2026, 8,  2876.42),
(4,  2,  1, 2026, 8,  2702.92),
(5,  3,  1, 2026, 8,  2369.50),
(6,  4,  1, 2026, 8,  2403.35),
(7,  5,  1, 2026, 8,  2463.19),
(8,  6,  1, 2026, 8,  2335.65),
(9,  7,  1, 2026, 8,  2352.58),
(10, 8,  1, 2026, 8,  2301.80),
(11, 9,  1, 2026, 8,  2395.24),
(12, 10, 1, 2026, 8,  2284.88),
(13, 11, 1, 2026, 8,  2267.95),
(14, 12, 1, 2026, 8,  2327.19),
(15, 13, 1, 2026, 8,  2242.56),
(16, 14, 1, 2026, 8,  2166.40),
(17, 15, 1, 2026, 8,  2200.25),
(18, 16, 1, 2026, 8,  2183.33),
(19, 17, 1, 2026, 8,  2217.18),
(20, 18, 1, 2026, 8,  2115.63),
(21, 19, 1, 2026, 8,  2064.85),
(22, 20, 1, 2026, 8,  2031.00),
(23, 21, 1, 2026, 8,  2293.31),
(24, 22, 1, 2026, 8,  2344.28),
(25, 23, 1, 2026, 8,  2267.95),
(26, 1,  1, 2026, 9,  3020.66),
(27, 2,  1, 2026, 9,  2840.66),
(28, 3,  1, 2026, 9,  2481.50),
(29, 4,  1, 2026, 9,  2525.83),
(30, 5,  1, 2026, 9,  2579.19),
(31, 6,  1, 2026, 9,  2446.05),
(32, 7,  1, 2026, 9,  2463.78),
(33, 8,  1, 2026, 9,  2419.10),
(34, 9,  1, 2026, 9,  2499.23),
(35, 10, 1, 2026, 9,  2392.88),
(36, 11, 1, 2026, 9,  2375.15),
(37, 12, 1, 2026, 9,  2437.19),
(38, 13, 1, 2026, 9,  2356.84),
(39, 14, 1, 2026, 9,  2268.80),
(40, 15, 1, 2026, 9,  2304.25),
(41, 16, 1, 2026, 9,  2286.53),
(42, 17, 1, 2026, 9,  2321.98),
(43, 18, 1, 2026, 9,  2215.63),
(44, 19, 1, 2026, 9,  2162.45),
(45, 20, 1, 2026, 9,  2127.00),
(46, 21, 1, 2026, 9,  2401.31),
(47, 22, 1, 2026, 9,  2454.68),
(48, 23, 1, 2026, 9,  2375.15);

-- Generación automática del cuadrante laboral completo de Octubre 2026 (22 días L-V sin findes,
-- 23 operarios activos por día compartiendo id_horario = YYYYMMDD y enlazando 2026-09-30 -> 2026-10-01 sin repetir puesto)
CALL sp_generar_horario_mes_completo(1, 2026, 10);

-- Registro de ausencias DESPUÉS de generar Octubre 2026 (días laborables L-V)
INSERT INTO ausencia (id_ausencia, id_empleado, tipo, fecha_inicio, fecha_fin, fecha_notificacion, porcentaje_cobro) VALUES
(1,  3,  'JUSTIFICADA',        '2026-10-05', '2026-10-06', '2026-10-04 18:00:00', 75.00),
(2,  4,  'MOTIVOS_PERSONALES', '2026-10-07', '2026-10-07', '2026-10-06 19:00:00', 100.00),
(3,  7,  'NO_JUSTIFICADA',     '2026-10-08', '2026-10-08', '2026-10-08 06:15:00', 0.00),
(4,  6,  'JUSTIFICADA',        '2026-10-12', '2026-10-13', '2026-10-11 12:30:00', 75.00),
(5,  8,  'MOTIVOS_PERSONALES', '2026-10-14', '2026-10-14', '2026-10-13 17:00:00', 100.00),
(6,  9,  'JUSTIFICADA',        '2026-10-15', '2026-10-16', '2026-10-14 09:00:00', 75.00),
(7,  10, 'NO_JUSTIFICADA',     '2026-10-15', '2026-10-15', '2026-10-15 06:20:00', 0.00),
(8,  11, 'MOTIVOS_PERSONALES', '2026-10-16', '2026-10-16', '2026-10-15 15:00:00', 100.00),
(9,  12, 'JUSTIFICADA',        '2026-10-19', '2026-10-20', '2026-10-18 11:00:00', 75.00),
(10, 13, 'MOTIVOS_PERSONALES', '2026-10-21', '2026-10-21', '2026-10-20 14:00:00', 100.00),
(11, 14, 'NO_JUSTIFICADA',     '2026-10-22', '2026-10-22', '2026-10-22 06:10:00', 0.00),
(12, 15, 'JUSTIFICADA',        '2026-10-22', '2026-10-23', '2026-10-21 08:30:00', 75.00),
(13, 16, 'MOTIVOS_PERSONALES', '2026-10-23', '2026-10-23', '2026-10-22 17:00:00', 100.00),
(14, 17, 'JUSTIFICADA',        '2026-10-26', '2026-10-26', '2026-10-25 12:00:00', 75.00),
(15, 18, 'MOTIVOS_PERSONALES', '2026-10-26', '2026-10-26', '2026-10-25 16:00:00', 100.00),
(16, 20, 'JUSTIFICADA',        '2026-10-27', '2026-10-27', '2026-10-26 10:00:00', 75.00);

-- Prueba automática en vivo sobre el cuadrante de Octubre 2026 (Miércoles 2026-10-28):
-- Si faltan las 2 personas asignadas a Producción [2], la 1ª deja 1 persona (no mueve nada)
-- y la 2ª deja 0 personas -> trg_ausencia_recolocar_horario cubre el puesto automáticamente sin repetir puesto.
SET @emp_p2_a = (
    SELECT id_empleado FROM horario
     WHERE fecha = '2026-10-28' AND id_departamento = 2 AND id_turno = 1 AND estado = 'ASIGNADO'
     ORDER BY id_empleado ASC LIMIT 1
);
SET @emp_p2_b = (
    SELECT id_empleado FROM horario
     WHERE fecha = '2026-10-28' AND id_departamento = 2 AND id_turno = 1 AND estado = 'ASIGNADO'
     ORDER BY id_empleado DESC LIMIT 1
);
INSERT INTO ausencia (id_empleado, tipo, fecha_inicio, fecha_fin, fecha_notificacion, porcentaje_cobro)
SELECT @emp_p2_a, 'JUSTIFICADA', '2026-10-28', '2026-10-28', '2026-10-27 18:00:00', 75.00
 WHERE @emp_p2_a IS NOT NULL;
INSERT INTO ausencia (id_empleado, tipo, fecha_inicio, fecha_fin, fecha_notificacion, porcentaje_cobro)
SELECT @emp_p2_b, 'NO_JUSTIFICADA', '2026-10-28', '2026-10-28', '2026-10-28 06:05:00', 0.00
 WHERE @emp_p2_b IS NOT NULL AND @emp_p2_b <> @emp_p2_a;

-- Fichajes reales de todo Octubre 2026 generados sobre los turnos ASIGNADO / RECOLOCADO
-- (id_fichaje YYYYMMDD compartido por todos los operarios de cada día y diferenciado por id_empleado)
INSERT INTO fichaje (id_fichaje, id_empleado, id_empresa, id_horario, hora_entrada, hora_salida, minutos_extra)
SELECT CAST(DATE_FORMAT(h.fecha, '%Y%m%d') AS UNSIGNED),
       h.id_empleado,
       1,
       h.id_horario,
       TIMESTAMP(h.fecha, t.hora_inicio),
       NULL,
       0
  FROM horario h
  INNER JOIN turno t ON h.id_turno = t.id_turno
 WHERE h.fecha BETWEEN '2026-10-01' AND '2026-10-30'
   AND h.estado IN ('ASIGNADO', 'RECOLOCADO')
 ORDER BY h.fecha ASC, h.id_empleado ASC;

UPDATE fichaje
   SET hora_salida = DATE_ADD(
       hora_entrada,
       INTERVAL (480 + (((id_empleado * 7 + DAY(hora_entrada) * 3) % 5) * 10)) MINUTE
   )
 WHERE hora_entrada >= '2026-10-01 00:00:00'
   AND hora_entrada < '2026-11-01 00:00:00'
   AND hora_salida IS NULL;

CALL sp_mantenimiento_anual_y_rotacion();

-- Cálculo oficial de nóminas de Octubre 2026 desde todas las horas fichadas, minutos extra y bajas
CALL sp_calcular_nomina_mensual(1, 2026, 10);

-- Cuentas de inicio de sesión 1:1 (se cargan antes de acceso_zona para que ID 24 tenga rol 'ADMIN' activo en ACCESO_ADMIN)
DELETE FROM usuario_sesion;
ALTER TABLE usuario_sesion AUTO_INCREMENT = 1;
INSERT INTO usuario_sesion (id_usuario_sesion, id_empleado, username, password_hash, salt, rol_app, activo, intentos_fallidos, bloqueado, ultimo_acceso) VALUES
(1,  1,  'carlos.mendoza',    SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad001', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad001', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(2,  2,  'laura.gomez',       SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad002', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad002', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(3,  3,  'miguel.torres',     SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad003', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad003', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(4,  4,  'elena.navarro',     SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad004', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad004', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(5,  5,  'david.serrano',     SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad005', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad005', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(6,  6,  'patricia.morales',  SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad006', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad006', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(7,  7,  'javier.dominguez',  SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad007', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad007', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(8,  8,  'sofia.romero',      SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad008', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad008', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(9,  9,  'alejandro.gil',     SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad009', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad009', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(10, 10, 'carmen.suarez',     SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad00a', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad00a', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(11, 11, 'ruben.marin',       SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad00b', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad00b', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(12, 12, 'lucia.alonso',      SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad00c', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad00c', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(13, 13, 'daniel.prieto',     SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad00d', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad00d', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(14, 14, 'paula.calvo',       SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad00e', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad00e', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(15, 15, 'adrian.gallego',    SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad00f', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad00f', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 14:00:00'),
(16, 16, 'marta.leon',        SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad010', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad010', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 14:00:00'),
(17, 17, 'sergio.herrera',    SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad011', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad011', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 14:00:00'),
(18, 18, 'beatriz.vega',      SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad012', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad012', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 14:00:00'),
(19, 19, 'fernando.reyes',    SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad013', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad013', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 14:00:00'),
(20, 20, 'natalia.cortes',    SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad014', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad014', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(21, 21, 'andres.lozano',     SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad015', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad015', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(22, 22, 'marta.serrano',     SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad016', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad016', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(23, 23, 'raul.gimenez',      SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad017', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad017', 'USUARIO', TRUE,  0, FALSE, '2026-10-30 06:00:00'),
(24, 24, 'admin.rrhh',        SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad018', 'Emp2026!'), 256), '9f86d081884c7d659a2feaa0c55ad018', 'ADMIN',   TRUE,  0, FALSE, '2026-10-30 08:00:00');

-- Autorizaciones excepcionales con explicación obligatoria en Octubre 2026 (autorizadas por encargados o RR.HH.)
INSERT INTO excepcion_acceso (id_excepcion, id_empleado, id_zona, tipo, autorizado_por, fecha_validez) VALUES
(1,  1,  10, 'Supervision extraordinaria de lote urgente en Laboratorio de Calidad',     2,  '2026-10-05'),
(2,  2,  4,  'Reunion de coordinacion tecnica de turnos en Oficinas Centrales',         1,  '2026-10-05'),
(3,  3,  9,  'Recogida de utillaje de prensa en Taller de Mantenimiento',                1,  '2026-10-06'),
(4,  4,  10, 'Entrega urgente de muestras de linea en Laboratorio de Calidad',           1,  '2026-10-07'),
(5,  5,  10, 'Verificacion de viscosidad de compuesto en Laboratorio',                   2,  '2026-10-08'),
(6,  6,  7,  'Comprobacion de albaran de entrada en Almacen Materias Primas',            1,  '2026-10-09'),
(7,  7,  11, 'Retirada de envases no conformes al Area de Residuos',                     2,  '2026-10-12'),
(8,  8,  6,  'Inspeccion conjunta de cinta transportadora en Maquinaria',                1,  '2026-10-13'),
(9,  9,  5,  'Toma de muestras de control en linea de Produccion',                       1,  '2026-10-14'),
(10, 10, 11, 'Traslado de mermas calibradas a Area de Residuos',                         2,  '2026-10-15'),
(11, 11, 6,  'Apoyo puntual en reajuste de troquel en Maquinaria',                       2,  '2026-10-16'),
(12, 12, 7,  'Inventario cruzado de lotes en Almacen Materias Primas',                   1,  '2026-10-19'),
(13, 13, 9,  'Solicitud de repuesto urgente en Taller de Mantenimiento',                 2,  '2026-10-20'),
(14, 14, 7,  'Descarga auxiliar de emergencia en Almacen Materias Primas',               1,  '2026-10-21'),
(15, 15, 8,  'Verificacion de palets preparados en Producto Terminado',                  1,  '2026-10-22'),
(16, 16, 12, 'Acompanamiento a revision de valvulas en Sala de Calderas',                2,  '2026-10-23'),
(17, 17, 4,  'Firma de certificacion de calidad autorizada por RR.HH. en Oficinas',      24, '2026-10-26'),
(18, 18, 6,  'Calibracion puntual de sensores autorizada por RR.HH. en Maquinaria',      24, '2026-10-27');

-- Auditoría automática de accesos a salas y puertas en Octubre 2026 (los 5 orígenes del trigger):
-- 1) Zonas comunes de libre paso (ZONA_COMUN)
INSERT INTO acceso_zona (id_empleado, id_zona, fecha_hora) VALUES
(1,  1,  '2026-10-05 05:50:00'),
(5,  2,  '2026-10-05 10:15:00'),
(6,  3,  '2026-10-05 05:55:00'),
(15, 13, '2026-10-05 13:50:00'),
(19, 14, '2026-10-06 13:52:00'),
(22, 1,  '2026-10-12 05:48:00'),
(18, 2,  '2026-10-15 17:30:00'),
(23, 3,  '2026-10-28 05:51:00');

-- 2) Accesos válidos exactamente en la sección y turno asignados en Octubre 2026 (SEGUN_HORARIO)
INSERT INTO acceso_zona (id_empleado, id_zona, fecha_hora)
SELECT h.id_empleado,
       z.id_zona,
       DATE_ADD(TIMESTAMP(h.fecha, t.hora_inicio), INTERVAL (15 + (h.id_empleado % 40)) MINUTE)
  FROM horario h
  INNER JOIN turno t ON h.id_turno = t.id_turno
  INNER JOIN zona z  ON z.id_departamento = h.id_departamento AND z.id_empresa = 1
 WHERE h.fecha IN ('2026-10-05', '2026-10-15', '2026-10-28')
   AND h.estado IN ('ASIGNADO', 'RECOLOCADO')
 ORDER BY h.fecha ASC, h.id_empleado ASC
 LIMIT 40;

-- 3) Accesos cubiertos por autorización puntual de encargado o RR.HH. (EXCEPCION_AUTORIZADA)
INSERT INTO acceso_zona (id_empleado, id_zona, fecha_hora)
SELECT ex.id_empleado,
       ex.id_zona,
       TIMESTAMP(ex.fecha_validez, '10:30:00')
  FROM excepcion_acceso ex
 WHERE ex.id_excepcion <= 12;

-- 4) Intentos no autorizados fuera de sección/horario ni excepción (FUERA_DE_HORARIO -> permitido=FALSE)
INSERT INTO acceso_zona (id_empleado, id_zona, fecha_hora) VALUES
(4,  12, '2026-10-06 11:45:00'),
(8,  12, '2026-10-07 12:30:00'),
(3,  10, '2026-10-12 09:20:00'),
(6,  4,  '2026-10-16 11:10:00'),
(18, 5,  '2026-10-20 15:10:00'),
(19, 10, '2026-10-27 16:05:00');

-- 5) Accesos universales de Administrador RR.HH. (ACCESO_ADMIN -> permitido=TRUE en cualquier sala)
INSERT INTO acceso_zona (id_empleado, id_zona, fecha_hora) VALUES
(24, 5,  '2026-10-05 08:15:00'),
(24, 10, '2026-10-12 11:00:00'),
(24, 12, '2026-10-20 16:45:00');


