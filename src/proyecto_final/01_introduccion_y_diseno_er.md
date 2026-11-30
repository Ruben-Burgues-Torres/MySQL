# 1. Identificación del Proyecto: Nombre, Autor, Objetivo y URL de GitHub

- **Nombre:** `sistema_horarios_pro` (`GestorHorariosUpgrade`) — Sistema Integral de Gestión de Turnos Rotativos, Fichajes, Nóminas, Historial entre Sucursales y Auditoría de Accesos por Zonas en MySQL 8.4.
- **Autor:** Rubén Burgués Torres
- **Objetivo:** Diseñar e implementar en MySQL 8.4 una base de datos relacional normalizada en **3ª Forma Normal (3FN)** compuesta por **17 tablas** (14 entidades y 3 tablas intermedias N:M), **12 Vistas**, **12 Triggers**, **3 Funciones UDF**, **11 Procedimientos Almacenados con Transacciones ACID** y **2 Eventos Programados**, donde toda la lógica de negocio se ejecuta directamente en el servidor automatizando la rotación justa de los 23 operarios de fábrica de Lunes a Viernes (Octubre 2026 completo + generación automática el día 1 de cada mes) más el perfil `ID 24 Administrador RR.HH.` con acceso universal a salas (`ACCESO_ADMIN`), los identificadores diarios compartidos `id_horario` e `id_fichaje` (`YYYYMMDD`) diferenciados mediante claves primarias compuestas `(id_horario, id_empleado)` y `(id_fichaje, id_empleado)`, el archivado automático al historial a partir de 1 año atrás (`v_historial_horarios`), el histórico de trabajadores (`v_historico_trabajadores`), las bajas/traslados con actualización automática de matriz y horario futuro, el control horario de fichajes, el cálculo de nóminas con selector de mes, la auditoría física de accesos por zonas (con autorizaciones creables y editables por RR.HH. o encargados) y el inicio de sesión seguro verificado en MySQL (`usuario_sesion`), quedando Python únicamente como visor y editor CRUD seguro frente a inyecciones SQL.
- **Destinatarios y Enfoque Operativo:** El sistema está diseñado específicamente **para administrar a los encargados de cada zona de la fábrica y al departamento de RR.HH.**, proporcionándoles control en tiempo real sobre cobertura de puestos, bajas, formación PRL y pases a salas restringidas, mientras cada trabajador accede a su propio **Portal Personal aislado**. Toda la lógica reside en [`03_sistema_horarios_pro.sql`](./03_sistema_horarios_pro.sql), el detalle código por código para exposición está en [`04_documentacion_tecnica_triggers_sp_udf.html`](./04_documentacion_tecnica_triggers_sp_udf.html) y la argumentación de mejoras en [`10_mejoras_y_argumentacion_exposicion_sql.txt`](./10_mejoras_y_argumentacion_exposicion_sql.txt).
- **URL de GitHub:** https://github.com/Ruben-Burgues-Torres/MySQL/edit/main/src/proyecto_final

---

# 2. Especificación de Requisitos

## 2.1 Requisitos de Información (Datos a almacenar)

1. **Empresas del grupo (`empresa`):** Se debe registrar un código interno único (`id_empresa`), el nombre de la sucursal o centro de trabajo (`nombre`) y el `cif` (único), permitiendo que los trabajadores se trasladen entre sucursales de la misma marca conservando su antigüedad.
2. **Departamentos y los 9 Sectores de Fábrica (`departamento`):** Se requiere un código único (`id_departamento`), la empresa a la que pertenece (`id_empresa`), el `nombre` del sector y un booleano (`es_rotativo`). En la fábrica principal se opera con **9 sectores**:
   - **6 sectores rotativos (`es_rotativo = TRUE`):** *Producción*, *Maquinaria*, *Almacén materias primas*, *Almacén producto terminado*, *Laboratorio de calidad* y *Residuos*.
   - **3 sectores fijos estructurales (`es_rotativo = FALSE`):** *Oficinas*, *Mantenimiento* y *Sala de calderas / instalaciones*.
3. **Zonas físicas con lector de tarjeta según el Plano de Planta (`zona`):** Se necesita un código único (`id_zona`), la sucursal (`id_empresa`), el departamento al que pertenece (`id_departamento`, que admite `NULL` cuando es una **Zona Común** de libre paso como *Servicios y vestuarios*, *Comedor*, *Entrada principal*, *Entrada de mercancías* o *Salida de producto*) y el `nombre_zona`. Si `id_departamento` tiene valor (`1..9`), corresponde a una de las **9 Secciones de Trabajo** donde solo puede entrar a quien le toque su horario o tenga excepción autorizada.
4. **Turnos y dotación mínima (`turno` y `necesidad_turno`):** De los turnos se almacena el código único (`id_turno`), el `nombre_turno` (`MANANA`, `TARDE`, `NOCHE`), la `hora_inicio` y la `hora_fin` (franjas de 8 horas). En la tabla intermedia `necesidad_turno` se registra cuántos `empleados_necesarios` requiere cada departamento en cada turno (por defecto `2` personas por puesto y turno, con restricción `CHECK > 0`).
5. **Empleados (`empleado`):** Se requiere el código único (`id_empleado`), datos personales como el `dni` (único) y la **`vivienda` (domicilio)**, además del `nombre_completo` y la `fecha_registro` inicial en el grupo empresarial para calcular sus años totales de antigüedad.
6. **Contratos por sucursal e histórico de bajas/traslados (`contrato_empresa`):** Se debe guardar un código único (`id_contrato`), el empleado (`id_empleado`), la sucursal (`id_empresa`), la `fecha_alta`, la `fecha_baja` (`NULL` si sigue en activo en esa sede) y el `motivo_baja` (`'ACTIVO'`, `'TRASLADO_SUCURSAL'`, `'DESPIDO'`, `'BAJA_VOLUNTARIA'`).
7. **Ausencias y bajas (`ausencia`):** Se debe registrar un código único (`id_ausencia`), el empleado (`id_empleado`), el `tipo` (`'JUSTIFICADA'`, `'MOTIVOS_PERSONALES'`, `'NO_JUSTIFICADA'`), la `fecha_inicio`, la `fecha_fin`, la `fecha_notificacion` (para auditar que avise con al menos 4 horas de antelación) y el `porcentaje_cobro` en nómina (`75.00%` en justificadas, `100.00%` en motivos personales y `0.00%` en no justificadas).
8. **Matriz de los 9 puestos y motor de rotación (`permiso_departamento` y `contabilizacion_rotacion`):**
   - En `permiso_departamento` se registra para cada par `(id_empleado, id_departamento)` de las 9 secciones del plano el booleano `puede_trabajar` (`TRUE` si tiene formación, `FALSE` si no).
   - En `contabilizacion_rotacion` entran únicamente los puestos habilitados (`puede_trabajar = TRUE`), registrando `le_corresponde` (`BOOL`), `veces_realizadas` (`CHECK >= 0`) y `completado_en_ciclo` (`BOOL`) para que nadie repita destino hasta haber rotado por todos los sectores que le corresponden.
9. **Cuadrante, PK Compuesta por Día y Retención Anual al Historial (`horario`):** Utiliza **clave primaria compuesta `(id_horario, id_empleado)`**: todos los turnos del mismo día comparten el **mismo `id_horario`** en formato `YYYYMMDD` (asignado automáticamente por `trg_asignar_id_horario_fecha`), diferenciándose cada fila por su `id_empleado`. Incluye el departamento actual (`id_departamento`), el previo tras recolocación (`id_departamento_anterior`), el turno (`id_turno`), la `fecha`, el `estado` unificado (**`'ASIGNADO'`**, **`'RECOLOCADO'`** o **`'AUSENTE'`**), el indicador anual **`en_historial`** (1 año en activo antes de pasar automáticamente al historial de `>= 1 año` mediante trigger/evento diario) y `UNIQUE(id_empleado, fecha)`.
10. **Control de fichajes y PK Compuesta por Día (`fichaje`):** Utiliza **clave primaria compuesta `(id_fichaje, id_empleado)`**: todos los fichajes de una misma jornada comparten el **mismo `id_fichaje`** en formato `YYYYMMDD` (asignado automáticamente por `trg_asignar_id_fichaje_fecha`), diferenciándose por `id_empleado`. Almacena además la sucursal (`id_empresa`), el horario asociado (`id_horario`, vinculado mediante clave foránea compuesta **`(id_horario, id_empleado) REFERENCES horario(id_horario, id_empleado) ON UPDATE CASCADE ON DELETE RESTRICT`**, opcional `id_horario NULL`), la `hora_entrada`, la `hora_salida` y los `minutos_extra` realizados sobre las 8 horas (480 minutos) del turno.
11. **Histórico de salarios y nóminas (`salario_historico` y `nomina`):**
    - En `salario_historico` se guarda `id_salario`, `id_empleado`, `precio_hora` (`CHECK >= 10.00`), `fecha_inicio` y `fecha_fin` (`NULL` para el salario vigente actual).
    - En `nomina` se guarda `id_nomina`, `id_empleado`, `id_empresa`, `anio`, `mes` (`CHECK BETWEEN 1 AND 12`) e `importe_bruto`, con `UNIQUE(id_empleado, id_empresa, anio, mes)`.
12. **Excepciones de RR.HH./jefes y auditoría de accesos a las salas del plano (`excepcion_acceso` y `acceso_zona`):**
    - En `excepcion_acceso` se guarda `id_excepcion`, `id_empleado` (trabajador autorizado), `id_zona`, `tipo` (motivo/explicación guardada), `autorizado_por` (RR.HH. `id_empleado = 24` o jefe que firma el permiso; editable completamente salvo `id_excepcion`, validado en `INSERT` y `UPDATE` por `trg_validar_excepcion_jefe` y `trg_validar_excepcion_jefe_upd` para garantizar `id_empleado <> autorizado_por` y motivo no vacío sin provocar el Error 3823 de InnoDB sobre claves foráneas) y `fecha_validez`.
    - En `acceso_zona` se registra cada paso por puerta: `id_acceso`, `id_empleado`, `id_zona`, `fecha_hora`, `permitido` (`BOOL`), **`validacion_horario` (`ENUM('CORRECTO', 'INCORRECTO')`)**, `origen` (`'ZONA_COMUN'`, **`'ACCESO_ADMIN'`**, `'SEGUN_HORARIO'`, `'EXCEPCION_AUTORIZADA'` o `'FUERA_DE_HORARIO'`) e `id_excepcion` (opcional `NULL`).
13. **Inicio de sesión y seguridad de cuentas (`usuario_sesion`):** Se almacena `id_usuario_sesion`, `id_empleado` (clave foránea con restricción `UNIQUE` para garantizar una relación **1:1** con `empleado`), `username` (`UNIQUE`), `password_hash` (`CHAR(64)` SHA-256), `salt` (`CHAR(32)` aleatorio por usuario), `rol_app` (`ENUM('USUARIO', 'ADMIN')`), `activo` (`BOOLEAN`, desactivado al registrar baja o despido), `intentos_fallidos` (`TINYINT UNSIGNED`, `CHECK <= 10`), `bloqueado` (`BOOLEAN`, bloqueo automático tras `>= 5` intentos erróneos), `ultimo_acceso` (`DATETIME NULL`) y `fecha_creacion`.

## 2.2 Reglas de Negocio (Restricciones y Automatización)

- **Estructura multiempresa y zonas comunes:** Una empresa se divide en varios departamentos y posee múltiples zonas físicas; cada departamento y cada zona pertenecen a una única sucursal. Si una zona tiene `id_departamento IS NULL`, es una zona común de libre paso (`origen = 'ZONA_COMUN'`).
- **Trazabilidad laboral entre sucursales, histórico de trabajadores y actualización automática de matriz y horario (`sp_gestionar_baja_o_traslado`):** Por defecto están `'ACTIVO'` los **23 operarios** en Sucursal 1 más `ID 24 Administrador RR.HH.` en Sucursal 16 (`Sede Corporativa Toledo`) (0 de baja por defecto). Cuando un trabajador se traslada de sucursal (`'TRASLADO_SUCURSAL'`), SQL cierra su contrato anterior (registrándose en `v_historico_trabajadores`), abre uno `'ACTIVO'` en la sucursal destino, desactiva los permisos `permiso_departamento` de la sucursal origen, inicializa formación en la sucursal destino y limpia/recoloca sus turnos futuros en `horario` desde `CURDATE()`. Si se registra `'DESPIDO'` o `'BAJA_VOLUNTARIA'`, SQL cierra su contrato en `v_historico_trabajadores`, desactiva sus permisos en `permiso_departamento` (desapareciendo de `v_matriz_puestos_plano`), desactiva su cuenta en `usuario_sesion` y marca/limpia sus turnos futuros recolocando a un compañero cualificado si la sección queda con `0` activos (respetando íntegramente el histórico pasado de jornadas ya trabajadas).
- **Sincronización automática de la matriz de rotación (`trg_sincronizar_puestos_rotacion` y `trg_sincronizar_puestos_rotacion_upd`):** Al insertar o activar en `permiso_departamento` un registro con `puede_trabajar = TRUE`, el sistema lo da de alta automáticamente en `contabilizacion_rotacion` con `veces_realizadas = 0` y `completado_en_ciclo = FALSE`.
- **Justicia rotativa de Lunes a Viernes, cero repeticiones entre días laborables o cambios de mes y generación automática a las `00:00:00` (`fn_obtener_depto_rotacion`, `sp_generar_horario_mes_completo`, `sp_cambiar_horario_sin_repetir` y `evt_generar_horario_dia_1`):** **Sábados y domingos son descanso** (no se trabaja ni se generan turnos en fin de semana). El evento mensual se dispara el día 1 del mes siguiente a las **`00:00:00`** (p. ej., **`2026-12-01 00:00:00`** ejecutándose con el servidor MySQL activo), calcula los días del mes (`28`/`29`/`30`/`31`) con `LAST_DAY()` y genera el cuadrante de Lunes a Viernes (`WEEKDAY < 5`), asignando mediante `trg_asignar_id_horario_fecha` el mismo `id_horario = YYYYMMDD` a los 23 turnos de cada jornada y consultando el **último día laborable anterior** (incluido el cierre del mes anterior, como `2026-09-30 -> 2026-10-01`) para garantizar que nadie repita el **mismo departamento dos días laborables seguidos**. Garantiza primero **1 persona por puesto** y completa hasta **2 personas** (`empleados_necesarios = 2`) mediante justicia rotativa.
- **Preaviso de bajas de 4 horas y recolocación automática tanto en `INSERT` como en `UPDATE` de `ausencia` (`sp_notificar_baja_y_recolocar`, `sp_recolocar_rango_ausencia`, `trg_ausencia_recolocar_horario` y `trg_ausencia_update_recolocar`):** Toda ausencia `'JUSTIFICADA'` (`75.00%` cobro) o por `'MOTIVOS_PERSONALES'` (`100.00%` cobro) notificada con `sp_notificar_baja_y_recolocar` exige al menos **4 horas (240 minutos)** de antelación al inicio del turno; las faltas `'NO_JUSTIFICADA'` (`0.00%` cobro) pueden registrarse al instante. Al insertarse o modificarse una fila en `ausencia`, los triggers invocan a **`sp_recolocar_rango_ausencia`**: pasa el turno a `'AUSENTE'` y solo recoloca (`'RECOLOCADO'`) cuando **faltan las 2 personas del puesto (`v_quedan_en_puesto = 0`)**, buscando un compañero habilitado desde una sección con $\ge 2$ personas activas que no trabajase allí en su último día laborable previo y reajustando el siguiente día laborable si repitiera puesto.
- **Cálculo de exceso en fichajes (`trg_asignar_id_fichaje_fecha` y `trg_salida_fichaje_y_nomina`), procedimiento atómico (`sp_registrar_o_actualizar_fichaje`) y nómina mensual (`sp_calcular_nomina_mensual`):** `trg_asignar_id_fichaje_fecha` (`BEFORE INSERT`) fija el mismo `id_fichaje = YYYYMMDD` por día para todos los operarios de esa fecha, enlaza `id_horario` y calcula `minutos_extra` si ya consta salida; al actualizar (`trg_salida_fichaje_y_nomina`), verifica `hora_salida > hora_entrada`, recalcula el exceso sobre 480 minutos en `minutos_extra` y actualiza `id_fichaje` si cambia el día. La función `fn_horas_trabajadas(id_fichaje, id_empleado)`, la vista `v_resumen_sueldo_mensual` y `sp_calcular_nomina_mensual` calculan todo el salario por horas trabajadas, más un suplemento del **+25%** sobre `minutos_extra` y las ausencias ponderadas en MySQL.
- **Revisión salarial anual (+3%) y archivado automático de horarios al año (`trg_asignar_id_horario_fecha`, `trg_historial_cambio_horario` y `sp_mantenimiento_anual_y_rotacion`):** Los triggers en `horario` (al insertar o modificar fecha) y el evento diario (`evt_mantenimiento_diario_sistema` -> `sp_mantenimiento_anual_y_rotacion()`) archivan automáticamente (`en_historial = TRUE`, `fecha_envio_historial = NOW()`) todos los horarios que alcanzan **1 año o más de antigüedad** —que son los únicos mostrados en `v_historial_horarios`—, mientras el procedimiento anual sube un **+3%** el tramo salarial vigente (`precio_hora * 1.03`) y reinicia ciclos completados.
- **Regla de seguridad física en puertas (`trg_validar_acceso_zona`) y trazabilidad de horarios (`trg_historial_cambio_horario`):** Las puertas nunca se bloquean físicamente, pero cada paso por el lector de una sala del plano se valida en MySQL priorizando: `1) ZONA_COMUN`, `2) ACCESO_ADMIN` (cualquier usuario activo con `usuario_sesion.rol_app = 'ADMIN'` y no bloqueado, como `ID 24 Administrador RR.HH.`, entra SIEMPRE con `CORRECTO` en todas las salas restringidas además de zonas comunes), `3) SEGUN_HORARIO`, `4) EXCEPCION_AUTORIZADA` (RR.HH. o encargado, editable salvo ID) y `5) FUERA_DE_HORARIO` (`INCORRECTO`). Asimismo, `trg_validar_excepcion_jefe` y `trg_validar_excepcion_jefe_upd` validan en `INSERT` y `UPDATE` de `excepcion_acceso` que `id_empleado <> autorizado_por` y que el motivo no quede vacío.
- **Autenticación verificada en MySQL y separación estricta SQL/Python (`sp_verificar_login_usuario`, `sp_gestionar_cuenta_usuario`, `trg_crear_usuario_sesion_empleado` y DCL de mínimo privilegio):** Toda verificación de usuario/contraseña se realiza en el servidor MySQL mediante el procedimiento `SQL SECURITY DEFINER` `sp_verificar_login_usuario` con consultas parametrizadas (`%s`), hash `SHA-256 + salt` y bloqueo automático tras 5 fallos. El rol `'usuario'` no posee `SELECT` directo sobre `usuario_sesion` para impedir la lectura de hashes, y Python actúa exclusivamente como visor de vistas/tablas, editor de datos básicos y disparador de `UPDATE` sobre `ausencia` y `excepcion_acceso`, ejecutándose toda la lógica de negocio íntegramente en MySQL.

---

# 3. Diagrama Entidad-Relación (Modelo Conceptual)

A partir de los requisitos anteriores, identificamos las **14 entidades** y las **3 relaciones N:M con atributos** (**25 relaciones en total**, equivalentes a las **17 tablas** del esquema lógico), fielmente representadas en [`06_generador_diagrama_er.html`](./06_generador_diagrama_er.html) y [`06_diagrama_entidad_relacion.png`](./06_diagrama_entidad_relacion.png):

## 3.1 Entidades y Atributos

- **EMPRESA:** `id_empresa` (PK), `nombre`, `cif` (clave candidata UNIQUE).
- **DEPARTAMENTO:** `id_departamento` (PK), `nombre`, `es_rotativo`.
- **ZONA:** `id_zona` (PK), `nombre_zona`.
- **TURNO:** `id_turno` (PK), `nombre_turno`, `hora_inicio`, `hora_fin`.
- **EMPLEADO:** `id_empleado` (PK), `dni` (clave candidata UNIQUE), `nombre_completo`, `vivienda`, `fecha_registro`.
- **CONTRATO_EMPRESA:** `id_contrato` (PK), `fecha_alta`, `fecha_baja`, `motivo_baja`.
- **AUSENCIA:** `id_ausencia` (PK), `tipo`, `fecha_inicio`, `fecha_fin`, `fecha_notificacion`, `porcentaje_cobro`.
- **SALARIO_HISTORICO:** `id_salario` (PK), `precio_hora`, `fecha_inicio`, `fecha_fin`.
- **NOMINA:** `id_nomina` (PK), `anio`, `mes`, *`importe_bruto`* (atributo derivado/calculado).
- **HORARIO** *(entidad identificadora/débil)*: `id_horario` (clave parcial `YYYYMMDD` compartida por día), junto con `id_empleado` vía `ASIGNA_HOR` como PK compuesta `(id_horario, id_empleado)`, `id_departamento_anterior`, `fecha`, `estado`, `en_historial`, `fecha_envio_historial`, `fecha_asignacion`, `ultima_modificacion`.
- **FICHAJE** *(entidad identificadora/débil)*: `id_fichaje` (clave parcial `YYYYMMDD` compartida por día), junto con `id_empleado` vía `REALIZA_FICH` como PK compuesta `(id_fichaje, id_empleado)`, `hora_entrada`, `hora_salida`, *`minutos_extra`* (atributo derivado/calculado por trigger).
- **EXCEPCION_ACCESO:** `id_excepcion` (PK), `tipo`, `fecha_validez`.
- **ACCESO_ZONA:** `id_acceso` (PK), `fecha_hora`, `permitido`, `validacion_horario` (`ENUM('CORRECTO', 'INCORRECTO')`), `origen`.
- **USUARIO_SESION:** `id_usuario_sesion` (PK), `username` (clave candidata UNIQUE), `password_hash`, `salt`, `rol_app`, `activo`, `intentos_fallidos`, `bloqueado`, `ultimo_acceso`, `fecha_creacion`.

## 3.2 Relaciones y Cardinalidades (100% Alineadas con el Diagrama E-R)

1. **`TIENE_DEPTO` (`EMPRESA` - `DEPARTAMENTO`):** Relación **1:N** `(1,N) - (1,1)`. Una Empresa tiene al menos un Departamento; un Departamento pertenece a una sola Empresa.
2. **`POSEE_ZONA` (`EMPRESA` - `ZONA`):** Relación **1:N** `(0,N) - (1,1)`. Una Empresa posee muchas Zonas físicas; una Zona se ubica en una sola Empresa.
3. **`ASOCIA_DEPTO` (`DEPARTAMENTO` - `ZONA`):** Relación **1:N opcional** `(0,N) - (0,1)`. Un Departamento agrupa varias Zonas; una Zona pertenece como máximo a un Departamento o a ninguno (`NULL` si es zona común de libre paso).
4. **`NECESIDAD_TURNO` (`DEPARTAMENTO` - `TURNO`):** Relación **N:M** `(0,N) - (0,N)` con el atributo `empleados_necesarios` (por defecto 2). Un Departamento requiere cubrir varios Turnos, y un Turno se aplica en muchos Departamentos.
5. **`CONTIENE` (`EMPRESA` - `CONTRATO_EMPRESA`) e `HIST_CONTRATO` (`CONTRATO_EMPRESA` - `EMPLEADO`):** Relaciones **N:1**: `CONTRATO_EMPRESA (1,1) - EMPRESA (0,N)` y `CONTRATO_EMPRESA (1,1) - EMPLEADO (1,N)`. Un Empleado acumula uno o varios Contratos en su historial laboral (altas, bajas y traslados), y cada Contrato pertenece a un único Empleado y a una única Empresa.
6. **`PERMISO_DEPARTAMENTO` (`EMPLEADO` - `DEPARTAMENTO`):** Relación **N:M** `(0,N) - (0,N)` con el atributo `puede_trabajar`. Matriz de formación que indica en qué Departamentos está cualificado cada Empleado.
7. **`CONTABILIZACION_ROTACION` (`EMPLEADO` - `DEPARTAMENTO`):** Relación **N:M** `(0,N) - (0,N)` con los atributos `le_corresponde`, `veces_realizadas` y `completado_en_ciclo`. Lleva la cuenta de rotaciones por sector y vuelta de cada Empleado.
8. **`TIENE_AUSENCIA` (`AUSENCIA` - `EMPLEADO`):** Relación **N:1** `(1,1) - (0,N)`. Un Empleado puede registrar varias Ausencias a lo largo del tiempo; una Ausencia pertenece a un solo Empleado.
9. **`HIST_SALARIO` (`SALARIO_HISTORICO` - `EMPLEADO`):** Relación **N:1** `(1,1) - (1,N)`. Un Empleado tiene uno o varios registros de Salario Histórico (uno nuevo por cada año cumplido con subida del 3%); cada tramo pertenece a un único Empleado.
10. **`PAGA_NOM` (`EMPRESA` - `NOMINA`) y `RECIBE_NOM` (`NOMINA` - `EMPLEADO`):** Relaciones **1:N** (`EMPRESA (0,N) - NOMINA (1,1)`) y **N:1** (`NOMINA (1,1) - EMPLEADO (0,N)`). Cada Nómina mensual corresponde a un único Empleado en una única Empresa para un año y mes determinados.
11. **`ASIGNA_HOR` (`EMPLEADO` - `HORARIO`), `PLANIFICA` (`DEPARTAMENTO` - `HORARIO`) y `EN_TURNO` (`HORARIO` - `TURNO`):** Relaciones **1:N / N:1** `(0,N) - (1,1)` (`ASIGNA_HOR` es identificadora al formar la clave primaria compuesta `(id_horario, id_empleado)`). Cada registro de Horario diario corresponde a un único Empleado, un único Departamento y un único Turno *(en SQL existe además la FK opcional de trazabilidad `id_departamento_anterior`, representada como atributo en `HORARIO`)*.
12. **`REALIZA_FICH` (`EMPLEADO` - `FICHAJE`), `FICHA_EN` (`EMPRESA` - `FICHAJE`) y `VERIFICA_FICH` (`FICHAJE` - `HORARIO`):**
    - Con `EMPLEADO` (`REALIZA_FICH`, identificadora al formar la clave primaria compuesta `(id_fichaje, id_empleado)`) y `EMPRESA` (`FICHA_EN`) son relaciones **1:N** `(0,N) - (1,1)`.
    - Con `HORARIO` (`VERIFICA_FICH`) es una relación **N:1 opcional** `FICHAJE (0,N) - HORARIO (0,1)` *(representada en el diagrama como `FICHAJE (0,1) - HORARIO (0,N)` mediante la FK compuesta `(id_horario, id_empleado)` con `id_horario NULL` permitido si el fichaje se realiza fuera de cuadrante y `ON DELETE RESTRICT`)*.
13. **`SOLICITA_EXC` (`EMPLEADO` - `EXCEPCION_ACCESO`), `AUTORIZA_EXC` (`EMPLEADO` - `EXCEPCION_ACCESO`) y `EXCEP_ZONA` (`EXCEPCION_ACCESO` - `ZONA`):** Relaciones **1:N / N:1** `(0,N) - (1,1)`. Una Excepción de Acceso es concedida a un único Empleado (`id_empleado`), sobre una única Zona (`id_zona`) y autorizada por un único encargado (`autorizado_por`, distinto del empleado).
14. **`ACCEDE_ZONA` (`EMPLEADO` - `ACCESO_ZONA`), `SE_REGISTRA` (`ZONA` - `ACCESO_ZONA`) y `JUSTIFICA` (`EXCEPCION_ACCESO` - `ACCESO_ZONA`):** Relaciones **1:N** (siendo la vinculación `JUSTIFICA` con `EXCEPCION_ACCESO` opcional `EXCEPCION_ACCESO (0,N) - ACCESO_ZONA (0,1)` mediante `id_excepcion NULL`).
15. **`TIENE_SESION` (`EMPLEADO` - `USUARIO_SESION`):** Relación **1:1** `(0,1) - (1,1)`. Cada Empleado dispone de una única cuenta de inicio de sesión segura (creada automáticamente mediante trigger/SP al dar el alta).

## 3.3 Esquema Entidad-Relación y Plano de Zonas de la Fábrica
![06_diagrama_entidad_relacion.png](./06_diagrama_entidad_relacion.png)

### Plano de Distribución de Zonas Comunes y las 9 Secciones de Trabajo
![09_plano_fabrica_zonas.jpg](./09_plano_fabrica_zonas.jpg)
- **Zonas Comunes (`id_departamento IS NULL` — acceso libre para todo el personal, `validacion_horario = 'CORRECTO'`)**: *Servicios y vestuarios*, *Comedor*, *Entrada principal*, *Entrada de mercancías* y *Salida de producto*.
- **9 Secciones de Trabajo (`id_departamento = 1..9` — acceso restringido únicamente al empleado con horario asignado en esa sección/turno o con excepción autorizada)**: *Oficinas*, *Zona de producción*, *Zona de maquinaria*, *Almacén de materias primas*, *Almacén de producto terminado*, *Mantenimiento*, *Laboratorio de control de calidad*, *Área de residuos* y *Sala de calderas / instalaciones*.

---

# 4. Modelo Relacional (Diseño Lógico en 3FN)

Transformamos el diagrama conceptual en **17 tablas físicas normalizadas en 3ª Forma Normal (3FN)**:

- Las relaciones **1:N** se resuelven propagando la clave primaria del lado «1» como clave foránea `(fk)` hacia la tabla del lado «N», y la relación **1:1** (`TIENE_SESION`) añadiendo `UNIQUE(id_empleado)` sobre la clave foránea de `USUARIO_SESION`.
- Las **3 relaciones N:M** (`NECESIDAD_TURNO`, `PERMISO_DEPARTAMENTO` y `CONTABILIZACION_ROTACION`) se transforman en **3 tablas intermedias** cuya clave primaria compuesta está formada por las claves foráneas de las entidades que conectan.
- **Notas adicionales de integridad:**
  - En `ZONA`, `id_departamento` admite `NULL` para representar las zonas comunes de libre paso.
  - En `CONTRATO_EMPRESA`, `fecha_baja` admite `NULL` cuando `motivo_baja = 'ACTIVO'`.
  - En `HORARIO`, `id_departamento_anterior` y `fecha_envio_historial` admiten `NULL`.
  - En `FICHAJE`, `id_horario` y `hora_salida` admiten `NULL` para fichajes en curso o no planificados.
  - En `SALARIO_HISTORICO`, `fecha_fin` admite `NULL` para identificar el salario actual vigente del trabajador.
  - En `ACCESO_ZONA`, se registran todos los pasos por puertas sin bloqueo físico, evaluando `permitido` (`TRUE`/`FALSE`), `origen` y `id_excepcion` (que admite `NULL` cuando entra por zona común, según horario o fuera de horario).
  - En `USUARIO_SESION`, `ultimo_acceso` admite `NULL` hasta el primer inicio de sesión correcto.

Las **Claves Primarias** se muestran en <u>**negrita y subrayado**</u>. Las **Claves Foráneas** están marcadas como `(fk)`.

* **EMPRESA** (<u>**id_empresa**</u>, nombre, cif¹)

* **DEPARTAMENTO** (<u>**id_departamento**</u>, id_empresa (fk), nombre, es_rotativo)
  * donde `{id_empresa (fk) referencia a EMPRESA.id_empresa}`

* **ZONA** (<u>**id_zona**</u>, id_empresa (fk), id_departamento² (fk), nombre_zona)
  * donde `{id_empresa (fk) referencia a EMPRESA.id_empresa}`
  * `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`

* **TURNO** (<u>**id_turno**</u>, nombre_turno, hora_inicio, hora_fin)

* **NECESIDAD_TURNO**³ (<u>**id_departamento (fk) + id_turno (fk)**</u>, empleados_necesarios)
  * donde `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`
  * `{id_turno (fk) referencia a TURNO.id_turno}`

* **EMPLEADO** (<u>**id_empleado**</u>, dni¹, nombre_completo, vivienda, fecha_registro)

* **CONTRATO_EMPRESA** (<u>**id_contrato**</u>, id_empleado (fk), id_empresa (fk), fecha_alta, fecha_baja², motivo_baja)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  * `{id_empresa (fk) referencia a EMPRESA.id_empresa}`

* **AUSENCIA** (<u>**id_ausencia**</u>, id_empleado (fk), tipo, fecha_inicio, fecha_fin, fecha_notificacion, porcentaje_cobro)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`

* **PERMISO_DEPARTAMENTO**³ (<u>**id_empleado (fk) + id_departamento (fk)**</u>, puede_trabajar)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  * `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`

* **CONTABILIZACION_ROTACION**³ (<u>**id_empleado (fk) + id_departamento (fk)**</u>, le_corresponde, veces_realizadas, completado_en_ciclo)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  * `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`

* **HORARIO** (<u>**id_horario + id_empleado (fk)**</u>, id_departamento (fk), id_departamento_anterior² (fk), id_turno (fk), fecha¹, estado, en_historial, fecha_envio_historial², fecha_asignacion, ultima_modificacion)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  * `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`
  * `{id_departamento_anterior (fk) referencia a DEPARTAMENTO.id_departamento}`
  * `{id_turno (fk) referencia a TURNO.id_turno}`

* **FICHAJE** (<u>**id_fichaje + id_empleado (fk)**</u>, id_empresa (fk), id_horario² (fk), hora_entrada, hora_salida², minutos_extra)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  * `{id_empresa (fk) referencia a EMPRESA.id_empresa}`
  * `{(id_horario, id_empleado) (fk) referencia compuesta a HORARIO(id_horario, id_empleado)}` (`ON DELETE RESTRICT`)

* **SALARIO_HISTORICO** (<u>**id_salario**</u>, id_empleado (fk), precio_hora, fecha_inicio, fecha_fin²)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`

* **NOMINA** (<u>**id_nomina**</u>, id_empleado¹ (fk), id_empresa¹ (fk), anio¹, mes¹, importe_bruto)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  * `{id_empresa (fk) referencia a EMPRESA.id_empresa}`

* **EXCEPCION_ACCESO** (<u>**id_excepcion**</u>, id_empleado (fk), id_zona (fk), tipo, autorizado_por⁴ (fk), fecha_validez)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  * `{id_zona (fk) referencia a ZONA.id_zona}`
  * `{autorizado_por (fk) referencia a EMPLEADO.id_empleado}`

* **ACCESO_ZONA** (<u>**id_acceso**</u>, id_empleado (fk), id_zona (fk), fecha_hora, permitido, validacion_horario, origen, id_excepcion² (fk))
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  * `{id_zona (fk) referencia a ZONA.id_zona}`
  * `{id_excepcion (fk) referencia a EXCEPCION_ACCESO.id_excepcion}`

* **USUARIO_SESION** (<u>**id_usuario_sesion**</u>, id_empleado¹ (fk), username¹, password_hash, salt, rol_app, activo, intentos_fallidos, bloqueado, ultimo_acceso², fecha_creacion)
  * donde `{id_empleado (fk) referencia a EMPLEADO.id_empleado}` (relación 1:1)

### Notas al pie del Modelo Relacional:
* **¹ Clave candidata (`UNIQUE`):** `cif` en `EMPRESA`, `dni` en `EMPLEADO`, `(id_empleado, fecha)` en `HORARIO`, `(id_empleado, id_empresa, anio, mes)` en `NOMINA`, y `id_empleado` y `username` en `USUARIO_SESION`.
* **² Atributo o Clave foránea anulable (`NULL`):** `id_departamento` en `ZONA` (zona común), `fecha_baja` en `CONTRATO_EMPRESA` (contrato activo), `id_departamento_anterior` y `fecha_envio_historial` en `HORARIO`, `id_horario` y `hora_salida` en `FICHAJE`, `fecha_fin` en `SALARIO_HISTORICO` (tramo salarial vigente), `id_excepcion` en `ACCESO_ZONA` y `ultimo_acceso` en `USUARIO_SESION`.
* **³ Tabla intermedia nacida de una relación N:M:** `NECESIDAD_TURNO`, `PERMISO_DEPARTAMENTO` y `CONTABILIZACION_ROTACION`.
* **⁴ Doble referencia a `EMPLEADO`:** `id_empleado` identifica al trabajador que recibe el permiso puntual y `autorizado_por` identifica al jefe o encargado que autoriza la excepción (regla `id_empleado <> autorizado_por` y motivo obligatorio protegidos por `trg_validar_excepcion_jefe` y `trg_validar_excepcion_jefe_upd`).
