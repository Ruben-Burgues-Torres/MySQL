# Arquitectura, Diagrama Mermaid y Comparativa Técnica (`sistema_horarios_pro`)

## 1. Arquitectura de Datos en 3ª Forma Normal (17 Tablas)

El modelo relacional se divide en **14 tablas de entidades** y **3 tablas intermedias N:M** (`necesidad_turno`, `permiso_departamento` y `contabilizacion_rotacion`), garantizando que cada atributo no clave dependa única, directa y exclusivamente de su clave primaria (3FN), con toda la lógica de negocio ejecutándose directamente en **MySQL 8.4** y quedando Python como cliente visor/editor seguro:

```mermaid
erDiagram
    EMPRESA ||--o{ DEPARTAMENTO : "posee (TIENE_DEPTO)"
    EMPRESA ||--o{ ZONA : "contiene (POSEE_ZONA)"
    DEPARTAMENTO |o--o{ ZONA : "delimita (ASOCIA_DEPTO, NULL=Comun)"
    DEPARTAMENTO ||--o{ NECESIDAD_TURNO : "requiere (N:M)"
    TURNO ||--o{ NECESIDAD_TURNO : "define franja (N:M)"
    EMPLEADO ||--o{ CONTRATO_EMPRESA : "historico sucursal (HIST_CONTRATO)"
    EMPRESA ||--o{ CONTRATO_EMPRESA : "contiene (CONTIENE)"
    EMPLEADO ||--o{ AUSENCIA : "notifica baja (TIENE_AUSENCIA)"
    EMPLEADO ||--o{ PERMISO_DEPARTAMENTO : "formacion (N:M)"
    DEPARTAMENTO ||--o{ PERMISO_DEPARTAMENTO : "habilita (N:M)"
    EMPLEADO ||--o{ CONTABILIZACION_ROTACION : "justicia rotativa (N:M)"
    DEPARTAMENTO ||--o{ CONTABILIZACION_ROTACION : "acumula ciclo (N:M)"
    EMPLEADO ||--o{ HORARIO : "planifica (ASIGNA_HOR)"
    DEPARTAMENTO ||--o{ HORARIO : "asigna sector (PLANIFICA)"
    TURNO ||--o{ HORARIO : "asigna turno (EN_TURNO)"
    EMPLEADO ||--o{ FICHAJE : "registra E/S (REALIZA_FICH)"
    EMPRESA ||--o{ FICHAJE : "sede fichaje (FICHA_EN)"
    HORARIO |o--o{ FICHAJE : "verifica turno (VERIFICA_FICH)"
    EMPLEADO ||--o{ SALARIO_HISTORICO : "evolucion anual (HIST_SALARIO)"
    EMPLEADO ||--o{ NOMINA : "percibe (RECIBE_NOM)"
    EMPRESA ||--o{ NOMINA : "abona (PAGA_NOM)"
    EMPLEADO ||--o{ EXCEPCION_ACCESO : "solicita / autoriza"
    ZONA ||--o{ EXCEPCION_ACCESO : "habilita paso puntual (EXCEP_ZONA)"
    EMPLEADO ||--o{ ACCESO_ZONA : "cruza lector (ACCEDE_ZONA)"
    ZONA ||--o{ ACCESO_ZONA : "audita puerta (SE_REGISTRA)"
    EXCEPCION_ACCESO |o--o{ ACCESO_ZONA : "justifica acceso (JUSTIFICA)"
    EMPLEADO |o--|| USUARIO_SESION : "inicia sesion 1:1 (TIENE_SESION)"
```

### Resumen de los 6 Bloques Funcionales

| Bloque | Tabla | Tipo | Clave Primaria (PK) | Reglas de Negocio y Restricciones Clave |
| :--- | :--- | :--- | :--- | :--- |
| **A** | `empresa` | Entidad (1) | `id_empresa` | `UNIQUE(cif)`. Catálogo de sucursales del grupo empresarial. |
| **A** | `departamento` | Entidad (2) | `id_departamento` | 9 sectores en fábrica principal: 6 con `es_rotativo = TRUE` (Producción, Maquinaria, Almacenes, Laboratorio, Residuos) y 3 con `FALSE` (Oficinas, Mantenimiento, Sala de calderas). |
| **A** | `zona` | Entidad (3) | `id_zona` | `id_departamento NULL` identifica zonas comunes de libre paso (Vestuarios, Comedor, Pasillos). |
| **A** | `turno` | Entidad (4) | `id_turno` | `ENUM('MANANA', 'TARDE', 'NOCHE')` con franjas de 8 horas (480 min). |
| **A** | `necesidad_turno` | **Intermedia N:M (5)** | `(id_departamento, id_turno)` | `DEFAULT 2`, `CHECK (empleados_necesarios > 0)`. |
| **B** | `empleado` | Entidad (6) | `id_empleado` | `UNIQUE(dni)`, `vivienda` (domicilio personal) y `fecha_registro` global en el grupo. |
| **B** | `contrato_empresa` | Entidad (7) | `id_contrato` | `motivo_baja` en `('ACTIVO', 'TRASLADO_SUCURSAL', 'DESPIDO', 'BAJA_VOLUNTARIA')`. |
| **B** | `ausencia` | Entidad (8) | `id_ausencia` | `porcentaje_cobro` en `(75.00, 100.00, 0.00)` según tipo de baja y control de `fecha_notificacion`. |
| **C** | `permiso_departamento` | **Intermedia N:M (9)** | `(id_empleado, id_departamento)` | Matriz de polivalencia (`puede_trabajar` `TRUE`/`FALSE`). |
| **C** | `contabilizacion_rotacion` | **Intermedia N:M (10)** | `(id_empleado, id_departamento)` | `CHECK (veces_realizadas >= 0)`, control de vuelta `completado_en_ciclo`. |
| **C** | `horario` | Entidad (11) | `(id_horario, id_empleado)` | `id_horario = YYYYMMDD` compartido por los 23 turnos del día (`trg_asignar_id_horario_fecha`), `UNIQUE(id_empleado, fecha)`, solo L-V, estados `'ASIGNADO'` / `'RECOLOCADO'` / `'AUSENTE'`, archivado automático tras 1 año (`en_historial`, vista `v_historial_horarios` solo `>= 1 año`) e historial `id_departamento_anterior`. |
| **D** | `fichaje` | Entidad (12) | `(id_fichaje, id_empleado)` | `id_fichaje = YYYYMMDD` compartido por los operarios del mismo día (`trg_asignar_id_fichaje_fecha`), FK compuesta `(id_horario, id_empleado)` hacia `horario` (`ON DELETE RESTRICT`, `id_horario NULL` permitido); calcula exceso sobre 480 min en `minutos_extra` al fichar salida (`BEFORE INSERT/UPDATE`). |
| **D** | `salario_historico` | Entidad (13) | `id_salario` | `CHECK (precio_hora >= 10.00)`, tramo actual con `fecha_fin IS NULL`. |
| **D** | `nomina` | Entidad (14) | `id_nomina` | `CHECK (mes BETWEEN 1 AND 12)`, `UNIQUE(id_empleado, id_empresa, anio, mes)`. |
| **E** | `excepcion_acceso` | Entidad (15) | `id_excepcion` | Regla `id_empleado <> autorizado_por` y motivo no vacío validados en INSERT/UPDATE por `trg_validar_excepcion_jefe` y `trg_validar_excepcion_jefe_upd` (evita Error 3823 de FK en MySQL 8.4). |
| **E** | `acceso_zona` | Entidad (16) | `id_acceso` | Audita paso por salas del plano con `validacion_horario ENUM('CORRECTO', 'INCORRECTO')`, `permitido` (`TRUE`/`FALSE`) y `origen` (incluye `'ACCESO_ADMIN'` para paso total de administradores). |
| **F** | `usuario_sesion` | Entidad (17) | `id_usuario_sesion` | Relación **1:1** (`UNIQUE(id_empleado)`, `UNIQUE(username)`). Almacena `password_hash` SHA-256 + `salt`, `rol_app` (`'USUARIO'`/`'ADMIN'`), `activo`, `intentos_fallidos` (bloqueo automático `>= 5`), `bloqueado` y `ultimo_acceso`. |

---

## 2. Comparativa Técnica entre el Borrador Inicial y la Versión Definitiva (`03_sistema_horarios_pro.sql`)

| Criterio de Evaluación | Borrador Inicial (`GestorHorariosUpgrade`) | Versión Definitiva (`03_sistema_horarios_pro.sql`) |
| :--- | :--- | :--- |
| **Líneas de código** | 230 líneas (solo `CREATE TABLE`) | **+ de 3.050 líneas optimizadas + índices y arquitectura 100% SQL** |
| **17 Tablas en 3FN** | 16 tablas básicas, sin `usuario_sesion` y **con carencias clave**: `vivienda`, `motivo_baja`, `fecha_notificacion`, `porcentaje_cobro`, `completado_en_ciclo`, `en_historial`, `id_departamento_anterior` y `validacion_horario`. | **Sí**, combina las **17 tablas completas (14 entidades + 3 N:M)** con PK compuestas `(id_horario, id_empleado)` y `(id_fichaje, id_empleado)` en `horario` y `fichaje`, FK compuesta en `fichaje`, autenticación segura (`usuario_sesion`), datos personales (`dni` + `vivienda`), archivado automático anual (`>= 1 año`) y validación de salas del plano. |
| **Restricciones (`CHECK` / `UNIQUE` / `NULL`)** | Solo `UNIQUE` en `cif` y `dni`. En `FICHAJES`, `id_horario` estaba como `NOT NULL` (bloqueando fichajes fuera de cuadrante). | **Incluye todas las restricciones `CHECK`, `UNIQUE` con nombre explícito (`CONSTRAINT ...`), `ON UPDATE CASCADE`, PK compuestas por día + `id_empleado`, FK compuesta `(id_horario, id_empleado)` (`ON DELETE RESTRICT`), relación 1:1 en `usuario_sesion` y validación por trigger sobre FKs (`trg_validar_excepcion_jefe`)**. |
| **Datos de prueba (≥ 15 por tabla)** | ❌ 0 registros | ✅ **23 operarios activos + ID 24 Admin RR.HH. (`admin.rrhh` en Sede Corporativa Toledo 16, 0 de baja)**, **cierre Septiembre 2026 + cuadrante rotativo completo de Octubre 2026 L-V (506 turnos)**, **muestra histórica completa 2025-10-15 (23 operarios)**, fichajes reales de todo Octubre 2026, nóminas Ago/Sep/Oct, excepciones (incl. RR.HH.), accesos `ACCESO_ADMIN` y ≥ 16 registros en las 17 tablas. |
| **12 Triggers en tiempo real** | ❌ No incluidos | ✅ **Incluidos y activos** (`trg_asignar_id_horario_fecha`, `trg_asignar_id_fichaje_fecha`, `trg_sincronizar_puestos_rotacion` y `_upd`, `trg_validar_acceso_zona` con `ACCESO_ADMIN`, `trg_historial_cambio_horario`, `trg_salida_fichaje_y_nomina`, `trg_validar_excepcion_jefe` y `_upd`, `trg_ausencia_recolocar_horario`, `trg_ausencia_update_recolocar` y `trg_crear_usuario_sesion_empleado`). |
| **3 Funciones UDF** | ❌ No incluidas | ✅ **Incluidas** (`fn_obtener_depto_rotacion`, `fn_porcentaje_accesos_permitidos`, `fn_horas_trabajadas`). |
| **11 Procedimientos ACID + Seguridad SQL** | ❌ No incluidos | ✅ **Incluidos con control transaccional ACID y `SQL SECURITY DEFINER`** (`sp_recolocar_rango_ausencia`, `sp_generar_horario_mes_completo` con `LAST_DAY` y L-V enlazando cierre mensual, `sp_notificar_baja_y_recolocar`, `sp_calcular_nomina_mensual`, `sp_gestionar_baja_o_traslado` actualizando contratos/matriz/horario futuro e histórico, `sp_mantenimiento_anual_y_rotacion`, `sp_cambiar_horario_sin_repetir`, `sp_verificar_login_usuario`, `sp_crear_empleado_completo`, `sp_registrar_o_actualizar_fichaje` y `sp_gestionar_cuenta_usuario`). |
| **2 Eventos Programados (`EVENT`)** | ❌ No incluidos | ✅ **Incluidos y activados (`evt_generar_horario_dia_1` el día 1 del mes siguiente a las `00:00:00`, p. ej. `2026-12-01`, y `evt_mantenimiento_diario_sistema` a las `01:00:00`)**. |
| **12 Vistas + 10 Consultas + Roles DCL** | ❌ No incluidos | ✅ **Incluidos al completo** (3 vistas de diccionario + `v_huecos_sin_cubrir` + `v_matriz_puestos_plano` solo `ACTIVO` Sucursal 1 + `v_historial_horarios` + `v_historico_trabajadores` + 4 vistas privadas `v_usuario_*` + `v_resumen_sueldo_mensual`), pestañas organizadas en Python (incl. subpestañas Accesos y Editor visual sin panel NumPy) y rol `'usuario'` sin `SELECT` directo sobre `usuario_sesion`. |
