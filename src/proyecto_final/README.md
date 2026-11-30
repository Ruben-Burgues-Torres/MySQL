# Sistema Integral de Gestión de Horarios, Fichajes, Nóminas y Accesos (`sistema_horarios_pro`)

**Autor:** Rubén Burgués Torres  
**Motor de Base de Datos:** MySQL 8.4 LTS (`InnoDB`, `utf8mb4_es_0900_ai_ci`)  
**Normalización:** 3ª Forma Normal (3FN) — 17 Tablas (14 Entidades + 3 Tablas Intermedias N:M)

---

## Estructura del Repositorio

Todos los archivos siguen una nomenclatura profesional sin espacios (`snake_case`) lista para control de versiones en **Git / GitHub**:

| Archivo | Descripción |
| :--- | :--- |
| [`01_introduccion_y_diseno_er.md`](./01_introduccion_y_diseno_er.md) | Memoria técnica del proyecto: objetivos, requisitos de información, plano de zonas de la fábrica, modelo conceptual Entidad-Relación (**14 entidades / 25 relaciones**) y diseño lógico. |
| [`02_modelo_relacional_3fn.md`](./02_modelo_relacional_3fn.md) | Esquema relacional normalizado en 3FN de las **17 tablas** (incluida `usuario_sesion`) con claves primarias, foráneas, candidatas y trazabilidad de historial y validación `ENUM('CORRECTO', 'INCORRECTO')`. |
| [`03_sistema_horarios_pro.sql`](./03_sistema_horarios_pro.sql) | **Script SQL único, completo y autoejecutable** en MySQL 8.4 (**17 tablas en 3FN** con `usuario_sesion`, `dni` + `vivienda`, **23 operarios activos en Sucursal 1 + ID 24 Administrador RR.HH. (`admin.rrhh`) en Sucursal 16**, PK compuestas `(id_horario, id_empleado)` y `(id_fichaje, id_empleado)` con identificador `YYYYMMDD` compartido por día, FK compuesta en `fichaje`, matriz 9 puestos L-V sin findes ni repetición entre meses, dataset completo de **Octubre 2026** + **muestra histórica 2025-10-15 de los 23 operarios** + nóminas Ago/Sep/Oct, **12 Triggers** —incl. `ACCESO_ADMIN` universal para `rol_app = 'ADMIN'`—, **3 UDF**, **11 Procedimientos ACID** —`sp_gestionar_baja_o_traslado` actualiza contratos, matriz e histórico y limpia/recoloca turnos futuros—, **2 Eventos `00:00:00`**, **12 Vistas** —`v_matriz_puestos_plano`, `v_historial_horarios` `>= 1 año`, **`v_historico_trabajadores`**, diccionario, huecos L-V, 4 privadas `v_usuario_*` y `v_resumen_sueldo_mensual`—, 10 Consultas y Roles DCL de mínimo privilegio). |
| [`04_documentacion_tecnica_triggers_sp_udf.html`](./04_documentacion_tecnica_triggers_sp_udf.html) | **Guía interactiva de exposición en HTML** (orientada a **encargados de cada zona y RR.HH.**): mapa CRUD Python → MySQL y explicación oral + **código SQL desplegable y copiable** de las **17 tablas**, **12 Triggers**, **3 Funciones UDF**, **11 Procedimientos ACID**, **2 Eventos**, **12 Vistas** y Roles DCL. |
| [`05_comparativa_y_arquitectura.md`](./05_comparativa_y_arquitectura.md) | Resumen arquitectónico de 6 bloques (17 tablas), diagrama E-R en Mermaid y comparativa técnica de evolución del modelo. |
| [`06_diagrama_entidad_relacion.png`](./06_diagrama_entidad_relacion.png) | Diagrama Entidad-Relación (E-R) completo del sistema con las **14 entidades**, **25 relaciones** (17 tablas en 3FN) y cardinalidades `(min, max)`. *(Recuerda regenerar este PNG pulsando el botón de descarga en `06_generador_diagrama_er.html` para ver reflejadas las últimas reglas.)* |
| [`06_generador_diagrama_er.html`](./06_generador_diagrama_er.html) | Generador HTML5/Canvas en Ultra-HD (4096×2560 px / 250+ DPI) independiente del gestor Python y sincronizado al 100% con [`03_sistema_horarios_pro.sql`](./03_sistema_horarios_pro.sql) para visualizar y exportar [`06_diagrama_entidad_relacion.png`](./06_diagrama_entidad_relacion.png). |
| [`07_base_datos_access.accdb`](./07_base_datos_access.accdb) | Base de datos binaria de Microsoft Access (esquema anterior de 16 tablas; requiere añadir manualmente la tabla `usuario_sesion` si se desea replicar allí el nuevo login de la v. final MySQL). |
| [`08_gestor_horarios_pandas_numpy.py`](./08_gestor_horarios_pandas_numpy.py) | **Visor y cliente CRUD gráfico en Python 3 (Tkinter + NumPy + Pandas)** para **encargados de cada zona, RR.HH. y operarios** (toda la lógica reside en MySQL 8.4): **Panel Admin (7 pestañas)** con **Modo Explicación SQL Interactivo por función/botón**, **Histórico de Horarios (`>= 1 año`)**, **`Histórico de Trabajadores` (`v_historico_trabajadores`)**, **Pestaña 5 con 3 subpestañas** (Autorizaciones RR.HH./encargados editables salvo ID, Simulador RFID con **Admin Total `ACCESO_ADMIN`** y Auditoría filtrable), **Editor Visual de Tablas SQL** (ID/PK ineditable y consola limpia sin NumPy) y **Portal Aislado de Usuario (3 pestañas privadas con tarjetas KPI y estado visual)**. |
| [`09_plano_fabrica_zonas.jpg`](./09_plano_fabrica_zonas.jpg) | Plano arquitectónico de la fábrica con las Zonas Comunes de libre paso y las 9 Secciones de trabajo restringidas por horario. |
| [`10_mejoras_y_argumentacion_exposicion_sql.txt`](./10_mejoras_y_argumentacion_exposicion_sql.txt) | **Bloc de notas técnico y guion de exposición oral**: mejoras futuras argumentadas para **SQL / MySQL 8.4** y para el **programa Python como escaparate visual de la base de datos**, más defensa de preguntas del tribunal. |
| [`Abrir_Gestor_Grafico_MySQL.bat`](./Abrir_Gestor_Grafico_MySQL.bat) | Lanzador rápido con doble clic para abrir la interfaz gráfica Python sin cierres inesperados. |
| [`requirements.txt`](./requirements.txt) | Dependencias de Python compatibles con toda la rama Python 3 (`numpy`, `pandas`, `mysql-connector-python`, `openpyxl`). |

---

## 1. Instrucciones de Despliegue en MySQL 8.4

1. Abrir **MySQL Workbench 8.4** o la consola cliente de MySQL.
2. Ejecutar el script completo [`03_sistema_horarios_pro.sql`](./03_sistema_horarios_pro.sql):
   ```sql
   SOURCE C:/Users/theki/Desktop/proyecto_sql/03_sistema_horarios_pro.sql;
   ```
3. Comprobar la matriz, el historial, el resumen salarial, el login verificado en servidor y las vistas de auditoría:
   ```sql
   USE sistema_horarios_pro;
   SELECT * FROM v_matriz_puestos_plano;
   SELECT * FROM v_historial_horarios;
   SELECT * FROM v_historico_trabajadores;
   SELECT * FROM v_resumen_sueldo_mensual;
   SELECT * FROM registros_tablas;
   SELECT * FROM v_huecos_sin_cubrir;
   CALL sp_verificar_login_usuario('carlos.mendoza', 'Emp2026!');
   ```

---

## 2. Uso del Gestor Python (`NumPy` + `Pandas`)

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python 08_gestor_horarios_pandas_numpy.py
```
*(Para probar la demostración en memoria sin necesidad de tener MySQL abierto: `.\.venv\Scripts\python 08_gestor_horarios_pandas_numpy.py --demo`)*
