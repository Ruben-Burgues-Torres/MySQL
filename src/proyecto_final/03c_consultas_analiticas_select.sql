-- =====================================================================================
-- CONSULTAS ANALÍTICAS (SELECT) - PROYECTO sistema_horarios_pro (MySQL 8.4)
-- =====================================================================================
-- Este archivo contiene exclusivamente las 14 consultas analíticas (10 originales de
-- auditoría + 4 nuevas consultas directivas de Riesgo PRL, Centros de Coste,
-- Estabilidad Operativa y Seguridad Integral), separadas del script principal
-- '03_sistema_horarios_pro.sql'.
--
-- ORDEN DE EJECUCIÓN EN MYSQL WORKBENCH / CONSOLA:
--   1) SOURCE C:/Users/theki/Desktop/proyecto_sql/03_sistema_horarios_pro.sql;
--   2) SOURCE C:/Users/theki/Desktop/proyecto_sql/03b_datos_prueba_inserts.sql;
--   3) SOURCE C:/Users/theki/Desktop/proyecto_sql/03c_consultas_analiticas_select.sql;
-- =====================================================================================

SET NAMES utf8mb4;
USE sistema_horarios_pro;

-- =====================================================================================
-- 8. LAS 14 CONSULTAS ANALÍTICAS (10 ORIGINALES + 4 NUEVAS DE ALTO VALOR DIRECTIVO)
-- =====================================================================================
-- Estas 14 consultas demuestran técnicas avanzadas de SQL (JOINs, CTEs, subconsultas,
-- funciones ventana DENSE_RANK/LAG/SUM OVER y llamadas a nuestras UDFs) y responden a
-- necesidades reales de RR.HH., Encargados de Zona, Dirección Financiera y Seguridad.

-- Consulta 1 (Window Function DENSE_RANK): Ranking de rotaciones por sección rotativa
SELECT
    d.nombre AS departamento_rotativo,
    e.id_empleado,
    e.nombre_completo,
    cr.veces_realizadas,
    IF(cr.completado_en_ciclo, 'SI', 'NO') AS completado_en_ciclo_actual,
    DENSE_RANK() OVER (
        PARTITION BY cr.id_departamento
        ORDER BY cr.veces_realizadas DESC
    ) AS ranking_rotacion_sector
FROM contabilizacion_rotacion cr
INNER JOIN empleado e     ON cr.id_empleado = e.id_empleado
INNER JOIN departamento d ON cr.id_departamento = d.id_departamento
WHERE d.es_rotativo = TRUE
ORDER BY d.nombre ASC, ranking_rotacion_sector ASC;

-- Consulta 2 (CTE): Coste teórico vs coste real abonado y ahorro por tipo de ausencia (100%, 75%, 0%)
WITH cte_coste_ausencias AS (
    SELECT
        a.id_ausencia,
        e.id_empleado,
        e.nombre_completo,
        a.tipo AS tipo_ausencia,
        (DATEDIFF(a.fecha_fin, a.fecha_inicio) + 1) AS dias_baja,
        sh.precio_hora,
        a.porcentaje_cobro,
        ROUND((DATEDIFF(a.fecha_fin, a.fecha_inicio) + 1) * 8 * sh.precio_hora, 2) AS coste_teorico_100,
        ROUND((DATEDIFF(a.fecha_fin, a.fecha_inicio) + 1) * 8 * sh.precio_hora * (a.porcentaje_cobro / 100.0), 2) AS coste_abonado_empresa
    FROM ausencia a
    INNER JOIN empleado e ON a.id_empleado = e.id_empleado
    INNER JOIN salario_historico sh
            ON sh.id_empleado = e.id_empleado
           AND sh.fecha_fin IS NULL
)
SELECT
    tipo_ausencia,
    porcentaje_cobro,
    COUNT(id_ausencia) AS total_partes_baja,
    SUM(dias_baja) AS total_dias_ausencia,
    SUM(coste_teorico_100) AS coste_sin_descuento_eur,
    SUM(coste_abonado_empresa) AS coste_real_abonado_eur,
    SUM(coste_teorico_100 - coste_abonado_empresa) AS ahorro_empresa_eur
FROM cte_coste_ausencias
GROUP BY tipo_ausencia, porcentaje_cobro
ORDER BY coste_real_abonado_eur DESC;

-- Consulta 3 (Window Functions LAG y SUM OVER): Evolución mensual y acumulado histórico de nóminas por empleado
SELECT
    e.id_empleado,
    e.nombre_completo,
    emp.nombre AS sucursal_pago,
    n.anio,
    n.mes,
    n.importe_bruto AS nomina_mes_actual,
    LAG(n.importe_bruto, 1, 0.00) OVER (
        PARTITION BY n.id_empleado
        ORDER BY n.anio ASC, n.mes ASC
    ) AS nomina_mes_anterior,
    ROUND(
        n.importe_bruto - LAG(n.importe_bruto, 1, n.importe_bruto) OVER (
            PARTITION BY n.id_empleado
            ORDER BY n.anio ASC, n.mes ASC
        ),
        2
    ) AS variacion_mensual_eur,
    SUM(n.importe_bruto) OVER (
        PARTITION BY n.id_empleado
        ORDER BY n.anio ASC, n.mes ASC
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS acumulado_historico_pagado_eur
FROM nomina n
INNER JOIN empleado e  ON n.id_empleado = e.id_empleado
INNER JOIN empresa emp ON n.id_empresa = emp.id_empresa
ORDER BY e.id_empleado ASC, n.anio ASC, n.mes ASC;

-- Consulta 4 (LEFT JOIN + UDF fn_porcentaje_accesos_permitidos): Auditoría de los 5 orígenes de acceso RFID por empleado
SELECT
    e.id_empleado,
    e.nombre_completo,
    COUNT(az.id_acceso) AS total_pasos_puerta,
    SUM(CASE WHEN az.validacion_horario = 'CORRECTO'   THEN 1 ELSE 0 END) AS accesos_enum_correcto,
    SUM(CASE WHEN az.validacion_horario = 'INCORRECTO' THEN 1 ELSE 0 END) AS accesos_enum_incorrecto,
    SUM(CASE WHEN az.origen = 'ZONA_COMUN'           THEN 1 ELSE 0 END) AS accesos_zona_comun,
    SUM(CASE WHEN az.origen = 'ACCESO_ADMIN'         THEN 1 ELSE 0 END) AS accesos_admin_total,
    SUM(CASE WHEN az.origen = 'SEGUN_HORARIO'        THEN 1 ELSE 0 END) AS accesos_segun_horario,
    SUM(CASE WHEN az.origen = 'EXCEPCION_AUTORIZADA' THEN 1 ELSE 0 END) AS accesos_con_excepcion_jefe,
    SUM(CASE WHEN az.origen = 'FUERA_DE_HORARIO'     THEN 1 ELSE 0 END) AS alertas_fuera_de_horario,
    fn_porcentaje_accesos_permitidos(e.id_empleado) AS porcentaje_cumplimiento
FROM empleado e
LEFT JOIN acceso_zona az ON e.id_empleado = az.id_empleado
GROUP BY e.id_empleado, e.nombre_completo
ORDER BY alertas_fuera_de_horario DESC, total_pasos_puerta DESC;

-- Consulta 5 (RIGHT JOIN): Mapa de calor de accesos e intrusiones por puerta/zona física
SELECT
    z.id_zona,
    emp.nombre AS sucursal,
    COALESCE(d.nombre, 'ZONA COMUN LIBRE PASO') AS sector_asociado,
    z.nombre_zona,
    COUNT(az.id_acceso) AS total_accesos_registrados,
    SUM(CASE WHEN az.permitido = FALSE THEN 1 ELSE 0 END) AS intrusiones_detectadas
FROM acceso_zona az
RIGHT JOIN zona z          ON az.id_zona = z.id_zona
INNER JOIN empresa emp     ON z.id_empresa = emp.id_empresa
LEFT JOIN departamento d   ON z.id_departamento = d.id_departamento
GROUP BY z.id_zona, emp.nombre, d.nombre, z.nombre_zona
ORDER BY total_accesos_registrados DESC, z.id_zona ASC;

-- Consulta 6 (Subconsultas correlacionadas): Antigüedad en el grupo, contratos firmados, traslados y sucursal activa
SELECT
    e.id_empleado,
    e.dni,
    e.nombre_completo,
    e.vivienda,
    e.fecha_registro AS fecha_ingreso_grupo,
    TIMESTAMPDIFF(YEAR, e.fecha_registro, CURDATE()) AS `años_antiguedad_grupo`,
    (SELECT COUNT(*) FROM contrato_empresa ce WHERE ce.id_empleado = e.id_empleado) AS total_contratos_firmados,
    (SELECT COUNT(*) FROM contrato_empresa ce WHERE ce.id_empleado = e.id_empleado AND ce.motivo_baja = 'TRASLADO_SUCURSAL') AS traslados_entre_sucursales,
    (
        SELECT emp.nombre
          FROM contrato_empresa ce
          INNER JOIN empresa emp ON ce.id_empresa = emp.id_empresa
         WHERE ce.id_empleado = e.id_empleado
           AND ce.motivo_baja = 'ACTIVO'
           AND ce.fecha_baja IS NULL
         LIMIT 1
    ) AS sucursal_actual_activa
FROM empleado e
ORDER BY traslados_entre_sucursales DESC, `años_antiguedad_grupo` DESC;

-- Consulta 7 (Window Function LAG): Evolución salarial y % real de subida aplicada por empleado
SELECT
    e.id_empleado,
    e.nombre_completo,
    sh.id_salario,
    sh.fecha_inicio,
    COALESCE(CAST(sh.fecha_fin AS CHAR), 'VIGENTE') AS fecha_fin,
    sh.precio_hora AS precio_hora_actual,
    LAG(sh.precio_hora) OVER (PARTITION BY sh.id_empleado ORDER BY sh.fecha_inicio ASC) AS precio_hora_anterior,
    ROUND(
        ((sh.precio_hora - LAG(sh.precio_hora) OVER (PARTITION BY sh.id_empleado ORDER BY sh.fecha_inicio ASC))
        / LAG(sh.precio_hora) OVER (PARTITION BY sh.id_empleado ORDER BY sh.fecha_inicio ASC)) * 100,
        2
    ) AS porcentaje_subida_aplicado
FROM salario_historico sh
INNER JOIN empleado e ON sh.id_empleado = e.id_empleado
ORDER BY e.id_empleado ASC, sh.fecha_inicio ASC;

-- Consulta 8 (JOIN múltiple + UDF fn_horas_trabajadas): Desglose de fichajes, horas reales y suplemento +25% de horas extra
SELECT
    f.id_fichaje,
    e.nombre_completo AS trabajador,
    d.nombre AS departamento_asignado,
    t.nombre_turno,
    f.hora_entrada,
    f.hora_salida,
    fn_horas_trabajadas(f.id_fichaje, f.id_empleado) AS horas_totales_trabajadas,
    f.minutos_extra,
    sh.precio_hora,
    ROUND(fn_horas_trabajadas(f.id_fichaje, f.id_empleado) * sh.precio_hora, 2) AS coste_base_mas_tiempo_eur,
    ROUND((f.minutos_extra / 60.0) * sh.precio_hora * 0.25, 2) AS suplemento_25_porciento_extra_eur
FROM fichaje f
INNER JOIN empleado e          ON f.id_empleado = e.id_empleado
LEFT JOIN horario h            ON f.id_horario = h.id_horario AND f.id_empleado = h.id_empleado
LEFT JOIN departamento d       ON h.id_departamento = d.id_departamento
LEFT JOIN turno t              ON h.id_turno = t.id_turno
INNER JOIN salario_historico sh
        ON sh.id_empleado = f.id_empleado
       AND sh.fecha_fin IS NULL
WHERE f.hora_salida IS NOT NULL
ORDER BY f.minutos_extra DESC, f.id_fichaje ASC, f.id_empleado ASC;

-- Consulta 9 (CTE + EXISTS + UDF fn_obtener_depto_rotacion): Polivalencia de operarios activos y próximo puesto rotativo
WITH cte_polivalencia AS (
    SELECT
        pd.id_empleado,
        SUM(CASE WHEN pd.puede_trabajar = TRUE  THEN 1 ELSE 0 END) AS sectores_habilitados,
        SUM(CASE WHEN pd.puede_trabajar = FALSE THEN 1 ELSE 0 END) AS sectores_no_habilitados
    FROM permiso_departamento pd
    GROUP BY pd.id_empleado
)
SELECT
    e.id_empleado,
    e.nombre_completo,
    pol.sectores_habilitados,
    pol.sectores_no_habilitados,
    fn_obtener_depto_rotacion(e.id_empleado) AS id_proximo_depto_rotativo,
    d_prox.nombre AS nombre_proximo_depto_rotativo
FROM empleado e
INNER JOIN cte_polivalencia pol ON e.id_empleado = pol.id_empleado
LEFT JOIN departamento d_prox   ON d_prox.id_departamento = fn_obtener_depto_rotacion(e.id_empleado)
WHERE EXISTS (
    SELECT 1
      FROM contrato_empresa ce
     WHERE ce.id_empleado = e.id_empleado
       AND ce.motivo_baja = 'ACTIVO'
       AND ce.fecha_baja IS NULL
)
ORDER BY pol.sectores_habilitados DESC, e.id_empleado ASC;

-- Consulta 10 (JOIN + LEFT JOIN auditoría): Trazabilidad de excepciones/urgencias autorizadas y cuántas veces se usaron en puerta
SELECT
    ex.id_excepcion,
    ex.fecha_validez,
    trab.nombre_completo AS trabajador_autorizado,
    jefe.nombre_completo AS encargado_autorizador,
    z.nombre_zona AS zona_autorizada,
    ex.tipo AS motivo_autorizacion,
    COUNT(az.id_acceso) AS veces_utilizada_en_lector,
    MIN(az.fecha_hora) AS primer_paso_registrado
FROM excepcion_acceso ex
INNER JOIN empleado trab ON ex.id_empleado = trab.id_empleado
INNER JOIN empleado jefe ON ex.autorizado_por = jefe.id_empleado
INNER JOIN zona z        ON ex.id_zona = z.id_zona
LEFT JOIN acceso_zona az ON az.id_excepcion = ex.id_excepcion
GROUP BY
    ex.id_excepcion,
    ex.fecha_validez,
    trab.nombre_completo,
    jefe.nombre_completo,
    z.nombre_zona,
    ex.tipo
ORDER BY veces_utilizada_en_lector DESC, ex.id_excepcion ASC;

-- Consulta 11 (NUEVA - CTE múltiple + DENSE_RANK): Análisis de Riesgo PRL y Cuellos de Botella de Formación por Sección
-- Sirve a RR.HH. para detectar en qué secciones críticas hay pocos operarios habilitados frente a la dotación diaria necesaria.
WITH cte_habilitados AS (
    SELECT
        pd.id_departamento,
        COUNT(DISTINCT pd.id_empleado) AS operarios_habilitados_activos
    FROM permiso_departamento pd
    INNER JOIN departamento d ON pd.id_departamento = d.id_departamento
    INNER JOIN contrato_empresa ce
            ON ce.id_empleado = pd.id_empleado
           AND ce.id_empresa = d.id_empresa
           AND ce.motivo_baja = 'ACTIVO'
           AND ce.fecha_baja IS NULL
    WHERE pd.puede_trabajar = TRUE
    GROUP BY pd.id_departamento
),
cte_necesidad AS (
    SELECT
        nt.id_departamento,
        SUM(nt.empleados_necesarios) AS dotacion_diaria_necesaria
    FROM necesidad_turno nt
    GROUP BY nt.id_departamento
)
SELECT
    d.id_departamento,
    emp.nombre AS sucursal,
    d.nombre AS seccion,
    IF(d.es_rotativo, 'ROTATIVO', 'ESPECIALISTA') AS tipo_seccion,
    COALESCE(h.operarios_habilitados_activos, 0) AS operarios_habilitados,
    COALESCE(n.dotacion_diaria_necesaria, 0) AS dotacion_diaria_necesaria,
    ROUND(
        COALESCE(h.operarios_habilitados_activos, 0) / NULLIF(COALESCE(n.dotacion_diaria_necesaria, 0), 0),
        2
    ) AS ratio_cobertura_prl,
    CASE
        WHEN COALESCE(h.operarios_habilitados_activos, 0) < COALESCE(n.dotacion_diaria_necesaria, 0) THEN 'CRITICO (DEFICIT)'
        WHEN COALESCE(h.operarios_habilitados_activos, 0) <= COALESCE(n.dotacion_diaria_necesaria, 0) + 2 THEN 'MEDIO (JUSTO)'
        ELSE 'SEGURO'
    END AS nivel_riesgo_prl,
    DENSE_RANK() OVER (ORDER BY COALESCE(h.operarios_habilitados_activos, 0) ASC) AS ranking_vulnerabilidad
FROM departamento d
INNER JOIN empresa emp ON d.id_empresa = emp.id_empresa
LEFT JOIN cte_habilitados h ON d.id_departamento = h.id_departamento
LEFT JOIN cte_necesidad n   ON d.id_departamento = n.id_departamento
WHERE d.id_empresa = 1
ORDER BY ranking_vulnerabilidad ASC, d.id_departamento ASC;

-- Consulta 12 (NUEVA - CTE + Window Function SUM OVER + UDF): Coste Laboral Real y Peso Presupuestario por Sección (Centro de Coste)
-- Sirve a Dirección Financiera para saber qué sección consume más presupuesto salarial y dónde se concentran las horas extra.
WITH cte_coste_seccion AS (
    SELECT
        d.id_departamento,
        d.nombre AS seccion,
        COUNT(f.id_fichaje) AS total_fichajes,
        ROUND(SUM(fn_horas_trabajadas(f.id_fichaje, f.id_empleado)), 2) AS horas_totales_trabajadas,
        SUM(f.minutos_extra) AS minutos_extra_totales,
        ROUND(SUM(fn_horas_trabajadas(f.id_fichaje, f.id_empleado) * sh.precio_hora), 2) AS coste_base_eur,
        ROUND(SUM((f.minutos_extra / 60.0) * sh.precio_hora * 0.25), 2) AS coste_plus_extra_25_eur
    FROM fichaje f
    INNER JOIN horario h
            ON f.id_horario = h.id_horario
           AND f.id_empleado = h.id_empleado
    INNER JOIN departamento d ON h.id_departamento = d.id_departamento
    INNER JOIN salario_historico sh
            ON sh.id_empleado = f.id_empleado
           AND DATE(f.hora_entrada) >= sh.fecha_inicio
           AND (sh.fecha_fin IS NULL OR DATE(f.hora_entrada) <= sh.fecha_fin)
    WHERE f.hora_salida IS NOT NULL
    GROUP BY d.id_departamento, d.nombre
)
SELECT
    id_departamento,
    seccion,
    total_fichajes,
    horas_totales_trabajadas,
    minutos_extra_totales,
    coste_base_eur,
    coste_plus_extra_25_eur,
    ROUND(coste_base_eur + coste_plus_extra_25_eur, 2) AS coste_total_seccion_eur,
    ROUND(
        ((coste_base_eur + coste_plus_extra_25_eur)
         / NULLIF(SUM(coste_base_eur + coste_plus_extra_25_eur) OVER (), 0)) * 100,
        2
    ) AS peso_presupuestario_pct,
    DENSE_RANK() OVER (ORDER BY (coste_base_eur + coste_plus_extra_25_eur) DESC) AS ranking_coste
FROM cte_coste_seccion
ORDER BY ranking_coste ASC, id_departamento ASC;

-- Consulta 13 (NUEVA - KPIs Operativos): Panel de Estabilidad del Cuadrante (Absentismo y Recolocaciones por Sección)
-- Sirve a los Encargados de Zona para identificar qué secciones sufren más bajas o requieren más recolocaciones de emergencia.
SELECT
    d.id_departamento,
    d.nombre AS seccion,
    COUNT(*) AS total_turnos_activos,
    SUM(CASE WHEN h.estado = 'ASIGNADO'   THEN 1 ELSE 0 END) AS turnos_normales,
    SUM(CASE WHEN h.estado = 'AUSENTE'    THEN 1 ELSE 0 END) AS turnos_ausentes,
    SUM(CASE WHEN h.estado = 'RECOLOCADO' THEN 1 ELSE 0 END) AS turnos_recolocados,
    ROUND((SUM(CASE WHEN h.estado = 'AUSENTE' THEN 1 ELSE 0 END) * 100.0) / COUNT(*), 2) AS tasa_absentismo_pct,
    ROUND((SUM(CASE WHEN h.estado = 'RECOLOCADO' THEN 1 ELSE 0 END) * 100.0) / COUNT(*), 2) AS tasa_recolocacion_pct,
    ROUND((SUM(CASE WHEN h.estado IN ('AUSENTE', 'RECOLOCADO') THEN 1 ELSE 0 END) * 100.0) / COUNT(*), 2) AS indice_inestabilidad_pct
FROM horario h
INNER JOIN departamento d ON h.id_departamento = d.id_departamento
WHERE h.en_historial = FALSE
GROUP BY d.id_departamento, d.nombre
ORDER BY indice_inestabilidad_pct DESC, turnos_ausentes DESC, d.id_departamento ASC;

-- Consulta 14 (NUEVA - Seguridad Integral): Radar Unificado de Incidentes (Login Bloqueado/Fallido + Intrusiones RFID)
-- Sirve a Seguridad y RR.HH. para cruzar en un único panel riesgos lógicos (cuentas) y riesgos físicos (puertas).
WITH cte_rfid_riesgo AS (
    SELECT
        az.id_empleado,
        COUNT(*) AS total_pasos_rfid,
        SUM(CASE WHEN az.permitido = FALSE OR az.origen = 'FUERA_DE_HORARIO' THEN 1 ELSE 0 END) AS intrusiones_rfid,
        MAX(CASE WHEN az.permitido = FALSE THEN az.fecha_hora ELSE NULL END) AS ultima_intrusion_rfid
    FROM acceso_zona az
    GROUP BY az.id_empleado
)
SELECT
    e.id_empleado,
    e.nombre_completo,
    us.username,
    us.rol_app,
    IF(us.activo, 'ACTIVA', 'DESACTIVADA') AS estado_cuenta,
    us.intentos_fallidos AS intentos_login_fallidos,
    IF(us.bloqueado, 'BLOQUEADA', 'OK') AS bloqueo_login,
    COALESCE(r.total_pasos_rfid, 0) AS total_pasos_rfid,
    COALESCE(r.intrusiones_rfid, 0) AS intrusiones_rfid,
    r.ultima_intrusion_rfid,
    CASE
        WHEN us.bloqueado = TRUE THEN 'CRITICA (CUENTA BLOQUEADA)'
        WHEN COALESCE(r.intrusiones_rfid, 0) >= 1 AND us.intentos_fallidos > 0 THEN 'ALTA (RIESGO MIXTO LOGIN+RFID)'
        WHEN COALESCE(r.intrusiones_rfid, 0) >= 1 THEN 'ALTA (INTRUSIONES RFID)'
        WHEN us.intentos_fallidos > 0 THEN 'MEDIA (INTENTOS FALLIDOS LOGIN)'
        ELSE 'NORMAL (SIN INCIDENCIAS)'
    END AS nivel_alerta_seguridad
FROM empleado e
INNER JOIN usuario_sesion us ON e.id_empleado = us.id_empleado
LEFT JOIN cte_rfid_riesgo r  ON e.id_empleado = r.id_empleado
ORDER BY
    us.bloqueado DESC,
    COALESCE(r.intrusiones_rfid, 0) DESC,
    us.intentos_fallidos DESC,
    e.id_empleado ASC;


