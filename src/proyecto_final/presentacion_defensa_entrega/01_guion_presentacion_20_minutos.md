# Guion de Presentación (20 Minutos) — Proyecto `sistema_horarios_pro`

**Autor:** Rubén Burgués Torres  
**Tecnologías:** MySQL 8.4 LTS (`InnoDB`, `utf8mb4_es_0900_ai_ci`) + Cliente Visual Python (Tkinter + Pandas + NumPy)  
**Duración total objetivo:** **20 minutos exactos** (6 bloques cronometrados + guía de qué enseñar en pantalla)

---

## Mapa de Tiempos (Hoja de Ruta Rápida)

| Bloque | Tiempo | Duración | Tema Principal | Qué mostrar en pantalla |
| :--- | :---: | :---: | :--- | :--- |
| **1. Problema y Porqué** | `00:00 – 02:30` | 2 min 30 s | Qué problema real resuelve y filosofía "Cerebro 100% SQL" | Plano de fábrica (`09_plano_fabrica_zonas.jpg`) + portada |
| **2. Arquitectura y 3FN** | `02:30 – 05:30` | 3 min 00 s | 17 tablas (6 bloques), PK compuestas `YYYYMMDD`, Admin ID 24 | Diagrama E-R (`06_diagrama_entidad_relacion.png`) |
| **3. Funciones, Triggers, SP y Eventos** | `05:30 – 11:00` | 5 min 30 s | Las 3 UDF, los SP ACID estrella, Triggers RFID/Urgencia y Eventos | Esquema / `03_sistema_horarios_pro.sql` + `04_documentacion_tecnica...html` |
| **4. Los `SELECT`: Análisis Crítico y Nuevas Consultas** | `11:00 – 16:00` | 5 min 00 s | Para qué sirven los 10 `SELECT` originales, cuáles flojean y los **4 nuevos `SELECT` directivos** | MySQL Workbench ejecutando las consultas clave |
| **5. Demostración en Vivo y Seguridad DCL** | `16:00 – 18:30` | 2 min 30 s | App Python (escaparate), Simulador RFID, baja/recolocación y bloqueo DCL | App Python (`08_gestor_horarios_pandas_numpy.py`) |
| **6. Cierre y Escalabilidad** | `18:30 – 20:00` | 1 min 30 s | Resumen de valor, separación DDL vs Datos (`03b`) y mejoras futuras | Diapositiva final / conclusión |

---

## BLOQUE 1 (`00:00 – 02:30`) — El Porqué del Proyecto y Qué Problema Resuelve

### Qué decir en voz alta (idea clave)
> *"Buenos días. Hoy presento `sistema_horarios_pro`, un sistema integral de gestión de horarios, fichajes, nóminas y control de accesos físicos para una planta industrial del Grupo Industrial Ibérica. Antes de enseñar código, quiero explicar **por qué existe este proyecto** y **qué problema real resuelve**."*

### Los 6 problemas reales de una fábrica que este proyecto elimina
1. **Cuadrantes manuales en Excel (injusticia y fatiga):** En muchas fábricas, los encargados hacen los turnos a mano. Eso provoca que siempre acaben las mismas personas en los puestos más duros (Residuos, Calderas, Producción) o repitiendo el mismo puesto varios días seguidos.
2. **Riesgo de Prevención de Riesgos Laborales (PRL):** Si asignas a un operario a *Sala de Calderas* o *Laboratorio de Calidad* sin estar habilitado, cometes una infracción grave de seguridad. El sistema impide esto mediante una **matriz de formación (`permiso_departamento`)** que el propio motor SQL respeta de forma estricta.
3. **Parálisis ante bajas de última hora:** Si faltan los 2 operarios de una sección en un turno, la línea se detiene. El sistema **recoloca automáticamente** a un compañero habilitado de otra sección que tenga margen ($\ge 2$ personas), sin hacerle repetir puesto ni ayer ni mañana.
4. **Control físico de accesos desconectado del horario:** Que un operario tenga tarjeta RFID no significa que pueda entrar a cualquier sala a cualquier hora. Nuestro sistema conecta el lector de puertas directamente con el cuadrante del día, las autorizaciones de encargados y el rol de Administrador RR.HH.
5. **Desconexión entre fichajes, ausencias y nómina:** Calcular manualmente horas normales, plus de horas extra (+25%), bajas médicas (75%), permisos (100%) y faltas injustificadas (0%) genera errores cada mes. Aquí el cálculo es **100% automático y reproducible en SQL**.
6. **Pérdida de histórico en traslados o despidos:** Si un empleado se traslada de Madrid a Barcelona, muchas bases de datos sobrescriben su sucursal y pierden su antigüedad o su historial. Nosotros preservamos todo el histórico laboral y archivamos automáticamente los horarios de más de 1 año.

### La regla de oro del proyecto (dilo mirando al tribunal)
> *"La decisión arquitectónica más importante del proyecto es que **el 100% de la lógica de negocio vive dentro de MySQL 8.4 LTS** (tablas 3FN, 14 triggers, 3 funciones UDF, 11 procedimientos ACID, 2 eventos, 12 vistas y roles DCL). El programa en Python **no contiene reglas duplicadas**: es un escaparate visual pensado para que encargados de zona, RR.HH. y operarios interactúen con la base de datos de forma cómoda sin ver una consola negra."*

---

## BLOQUE 2 (`02:30 – 05:30`) — Arquitectura, Normalización 3FN y Decisiones de Diseño

### Estructura de las 17 Tablas (6 Bloques)
Muestra `06_diagrama_entidad_relacion.png` y resume los 6 bloques en 45 segundos:
- **Bloque A (Estructura física y turnos):** `empresa`, `departamento`, `zona`, `turno`, `necesidad_turno` (N:M).
- **Bloque B (Personas y contratos):** `empleado`, `contrato_empresa` (histórico de sucursales/bajas), `ausencia`.
- **Bloque C (Motor de horarios y rotación):** `permiso_departamento` (matriz PRL N:M), `contabilizacion_rotacion` (justicia rotativa N:M), `horario`.
- **Bloque D (Tiempo y dinero):** `fichaje`, `salario_historico`, `nomina`.
- **Bloque E (Seguridad física RFID):** `excepcion_acceso`, `acceso_zona`.
- **Bloque F (Seguridad lógica / Login):** `usuario_sesion` (relación 1:1 con `empleado`, contraseñas con `SHA-256 + salt`).

### 3 decisiones de diseño que te harán destacar ante el tribunal
1. **Claves Primarias Compuestas con `YYYYMMDD` en `horario` y `fichaje`:**
   - En vez de usar un `AUTO_INCREMENT` sin significado, todos los operarios de un mismo día comparten `id_horario = 20261015` (y `id_fichaje = 20261015`), diferenciándose por la PK compuesta `(id_horario, id_empleado)` y `(id_fichaje, id_empleado)`.
   - Además, `fichaje` tiene una **FK compuesta** `(id_horario, id_empleado) REFERENCES horario(id_horario, id_empleado)`. *¿Por qué importa?* Porque garantiza a nivel de motor que es **imposible** asignar el fichaje de un empleado al turno de otro empleado.
2. **Separación modular en 3 Scripts (Estructura vs Datos vs Consultas):**
   - El código principal (`03_sistema_horarios_pro.sql`) contiene toda la arquitectura, lógica programable, vistas y seguridad DCL.
   - Los `INSERT` y la población de datos de prueba están separados en `03b_datos_prueba_inserts.sql`.
   - Las 14 consultas analíticas (`SELECT`) están separadas en `03c_consultas_analiticas_select.sql`. Esto imita el despliegue profesional real (esquema limpio + *seeding* + *reporting*).
3. **Administrador RR.HH. (ID 24) en Sucursal 16:**
   - Los 23 operarios trabajan en la Sucursal 1 (Fábrica Principal Madrid). El Administrador RR.HH. está contratado en la Sucursal 16 (Sede Corporativa Toledo). Así **no distorsiona** ni la matriz de 9 puestos ni el reparto de turnos de la fábrica, pero existe como usuario real capaz de firmar excepciones y abrir todas las puertas (`ACCESO_ADMIN`).

---

## BLOQUE 3 (`05:30 – 11:00`) — Las Funciones, Triggers, Procedimientos y Eventos MÁS IMPORTANTES

Este es el corazón técnico de tu exposición. No leas código línea a línea; explica **qué hace cada pieza y por qué es vital**.

### A. Las 3 Funciones UDF (Reutilizables en `SELECT`, Vistas y Procedimientos)
1. **`fn_obtener_depto_rotacion(id_empleado)` — El motor de justicia rotativa:**
   - Busca la sucursal activa del empleado, cruza su matriz de formación (`puede_trabajar = TRUE`) con `contabilizacion_rotacion` y devuelve la sección rotativa que **aún no ha completado en el ciclo actual** y que **menos veces ha realizado** (`ORDER BY veces_realizadas ASC`). Si ya completó el ciclo o solo tiene puestos fijos, aplica dos niveles de respaldo estrictos dentro de su matriz.
   - *Por qué importa:* Garantiza equidad matemática y reutiliza exactamente la misma regla tanto al generar el mes como en informes analíticos.
2. **`fn_horas_trabajadas(id_fichaje, id_empleado)` — Precisión con PK compuesta:**
   - Recibe la clave compuesta `(día YYYYMMDD, empleado)` y devuelve las horas exactas trabajadas con 2 decimales (`ROUND(TIMESTAMPDIFF(MINUTE, entrada, salida) / 60.0, 2)`), devolviendo `0.00` si el fichaje sigue abierto.
   - *Por qué importa:* Centraliza la fórmula de horas para que la vista del operario (`v_usuario_mis_fichajes`), el resumen salarial (`v_resumen_sueldo_mensual`) y el cálculo de nóminas (`sp_calcular_nomina_mensual`) den **exactamente el mismo céntimo**.
3. **`fn_porcentaje_accesos_permitidos(id_empleado)` — KPI de cumplimiento RFID:**
   - Calcula qué porcentaje de intentos de paso por puertas del empleado fueron permitidos (`permitido = TRUE`). Si aún no tiene registros, devuelve `100.00%`.

### B. Los 5 Procedimientos Almacenados ACID Estrella (de los 11 totales)
Todos usan `START TRANSACTION`, `COMMIT` y `DECLARE EXIT HANDLER FOR SQLEXCEPTION ROLLBACK; RESIGNAL;` para que nunca quede un dato a medias:

1. **`sp_generar_horario_mes_completo(id_empresa, anio, mes)`:**
   - Detecta automáticamente si el mes tiene 28, 29, 30 o 31 días (`LAST_DAY`) y salta sábados y domingos (`WEEKDAY < 5`).
   - Ordena a los operarios por **menor polivalencia primero** (los menos polivalentes eligen antes para que no se queden sin hueco) y prioriza las secciones que aún tienen 0 personas y mayor escasez de personal habilitado.
   - **Prohíbe repetir sección dos días laborables seguidos**, comprobando incluso el salto de viernes a lunes y del día 30/31 del mes anterior al día 1 del nuevo mes.
   - Actualiza `contabilizacion_rotacion` y, cuando un trabajador completa todas sus secciones rotativas, reinicia su ciclo (`completado_en_ciclo = FALSE`).
2. **`sp_notificar_baja_y_recolocar` + `sp_recolocar_rango_ausencia`:**
   - Valida que sea día laborable (L–V), que el empleado tenga turno ese día y exige **4 horas de antelación** para `JUSTIFICADA` (75% cobro) y `MOTIVOS_PERSONALES` (100% cobro), admitiendo `NO_JUSTIFICADA` (0%) en el acto.
   - Al insertar la ausencia, un trigger llama a `sp_recolocar_rango_ausencia`: marca `AUSENTE` y cuenta cuántas personas activas quedan en esa sección. Si queda $\ge 1$, no molesta a nadie. **Si quedan 0**, busca un sustituto habilitado en otra sección con $\ge 2$ personas, sin repetir puesto del día anterior. Y lo más avanzado: **comprueba si mañana ese sustituto tenía asignado ese mismo puesto**, y si es así, hace un *swap* (intercambio) automático con un compañero para no romper la regla de no repetir dos días seguidos.
3. **`sp_calcular_nomina_mensual(id_empresa, anio, mes)`:**
   - Liquida la nómina bruta de toda la sucursal en un solo `INSERT ... ON DUPLICATE KEY UPDATE`: suma las horas presenciales (usando `fn_horas_trabajadas` + el tramo vigente de `salario_historico` en la fecha de cada fichaje) + el **plus del +25% por minutos extra** + el importe prorrateado de ausencias dentro del mes (`LEAST`/`GREATEST`).
4. **`sp_gestionar_baja_o_traslado(id_empleado, accion, id_nueva_sucursal)`:**
   - En una sola transacción: cierra el contrato vigente (pasando a `v_historico_trabajadores`), desactiva su matriz en la sucursal origen, si es traslado abre contrato en destino **conservando su `fecha_registro` original (antigüedad)** y le habilita 4 puestos iniciales; si es baja/despido desactiva su `usuario_sesion`; y finalmente recorre con un cursor sus turnos futuros para eliminarlos y recolocar compañeros si algún puesto se queda vacío.
5. **`sp_verificar_login_usuario(identificador, password)` (`SQL SECURITY DEFINER`):**
   - Permite entrar por `username` o `DNI`. Calcula `SHA2(CONCAT(salt, password), 256)` **dentro del servidor MySQL**, bloquea la cuenta automáticamente al **5º intento fallido** y nunca expone los hashes al cliente.

*(Menciona brevemente que también existen `sp_crear_empleado_completo`, `sp_registrar_o_actualizar_fichaje`, `sp_cambiar_horario_sin_repetir`, `sp_mantenimiento_anual_y_rotacion` y `sp_gestionar_cuenta_usuario`.)*

### C. Los Triggers Clave (de los 14 totales)
- **`trg_validar_acceso_zona` (`BEFORE INSERT ON acceso_zona`):** El cerebro de las puertas RFID. Decide en tiempo real en **5 niveles de prioridad**:
  1. ¿Es Zona Común (`id_departamento IS NULL`)? → `PERMITIDO` (`ZONA_COMUN`).
  2. ¿Es un Admin activo (`rol_app = 'ADMIN'`)? → `PERMITIDO` (`ACCESO_ADMIN`).
  3. ¿Tiene turno activo (`ASIGNADO`/`RECOLOCADO`) en esa sección y dentro de su franja horaria (soportando turnos nocturnos 22:00–06:00)? → `PERMITIDO` (`SEGUN_HORARIO`).
  4. ¿Tiene excepción firmada hoy en `excepcion_acceso`? → `PERMITIDO` (`EXCEPCION_AUTORIZADA`).
  5. Si no → `DENEGADO` (`FUERA_DE_HORARIO`, `validacion_horario = 'INCORRECTO'`).
- **`trg_excepcion_regularizar_accesos` (`AFTER INSERT/UPDATE ON excepcion_acceso`):** **Regularización retroactiva por urgencia.** Si un operario tuvo que entrar de emergencia a una sala (quedando como intrusión) y luego lo justifica a su encargado, al registrar la excepción MySQL regulariza automáticamente los accesos denegados de ese día y sala a `EXCEPCION_AUTORIZADA`.
- **`trg_validar_excepcion_jefe`:** Impide que un empleado se autoautorice (`id_empleado = autorizado_por`) —necesario además porque MySQL 8.4 da Error 3823 si se pone un `CHECK` sobre columnas con FK— y obliga a escribir un motivo.
- **`trg_asignar_id_fichaje_fecha` / `trg_salida_fichaje_y_nomina`:** Asignan automáticamente `id_fichaje = YYYYMMDD`, enlazan el fichaje con `horario`, impiden `hora_salida <= hora_entrada` y calculan los `minutos_extra` a partir de 480 min (8 h).

### D. Los 2 Eventos Programados (Automatización sin intervención humana)
- **`evt_generar_horario_dia_1`:** Cada día 1 de mes a las `00:00:00`, recorre con un cursor todas las sucursales y ejecuta `sp_generar_horario_mes_completo`.
- **`evt_mantenimiento_diario_sistema`:** Cada noche a las `01:00:00`, ejecuta `sp_mantenimiento_anual_y_rotacion`: aplica automáticamente la **subida salarial del +3% anual** a quien cumpla 1 año con la misma tarifa, reinicia ciclos de rotación completados y **archiva en el historial (`en_historial = TRUE`)** los horarios con $\ge 1$ año de antigüedad.

---

## BLOQUE 4 (`11:00 – 16:00`) — Los `SELECT` Analíticos: Por Qué Existen, Crítica Honesta y Nuevas Consultas

> **Consejo para tu exposición:** Los tribunales valoran muchísimo cuando no te limitas a decir "tengo 10 `SELECT`", sino que explicas **qué decisión de negocio permite tomar cada consulta**, reconoces **qué limitaciones tenían algunas** y demuestras criterio añadiendo **consultas nuevas con verdadero valor directivo**.

### 1. Evaluación de los 10 `SELECT` Originales (Qué hacen y para qué sirven)

| # | Consulta Original | Técnica SQL | ¿Para qué sirve realmente en la empresa? | Valoración |
| :---: | :--- | :--- | :--- | :---: |
| **C1** | Ranking de rotaciones por sección | `DENSE_RANK() OVER (PARTITION BY ...)` | Auditar la **justicia rotativa**: comprobar si algún operario está haciendo demasiadas veces un puesto pesado frente a sus compañeros. | **Alto** |
| **C2** | Coste teórico vs real y ahorro por ausencias | `CTE` + `DATEDIFF` + `GROUP BY` | Permite a Dirección Financiera saber cuánto dinero cuestan las bajas al 100% y 75% y cuánto se deja de abonar por faltas al 0%. | **Alto** |
| **C3** | Evolución mensual y acumulado de nóminas | `LAG()` + `SUM() OVER (ROWS BETWEEN...)` | Control de **desviaciones salariales mes a mes**: si un empleado cobra 400 € más que el mes pasado, salta a la vista al instante, junto con su coste acumulado. | **Muy Alto** |
| **C4** | Auditoría de los 5 orígenes RFID por empleado | `LEFT JOIN` + `CASE` + UDF `fn_porcentaje_accesos_permitidos` | Informe individual de seguridad física: muestra cuántos pasos fueron normales, por excepción o **alertas `FUERA_DE_HORARIO`**, ordenando por los más conflictivos. | **Muy Alto** |
| **C5** | Mapa de calor de accesos e intrusiones por puerta | `RIGHT JOIN` + `COALESCE` | Detectar **qué puertas físicas** reciben más tráfico y más intentos de intrusión (ej. Sala de Calderas o Laboratorio). *(Nota técnica: usa `RIGHT JOIN` para demostrar dominio del operador, aunque en producción suele escribirse como `LEFT JOIN` desde `zona`).* | **Medio-Alto** |
| **C6** | Antigüedad, contratos, traslados y sucursal activa | 3 Subconsultas correlacionadas | Informe de fidelidad y movilidad interna. *(Crítica constructiva: al usar 3 subconsultas correlacionadas en el `SELECT`, escala peor que un `LEFT JOIN` agregado, y parte de esta información ya la ofrece la vista `v_historico_trabajadores`).* | **Medio** (mejorable) |
| **C7** | Evolución salarial y % de subida aplicada | `LAG()` repetido 3 veces | Verifica que la subida del +3% anual se aplicó bien. *(Crítica constructiva: la mayoría de empleados solo tienen 1 tramo salarial inicial, por lo que devuelve muchas filas con `NULL` en el %; solo aporta valor real cuando hay histórico de varios años).* | **Bajo-Medio** (solo útil a medio plazo) |
| **C8** | Desglose de fichajes, horas y suplemento +25% | `JOIN` múltiple + UDF `fn_horas_trabajadas` | Detalle de cada jornada para detectar qué días y qué operarios están generando más horas extra y cuánto cuesta el recargo del 25%. *(Ojo: es muy similar a `v_usuario_mis_fichajes`, pero añade el departamento y turno del cuadrante).* | **Medio-Alto** |
| **C9** | Polivalencia de activos y próximo puesto rotativo | `CTE` + `EXISTS` + UDF `fn_obtener_depto_rotacion` | Ayuda a los encargados a ver quién es más polivalente y **predecir** qué puesto le tocará mañana a cada operario. | **Alto** |
| **C10** | Trazabilidad de excepciones de acceso y uso real | `INNER JOIN` doble a `empleado` + `LEFT JOIN` | Auditoría interna: comprueba quién firmó cada permiso puntual y si el trabajador realmente llegó a usar esa autorización en el lector o si se firmó "por si acaso". | **Alto** |

### 2. ¿Qué nos faltaba responder? → Las 4 NUEVAS Consultas Directivas (Consultas 11 a 14)

Explica al tribunal:
> *"Al analizar críticamente los 10 `SELECT` originales, vi que cubrían bien el detalle por empleado, pero **faltaban 4 preguntas críticas que cualquier director de fábrica o jefe de RR.HH. haría cada semana**. Por eso añadí las Consultas 11, 12, 13 y 14 directamente al script principal:"*

1. **Consulta 11 — Análisis de Riesgo PRL y Cuellos de Botella de Formación (CTE múltiple + `DENSE_RANK`):**
   - **Qué responde:** *¿En qué secciones de la fábrica estamos en peligro si dos operarios caen de baja?*
   - **Cómo funciona:** Cruza `permiso_departamento` (solo contratos `ACTIVO`) con `necesidad_turno`, calcula el `ratio_cobertura_prl` y etiqueta automáticamente cada sección como `CRITICO (DEFICIT)`, `MEDIO (JUSTO)` o `SEGURO`.
   - **Valor real:** Permite a RR.HH. **planificar cursos de formación PRL antes de que se pare la fábrica**, no después.
2. **Consulta 12 — Centros de Coste: Coste Laboral Real y Peso Presupuestario por Sección (CTE + `SUM() OVER()` + UDF):**
   - **Qué responde:** *¿Cuánto dinero nos cuesta realmente cada sección de la fábrica y qué porcentaje del presupuesto salarial absorbe?*
   - **Cómo funciona:** Cruza `fichaje` → `horario` (por FK compuesta) → `departamento` → `salario_historico` vigente en esa fecha, suma coste base + plus +25% y calcula el `% del total` usando `SUM(...) OVER ()` sin perder el desglose por sección.
   - **Valor real:** Control presupuestario real por centro de coste para Dirección Financiera.
3. **Consulta 13 — Panel de Estabilidad Operativa (Absentismo y Recolocaciones por Sección):**
   - **Qué responde:** *¿Qué secciones sufren más bajas y obligan a hacer más recolocaciones de emergencia?*
   - **Cómo funciona:** Analiza los estados `ASIGNADO`, `AUSENTE` y `RECOLOCADO` en el cuadrante activo (`en_historial = FALSE`) y calcula un **índice de inestabilidad (%)** por sección.
   - **Valor real:** Detecta problemas ocultos (ej. una sección con demasiadas bajas o mal dimensionada).
4. **Consulta 14 — Radar Unificado de Seguridad Integral (Ciberseguridad Login + Seguridad Física RFID):**
   - **Qué responde:** *¿Qué empleados presentan riesgos activos de seguridad, ya sea intentando entrar en cuentas ajenas o en salas prohibidas?*
   - **Cómo funciona:** Cruza `usuario_sesion` (`bloqueado`, `intentos_fallidos`) con `acceso_zona` (`intrusiones_rfid`, `ultima_intrusion_rfid`) y clasifica la alerta (`CRITICA`, `ALTA`, `MEDIA`, `NORMAL`).
   - **Valor real:** Une por primera vez la seguridad lógica (Bloque F) y la seguridad física (Bloque E) en un único cuadro de mando.

---

## BLOQUE 5 (`16:00 – 18:30`) — Demostración en Vivo y Seguridad DCL

Haz una demo corta, ensayada y sin improvisar (2 minutos y medio):
1. **Login seguro (`sp_verificar_login_usuario`):** Inicia sesión como `admin.rrhh` (muestra que la contraseña nunca se compara en Python, sino por `SHA-256 + salt` en MySQL).
2. **Cuadrante y Modo Explicación SQL:** Enseña el calendario L–V de Octubre 2026 y activa brevemente el botón de explicación SQL para demostrar que la app solo pinta lo que decide MySQL.
3. **Simulador RFID (`trg_validar_acceso_zona`):**
   - Prueba un operario en una sala que no le toca → **DENEGADO (`FUERA_DE_HORARIO`)**.
   - Prueba al Admin RR.HH. (ID 24) en Sala de Calderas → **PERMITIDO (`ACCESO_ADMIN`)**.
   - Crea una excepción de urgencia para el primer operario → enseña cómo **automáticamente** el trigger regulariza retroactivamente el acceso anterior a `EXCEPCION_AUTORIZADA`.
4. **Seguridad DCL (Mínimo privilegio):**
   - Explica los 2 roles de MySQL: `'administrador'` (`admin_rrhh`) y `'usuario'` (`empleado_terminal`).
   - Remarca el punto fuerte: **`empleado_terminal` NO tiene `SELECT` sobre `usuario_sesion`**. Solo puede llamar a `sp_verificar_login_usuario` (`SQL SECURITY DEFINER`). Aunque alguien robara la cuenta del terminal de fichajes, no podría volcar ni un solo hash de contraseña.

---

## BLOQUE 6 (`18:30 – 20:00`) — Conclusiones y Evolución Futura

### Cierre de impacto (qué decir)
> *"En resumen, `sistema_horarios_pro` demuestra que una base de datos relacional bien diseñada en 3FN no es un simple almacén pasivo de tablas, sino un **motor inteligente, seguro y autónomo** capaz de generar cuadrantes justos, proteger la seguridad PRL y RFID en tiempo real, liquidar nóminas exactas y auditar toda la planta."*

### 4 mejoras futuras realistas (si las mencionas en 30 segundos, demuestras visión de ingeniero senior)
1. **Hash lento (`Argon2id` / `bcrypt`)** en lugar de `SHA-256` rápido para resistir fuerza bruta offline ante robos de backup.
2. **Particionamiento por rango anual (`PARTITION BY RANGE`)** en `horario`, `fichaje` y `acceso_zona` para escalar a millones de filas.
3. **Calendario de festivos y descanso legal de 12 horas** entre turno de noche y turno de mañana (Estatuto de los Trabajadores).
4. **Rol intermedio `'encargado_zona'`** con tabla `encargado_departamento` y tabla inmutable de auditoría forense (`audit_log` en JSON).

> *"Muchas gracias por su atención. Quedo a disposición del tribunal para cualquier pregunta técnica sobre el diseño, el código SQL o la aplicación."*
