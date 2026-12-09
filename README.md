# 🗄️ IFCD47 — Diseño y Programación con SQL y BBDD Relacionales

Repositorio de estudio, prácticas y proyecto final del curso **IFCD47: Diseño y Programación con SQL y Bases de Datos Relacionales** (200 horas) con **MySQL 8.4**. El contenido está organizado por Unidades Formativas, abarcando desde el análisis de requisitos y diseño conceptual hasta la programación de lógica de negocio en el servidor.

---

## 📚 Unidades Formativas (UFs)

<details>
<summary><b>UF01. Introducción y Diseño de Bases de Datos Relacionales (30 Horas)</b></summary>
<br>

> **Objetivo:** Analizar las necesidades de almacenamiento de información de una organización y realizar el diseño conceptual de la Base de Datos.

### 1. Introducción a los Sistemas de Bases de Datos y Fases del Diseño

**Resumen: Ciclo de vida de los datos (DLM)**
El Ciclo de Vida de los Datos (DLM) abarca todas las etapas por las que pasa un dato, desde su captura hasta su destrucción, para garantizar la seguridad y eficiencia. Las fases principales incluyen: creación/captura, almacenamiento, uso y procesamiento, compartición, archivo y destrucción. Además, se destaca la importancia de definir metadatos adecuados (descriptivos, estructurales y administrativos) para organizar la información y seguir normativas como el formato ISO 8601 para fechas.

**Resumen: Introducción a las Bases de Datos Relacionales**
Una base de datos es una colección lógicamente coherente de datos con significado implícito. El modelo relacional es el estándar para bases transaccionales porque evita la duplicidad de registros y garantiza la integridad de los datos mediante el uso de tablas. Un Sistema Gestor de Bases de Datos (SGBD) es el conjunto de programas que permite definir, construir y manipular estos datos ocultando los detalles de almacenamiento al usuario. El diseño de una base de datos consta de cuatro fases: descripción de requisitos, diseño conceptual, diseño lógico y diseño físico.

**Ejercicios:**
*   [Ejercicios resueltos del Ciclo de Vida de los Datos](src/UF01/Ejercicio1/ejercicios_del_ciclo_de_vida_de_los_datos.md): Casos prácticos de "La tienda de ropa de Ana" y "Rutas Eficientes S.A.".

---

### 2. Diseño Conceptual. Diagrama Entidad-Relación

**Resumen del temario**
El diseño conceptual sirve para plasmar los requisitos de los usuarios en un esquema comprensible llamado Diagrama Entidad-Relación. Este modelo se basa en **Entidades** (objetos o elementos con características comunes), **Atributos** (propiedades de esas entidades, incluyendo atributos identificadores únicos) y **Relaciones** (asociaciones entre dos o más entidades). Las relaciones poseen una **Cardinalidad** que define el número de ocurrencias asociadas (1:1, 1:N o N:M).

**Ejercicios Resueltos (Modelo Entidad/Relación):**
*   [Diagramas en HTML](src/UF01/Ejercicio2/DiagramasHTML.html)

1.  **Ejercicio 1: Artículos y encargos**
    ![Diseño Ejercicio 1](src/UF01/Ejercicio2/diseño1.png)

2.  **Ejercicio 2: Sistema de ventas**
    ![Diseño Ejercicio 2](src/UF01/Ejercicio2/diseño2.png)

3.  **Ejercicio 3: Carreteras**
    ![Diseño Ejercicio 3](src/UF01/Ejercicio2/diseño3.png)

4.  **Ejercicio 4: Sistema de vuelos**
    ![Diseño Ejercicio 4](src/UF01/Ejercicio2/diseño4.png)

---

### 3. Del Modelo Conceptual al Modelo Lógico. El Modelo Relacional

**Resumen: El Modelo Relacional y Reglas de Transformación**
El diseño lógico transforma el modelo conceptual abstracto en un conjunto de tablas comprensibles e implementables por un SGBD:
*   **Relaciones 1:1:** En la mayoría de los casos, se fusionan ambas entidades en una sola tabla.
*   **Relaciones 1:N:** La clave primaria de la entidad con cardinalidad 1 pasa como clave foránea a la entidad con cardinalidad N.
*   **Relaciones N:M:** Se crea una nueva tabla intermedia cuya clave primaria es la concatenación de las claves primarias de las entidades asociadas.

**Resumen: La Matriz de Relaciones**
Herramienta en formato de tabla que ayuda a determinar de manera visual cómo interactúan o dependen entre sí las distintas entidades del sistema.

**Ejercicios:**
*   [Transformación al Modelo Lógico Relacional (Ejercicios 1 al 4)](src/UF01/Ejercicio3/diseño_logico_ejercicio.md)

</details>

<details>
<summary><b>UF02. Modelo Entidad-Relación Extendido y Normalización (30 Horas)</b></summary>
<br>

> **Objetivo:** Transformar el diseño conceptual en un modelo lógico relacional, modelar jerarquías y entidades débiles, definir restricciones de integridad y aplicar el proceso de normalización hasta la 3ª Forma Normal.

### 1. Normalización y Modelo E-R Extendido

**Resumen: Formas Normales (1FN, 2FN y 3FN), E-R Extendido e Integridad**
La normalización organiza las tablas y columnas de una base de datos relacional para minimizar la redundancia y evitar anomalías de inserción, actualización y borrado, complementada con restricciones de integridad referencial (`PK`, `FK`, `UNIQUE`, `ON DELETE CASCADE`):
*   **Primera Forma Normal (1FN):** Elimina grupos repetitivos y asegura que cada celda contenga un único valor atómico.
*   **Segunda Forma Normal (2FN):** Cumple la 1FN y elimina dependencias parciales; todos los atributos no clave deben depender de la clave primaria completa.
*   **Tercera Forma Normal (3FN):** Cumple la 2FN y elimina dependencias transitivas; ningún atributo no clave puede depender de otro atributo no clave.
*   **Modelo E-R Extendido:** Incorpora jerarquías de especialización/generalización (superclases y subclases totales/parciales, disjuntas/solapadas) y entidades débiles dependientes de una entidad fuerte.

**Ejercicios:**
*   [Ejercicio 4 — Sistema de Vuelos (Microsoft Access)](src/UF02/ejercicio4.accdb): Base de datos relacional normalizada en 3FN con relaciones implementadas en Access.
*   [Ejercicio 5 — Empresa de Transporte de Mercancías (SQL)](src/UF02/UF02_ejercicio05_transporte.sql): Diseño conceptual E-R extendido (especialización total y disjunta en `vehiculo` y `empleado`, entidad débil `tramo` con `ON DELETE CASCADE`, relación N:M `gestion_viaje`), paso a modelo relacional en 3FN y script DDL completo en MySQL 8.4.
*   [Ejercicio 5 — Empresa de Transporte de Mercancías (Microsoft Access)](src/UF02/ejercicio5.accdb): Implementación física y diagrama de relaciones en Access.

</details>

<details>
<summary><b>UF03. Lenguaje de Definición de Datos (DDL) (40 Horas)</b></summary>
<br>

> **Objetivo:** Crear, modificar y gestionar estructuras físicas de Bases de Datos en un SGBD utilizando sentencias del lenguaje de definición de datos (DDL y DML).

### 1. Creación de Estructuras, Usuarios y Restricciones

**Resumen: Lenguaje DDL en MySQL**
El Lenguaje de Definición de Datos (DDL) permite crear, modificar y eliminar la estructura física de la base de datos mediante sentencias como `CREATE`, `ALTER` y `DROP`. Incluye la creación de usuarios y asignación de privilegios, la selección de tipos de datos adecuados y la definición de restricciones (`PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, `UNIQUE`, `CHECK`).

**Ejercicios:**
*   **Ejercicio 1 — Usuarios y Creación de Tablas:**
    *   [Crear usuario administrador](src/UF03/Ejercicio1/crear-usuario-admin.sql)
    *   [Ejercicio 1 (DDL)](src/UF03/Ejercicio1/Ejercicio1.sql)
    *   [Ejercicio 2 (DDL)](src/UF03/Ejercicio1/Ejercicio2.sql)
    *   [Ejercicio 3 (DDL)](src/UF03/Ejercicio1/Ejercicio3.sql)
    *   [Ejercicio 4 (DDL)](src/UF03/Ejercicio1/Ejercicio4.sql)
    *   [Notas de la práctica](src/UF03/Ejercicio1/nota.md)

---

### 2. Carga Inicial de Datos (DML), Triggers e Integración con Power Query

**Resumen: Poblado de Tablas, Automatización e Importación**
Una vez definidas las estructuras, se insertan los registros iniciales respetando la integridad referencial (`INSERT`), se implementan disparadores (`TRIGGERS`) asociados a eventos de tabla y se integran fuentes externas (`.csv`) conectando MySQL con Power Query.

**Ejercicios:**
*   **Ejercicio 2 — Inserciones y Nóminas:**
    *   [Inserciones 2](src/UF03/Ejercicio2/insert2.sql) | [Inserciones 3](src/UF03/Ejercicio2/insert3.sql) | [Inserciones 4](src/UF03/Ejercicio2/insert4.sql)
    *   [Script de Nóminas](src/UF03/Ejercicio2/nómina.sql)
*   **Ejercicio 3 — Creación de tablas, triggers e inserciones:**
    *   [Script de tablas, triggers e inserciones](src/UF03/Ejercicio3/Ejercicio_Crear_tablas_triggers_insertar_registros.sql)
*   **Power Query y Datos CSV:**
    *   [Script Power Query SQL](src/UF03/PowerQuery/Power_Query.sql)
    *   Datasets: [llamadas.csv](src/UF03/PowerQuery/llamadas.csv) | [Ventas.csv](src/UF03/PowerQuery/Ventas.csv)

</details>

<details>
<summary><b>UF04. Lenguaje de Manipulación de Datos (DML) (50 Horas)</b></summary>
<br>

> **Objetivo:** Manipular y consultar la información almacenada mediante sentencias DML complejas, incluyendo operaciones multitabla y agregaciones.

### 1. Consultas, Combinaciones, Vistas, Conjuntos, Subconsultas y Window Functions

**Resumen: Lenguaje DML Avanzado en MySQL**
El Lenguaje de Manipulación de Datos (DML) permite consultar, transformar y analizar la información almacenada. Abarca el orden lógico de ejecución de `SELECT`, filtrado avanzado (`WHERE`, `IN`, `BETWEEN`), combinaciones multitabla (`INNER JOIN`, `LEFT JOIN`, `Self Join`), vistas (`VIEW`), variables de sesión, funciones de agregación (`GROUP BY`, `HAVING`, `WITH ROLLUP`), operaciones de conjunto (`UNION`, `INTERSECT`, `EXCEPT`), subconsultas, expresiones de tabla comunes (`CTE / WITH`) y funciones de ventana (`OVER`, `PARTITION BY`, `ROWS`, `RANGE`, `DENSE_RANK`).

**Ejercicios:**
*   **Bloque 1 — Consultas Iniciales:**
    *   [Ejercicio 07 (`nomina`)](src/UF04/Ejercicio1/ejercicio07.sql)
    *   [Ejercicio 08 (`jardineria`)](src/UF04/Ejercicio1/ejercicio08.sql)
*   **Bloque 2 — [Ejercicios 9 al 14: Consultas Avanzadas SQL](src/UF04/Ejercicio1/UF04_Ejercicios_9_al_14_Consultas_SQL.md):**
    *   **Ejercicio 9:** Consultas Multitabla (`JOIN` en `nomina` y `jardineria`).
    *   **Ejercicio 10:** Vistas, creación de tablas a partir de vistas y variables de sesión (`jardineria` y `nomina`).
    *   **Ejercicio 11:** Consultas de datos agrupados (`GROUP BY` y `HAVING` en `nomina` y `jardineria`).
    *   **Ejercicio 12:** Operaciones de conjunto (`UNION`, `EXCEPT` e `INTERSECT` en `jardineria`).
    *   **Ejercicio 13:** Subconsultas (`ALL`, `ANY`, `IN`, `NOT IN`, `EXISTS`, `NOT EXISTS`) y CTE (`WITH` en `jardineria`).
    *   **Ejercicio 14:** Window Functions (`AVG() OVER`, acumulados `ROWS` y `RANGE`, media móvil, vista `view_producto_gama` y `DENSE_RANK()` en `jardineria`).

</details>

<details>
<summary><b>UF05. Programación de objetos de BBDD (Funciones UDF, Stored Procedures y Eventos) (50 Horas)</b></summary>
<br>

> **Objetivo:** Auditar el rendimiento de las consultas ejecutadas y programar lógica de negocio a nivel de servidor en el motor de base de datos.

### 1. Lógica de Negocio en el Servidor, Control de Flujo, Transacciones y Seguridad

**Resumen: Objetos Programables y Administración en MySQL**
Programación directa dentro del motor de base de datos para encapsular reglas de negocio, garantizar la consistencia y administrar accesos:
*   **Funciones Definidas por el Usuario (`UDF`):** Rutinas reutilizables con parámetros de entrada que devuelven un valor único utilizable dentro de consultas `SELECT`.
*   **Procedimientos Almacenados (`STORED PROCEDURES`):** Bloques de código SQL con parámetros de entrada/salida para automatizar procesos complejos.
*   **Estructuras de Control y Cursores:** Uso de condicionales (`IF`, `CASE`), bucles (`LOOP`, `REPEAT`, `WHILE`) y cursores para recorrer resultados fila a fila.
*   **Manejo de Errores y Transacciones:** Controladores de excepciones (`HANDLERS`, `SIGNAL`) y transacciones seguras (`START TRANSACTION`, `COMMIT`, `ROLLBACK`, propiedades ACID).
*   **Eventos y Gestión de Usuarios:** Programación de tareas automáticas (`EVENTS`) y control de privilegios (`CREATE USER`, `GRANT`, `REVOKE`).

**Ejercicios:**
*   [Ejercicios 15 y 16 — Funciones UDF y Stored Procedures](src/UF05/UF05_Ejercicios_15_y_16_UDF_Stored_Procedures.md):
    *   **Ejercicio 15:** Funciones UDF `nombre_resumido` y `fx_bonos_mes`, vista `vista_bonos_del_mes` (`nomina`) y procedimiento `sp_mayor_limite_credito(IN lc)` (`jardineria`).
    *   **Ejercicio 16 (DOCX):** Procedimientos `sp_mayor_lc` (`jardineria`) y `sp_actualizar_bonos_mes` junto con el campo `bono` y la vista `vista_bonos_del_mes` (`nomina`).
*   [Ejercicio 16 (PDF) — Estructuras de Control y Bucles](src/UF05/UF05_ejercicio16_estructuras_control.sql): Procedimientos con `IF/ELSEIF/ELSE` (`sp_empleados_departamento`, `sp_clasificar_stock_producto`), `CASE` (`sp_evaluar_cliente_pagos`) y generación de calendario con `REPEAT`, `WHILE` y `LOOP` + tabla temporal `fechas_sin_pedidos`.
*   [Ejercicio 17 — Cursores y Manejador NOT FOUND](src/UF05/UF05_ejercicio17_cursor_bonificaciones.sql): Procedimiento `sp_calcular_bonificaciones_empleados` para cálculo escalonado de bonificaciones por empleado (`jardineria`).
*   [Ejercicio 18 — Transacciones y Control de Errores](src/UF05/UF05_ejercicio18_transacciones_rollback.sql): Procedimiento `sp_insertar_pago_simple` con `SQLEXCEPTION`, `START TRANSACTION`, `COMMIT` y `ROLLBACK` (`jardineria`).
*   [Ejercicio 19 — Gestión de Usuarios y Privilegios](src/UF05/UF05_ejercicio19_gestion_usuarios.sql): Creación y verificación de permisos para `lector_jardineria` y `gestor_ventas_jardineria` en MySQL 8.x (`jardineria`).
*   [Ejercicio 20 — Eventos Programados](src/UF05/UF05_ejercicio20_eventos.sql): Activación de `event_scheduler`, eventos únicos (`AT`) y recurrentes (`EVERY`, `STARTS`/`ENDS`), consulta en `INFORMATION_SCHEMA.EVENTS` y ciclo de vida (`tienda_eventos`).

</details>

---

## 🏆 Proyecto del Curso

<details>
<summary><b>Sistema de Fichaje y Horarios — Documentación, SQL, Python y Diagramas</b></summary>
<br>

**Resumen del Proyecto**
Desarrollo integral de un sistema de fichaje y gestión de horarios aplicando todas las fases del curso: diseño conceptual (E-R), normalización en 3FN, implementación en MySQL 8.4 (tablas, triggers y procedimientos almacenados), base de datos en Microsoft Access y gestor gráfico/analítico en Python (`pandas` y `numpy`).

📂 **[Ver carpeta completa y README interno del Proyecto](src/proyecto_final/README.md)**

**Documentación y Diseño:**
*   📄 [01. Introducción y Diseño E-R](src/proyecto_final/01_introduccion_y_diseno_er.md)
*   📄 [02. Modelo Relacional en 3FN](src/proyecto_final/02_modelo_relacional_3fn.md)
*   🌐 [04. Documentación técnica de Triggers y Stored Procedures](src/proyecto_final/04_documentacion_tecnica_triggers_sp_udf.html)
*   📄 [05. Comparativa y Arquitectura](src/proyecto_final/05_comparativa_y_arquitectura.md)
*   📝 [10. Mejoras y Argumentación para la Exposición](src/proyecto_final/10_mejoras_y_argumentacion_exposicion_sql.txt)

**Implementación, Scripts y Herramientas:**
*   🗄️ [03. Script Principal MySQL (`03_sistema_horarios_pro.sql`)](src/proyecto_final/03_sistema_horarios_pro.sql)
*   🌐 [06. Generador de Diagrama E-R (HTML)](src/proyecto_final/06_generador_diagrama_er.html)
*   🗄️ [07. Base de Datos en Microsoft Access (`.accdb`)](src/proyecto_final/07_base_datos_access.accdb)
*   🐍 [08. Gestor de Horarios en Python (`pandas` / `numpy`)](src/proyecto_final/08_gestor_horarios_pandas_numpy.py)
*   ⚙️ [Lanzador Gestor Gráfico MySQL (`.bat`)](src/proyecto_final/Abrir_Gestor_Grafico_MySQL.bat)

**Diagramas y Planos:**
*   🖼️ [09. Plano de la Fábrica por Zonas](src/proyecto_final/09_plano_fabrica_zonas.jpg)

![Diagrama Entidad-Relación](src/proyecto_final/06_diagrama_entidad_relacion.png)

</details>
