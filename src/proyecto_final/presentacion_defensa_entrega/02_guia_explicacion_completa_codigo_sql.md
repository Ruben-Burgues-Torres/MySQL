# Manual de Defensa del Código SQL — Explicación Completa de `sistema_horarios_pro`

**Objetivo de este documento:** Ser tu **guía de estudio y chuleta técnica** para responder con seguridad a **cualquier pregunta** que te hagan sobre el código de [`03_sistema_horarios_pro.sql`](../03_sistema_horarios_pro.sql) y [`03b_datos_prueba_inserts.sql`](../03b_datos_prueba_inserts.sql).

---

## 0. Organización de los Archivos SQL y Configuración Inicial

### Separación en 3 archivos SQL
- **`03_sistema_horarios_pro.sql`** (Script principal — *Estructura, Lógica y Seguridad*): Crea la base de datos, las **17 tablas**, **14 triggers**, **3 funciones UDF**, **11 procedimientos almacenados**, **2 eventos**, **12 vistas** y la **seguridad DCL (roles y usuarios)**.
- **`03b_datos_prueba_inserts.sql`** (Script de carga — *Datos de prueba / INSERTs*): Contiene únicamente los `INSERT` (y los `CALL` de generación de Octubre 2026 y nóminas) para poblar las 17 tablas con $\ge 15$ registros cada una.
- **`03c_consultas_analiticas_select.sql`** (Script de análisis — *Consultas SELECT*): Contiene las **14 consultas analíticas** (10 originales + 4 nuevas directivas) separadas para ejecutar informes sin mezclarlos con la creación del esquema.
- **Orden de ejecución:**
  ```sql
  SOURCE C:/Users/theki/Desktop/proyecto_sql/03_sistema_horarios_pro.sql;
  SOURCE C:/Users/theki/Desktop/proyecto_sql/03b_datos_prueba_inserts.sql;
  SOURCE C:/Users/theki/Desktop/proyecto_sql/03c_consultas_analiticas_select.sql;
  ```

### ¿Qué hace cada `SET` al principio del script?
| Sentencia | Qué hace | Por qué está ahí (si te preguntan) |
| :--- | :--- | :--- |
| `SET NAMES utf8mb4;` | Configura la conexión en UTF-8 completo (4 bytes). | Soporta tildes, `ñ` y caracteres especiales sin corromper textos. |
| `SET FOREIGN_KEY_CHECKS = 0;` | Desactiva temporalmente la comprobación de FKs mientras se crean tablas (y se vuelve a poner en `1` al acabar las 17 tablas). | Garantiza una creación limpia sin problemas de orden de dependencias. |
| `SET SQL_SAFE_UPDATES = 0;` | Permite `UPDATE`/`DELETE` sin filtrar por clave primaria. | Necesario en procedimientos de mantenimiento masivo y scripts de carga. |
| `SET GLOBAL log_bin_trust_function_creators = 1;` | Permite crear funciones UDF y triggers aunque el *binary log* esté activo. | Evita el Error 1418 de MySQL al crear `CREATE FUNCTION`. |
| `SET GLOBAL event_scheduler = ON;` | Enciende el reloj interno de MySQL. | Sin esto, los 2 eventos (`CREATE EVENT`) existirían pero nunca se ejecutarían. |
| `COLLATE utf8mb4_es_0900_ai_ci` | Colación oficial española de MySQL 8 (`ai` = insensible a acentos, `ci` = insensible a mayúsculas). | Ordena correctamente la `ñ` y evita que `'Producción'` y `'Produccion'` fallen en búsquedas. |
| `ENGINE=InnoDB` | Motor transaccional de MySQL. | Es obligatorio para soportar **claves foráneas (FK)** y **transacciones ACID** (`COMMIT`/`ROLLBACK`). |

---

## 1. Las 17 Tablas (DDL en 3ª Forma Normal — 3FN)

### Regla general de Claves Foráneas (`ON UPDATE` / `ON DELETE`)
Si te preguntan *¿por qué usas `RESTRICT` en unas y `CASCADE` o `SET NULL` en otras?*:
- **`ON UPDATE CASCADE`**: Si cambia un ID padre, se propaga automáticamente a los hijos.
- **`ON DELETE RESTRICT`**: Impide borrar un empleado, empresa o departamento si tiene horarios, fichajes, nóminas o accesos históricos (**protege la integridad legal y contable**).
- **`ON DELETE CASCADE`**: Solo en tablas auxiliares dependientes (`necesidad_turno`, `permiso_departamento`, `contabilizacion_rotacion`, `usuario_sesion`) que no tienen sentido si se borra la entidad padre.
- **`ON DELETE SET NULL`**: En campos opcionales como `zona.id_departamento` (pasa a zona común), `horario.id_departamento_anterior` o `acceso_zona.id_excepcion`.

### Explicación tabla por tabla (Bloques A–F)

#### Bloque A — Estructura Física y Turnos
1. **`empresa`**: Catálogo de sucursales del grupo (16 sucursales; `id_empresa = 1` es Fábrica Principal Madrid, `16` es Sede RR.HH. Toledo). Tiene `UNIQUE(cif)` para impedir empresas duplicadas.
2. **`departamento`**: Puestos/sectores de cada sucursal. `es_rotativo BOOLEAN` distingue puestos rotativos (`TRUE`: Producción, Maquinaria, Almacenes, Laboratorio, Residuos) de especialistas fijos (`FALSE`: Oficinas, Mantenimiento, Calderas). Índice compuesto `(id_empresa, es_rotativo)` para acelerar la generación de horarios.
3. **`zona`**: Puertas físicas con lector RFID. **Clave de diseño:** `id_departamento NULL` significa **Zona Común de libre paso** (comedor, vestuarios, entrada, muelles); si tiene ID, es una sala restringida.
4. **`turno`**: Catálogo de turnos de 8 horas con `ENUM('MANANA', 'TARDE', 'NOCHE')`, `hora_inicio` y `hora_fin`.
5. **`necesidad_turno`** *(Intermedia N:M)*: PK compuesta `(id_departamento, id_turno)`. Define cuántos operarios hacen falta (`empleados_necesarios`, con `CHECK > 0`, por defecto `2`).

#### Bloque B — Empleados, Contratos y Ausencias
6. **`empleado`**: Datos maestros personales (`dni UNIQUE`, `nombre_completo`, `vivienda`, `fecha_registro`). **Importante:** `fecha_registro` nunca se sobreescribe en un traslado para conservar la antigüedad en el grupo.
7. **`contrato_empresa`**: Histórico laboral por sucursal. Permite saber en qué sucursal estuvo cada empleado y cuándo (`fecha_alta`, `fecha_baja NULL` si sigue activo, `motivo_baja ENUM('ACTIVO', 'TRASLADO_SUCURSAL', 'DESPIDO', 'BAJA_VOLUNTARIA')`). Índice `idx_contrato_activo(id_empresa, motivo_baja, fecha_baja)`.
8. **`ausencia`**: Bajas y faltas. `tipo ENUM('JUSTIFICADA', 'MOTIVOS_PERSONALES', 'NO_JUSTIFICADA')`, `fecha_notificacion` (para comprobar las 4 horas de antelación), `porcentaje_cobro` con `CHECK IN (0.00, 75.00, 100.00)` y `CHECK (fecha_fin >= fecha_inicio)`.

#### Bloque C — Matriz PRL, Rotación y Cuadrante
9. **`permiso_departamento`** *(Intermedia N:M)*: Matriz de formación/habilitación PRL. PK `(id_empleado, id_departamento)` + `puede_trabajar BOOLEAN`.
10. **`contabilizacion_rotacion`** *(Intermedia N:M)*: Motor de justicia rotativa. PK `(id_empleado, id_departamento)`. Guarda `veces_realizadas` (`CHECK >= 0`), `le_corresponde` y `completado_en_ciclo` (cuando todos los puestos del empleado están en `TRUE`, se reinicia el ciclo).
11. **`horario`**: Cuadrante diario L–V.
    - **PK compuesta `(id_horario, id_empleado)`** donde `id_horario` es la fecha en formato entero `YYYYMMDD` (ej. `20261015`) compartida por toda la plantilla ese día.
    - `UNIQUE (id_empleado, fecha)`: impide que un trabajador tenga dos turnos el mismo día.
    - `id_departamento_anterior`: guarda de qué puesto venía si fue recolocado.
    - `estado ENUM('ASIGNADO', 'AUSENTE', 'RECOLOCADO')`.
    - `en_historial` y `fecha_envio_historial`: controlan el archivado automático al cumplir 1 año.

#### Bloque D — Fichajes, Salarios y Nóminas
12. **`fichaje`**: Registro de entrada/salida y `minutos_extra` (`CHECK >= 0`).
    - **PK compuesta `(id_fichaje, id_empleado)`** con `id_fichaje = YYYYMMDD`.
    - **FK compuesta `(id_horario, id_empleado) REFERENCES horario(id_horario, id_empleado)`**: impide cruzar el fichaje de un empleado con el horario de otro.
13. **`salario_historico`**: Evolución del `precio_hora` (`CHECK >= 10.00` por convenio). `fecha_fin IS NULL` indica el tramo salarial vigente hoy; los anteriores quedan cerrados para recalcular nóminas pasadas con exactitud.
14. **`nomina`**: Liquidación mensual (`anio`, `mes` con `CHECK BETWEEN 1 AND 12`, `importe_bruto`). `UNIQUE (id_empleado, id_empresa, anio, mes)` permite usar `ON DUPLICATE KEY UPDATE` para recalcular sin duplicar recibos.

#### Bloque E — Seguridad Física RFID
15. **`excepcion_acceso`**: Autorizaciones puntuales firmadas por un encargado o RR.HH. (`autorizado_por` es FK a `empleado`).
    - **Pregunta trampa habitual:** *¿Por qué no pusiste `CHECK (id_empleado <> autorizado_por)` en el `CREATE TABLE`?*
    - **Respuesta ganadora:** Porque en **MySQL 8.4 (Error 3823)** InnoDB prohíbe restricciones `CHECK` sobre columnas referenciadas por una `FOREIGN KEY` con `ON UPDATE CASCADE`. Por eso se valida mediante los triggers `trg_validar_excepcion_jefe` y `trg_validar_excepcion_jefe_upd`.
16. **`acceso_zona`**: Auditoría de cada paso por lector RFID. Guarda `permitido BOOLEAN`, `validacion_horario ENUM('CORRECTO', 'INCORRECTO')`, `origen ENUM('ZONA_COMUN', 'ACCESO_ADMIN', 'SEGUN_HORARIO', 'EXCEPCION_AUTORIZADA', 'FUERA_DE_HORARIO')` y `id_excepcion` (FK nullable).

#### Bloque F — Autenticación y Seguridad Lógica
17. **`usuario_sesion`**: Relación **1:1** con `empleado` (`UNIQUE(id_empleado)` y `UNIQUE(username)`).
    - `password_hash CHAR(64)` (longitud fija exacta de SHA-256 en hexadecimal).
    - `salt CHAR(32)` (16 bytes aleatorios en hexadecimal, únicos por usuario para neutralizar tablas arcoíris).
    - `rol_app ENUM('USUARIO', 'ADMIN')`, `activo`, `intentos_fallidos` (`CHECK <= 10`), `bloqueado`, `ultimo_acceso`.

---

## 2. Los 14 Triggers (Disparadores Automáticos en Tiempo Real)

*Nota sobre `DELIMITER $$`:* Se cambia temporalmente el separador de sentencias de `;` a `$$` para que MySQL no corte el trigger o procedimiento al ver el primer `;` interno. Al terminar los eventos se restaura con `DELIMITER ;`.

| # | Nombre del Trigger | Momento / Tabla | Qué hace exactamente y detalle técnico clave |
| :---: | :--- | :--- | :--- |
| **1** | `trg_sincronizar_puestos_rotacion` | `AFTER INSERT` en `permiso_departamento` | Si `NEW.puede_trabajar = TRUE`, inserta la fila base `(veces=0, completado=FALSE)` en `contabilizacion_rotacion` usando `INSERT IGNORE` (evita error si ya existía). |
| **2** | `trg_sincronizar_puestos_rotacion_upd` | `AFTER UPDATE` en `permiso_departamento` | Si un puesto pasa de `FALSE` a `TRUE` (`OLD=FALSE AND NEW=TRUE`), crea su fila en `contabilizacion_rotacion`. |
| **3** | `trg_validar_acceso_zona` | `BEFORE INSERT` en `acceso_zona` | **Cerebro RFID en 5 niveles:** 1) `ZONA_COMUN` si `zona.id_departamento IS NULL`; 2) `ACCESO_ADMIN` si `usuario_sesion.rol_app = 'ADMIN'` activo y no bloqueado; 3) `SEGUN_HORARIO` si tiene turno `ASIGNADO`/`RECOLOCADO` ese día y la hora encaja (soporta turnos nocturnos donde `hora_inicio > hora_fin` con `OR`); 4) `EXCEPCION_AUTORIZADA` si hay fila en `excepcion_acceso` hoy; 5) `FUERA_DE_HORARIO` (`permitido=FALSE`, `INCORRECTO`). |
| **4** | `trg_asignar_id_horario_fecha` | `BEFORE INSERT` en `horario` | Calcula `NEW.id_horario = CAST(DATE_FORMAT(NEW.fecha, '%Y%m%d') AS UNSIGNED)`. Si `NEW.fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)`, marca `en_historial = TRUE` automáticamente. |
| **5** | `trg_historial_cambio_horario` | `BEFORE UPDATE` en `horario` | Si cambia `fecha`, recalcula `id_horario` y `en_historial`. Si cambia `id_departamento` (`OLD <> NEW`), guarda el anterior en `NEW.id_departamento_anterior` (trazabilidad de recolocaciones). |
| **6** | `trg_asignar_id_fichaje_fecha` | `BEFORE INSERT` en `fichaje` | Asigna `id_fichaje = YYYYMMDD`, busca automáticamente el `id_horario` de ese día si viene `NULL`, lanza `SIGNAL SQLSTATE '45000'` si `hora_salida <= hora_entrada`, y calcula `minutos_extra = GREATEST(0, minutos - 480)`. |
| **7** | `trg_salida_fichaje_y_nomina` | `BEFORE UPDATE` en `fichaje` | Recalcula `id_fichaje`, `id_horario` y `minutos_extra` al fichar la salida o corregir una entrada, validando siempre `salida > entrada`. |
| **8** | `trg_validar_excepcion_jefe` | `BEFORE INSERT` en `excepcion_acceso` | Lanza `SIGNAL '45000'` si `id_empleado = autorizado_por` (prohíbe autoautorización) o si `TRIM(tipo) = ''` (obliga a justificar el motivo). |
| **9** | `trg_validar_excepcion_jefe_upd` | `BEFORE UPDATE` en `excepcion_acceso` | Mismas validaciones que el #8 al editar una excepción existente. |
| **10** | `trg_excepcion_regularizar_accesos` | `AFTER INSERT` en `excepcion_acceso` | **Regularización retroactiva por urgencia:** busca en `acceso_zona` accesos denegados de ese mismo `(empleado, zona, fecha)` y los actualiza a `permitido=TRUE`, `CORRECTO`, `EXCEPCION_AUTORIZADA`, enlazando `id_excepcion`. |
| **11** | `trg_excepcion_regularizar_accesos_upd` | `AFTER UPDATE` en `excepcion_acceso` | Igual que el #10 si RR.HH. corrige la fecha, sala o empleado de una autorización. |
| **12** | `trg_ausencia_recolocar_horario` | `AFTER INSERT` en `ausencia` | Invoca `CALL sp_recolocar_rango_ausencia(NEW.id_empleado, NEW.fecha_inicio, NEW.fecha_fin)` para marcar `AUSENTE` y cubrir vacantes críticas. |
| **13** | `trg_ausencia_update_recolocar` | `AFTER UPDATE` en `ausencia` | Vuelve a ejecutar `sp_recolocar_rango_ausencia` si se amplían o cambian las fechas de una baja. |
| **14** | `trg_crear_usuario_sesion_empleado` | `AFTER INSERT` en `empleado` | Crea automáticamente la cuenta 1:1 en `usuario_sesion` con `salt = LOWER(HEX(RANDOM_BYTES(16)))`, usuario `emp_<id>_<dni>` y contraseña inicial hasheada `SHA2(CONCAT(salt, dni), 256)`. |

---

## 3. Las 3 Funciones UDF (User-Defined Functions)

Todas llevan `READS SQL DATA` (leen tablas pero no modifican datos) y `DETERMINISTIC`:

1. **`fn_obtener_depto_rotacion(p_id_empleado INT) RETURNS INT`**
   - Paso 1: Obtiene la sucursal activa del empleado en `contrato_empresa`.
   - Paso 2: Busca un departamento **rotativo**, habilitado (`puede_trabajar = TRUE`), con `le_corresponde = TRUE` y `completado_en_ciclo = FALSE`, ordenado por `veces_realizadas ASC, id_departamento ASC`.
   - Paso 3 (Respaldo 1): Si ya completó el ciclo, busca el rotativo habilitado con menos `veces_realizadas`.
   - Paso 4 (Respaldo 2): Si el empleado solo tiene puestos fijos (no rotativos), devuelve el primer puesto habilitado de su matriz.
2. **`fn_porcentaje_accesos_permitidos(p_id_empleado INT) RETURNS DECIMAL(5,2)`**
   - Cuenta el total de filas y cuántas tienen `permitido = TRUE` en `acceso_zona`. Si `total = 0`, devuelve `100.00` (evita división por cero). Si no, `ROUND((permitidos * 100.0) / total, 2)`.
3. **`fn_horas_trabajadas(p_id_fichaje INT, p_id_empleado INT) RETURNS DECIMAL(8,2)`**
   - Busca `hora_entrada` y `hora_salida` por la PK compuesta `(id_fichaje, id_empleado)`. Si falta alguno o la diferencia es negativa, devuelve `0.00`; si no, `ROUND(TIMESTAMPDIFF(MINUTE, entrada, salida) / 60.0, 2)`.

---

## 4. Los 11 Procedimientos Almacenados (ACID)

### Patrón ACID común en los procedimientos
```sql
DECLARE EXIT HANDLER FOR SQLEXCEPTION
BEGIN
    ROLLBACK;
    RESIGNAL;
END;
START TRANSACTION;
-- ... operaciones ...
COMMIT;
```
- Si ocurre cualquier error (por ejemplo, una violación de FK o un `SIGNAL '45000'`), el `EXIT HANDLER` hace `ROLLBACK` (deshace todo para no dejar datos inconsistentes) y `RESIGNAL` reenvía el mensaje de error exacto al cliente (Workbench o Python).

### Explicación de cada uno de los 11 procedimientos
1. **`sp_recolocar_rango_ausencia(id_emp, f_ini, f_fin)`**:
   - Recorre cada día del rango con `WHILE v_fecha <= p_fecha_fin`.
   - Marca el turno del empleado como `'AUSENTE'`.
   - Cuenta cuántos activos quedan en `(fecha, depto, turno)`. Solo actúa si **`v_quedan_en_puesto = 0`**.
   - Busca un sustituto en el mismo turno que: (a) esté habilitado en la matriz (`puede_trabajar = TRUE`), (b) su sección actual tenga $\ge 2$ personas activas (para no desvestir otro santo), y (c) **no haya trabajado en esa sección el día laborable anterior**.
   - Lo recoloca (`estado = 'RECOLOCADO'`). Luego busca el **siguiente día laborable** de ese sustituto: si por casualidad tenía asignado ese mismo departamento, busca un compañero para hacer un **swap (intercambio mutuo)** válido sin romper ninguna regla, o como plan B le asigna otro puesto de su matriz.
2. **`sp_generar_horario_mes_completo(id_empresa, anio, mes)`**:
   - Usa `LAST_DAY` para adaptarse a meses de 28, 29, 30 o 31 días y `WEEKDAY(fecha) < 5` para saltar sábados (`5`) y domingos (`6`).
   - El cursor `cur_empleados` ordena a los operarios activos (sin ausencia ese día y sin horario previo) de **menor a mayor número de permisos en la matriz** (estrategia *MRV / Minimum Remaining Values*: los menos polivalentes eligen primero para evitar bloqueos).
   - Para cada operario, consulta el puesto del último día laborable previo (`v_id_depto_ayer`, incluso del mes anterior) y del siguiente (`v_id_depto_siguiente`), y selecciona `(id_departamento, id_turno)` con vacantes libres priorizando: 1) secciones aún vacías (0 personas), 2) turno más temprano, 3) sección con menos operarios habilitados (escasez), 4) resultado de `fn_obtener_depto_rotacion`, 5) no completado en ciclo y menos veces realizadas.
   - Inserta en `horario`, incrementa `contabilizacion_rotacion` con `ON DUPLICATE KEY UPDATE`, y si el empleado terminó todos sus puestos rotativos, reinicia su `completado_en_ciclo = FALSE`.
3. **`sp_notificar_baja_y_recolocar(id_emp, tipo, fecha, aviso)`**:
   - Valida que no sea fin de semana (`WEEKDAY >= 5`), que tenga turno asignado ese día, y calcula `TIMESTAMPDIFF(MINUTE, aviso, inicio_turno)`.
   - Exige $\ge 240$ minutos (4 h) para `JUSTIFICADA` (75%) y `MOTIVOS_PERSONALES` (100%); `NO_JUSTIFICADA` (0%) no exige preaviso.
   - Inserta en `ausencia` (lo que dispara automáticamente el trigger #12 → `sp_recolocar_rango_ausencia`).
4. **`sp_calcular_nomina_mensual(id_empresa, anio, mes)`** `[SQL SECURITY DEFINER]`:
   - Reúne a todos los empleados con contrato vigente o fichajes ese mes (`UNION`).
   - Suma el **bloque presencial** (`fn_horas_trabajadas * precio_hora` vigente en la fecha del fichaje + `(minutos_extra / 60) * precio_hora * 0.25`) y el **bloque de ausencias** (usando `LEAST(fecha_fin, fin_mes)` y `GREATEST(fecha_inicio, ini_mes)` para no cobrar días de otro mes si una baja cruza de mes).
   - Inserta o actualiza la tabla `nomina` mediante `ON DUPLICATE KEY UPDATE`.
5. **`sp_gestionar_baja_o_traslado(id_emp, accion, id_nueva_sucursal)`**:
   - Valida la acción (`DESPIDO`, `BAJA_VOLUNTARIA`, `TRASLADO_SUCURSAL`) y que exista contrato `ACTIVO`.
   - Cierra el contrato actual con `fecha_baja = CURDATE()` y desactiva su matriz (`puede_trabajar = FALSE`) en la sucursal origen.
   - Si es traslado: abre nuevo contrato `ACTIVO` en destino (conservando `empleado.fecha_registro`) y le habilita 4 puestos iniciales usando `ROW_NUMBER() OVER (...)`. Si es despido/baja: pone `usuario_sesion.activo = FALSE`.
   - Recorre con un cursor `cur_futuros` los turnos con `fecha >= CURDATE()`: si tienen fichaje pasan a `'AUSENTE'`, si no se borran (`DELETE`), y si dejan la sección a 0, recoloca automáticamente a un compañero.
6. **`sp_mantenimiento_anual_y_rotacion()`**:
   - Usa tablas temporales (`CREATE TEMPORARY TABLE`) para evitar el error de MySQL de modificar la misma tabla que se está leyendo en una subconsulta:
     1. Cierra tarifas salariales con $\ge 1$ año y crea nuevas con `ROUND(precio_hora * 1.03, 2)` (+3%).
     2. Reinicia `completado_en_ciclo = FALSE` a empleados que ya completaron todas sus secciones rotativas.
     3. Marca `en_historial = TRUE` en `horario` cuando `fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)`.
7. **`sp_cambiar_horario_sin_repetir(id_emp, depto_nuevo, turno_nuevo, fecha, estado)`**:
   - Permite cambios manuales seguros: bloquea fines de semana, valida matriz PRL, prohíbe repetir el puesto del día laborable anterior, aplica `INSERT ... ON DUPLICATE KEY UPDATE`, y si genera repetición con el día laborable siguiente, hace *swap* automático igual que `sp_recolocar_rango_ausencia`.
8. **`sp_verificar_login_usuario(identificador, password)`** `[SQL SECURITY DEFINER]`:
   - Busca por `LOWER(username)` o `UPPER(dni)`.
   - Comprueba si existe, si está `activo` y si está `bloqueado`.
   - Verifica `SHA2(CONCAT(v_salt, p_password), 256) = v_hash`. Si acierta, resetea `intentos_fallidos = 0` y actualiza `ultimo_acceso = NOW()`. Si falla, suma 1 intento y al llegar a 5 pone `bloqueado = TRUE`.
   - **¿Por qué `SQL SECURITY DEFINER`?** Porque el usuario MySQL `empleado_terminal` no tiene permiso `SELECT` ni `UPDATE` sobre `usuario_sesion`; gracias a `DEFINER`, el procedimiento se ejecuta con los privilegios de quien lo creó, manteniendo los hashes ocultos.
9. **`sp_crear_empleado_completo(...)`** `[SQL SECURITY DEFINER]`:
   - Alta integral en una sola transacción: inserta en `empleado` (recupera `LAST_INSERT_ID()`), crea `contrato_empresa` activo, crea `salario_historico` ($\ge 10$ €/h), inicializa 4 puestos en `permiso_departamento` y actualiza `usuario_sesion` con `username` y `salt + SHA2` personalizados.
10. **`sp_registrar_o_actualizar_fichaje(...)`** `[SQL SECURITY DEFINER]`:
    - Si `p_id_fichaje > 0`, actualiza el fichaje existente; si no, hace `INSERT ... ON DUPLICATE KEY UPDATE` con `YYYYMMDD`. Al hacer `COMMIT`, llama automáticamente a `sp_calcular_nomina_mensual` para que el sueldo del mes esté siempre actualizado al segundo.
11. **`sp_gestionar_cuenta_usuario(id_emp, nueva_pass, desbloquear, activo)`** `[SQL SECURITY DEFINER]`:
    - Permite a RR.HH. reactivar cuentas, desbloquear tras 5 fallos (poniendo `intentos_fallidos = 0` y `bloqueado = FALSE`) o cambiar contraseñas generando un nuevo `salt` aleatorio con `RANDOM_BYTES(16)`.

---

## 5. Los 2 Eventos Programados (Event Scheduler)

1. **`evt_generar_horario_dia_1`**:
   - `ON SCHEDULE EVERY 1 MONTH`, `STARTS` el día 1 del próximo mes a las `00:00:00`, `ON COMPLETION PRESERVE` (para que no se borre tras ejecutarse).
   - Recorre todas las empresas con departamentos y llama a `sp_generar_horario_mes_completo`.
2. **`evt_mantenimiento_diario_sistema`**:
   - `ON SCHEDULE EVERY 1 DAY` a las `01:00:00`. Llama a `sp_mantenimiento_anual_y_rotacion()`.
- **Matiz clave si te preguntan:** Si el PC está apagado a las 00:00, el Event Scheduler de MySQL no ejecuta retroactivamente el evento perdido; al encender, basta con llamar a `CALL sp_generar_horario_mes_completo(1, anio, mes);` o pulsar el botón en Python.

---

## 6. Las 12 Vistas (Tablas Virtuales)

| # | Vista | Qué hace / Técnica destacada |
| :---: | :--- | :--- |
| **1** | `info_tablas` | Consulta `information_schema.TABLES`: muestra motor `InnoDB`, filas estimadas, tamaño en KB y colación de las 17 tablas. |
| **2** | `registros_tablas` | `SQL SECURITY DEFINER` + 17 `SELECT COUNT(*)` unidos con `UNION ALL`: audita que todas las tablas cumplen el mínimo de $\ge 15$ registros. |
| **3** | `estructura_bbdd` | Cruza `information_schema.COLUMNS` con `KEY_COLUMN_USAGE`: diccionario de datos automático con PKs y FKs. |
| **4** | `v_huecos_sin_cubrir` | Usa **CTE Recursiva (`WITH RECURSIVE`)** para generar los días de Octubre 2026, hace `CROSS JOIN necesidad_turno`, filtra L–V (`WEEKDAY < 5`) y con `HAVING COUNT < empleados_necesarios` detecta huecos sin cubrir. |
| **5** | `v_matriz_puestos_plano` | **Pivoteo SQL (`MAX(CASE WHEN ...)`)**: transforma las filas N:M de `permiso_departamento` en una matriz 2D legible de 9 columnas (`SI`/`NO`) + `% de polivalencia`, filtrando solo empleados `ACTIVO` en Sucursal 1 con `EXISTS`. |
| **6** | `v_historial_horarios` | Muestra exclusivamente horarios archivados (`WHERE h.en_historial = TRUE`, $\ge 1$ año) con su sección actual y la anterior si hubo recolocación. |
| **7** | `v_usuario_mi_ficha` | `SQL SECURITY DEFINER`. Ficha completa del empleado (antigüedad, tarifa vigente, sucursal, estado de contrato y `username`/`rol_app` **sin exponer `password_hash` ni `salt`**). |
| **8** | `v_usuario_mi_horario` | Cuadrante personal L–V del operario con estado, recolocación previa y ciclo de retención. |
| **9** | `v_usuario_mis_fichajes` | `SQL SECURITY DEFINER`. Calcula por cada fichaje las horas (`fn_horas_trabajadas`), sueldo base, plus +25% y total en euros usando el tramo de `salario_historico` vigente en esa fecha. |
| **10** | `v_usuario_mis_accesos` | Historial RFID del trabajador con sala, `ENUM` (`CORRECTO`/`INCORRECTO`), origen y el jefe/motivo si usó excepción. |
| **11** | `v_resumen_sueldo_mensual` | `SQL SECURITY DEFINER`. Consolida por `(empresa, año, mes, empleado)` el total de horas, minutos extra, sueldo fichado y nómina oficial (`COALESCE(MAX(n.importe_bruto), SUM(...))`). |
| **12** | `v_historico_trabajadores` | Historial de `contrato_empresa` con días trabajados en cada sucursal y antigüedad en el grupo, ordenando los contratos activos primero. |

---

## 7. Las 14 Consultas Analíticas (`SELECT` — 10 Originales + 4 Nuevas)

| # | Qué calcula | Conceptos SQL clave que debes saber explicar |
| :---: | :--- | :--- |
| **C1** | Ranking de rotaciones por sección | `DENSE_RANK() OVER (PARTITION BY id_departamento ORDER BY veces_realizadas DESC)`: crea rankings independientes por cada departamento sin dejar huecos numéricos en empates. |
| **C2** | Coste teórico vs real de ausencias | `WITH cte_coste_ausencias AS (...)`: CTE que calcula el coste al 100% y el abonado según `porcentaje_cobro`, y luego el `SELECT` exterior agrupa por tipo para mostrar el ahorro. |
| **C3** | Evolución mensual y acumulado de nóminas | `LAG(importe_bruto, 1, 0.00) OVER (...)` mira la fila anterior del mismo empleado; `SUM() OVER (... ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` calcula el acumulado progresivo. |
| **C4** | Auditoría de los 5 orígenes RFID | `LEFT JOIN` para no perder empleados sin accesos + suma condicional `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` + UDF `fn_porcentaje_accesos_permitidos`. |
| **C5** | Mapa de calor por puerta/zona | `RIGHT JOIN zona z` garantiza que salgan incluso las puertas con 0 accesos; `COALESCE(d.nombre, 'ZONA COMUN...')` sustituye los `NULL`. |
| **C6** | Antigüedad, contratos y traslados | `TIMESTAMPDIFF(YEAR, fecha_registro, CURDATE())` + 3 subconsultas correlacionadas en la lista `SELECT`. |
| **C7** | Evolución salarial y % de subida | `LAG(precio_hora)` para comparar cada tramo con el anterior y calcular `((actual - anterior) / anterior) * 100`. |
| **C8** | Desglose de fichajes y plus +25% | `LEFT JOIN horario` usando la **clave compuesta** (`f.id_horario = h.id_horario AND f.id_empleado = h.id_empleado`) + UDF `fn_horas_trabajadas`. |
| **C9** | Polivalencia y próximo puesto rotativo | `CTE` + `WHERE EXISTS (...)` para filtrar activos + `fn_obtener_depto_rotacion` usada tanto en el `SELECT` como en el `LEFT JOIN`. |
| **C10** | Trazabilidad de excepciones de acceso | **Doble `INNER JOIN` a la misma tabla `empleado`** con alias distintos (`trab` y `jefe`) para mostrar quién entra y quién autoriza. |
| **C11** *(Nueva)* | **Riesgo PRL y cuellos de botella** | Doble CTE (`cte_habilitados` y `cte_necesidad`) + `NULLIF(..., 0)` (evita división por cero) + `CASE` de clasificación de riesgo + `DENSE_RANK` de vulnerabilidad. |
| **C12** *(Nueva)* | **Centros de Coste por sección** | CTE de costes por departamento + `SUM(...) OVER ()` (ventana global sobre toda la fábrica para calcular el `%` presupuestario de cada sección). |
| **C13** *(Nueva)* | **Estabilidad operativa (absentismo/recolocaciones)** | Agregación condicional sobre `horario` (`en_historial = FALSE`) para medir qué secciones sufren más bajas y parches. |
| **C14** *(Nueva)* | **Radar de Seguridad Integral (Login + RFID)** | Cruza `usuario_sesion` con una CTE de intrusiones en `acceso_zona` para priorizar alertas críticas (cuentas bloqueadas + intrusiones físicas). |

---

## 8. Seguridad DCL (Roles y Usuarios en MySQL 8.4)

- **Dos roles reales:**
  1. `'administrador'` → `GRANT ALL PRIVILEGES ON sistema_horarios_pro.* WITH GRANT OPTION` → asignado a `'admin_rrhh'@'localhost'`.
  2. `'usuario'` → **Principio de mínimo privilegio** → asignado a `'empleado_terminal'@'localhost'`:
     - Tiene `SELECT` sobre 16 tablas y las 12 vistas, **EXCLUYENDO `usuario_sesion`**.
     - Solo tiene escritura (`INSERT, UPDATE`) en `fichaje` y `INSERT` en `acceso_zona`.
     - Solo puede ejecutar (`EXECUTE`) las 3 UDF y los 2 procedimientos de usuario (`sp_verificar_login_usuario` y `sp_registrar_o_actualizar_fichaje`).
- **`SET DEFAULT ROLE`**: En MySQL 8, crear un rol y asignarlo con `GRANT` no basta: el rol nace inactivo al conectar salvo que se ejecute `SET DEFAULT ROLE` (o `SET ROLE` manual).
- **`FLUSH PRIVILEGES`**: Recarga en memoria las tablas de permisos del servidor.

---

## 9. Banco de 10 Preguntas Trampa del Tribunal (Respuestas Rápidas)

1. **¿Por qué `id_horario` e `id_fichaje` no son `AUTO_INCREMENT`?**  
   Porque queríamos un identificador legible por fecha (`YYYYMMDD`, ej. `20261015`) compartido por todos los trabajadores de ese día, diferenciados por `id_empleado` en una PK compuesta. Además, nos permite una FK compuesta en `fichaje` que impide cruzar fichajes y horarios de distintos empleados.
2. **¿No entra en bucle infinito `trg_ausencia_recolocar_horario` al llamar a `sp_recolocar_rango_ausencia`?**  
   No, porque el trigger está en `ausencia` y el procedimiento solo hace `UPDATE` sobre `horario` (nunca inserta ni actualiza `ausencia`).
3. **¿Por qué `trg_validar_acceso_zona` es `BEFORE INSERT` y no `AFTER INSERT`?**  
   Porque en `BEFORE INSERT` podemos modificar las columnas `NEW.permitido`, `NEW.validacion_horario`, `NEW.origen` y `NEW.id_excepcion` **antes** de que la fila se escriba en disco, sin necesidad de hacer un `UPDATE` adicional (que además MySQL prohíbe sobre la misma tabla en un trigger).
4. **¿Qué pasa si un empleado entra a las 23:00 en un turno de NOCHE (22:00 a 06:00)?**  
   Un `BETWEEN '22:00:00' AND '06:00:00'` fallaría porque la hora fin es menor que la de inicio. Por eso `trg_validar_acceso_zona` detecta `t.hora_inicio > t.hora_fin` y aplica `(hora >= inicio OR hora <= fin)`.
5. **¿Por qué usas `SHA-256 + salt` dentro de MySQL en vez de guardar contraseñas en claro o solo `MD5`?**  
   Nunca se guardan contraseñas en claro. `MD5` está roto criptográficamente. El `salt` aleatorio de 16 bytes único por usuario impide ataques con tablas arcoíris (dos empleados con la misma contraseña tienen hashes completamente distintos). Como mejora futura en producción se migraría a `Argon2id` o `bcrypt`.
6. **¿Qué ocurre si el usuario `empleado_terminal` intenta ejecutar `SELECT * FROM usuario_sesion`?**  
   MySQL lo bloquea inmediatamente con **Error 1142 (`SELECT command denied`)**. Solo puede autenticarse llamando a `sp_verificar_login_usuario`, que usa `SQL SECURITY DEFINER`.
7. **¿Por qué `sp_mantenimiento_anual_y_rotacion` crea tablas temporales (`CREATE TEMPORARY TABLE`)?**  
   Porque en MySQL no se puede hacer un `UPDATE` o `INSERT` sobre una tabla leyendo directamente de esa misma tabla en una subconsulta (Error 1093). Las tablas temporales en memoria resuelven esto de forma limpia y atómica dentro de la transacción.
8. **¿Qué garantiza que `sp_generar_horario_mes_completo` no deje la base de datos a medias si falla el día 18?**  
   El bloque transaccional `START TRANSACTION` + `DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;` garantiza atomicidad ACID: o se genera el mes completo bien, o se revierte todo.
9. **¿Por qué `v_matriz_puestos_plano` usa `MAX(CASE WHEN ...)`?**  
   Porque `permiso_departamento` está normalizada en 3FN (1 fila por empleado y departamento). Para mostrarla como una tabla 2D de 9 columnas en pantalla, agrupamos por empleado (`GROUP BY`) y pivotamos cada departamento con `MAX(CASE WHEN ...)`.
10. **¿Por qué separaste los `INSERT` en `03b_datos_prueba_inserts.sql`?**  
    Por buena práctica de ingeniería de bases de datos: separar el **esquema y lógica (DDL/Rutinas/DCL)** de los **datos de prueba (DML/Seeding)** permite desplegar la base de datos vacía en producción sin cargar datos ficticios, y mantener los datos de demostración en un archivo independiente.
