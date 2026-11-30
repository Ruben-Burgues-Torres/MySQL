# -*- coding: utf-8 -*-
"""
=====================================================================================
GESTOR GRÁFICO Y ANALÍTICO DE BASE DE DATOS: sistema_horarios_pro (MySQL 8.4)
Archivo: 08_gestor_horarios_pandas_numpy.py
Compatibilidad universal: Toda la rama Python 3 (Python 3.0 a Python 3.14+)
Interfaz gráfica (Tkinter) + Login por Roles (Administrador / Usuario Personal)
=====================================================================================
Características principales:
  - Selector de Inicio de Sesión MySQL: Administrador Normal (7 pestañas),
    Administrador Modo Explicación SQL (solo visible al elegir ese perfil) y
    Portal Personal de Usuario (3 pestañas aisladas por trabajador / DNI).
  - Fin de semana libre: sábados y domingos sin turnos generados.
  - Estados unificados: ASIGNADO (Azul), RECOLOCADO (Amarillo), AUSENTE (Rojo).
  - Cero repeticiones consecutivas incluso entre cierre de mes / viernes->lunes.
  - Retención de horarios 1 año en activo y archivado automático al Historial (>1 año).
  - Ficha de Empleados: DNI, Vivienda, Alta, Baja, Traslado y Edición sin cambiar ID.
  - Matriz de los 9 Puestos en colores (SI = Verde / NO = Rojo) interactiva a 1 clic.
  - Autorizaciones de acceso a salas guardando explicación obligatoria (excepcion_acceso).
  - Apartado de Fichajes y recálculo automático del sueldo total por horas fichadas.
=====================================================================================
"""

import os
import re
import sys
import shutil
import hashlib
import calendar
import subprocess
import traceback
from datetime import datetime, timedelta

# Configuración segura de salida UTF-8 en consola Windows (Python 3.7+ sin romper 3.0-3.6)
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Importaciones seguras de Tkinter (GUI nativa de Python 3)
TK_DISPONIBLE = False
tk = None
ttk = None
messagebox = None
filedialog = None

try:
    import tkinter as _tk
    from tkinter import ttk as _ttk
    from tkinter import messagebox as _messagebox
    from tkinter import filedialog as _filedialog
    tk = _tk
    ttk = _ttk
    messagebox = _messagebox
    filedialog = _filedialog
    TK_DISPONIBLE = True
except ImportError:
    TK_DISPONIBLE = False

# Importaciones seguras de NumPy y Pandas
NUMPY_DISPONIBLE = False
PANDAS_DISPONIBLE = False
np = None
pd = None


def cargar_librerias_datos():
    """Intenta importar o recargar NumPy y Pandas sin lanzar excepción fatal."""
    global NUMPY_DISPONIBLE, PANDAS_DISPONIBLE, np, pd
    try:
        import numpy as _np
        np = _np
        NUMPY_DISPONIBLE = True
    except ImportError:
        np = None
        NUMPY_DISPONIBLE = False

    try:
        import pandas as _pd
        pd = _pd
        PANDAS_DISPONIBLE = True
        pd.set_option("display.max_columns", None)
        pd.set_option("display.max_rows", 100)
        pd.set_option("display.width", 140)
        try:
            pd.set_option("display.colheader_justify", "left")
        except Exception:
            pass
    except ImportError:
        pd = None
        PANDAS_DISPONIBLE = False


# Importaciones seguras de conectores MySQL (mysql-connector-python o PyMySQL)
CONECTOR_NOMBRE = None
MYSQL_DISPONIBLE = False
mysql_connector = None
pymysql = None
MySQLError = Exception


def cargar_conectores_mysql():
    """Detecta mysql-connector-python o PyMySQL disponibles en el entorno."""
    global CONECTOR_NOMBRE, MYSQL_DISPONIBLE, mysql_connector, pymysql, MySQLError
    CONECTOR_NOMBRE = None
    MYSQL_DISPONIBLE = False
    mysql_connector = None
    pymysql = None
    MySQLError = Exception

    try:
        import mysql.connector as _mysql_connector
        from mysql.connector import Error as _MySQLConnectorError
        mysql_connector = _mysql_connector
        MySQLError = _MySQLConnectorError
        CONECTOR_NOMBRE = "mysql-connector-python"
        MYSQL_DISPONIBLE = True
    except ImportError:
        try:
            import pymysql as _pymysql
            import pymysql.cursors
            pymysql = _pymysql
            MySQLError = _pymysql.MySQLError
            CONECTOR_NOMBRE = "PyMySQL"
            MYSQL_DISPONIBLE = True
        except ImportError:
            MYSQL_DISPONIBLE = False


cargar_librerias_datos()
cargar_conectores_mysql()


# =============================================================================
# HELPERS UNIVERSALES DE COMPATIBILIDAD PYTHON 3.0 - 3.14+ Y PANDAS/NUMPY
# =============================================================================
def _a_numpy(objeto, dtype=None):
    """Convierte DataFrame/Series a ndarray compatible con Pandas clásico y moderno."""
    if hasattr(objeto, "to_numpy"):
        if dtype is not None:
            return objeto.to_numpy(dtype=dtype)
        return objeto.to_numpy()
    if hasattr(objeto, "values"):
        arr = objeto.values
        if dtype is not None:
            return np.asarray(arr, dtype=dtype)
        return np.asarray(arr)
    if dtype is not None:
        return np.asarray(objeto, dtype=dtype)
    return np.asarray(objeto)


def _es_nulo(valor):
    """Comprueba valores nulos de manera compatible con Pandas 0.x y 2.x/3.x."""
    if PANDAS_DISPONIBLE:
        return pd.isnull(valor)
    return valor is None


def _directorio_base():
    """Devuelve el directorio del script actual de forma segura aunque falte __file__."""
    if "__file__" in globals():
        return os.path.dirname(os.path.abspath(__file__))
    return os.getcwd()


def _pausa_segura(mensaje="\nPulsa ENTER para cerrar..."):
    """Mantiene abierta la consola si existe entrada estándar interactiva."""
    try:
        if sys.stdin is not None and not sys.stdin.closed:
            input(mensaje)
    except Exception:
        pass


def _desplazar_fecha(fecha_str, dias):
    """Suma o resta días a una fecha ISO YYYY-MM-DD."""
    dt = datetime.strptime(str(fecha_str).strip()[:10], "%Y-%m-%d")
    return (dt + timedelta(days=int(dias))).strftime("%Y-%m-%d")


def _es_fin_de_semana(fecha_str):
    """Devuelve True si la fecha YYYY-MM-DD corresponde a Sábado o Domingo."""
    dt = datetime.strptime(str(fecha_str).strip()[:10], "%Y-%m-%d")
    return dt.weekday() >= 5


def _diff_minutos(dt_fin, dt_ini):
    """Calcula diferencia en minutos compatible con Python 3.0-3.14+."""
    delta = dt_fin - dt_ini
    return (delta.days * 86400 + delta.seconds) / 60.0


def _formatear_valor_sql(valor):
    """Formatea un literal para mostrar la sentencia SQL legible en la barra en vivo."""
    if valor is None:
        return "NULL"
    texto = str(valor)
    if texto.upper() == "NULL":
        return "NULL"
    try:
        float(texto)
        if texto.isdigit() or ("." in texto and texto.replace(".", "", 1).isdigit()):
            return texto
    except Exception:
        pass
    return "'" + texto.replace("'", "''") + "'"


def _validar_identificador_sql(nombre):
    """Valida identificadores SQL (tablas, vistas, SPs) contra inyección SQL."""
    texto = str(nombre or "").strip()
    if not texto or not re.match(r"^[A-Za-z0-9_]+$", texto):
        raise ValueError("Identificador SQL inválido o bloqueado por seguridad: '{0}'.".format(texto))
    return texto


def _validar_credenciales_login_anti_sqli(identificador, password):
    """Filtro preventivo anti-inyección SQL previo a la llamada parametrizada al SP MySQL."""
    ident = str(identificador or "").strip()
    pwd = "" if password is None else str(password)
    if not ident or len(ident) > 60:
        raise ValueError("Debes indicar un nombre de usuario o DNI válido (1 a 60 caracteres).")
    if not pwd or len(pwd) > 128:
        raise ValueError("Debes indicar una contraseña válida (1 a 128 caracteres).")
    for txt in (ident, pwd):
        if "\x00" in txt or "\r" in txt or "\n" in txt:
            raise ValueError("Bloqueo de seguridad anti-inyección SQL: caracteres de control no permitidos.")
    if not re.match(r"^[A-Za-z0-9._@-]+$", ident):
        raise ValueError(
            "Bloqueo de seguridad anti-inyección SQL: el usuario/DNI solo admite letras, números, '.', '_', '@' o '-' "
            "(no se permiten comillas, ';', '--', '/*' ni espacios)."
        )
    return ident, pwd


def _extraer_opciones_columna(nombre_col, tipo_sql):
    """Devuelve lista de opciones para ENUM o booleanos si aplica a la columna."""
    tipo_low = str(tipo_sql or "").strip().lower()
    if tipo_low.startswith("enum(") and tipo_low.endswith(")"):
        cuerpo = str(tipo_sql)[5:-1]
        opciones = []
        for parte in cuerpo.split(","):
            limpio = parte.strip()
            if len(limpio) >= 2 and limpio[0] == "'" and limpio[-1] == "'":
                opciones.append(limpio[1:-1])
        if opciones:
            return opciones
    if tipo_low.startswith("tinyint(1)") or tipo_low == "boolean":
        return ["1", "0"]
    return OPCIONES_COLUMNAS_CONOCIDAS.get(nombre_col, [])


# Catálogos oficiales alineados con 03_sistema_horarios_pro.sql y 09_plano_fabrica_zonas.jpg
SALAS_PLANO_FABRICA = [
    (1,  None, "Servicios y vestuarios (Zona Común)"),
    (2,  None, "Comedor (Zona Común)"),
    (3,  None, "Entrada principal (Zona Común)"),
    (4,  1,    "Oficinas"),
    (5,  2,    "Zona de producción"),
    (6,  3,    "Zona de maquinaria"),
    (7,  4,    "Almacén de materias primas"),
    (8,  5,    "Almacén de producto terminado"),
    (9,  6,    "Mantenimiento"),
    (10, 7,    "Laboratorio de control de calidad"),
    (11, 8,    "Área de residuos"),
    (12, 9,    "Sala de calderas / instalaciones"),
    (13, None, "Entrada de mercancías - Muelle Norte (Zona Común)"),
    (14, None, "Salida de producto - Muelle Este (Zona Común)"),
]

SECCIONES_9_PLANO = {
    1: ("Oficinas", False),
    2: ("Producción", True),
    3: ("Maquinaria", True),
    4: ("Almacén materias primas", True),
    5: ("Almacén producto terminado", True),
    6: ("Mantenimiento", False),
    7: ("Laboratorio de calidad", True),
    8: ("Residuos", True),
    9: ("Sala de calderas / instalaciones", False),
}

SECCIONES_CORTO = {
    "Oficinas": "Oficinas",
    "Producción": "Producción",
    "Maquinaria": "Maquinaria",
    "Almacén materias primas": "Alm. MP",
    "Almacén producto terminado": "Alm. PT",
    "Mantenimiento": "Mantenim.",
    "Laboratorio de calidad": "Laborat.",
    "Residuos": "Residuos",
    "Sala de calderas / instalaciones": "Calderas",
}

TURNOS_CATALOGO = {
    1: ("MANANA", "06:00:00", "14:00:00"),
    2: ("TARDE", "14:00:00", "22:00:00"),
    3: ("NOCHE", "22:00:00", "06:00:00"),
}

OPCIONES_COLUMNAS_CONOCIDAS = {
    "estado": ["ASIGNADO", "RECOLOCADO", "AUSENTE"],
    "tipo": ["JUSTIFICADA", "MOTIVOS_PERSONALES", "NO_JUSTIFICADA"],
    "motivo_baja": ["ACTIVO", "TRASLADO_SUCURSAL", "DESPIDO", "BAJA_VOLUNTARIA"],
    "validacion_horario": ["CORRECTO", "INCORRECTO"],
    "origen": ["ZONA_COMUN", "ACCESO_ADMIN", "SEGUN_HORARIO", "EXCEPCION_AUTORIZADA", "FUERA_DE_HORARIO"],
    "nombre_turno": ["MANANA", "TARDE", "NOCHE"],
    "rol_app": ["USUARIO", "ADMIN"],
    "puede_trabajar": ["1", "0"],
    "es_rotativo": ["1", "0"],
    "le_corresponde": ["1", "0"],
    "completado_en_ciclo": ["1", "0"],
    "en_historial": ["0", "1"],
    "permitido": ["1", "0"],
    "activo": ["1", "0"],
    "bloqueado": ["0", "1"],
}

MESES_ES = [
    (1, "01 - Enero"),
    (2, "02 - Febrero"),
    (3, "03 - Marzo"),
    (4, "04 - Abril"),
    (5, "05 - Mayo"),
    (6, "06 - Junio"),
    (7, "07 - Julio"),
    (8, "08 - Agosto"),
    (9, "09 - Septiembre"),
    (10, "10 - Octubre"),
    (11, "11 - Noviembre"),
    (12, "12 - Diciembre"),
]

DIAS_SEMANA_ES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
DIAS_SEMANA_LARGO = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

# Catálogo de referencia para Demo y ayuda visual (17 tablas: empleado + usuario_sesion)
EMPLEADOS_LOGIN_BASE = [
    (1,  "Carlos Mendoza Rivera",           "10000001A", "carlos.mendoza",    "9f86d081884c7d659a2feaa0c55ad001", "USUARIO", True),
    (2,  "Laura Gomez Santamaria",          "10000002B", "laura.gomez",       "9f86d081884c7d659a2feaa0c55ad002", "USUARIO", True),
    (3,  "Miguel Angel Torres Ruiz", "10000003C", "miguel.torres",     "9f86d081884c7d659a2feaa0c55ad003", "USUARIO", True),
    (4,  "Elena Navarro Castillo",   "10000004D", "elena.navarro",     "9f86d081884c7d659a2feaa0c55ad004", "USUARIO", True),
    (5,  "David Serrano Molina",     "10000005E", "david.serrano",     "9f86d081884c7d659a2feaa0c55ad005", "USUARIO", True),
    (6,  "Patricia Morales Ortega",  "10000006F", "patricia.morales",  "9f86d081884c7d659a2feaa0c55ad006", "USUARIO", True),
    (7,  "Javier Dominguez Castro",  "10000007G", "javier.dominguez",  "9f86d081884c7d659a2feaa0c55ad007", "USUARIO", True),
    (8,  "Sofia Romero Vazquez",     "10000008H", "sofia.romero",      "9f86d081884c7d659a2feaa0c55ad008", "USUARIO", True),
    (9,  "Alejandro Gil Blanco",     "10000009J", "alejandro.gil",     "9f86d081884c7d659a2feaa0c55ad009", "USUARIO", True),
    (10, "Carmen Suarez Delgado",    "10000010K", "carmen.suarez",     "9f86d081884c7d659a2feaa0c55ad00a", "USUARIO", True),
    (11, "Ruben Marin Aguirre",      "10000011L", "ruben.marin",       "9f86d081884c7d659a2feaa0c55ad00b", "USUARIO", True),
    (12, "Lucia Alonso Cano",        "10000012M", "lucia.alonso",      "9f86d081884c7d659a2feaa0c55ad00c", "USUARIO", True),
    (13, "Daniel Prieto Garrido",    "10000013N", "daniel.prieto",     "9f86d081884c7d659a2feaa0c55ad00d", "USUARIO", True),
    (14, "Paula Calvo Peña",         "10000014P", "paula.calvo",       "9f86d081884c7d659a2feaa0c55ad00e", "USUARIO", True),
    (15, "Adrian Gallego Soto",      "10000015Q", "adrian.gallego",    "9f86d081884c7d659a2feaa0c55ad00f", "USUARIO", True),
    (16, "Marta León Pascual",       "10000016R", "marta.leon",        "9f86d081884c7d659a2feaa0c55ad010", "USUARIO", True),
    (17, "Sergio Herrera Campos",    "10000017S", "sergio.herrera",    "9f86d081884c7d659a2feaa0c55ad011", "USUARIO", True),
    (18, "Beatriz Vega Fuentes",     "10000018T", "beatriz.vega",      "9f86d081884c7d659a2feaa0c55ad012", "USUARIO", True),
    (19, "Fernando Reyes Cabrera",   "10000019V", "fernando.reyes",    "9f86d081884c7d659a2feaa0c55ad013", "USUARIO", True),
    (20, "Natalia Cortes Nieto",     "10000020W", "natalia.cortes",    "9f86d081884c7d659a2feaa0c55ad014", "USUARIO", True),
    (21, "Andres Lozano Vega",       "10000021X", "andres.lozano",     "9f86d081884c7d659a2feaa0c55ad015", "USUARIO", True),
    (22, "Marta Serrano Pardo",             "10000022Y", "marta.serrano",     "9f86d081884c7d659a2feaa0c55ad016", "USUARIO", True),
    (23, "Raul Gimenez Ortiz",              "10000023Z", "raul.gimenez",      "9f86d081884c7d659a2feaa0c55ad017", "USUARIO", True),
    (24, "Administrador RR.HH. (Dirección)", "00000024A", "admin.rrhh",       "9f86d081884c7d659a2feaa0c55ad018", "ADMIN",   True),
]

# Perfiles rápidos para el Selector de Inicio de Sesión MySQL
PERFILES_LOGIN = [
    {
        "etiqueta": "Administrador Root (root)",
        "host": "localhost",
        "port": "3306",
        "user": "root",
        "password": "",
        "database": "sistema_horarios_pro",
        "modo_demo": False,
        "modo_explicacion": False,
        "modo_usuario": False,
        "descripcion": "Administrador normal (root): gestión completa de las 7 pestañas de administración sin panel explicativo.",
    },
    {
        "etiqueta": "Administrador RR.HH. (admin_rrhh - Rol administrador)",
        "host": "localhost",
        "port": "3306",
        "user": "admin_rrhh",
        "password": "AdminRRHH_2026!",
        "database": "sistema_horarios_pro",
        "modo_demo": False,
        "modo_explicacion": False,
        "modo_usuario": False,
        "descripcion": "Administrador normal (admin_rrhh): gestión completa sin paneles de explicación de código.",
    },
    {
        "etiqueta": "Administrador — Modo Explicación SQL (admin_rrhh: Qué Tablas y Código MySQL se Aplica)",
        "host": "localhost",
        "port": "3306",
        "user": "admin_rrhh",
        "password": "AdminRRHH_2026!",
        "database": "sistema_horarios_pro",
        "modo_demo": False,
        "modo_explicacion": True,
        "modo_usuario": False,
        "descripcion": "Administrador didáctico: muestra qué tablas de las 17 y qué código MySQL aplica cada apartado.",
    },
    {
        "etiqueta": "Usuario / Empleado (Inicio de Sesión Verificado en MySQL - Rol usuario)",
        "host": "localhost",
        "port": "3306",
        "user": "empleado_terminal",
        "password": "TerminalLector_2026!",
        "database": "sistema_horarios_pro",
        "modo_demo": False,
        "modo_explicacion": False,
        "modo_usuario": True,
        "descripcion": "Login seguro contra inyección SQL verificado en MySQL ('usuario_sesion' + sp_verificar_login_usuario con SHA-256 + salt).",
    },
    {
        "etiqueta": "Modo Demo en Memoria (17 tablas + simulador offline sin MySQL)",
        "host": "memoria",
        "port": "0",
        "user": "demo_offline",
        "password": "",
        "database": "demo_en_memoria",
        "modo_demo": True,
        "modo_explicacion": False,
        "modo_usuario": False,
        "descripcion": "Simulador local completo sin MySQL: 17 tablas, L-V sin findes, login seguro SHA-256, autorizaciones y sueldo.",
    },
]

# Catálogo didáctico INTERACTIVO para el Modo Explicación SQL (RR.HH. y Encargados de Zona)
# Explica botón por botón: Python solo hace CRUD / visor; MySQL 8.4 ejecuta el 100% de la lógica.
EXPLICACIONES_MYSQL_APARTADOS = [
    {
        "indice_tab": 0,
        "titulo": "1. Calendario Horarios (Encargados de Zona y RR.HH.)",
        "tablas": "horario, empleado, departamento, turno, ausencia, permiso_departamento, contabilizacion_rotacion, necesidad_turno, contrato_empresa",
        "objetos_sql": "Vistas v_usuario_mi_horario y v_huecos_sin_cubrir | Evento evt_generar_horario_dia_1 (00:00 Día 1) | SPs sp_generar_horario_mes_completo, sp_recolocar_rango_ausencia, sp_notificar_baja_y_recolocar y sp_cambiar_horario_sin_repetir | UDF fn_obtener_depto_rotacion | Triggers trg_asignar_id_horario_fecha, trg_ausencia_recolocar_horario, trg_ausencia_update_recolocar y trg_historial_cambio_horario",
        "explicacion": (
            "ARQUITECTURA: Pensado para que los encargados de cada zona y RR.HH. consulten y gestionen el cuadrante L-V. "
            "Python únicamente realiza operaciones CRUD y visualización; TODA la rotación, la regla de no repetir días seguidos ni entre meses y la recolocación automática residen en MySQL 8.4."
        ),
        "codigo_sql": (
            "SELECT * FROM v_usuario_mi_horario WHERE fecha BETWEEN '2026-10-01' AND '2026-10-31' ORDER BY fecha ASC, id_empleado ASC;\n"
            "CALL sp_generar_horario_mes_completo(1, 2026, 12);"
        ),
        "acciones": [
            {
                "nombre": "1) Cargar cuadrante mensual L-V y detalle del día",
                "tipo_crud": "READ (SELECT Vista)",
                "rol_python": "Solo ejecuta un SELECT sobre la vista SQL y pinta cada día del calendario en azul (ASIGNADO), amarillo (RECOLOCADO), rojo (AUSENTE) o gris (sábado/domingo). No calcula turnos.",
                "rol_mysql": "La vista 'v_usuario_mi_horario' une horario + empleado + departamento (actual y anterior) + turno, mostrando el id_horario compartido por día (YYYYMMDD) diferenciado por id_empleado.",
                "codigo_python": "df = self.gestor.obtener_historial_horarios(fecha_inicio='2026-10-01', fecha_fin='2026-10-31')",
                "codigo_sql": (
                    "SELECT * FROM v_usuario_mi_horario\n"
                    " WHERE fecha BETWEEN %s AND %s\n"
                    " ORDER BY fecha ASC, id_empleado ASC;"
                ),
            },
            {
                "nombre": "2) Botón 'Generar Mes L-V (00:00 Día 1)'",
                "tipo_crud": "CALL SP (Lógica 100% MySQL)",
                "rol_python": "Solo recoge sucursal, año y mes del selector y envía CALL parametrizado (%s). Además, el día 1 a las 00:00:00 lo dispara automáticamente el evento MySQL 'evt_generar_horario_dia_1' sin abrir Python.",
                "rol_mysql": "'sp_generar_horario_mes_completo' usa LAST_DAY() (28/29/30/31 días), salta sábados/domingos (WEEKDAY < 5), consulta el último día laborable previo (incluido cierre del mes anterior) para no repetir puesto y usa 'fn_obtener_depto_rotacion' + 'trg_asignar_id_horario_fecha'.",
                "codigo_python": "self.gestor.generar_horario_mes(id_empresa=1, anio=2026, mes=12)",
                "codigo_sql": (
                    "-- Llamada manual desde Python o automática cada Día 1 a las 00:00:00 (evt_generar_horario_dia_1):\n"
                    "CALL sp_generar_horario_mes_completo(%s, %s, %s);\n"
                    "-- Verifica que el planificador de eventos está activo:\n"
                    "SHOW EVENTS FROM sistema_horarios_pro;"
                ),
            },
            {
                "nombre": "3) Botón 'Guardar / Cambiar Turno'",
                "tipo_crud": "UPDATE / CALL SP",
                "rol_python": "Recoge empleado, sección, turno y fecha del formulario y delega la validación íntegra al procedimiento almacenado.",
                "rol_mysql": "'sp_cambiar_horario_sin_repetir' bloquea fines de semana, exige permiso PRL en 'permiso_departamento', prohíbe repetir el puesto del día laborable anterior (SIGNAL 45000) y reajusta el día siguiente; 'trg_historial_cambio_horario' guarda id_departamento_anterior.",
                "codigo_python": "self.gestor.guardar_o_modificar_horario(id_emp, id_dep, id_tur, fecha, estado)",
                "codigo_sql": (
                    "CALL sp_cambiar_horario_sin_repetir(%s, %s, %s, %s, %s);"
                ),
            },
            {
                "nombre": "4) Botón 'Marcar Falta (Recoloca si faltan 2)'",
                "tipo_crud": "CREATE (INSERT ausencia + Triggers)",
                "rol_python": "Envía empleado, tipo de falta, fecha y hora de aviso al SP. Python no decide quién sustituye a quién.",
                "rol_mysql": "'sp_notificar_baja_y_recolocar' exige >= 4h (240 min) de antelación en JUSTIFICADA (75%) / MOTIVOS_PERSONALES (100%) e inserta en 'ausencia'. Los triggers 'trg_ausencia_recolocar_horario' (INSERT) y 'trg_ausencia_update_recolocar' (UPDATE) llaman a 'sp_recolocar_rango_ausencia', que solo recoloca si quedan 0 activos en esa zona.",
                "codigo_python": "self.gestor.registrar_falta_y_recolocar(id_emp, tipo_falta, fecha, aviso_dt)",
                "codigo_sql": (
                    "CALL sp_notificar_baja_y_recolocar(%s, %s, %s, %s);\n"
                    "-- Internamente dispara trg_ausencia_recolocar_horario -> CALL sp_recolocar_rango_ausencia(...);"
                ),
            },
        ],
    },
    {
        "indice_tab": 1,
        "titulo": "2. Historial de Horarios (>= 1 Año)",
        "tablas": "horario, empleado, departamento, turno, salario_historico, contabilizacion_rotacion",
        "objetos_sql": "Vista v_historial_horarios (exclusiva >= 1 año) | Triggers trg_asignar_id_horario_fecha y trg_historial_cambio_horario | SP sp_mantenimiento_anual_y_rotacion | Evento evt_mantenimiento_diario_sistema (01:00) | Índice idx_horario_retencion_anual",
        "explicacion": (
            "ARQUITECTURA: Los cuadrantes del año en curso permanecen activos (en_historial = FALSE) y al cumplir 1 año pasan automáticamente al historial. "
            "Python solo consulta la vista y permite invocar el mantenimiento diario."
        ),
        "codigo_sql": (
            "SELECT * FROM v_historial_horarios ORDER BY fecha DESC, id_empleado ASC;\n"
            "CALL sp_mantenimiento_anual_y_rotacion();"
        ),
        "acciones": [
            {
                "nombre": "1) Consultar horarios archivados (>= 1 año atrás)",
                "tipo_crud": "READ (SELECT Vista)",
                "rol_python": "Filtra visualmente el DataFrame recibido de la vista 'v_historial_horarios' (que solo contiene registros de >= 1 año) sin modificar datos.",
                "rol_mysql": "La vista 'v_historial_horarios' filtra WHERE h.en_historial = TRUE apoyándose en el índice compuesto 'idx_horario_retencion_anual (en_historial, fecha)'.",
                "codigo_python": "df = self.gestor.obtener_historial_horarios(solo_historial=True)",
                "codigo_sql": (
                    "SELECT * FROM v_historial_horarios\n"
                    " ORDER BY fecha DESC, id_empleado ASC;"
                ),
            },
            {
                "nombre": "2) Botón 'Archivar > 1 Año (+3% Salario y Ciclos)'",
                "tipo_crud": "CALL SP (Evento diario 01:00)",
                "rol_python": "Invoca manualmente el mismo procedimiento que MySQL ejecuta cada madrugada a la 01:00:00 mediante 'evt_mantenimiento_diario_sistema'.",
                "rol_mysql": "'sp_mantenimiento_anual_y_rotacion' ejecuta en una transacción ACID: (1) subida +3% anual en 'salario_historico', (2) reinicio de ciclos completados en 'contabilizacion_rotacion' y (3) UPDATE horario SET en_historial = TRUE WHERE fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR).",
                "codigo_python": "self.gestor.archivar_horarios_antiguos()",
                "codigo_sql": (
                    "CALL sp_mantenimiento_anual_y_rotacion();"
                ),
            },
        ],
    },
    {
        "indice_tab": 2,
        "titulo": "3. Empleados / Bajas / Traslados e Histórico Laboral",
        "tablas": "empleado, usuario_sesion, contrato_empresa, empresa, salario_historico, permiso_departamento, horario",
        "objetos_sql": "SPs sp_crear_empleado_completo, sp_gestionar_baja_o_traslado y sp_gestionar_cuenta_usuario | Triggers trg_crear_usuario_sesion_empleado y trg_sincronizar_puestos_rotacion | Vistas v_usuario_mi_ficha y v_historico_trabajadores",
        "explicacion": (
            "ARQUITECTURA: Permite a RR.HH. y encargados gestionar altas, ediciones (ID ineditable), bajas, traslados entre sucursales y cuentas de acceso. "
            "La búsqueda filtra por ID, Nombre o DNI (nunca por vivienda) y todas las consecuencias sobre matriz, horario futuro e histórico las resuelve MySQL."
        ),
        "codigo_sql": (
            "SELECT * FROM v_usuario_mi_ficha ORDER BY id_empleado ASC;\n"
            "SELECT * FROM v_historico_trabajadores;\n"
            "CALL sp_gestionar_baja_o_traslado(15, 'TRASLADO_SUCURSAL', 2);"
        ),
        "acciones": [
            {
                "nombre": "1) Listar Plantilla Actual e Histórico de Trabajadores",
                "tipo_crud": "READ (2 Vistas SQL)",
                "rol_python": "Rellena las dos subpestañas (Plantilla Actual e Histórico de Trabajadores) con SELECT directos; el buscador excluye la columna 'vivienda'.",
                "rol_mysql": "'v_usuario_mi_ficha' calcula 'años_antiguedad', tarifa y estado de sesión sin exponer hashes; 'v_historico_trabajadores' muestra todos los contratos cerrados (BAJAS, DESPIDOS, TRASLADOS) y activos.",
                "codigo_python": "df_act = self.gestor.obtener_ficha_empleados()\ndf_hist = self.gestor.obtener_historico_trabajadores()",
                "codigo_sql": (
                    "SELECT * FROM v_usuario_mi_ficha ORDER BY id_empleado ASC;\n"
                    "SELECT * FROM v_historico_trabajadores;"
                ),
            },
            {
                "nombre": "2) Botón 'Añadir Nuevo Empleado (Alta)'",
                "tipo_crud": "CREATE (CALL SP Atómico)",
                "rol_python": "Recoge DNI, nombre, vivienda, fecha, sucursal, tarifa y usuario/clave inicial y llama a 'sp_crear_empleado_completo'.",
                "rol_mysql": "En una sola transacción ACID inserta en 'empleado' (disparando 'trg_crear_usuario_sesion_empleado' para generar salt + SHA-256), crea contrato ACTIVO, tramo salarial (>=10 EUR), inicializa su matriz y personaliza su cuenta en 'usuario_sesion'.",
                "codigo_python": "nuevo_id = self.gestor.crear_empleado(dni, nombre, vivienda, fecha, id_suc, precio, usr, pwd)",
                "codigo_sql": (
                    "CALL sp_crear_empleado_completo(%s, %s, %s, %s, %s, %s, %s, %s);"
                ),
            },
            {
                "nombre": "3) Botón 'Guardar Cambios (sin tocar ID)'",
                "tipo_crud": "UPDATE (ID bloqueado)",
                "rol_python": "El campo ID está deshabilitado (state='disabled'). Envía UPDATE parametrizado sobre 'empleado' y tramo vigente de 'salario_historico'.",
                "rol_mysql": "Valida UNIQUE(dni), CHECK(precio_hora >= 10.00) y mantiene intacta la clave primaria 'id_empleado' y todas sus claves foráneas.",
                "codigo_python": "self.gestor.actualizar_datos_empleado(id_emp, dni, nombre, vivienda, fecha, precio)",
                "codigo_sql": (
                    "UPDATE empleado SET dni=%s, nombre_completo=%s, vivienda=%s, fecha_registro=%s WHERE id_empleado=%s;\n"
                    "UPDATE salario_historico SET precio_hora=%s WHERE id_empleado=%s AND fecha_fin IS NULL;"
                ),
            },
            {
                "nombre": "4) Botones 'Trasladar de Sucursal' y 'Dar de Baja / Despido'",
                "tipo_crud": "CALL SP (Cascada lógica SQL)",
                "rol_python": "Envía id_empleado, acción y sucursal destino al SP y refresca en pantalla empleados, histórico, matriz y calendario.",
                "rol_mysql": "'sp_gestionar_baja_o_traslado' cierra el contrato en 'contrato_empresa' (pasa a 'v_historico_trabajadores'), desactiva 'permiso_departamento' en origen (sale de 'v_matriz_puestos_plano'), abre contrato y matriz en destino si es traslado o desactiva 'usuario_sesion' si es baja, y recorre turnos futuros (>= hoy) eliminando/marcando AUSENTE y recolocando si una sección queda a 0.",
                "codigo_python": "self.gestor.gestionar_baja_o_traslado(id_emp, 'TRASLADO_SUCURSAL', id_nueva_suc)",
                "codigo_sql": (
                    "CALL sp_gestionar_baja_o_traslado(%s, %s, %s);"
                ),
            },
            {
                "nombre": "5) Botón 'Actualizar Clave / Desbloquear Acceso'",
                "tipo_crud": "CALL SP Seguridad",
                "rol_python": "Envía la nueva contraseña (en tránsito seguro) al SP sin generar hashes ni leer salts en Python.",
                "rol_mysql": "'sp_gestionar_cuenta_usuario' (SQL SECURITY DEFINER) rota el salt con RANDOM_BYTES(16), calcula SHA2(CONCAT(salt, pwd), 256), reinicia intentos_fallidos = 0 y desbloquea la cuenta.",
                "codigo_python": "self.gestor.gestionar_cuenta_usuario(id_emp, nueva_pwd, desbloquear=True, activo=True)",
                "codigo_sql": (
                    "CALL sp_gestionar_cuenta_usuario(%s, %s, 1, 1);"
                ),
            },
        ],
    },
    {
        "indice_tab": 3,
        "titulo": "4. Matriz de Colores SI/NO (9 Puestos de Fábrica)",
        "tablas": "permiso_departamento, empleado, contrato_empresa, departamento, contabilizacion_rotacion",
        "objetos_sql": "Vista v_matriz_puestos_plano (solo activos Sucursal 1) | Triggers trg_sincronizar_puestos_rotacion (INSERT) y trg_sincronizar_puestos_rotacion_upd (UPDATE) | Función fn_obtener_depto_rotacion",
        "explicacion": (
            "ARQUITECTURA: Herramienta visual para que los encargados de zona y RR.HH. habiliten o retiren formación PRL por sección. "
            "Cada clic solo hace un UPSERT CRUD y MySQL sincroniza la tabla de rotación automáticamente."
        ),
        "codigo_sql": (
            "SELECT * FROM v_matriz_puestos_plano ORDER BY id_empleado ASC;\n"
            "INSERT INTO permiso_departamento (id_empleado, id_departamento, puede_trabajar) VALUES (%s, %s, %s) ON DUPLICATE KEY UPDATE puede_trabajar = VALUES(puede_trabajar);"
        ),
        "acciones": [
            {
                "nombre": "1) Pintar cuadrícula verde (SI) / rojo (NO) solo de activos",
                "tipo_crud": "READ (SELECT Vista)",
                "rol_python": "Lee 'v_matriz_puestos_plano' y dibuja botones verdes (SI) y rojos (NO) con el total y % de polivalencia ya calculados en MySQL.",
                "rol_mysql": "La vista pivota las 9 secciones con CASE/MAX y filtra mediante EXISTS a empleados con contrato ACTIVO en Sucursal 1 (bajas y traslados salen automáticamente).",
                "codigo_python": "df_m = self.gestor.obtener_matriz_puestos_plano()",
                "codigo_sql": (
                    "SELECT * FROM v_matriz_puestos_plano ORDER BY id_empleado ASC;"
                ),
            },
            {
                "nombre": "2) Clic en cualquier celda SI/NO (Cambiar permiso PRL)",
                "tipo_crud": "UPSERT (INSERT/UPDATE)",
                "rol_python": "Envía únicamente (id_empleado, id_departamento, 1/0) a 'permiso_departamento' y repinta la cuadrícula.",
                "rol_mysql": "Al activar un puesto (puede_trabajar = TRUE), los triggers 'trg_sincronizar_puestos_rotacion' y 'trg_sincronizar_puestos_rotacion_upd' ejecutan INSERT IGNORE en 'contabilizacion_rotacion' para incluirlo al instante en la rotación justa.",
                "codigo_python": "self.gestor.actualizar_permiso_matriz(id_emp, id_sec, nuevo_estado)",
                "codigo_sql": (
                    "INSERT INTO permiso_departamento (id_empleado, id_departamento, puede_trabajar)\n"
                    "VALUES (%s, %s, %s)\n"
                    "ON DUPLICATE KEY UPDATE puede_trabajar = VALUES(puede_trabajar);"
                ),
            },
        ],
    },
    {
        "indice_tab": 4,
        "titulo": "5. Accesos y Autorizaciones (3 Subpestañas + Admin Total)",
        "tablas": "acceso_zona, excepcion_acceso, zona, departamento, empleado, usuario_sesion, horario, turno",
        "objetos_sql": "Vista v_usuario_mis_accesos | Trigger trg_validar_acceso_zona (ZONA_COMUN, ACCESO_ADMIN, SEGUN_HORARIO, EXCEPCION_AUTORIZADA, FUERA_DE_HORARIO) | Triggers trg_validar_excepcion_jefe y _upd | UDF fn_porcentaje_accesos_permitidos",
        "explicacion": (
            "ARQUITECTURA: Organizada en 3 subpestañas para encargados de zona y RR.HH.: (5.1) crear/editar autorizaciones con explicación guardada, "
            "(5.2) simulador RFID con Admin Acceso Total (ID 24 RR.HH.) y (5.3) auditoría filtrable. MySQL dicta CORRECTO/INCORRECTO en BEFORE INSERT."
        ),
        "codigo_sql": (
            "INSERT INTO acceso_zona (id_empleado, id_zona, fecha_hora) VALUES (24, 5, '2026-10-05 08:15:00');\n"
            "SELECT * FROM v_usuario_mis_accesos ORDER BY fecha_hora DESC, id_acceso DESC;"
        ),
        "acciones": [
            {
                "nombre": "1) Subpestaña 5.1: Crear autorización con explicación (RR.HH. / Encargado)",
                "tipo_crud": "CREATE (INSERT excepcion_acceso)",
                "rol_python": "Recoge empleado, sala, autorizador (RR.HH. ID 24 o encargado), fecha y motivo, y ejecuta INSERT parametrizado.",
                "rol_mysql": "'trg_validar_excepcion_jefe' (BEFORE INSERT) impide autoautorización (id_empleado <> autorizado_por) y rechaza explicaciones vacías evitando el Error 3823 de FK en MySQL 8.4.",
                "codigo_python": "self.gestor.autorizar_excepcion_sala(id_emp, id_z, id_jefe, fecha, explicacion)",
                "codigo_sql": (
                    "INSERT INTO excepcion_acceso (id_empleado, id_zona, tipo, autorizado_por, fecha_validez)\n"
                    "VALUES (%s, %s, %s, %s, %s);"
                ),
            },
            {
                "nombre": "2) Subpestaña 5.1: Editar autorización existente (ID bloqueado)",
                "tipo_crud": "UPDATE (excepcion_acceso)",
                "rol_python": "Al hacer clic en una autorización carga todos los campos salvo id_excepcion (disabled) y envía UPDATE completo.",
                "rol_mysql": "'trg_validar_excepcion_jefe_upd' (BEFORE UPDATE) vuelve a exigir id_empleado <> autorizado_por y explicación obligatoria antes de grabar.",
                "codigo_python": "self.gestor.actualizar_excepcion_sala(id_exc, id_emp, id_z, id_jefe, fecha, explicacion)",
                "codigo_sql": (
                    "UPDATE excepcion_acceso\n"
                    "   SET id_empleado=%s, id_zona=%s, autorizado_por=%s, fecha_validez=%s, tipo=%s\n"
                    " WHERE id_excepcion=%s;"
                ),
            },
            {
                "nombre": "3) Subpestaña 5.2: Simulador Puerta RFID (Empleado o Admin Total)",
                "tipo_crud": "CREATE (INSERT acceso_zona + Trigger)",
                "rol_python": "Python SOLO inserta (id_empleado, id_zona, fecha_hora) y lee el veredicto que devolvió MySQL. Nunca decide si abre o no.",
                "rol_mysql": "'trg_validar_acceso_zona' (BEFORE INSERT) evalúa 5 reglas en orden: (1) ZONA_COMUN -> CORRECTO, (2) usuario_sesion.rol_app='ADMIN' activo (ID 24 RR.HH.) -> ACCESO_ADMIN (CORRECTO en TODAS las salas), (3) SEGUN_HORARIO, (4) EXCEPCION_AUTORIZADA y (5) FUERA_DE_HORARIO -> INCORRECTO.",
                "codigo_python": "df_res = self.gestor.registrar_entrada_sala(id_emp, id_zona, fecha_hora)",
                "codigo_sql": (
                    "INSERT INTO acceso_zona (id_empleado, id_zona, fecha_hora) VALUES (%s, %s, %s);\n"
                    "-- El trigger BEFORE INSERT fija permitido, validacion_horario, origen e id_excepcion."
                ),
            },
            {
                "nombre": "4) Subpestaña 5.3: Auditoría filtrable por Origen",
                "tipo_crud": "READ (SELECT Vista)",
                "rol_python": "Consulta 'v_usuario_mis_accesos' y permite filtrar por ACCESO_ADMIN, ZONA_COMUN, SEGUN_HORARIO, EXCEPCION_AUTORIZADA o FUERA_DE_HORARIO.",
                "rol_mysql": "La vista enlaza acceso_zona + empleado + zona + departamento + excepcion_acceso + jefe autorizador para mostrar en una fila quién entró, por qué y con qué explicación.",
                "codigo_python": "df = self.gestor.auditar_accesos_salas()",
                "codigo_sql": (
                    "SELECT * FROM v_usuario_mis_accesos\n"
                    " ORDER BY fecha_hora DESC, id_acceso DESC;"
                ),
            },
        ],
    },
    {
        "indice_tab": 5,
        "titulo": "6. Fichajes y Sueldo Mensual (Selector de Mes)",
        "tablas": "fichaje, empleado, empresa, horario, salario_historico, ausencia, nomina",
        "objetos_sql": "Vistas v_usuario_mis_fichajes y v_resumen_sueldo_mensual | Triggers trg_asignar_id_fichaje_fecha y trg_salida_fichaje_y_nomina | UDF fn_horas_trabajadas(id_fichaje, id_empleado) | SPs sp_registrar_o_actualizar_fichaje y sp_calcular_nomina_mensual",
        "explicacion": (
            "ARQUITECTURA: Todos los fichajes de una misma jornada comparten id_fichaje = YYYYMMDD (PK compuesta con id_empleado). "
            "El cálculo de horas, minutos extra (+25%) y nómina mensual se ejecuta íntegramente en MySQL."
        ),
        "codigo_sql": (
            "SELECT * FROM v_resumen_sueldo_mensual WHERE id_empresa = 1 AND anio = 2026 AND mes = 10;\n"
            "CALL sp_calcular_nomina_mensual(1, 2026, 10);"
        ),
        "acciones": [
            {
                "nombre": "1) Cambiar Sucursal / Año / Mes (Desplegable Sueldos)",
                "tipo_crud": "READ (2 Vistas SQL)",
                "rol_python": "Consulta las vistas filtradas por sucursal, año y mes seleccionado y pinta el detalle de fichajes y el resumen salarial.",
                "rol_mysql": "'v_usuario_mis_fichajes' usa 'fn_horas_trabajadas(id_fichaje, id_empleado)' y 'salario_historico' vigente; 'v_resumen_sueldo_mensual' agrega horas, minutos extra e importe bruto por mes.",
                "codigo_python": "df_f = self.gestor.obtener_fichajes_detallados(suc, anio, mes)\ndf_r = self.gestor.resumen_sueldo_por_horas(suc, anio, mes)",
                "codigo_sql": (
                    "SELECT * FROM v_usuario_mis_fichajes WHERE id_empresa=%s AND YEAR(hora_entrada)=%s AND MONTH(hora_entrada)=%s;\n"
                    "SELECT * FROM v_resumen_sueldo_mensual WHERE id_empresa=%s AND anio=%s AND mes=%s;"
                ),
            },
            {
                "nombre": "2) Botón 'Guardar Fichaje y Recalcular Sueldo'",
                "tipo_crud": "CREATE/UPDATE (CALL SP Atómico)",
                "rol_python": "Envía empleado, sucursal, hora_entrada y hora_salida al procedimiento almacenado sin calcular horas extra en Python.",
                "rol_mysql": "'sp_registrar_o_actualizar_fichaje' inserta/actualiza 'fichaje' (los triggers fijan id_fichaje=YYYYMMDD, enlazan FK compuesta a horario y calculan minutos_extra > 480) y llama automáticamente a 'sp_calcular_nomina_mensual'.",
                "codigo_python": "self.gestor.registrar_fichaje_y_recalcular(id_emp, id_suc, entrada, salida, id_fichaje)",
                "codigo_sql": (
                    "CALL sp_registrar_o_actualizar_fichaje(%s, %s, %s, %s, %s);"
                ),
            },
            {
                "nombre": "3) Botón 'Recalcular Sueldo Total por Horas Fichadas'",
                "tipo_crud": "CALL SP (Liquidación ACID)",
                "rol_python": "Lanza el recálculo mensual completo en MySQL y refresca la tabla inferior.",
                "rol_mysql": "'sp_calcular_nomina_mensual' suma horas fichadas * precio_hora + recargo 25% de minutos_extra + bajas ponderadas por porcentaje_cobro (75%/100%/0%) y actualiza 'nomina' con ON DUPLICATE KEY UPDATE.",
                "codigo_python": "self.gestor.calcular_nominas_mes(id_suc, anio, mes)",
                "codigo_sql": (
                    "CALL sp_calcular_nomina_mensual(%s, %s, %s);"
                ),
            },
        ],
    },
    {
        "indice_tab": 6,
        "titulo": "7. Editor Visual de Tablas SQL (ID Ineditable) y Consola",
        "tablas": "Las 17 tablas físicas de sistema_horarios_pro + las 12 Vistas + information_schema",
        "objetos_sql": "12 Triggers activos | Diccionario (info_tablas, registros_tablas, estructura_bbdd) | 12 Vistas | Roles DCL 'administrador' y 'usuario' de mínimo privilegio",
        "explicacion": (
            "ARQUITECTURA: Editor CRUD visual genérico sobre el diccionario vivo de MySQL (information_schema + SHOW COLUMNS) con bloqueo estricto de PKs "
            "y consola SQL directa para demostrar consultas analíticas y auditoría en vivo."
        ),
        "codigo_sql": (
            "SELECT * FROM registros_tablas;\n"
            "SELECT * FROM estructura_bbdd;"
        ),
        "acciones": [
            {
                "nombre": "1) Descubrir Tablas Base (17), Vistas (12) y columnas",
                "tipo_crud": "READ (Diccionario MySQL)",
                "rol_python": "Lee dinámicamente los objetos del esquema y sus tipos (PK, ENUM, BOOL, NULL, REQ) para generar la ficha visual sin hardcodear columnas.",
                "rol_mysql": "Consulta 'information_schema.TABLES' y 'SHOW COLUMNS FROM tabla', validando el nombre contra inyección SQL.",
                "codigo_python": "df_objs = self.gestor.listar_tablas_y_vistas()\ndf_cols = self.gestor.obtener_columnas_tabla(nombre)",
                "codigo_sql": (
                    "SELECT TABLE_NAME AS nombre, TABLE_TYPE AS tipo FROM information_schema.TABLES WHERE TABLE_SCHEMA = 'sistema_horarios_pro';\n"
                    "SHOW COLUMNS FROM `empleado`;"
                ),
            },
            {
                "nombre": "2) Botones 'Guardar Cambios (UPDATE)', 'Insertar (INSERT)' y 'Eliminar (DELETE)'",
                "tipo_crud": "CRUD Parametrizado (%s)",
                "rol_python": "Mantiene todos los campos ID/PK deshabilitados (state='disabled') en edición y auto_increment en alta, y construye sentencias parametrizadas mostrando la consulta real en la barra inferior.",
                "rol_mysql": "MySQL aplica automáticamente todas las restricciones InnoDB (FKs, UNIQUE, CHECK) y los 12 triggers aunque el cambio se haga desde el editor genérico.",
                "codigo_python": "self.gestor.actualizar_fila_completa_por_pk(tabla, pk_pares, cambios)",
                "codigo_sql": (
                    "UPDATE `tabla` SET `columna` = %s WHERE `id_pk` = %s;\n"
                    "INSERT INTO `tabla` (`col1`, `col2`) VALUES (%s, %s);\n"
                    "DELETE FROM `tabla` WHERE `id_pk` = %s;"
                ),
            },
            {
                "nombre": "3) Consola SQL Libre y Plantillas de Auditoría",
                "tipo_crud": "SQL Directo (Admin)",
                "rol_python": "Envía la sentencia escrita directamente al servidor MySQL y presenta el resultado tabular en pantalla.",
                "rol_mysql": "Permite demostrar en directo las 12 vistas, las 10 consultas analíticas con CTE/Window Functions y los permisos DCL.",
                "codigo_python": "df = self.gestor.consultar_df(consulta)",
                "codigo_sql": (
                    "SELECT * FROM registros_tablas;\n"
                    "SELECT * FROM v_huecos_sin_cubrir;\n"
                    "SELECT * FROM v_historico_trabajadores;"
                ),
            },
        ],
    },
    {
        "indice_tab": 7,
        "titulo": "8. Portal Personal de Usuario (Login Anti-SQLi + 3 Vistas Privadas)",
        "tablas": "usuario_sesion (acceso solo vía SP), empleado, horario, fichaje, acceso_zona, permiso_departamento",
        "objetos_sql": "SP sp_verificar_login_usuario (SQL SECURITY DEFINER) | Vistas privadas v_usuario_mi_ficha, v_usuario_mi_horario, v_usuario_mis_fichajes, v_usuario_mis_accesos y v_matriz_puestos_plano | Rol DCL 'usuario' sin SELECT en usuario_sesion",
        "explicacion": (
            "ARQUITECTURA: Aislamiento estricto por trabajador. El empleado solo ve su horario, sus fichajes, sus accesos y su ficha/matriz personal, "
            "nunca puede acceder a pestañas de RR.HH./encargados ni leer hashes de contraseñas."
        ),
        "codigo_sql": (
            "CALL sp_verificar_login_usuario('carlos.mendoza', 'Emp2026!');\n"
            "SELECT * FROM v_usuario_mi_horario WHERE id_empleado = 1;"
        ),
        "acciones": [
            {
                "nombre": "1) Inicio de Sesión verificado en MySQL (Anti-Inyección SQL)",
                "tipo_crud": "CALL SP Seguridad (DEFINER)",
                "rol_python": "Aplica validación léxica preventiva (bloquea comillas, ';', '--', '/*') y llama a 'sp_verificar_login_usuario' con parámetros vinculados (%s).",
                "rol_mysql": "Verifica SHA2(CONCAT(salt, password), 256) = password_hash dentro del servidor, cuenta intentos_fallidos (bloqueo automático al 5º fallo) y actualiza ultimo_acceso. El rol 'usuario' no tiene SELECT sobre 'usuario_sesion'.",
                "codigo_python": "self.gestor.autenticar_usuario_portal(identificador, password)",
                "codigo_sql": (
                    "CALL sp_verificar_login_usuario(%s, %s);"
                ),
            },
            {
                "nombre": "2) Consulta privada de Horario, Fichajes, Accesos y Ficha",
                "tipo_crud": "READ (4 Vistas Privadas)",
                "rol_python": "Fija id_empleado al trabajador autenticado (no seleccionable) y lee sus 4 vistas privadas + su fila de la matriz.",
                "rol_mysql": "Las vistas con SQL SECURITY DEFINER exponen únicamente datos laborales y 'años_antiguedad' protegiendo columnas sensibles y credenciales.",
                "codigo_python": "df_h = self.gestor.obtener_horario_usuario_individual(eid, f_ini, f_fin)",
                "codigo_sql": (
                    "SELECT * FROM v_usuario_mi_ficha WHERE id_empleado = %s;\n"
                    "SELECT * FROM v_usuario_mi_horario WHERE id_empleado = %s AND fecha BETWEEN %s AND %s;\n"
                    "SELECT * FROM v_usuario_mis_fichajes WHERE id_empleado = %s;\n"
                    "SELECT * FROM v_usuario_mis_accesos WHERE id_empleado = %s;"
                ),
            },
        ],
    },
]


# =============================================================================
# CLIENTE MYSQL REAL CON PANDAS Y NUMPY
# =============================================================================
class GestorHorariosSQL(object):
    """Cliente de visualización, edición y análisis con Pandas y NumPy para sistema_horarios_pro."""

    def __init__(self, host="localhost", port=3306, user="root", password="", database="sistema_horarios_pro"):
        self.config = {
            "host": host,
            "port": int(port),
            "user": user,
            "password": password,
            "database": database,
            "charset": "utf8mb4",
            "autocommit": False,
        }
        self.conn = None
        self.es_demo = False
        self.ultimo_error = ""
        self.ultimo_sql_ejecutado = ""
        self.ultimo_resumen_falta = ""

    def _esta_conectado(self):
        if self.conn is None:
            return False
        if hasattr(self.conn, "is_connected"):
            return bool(self.conn.is_connected())
        if hasattr(self.conn, "open"):
            return bool(self.conn.open)
        return True

    def _obtener_cursor(self, diccionario=False):
        if CONECTOR_NOMBRE == "mysql-connector-python":
            return self.conn.cursor(dictionary=diccionario)
        if diccionario:
            return self.conn.cursor(pymysql.cursors.DictCursor)
        return self.conn.cursor()

    def conectar(self):
        cargar_conectores_mysql()
        if not MYSQL_DISPONIBLE:
            self.ultimo_error = (
                "No se encontró ningún conector MySQL ('mysql-connector-python' ni 'PyMySQL').\n"
                "Usa el botón 'Instalar Librerías Python' en la ventana de inicio."
            )
            return False
        if not PANDAS_DISPONIBLE or not NUMPY_DISPONIBLE:
            self.ultimo_error = (
                "Falta instalar NumPy y/o Pandas.\n"
                "Usa el botón 'Instalar Librerías Python' en la ventana de inicio."
            )
            return False

        try:
            if CONECTOR_NOMBRE == "mysql-connector-python":
                self.conn = mysql_connector.connect(**self.config)
            else:
                self.conn = pymysql.connect(
                    host=self.config["host"],
                    port=self.config["port"],
                    user=self.config["user"],
                    password=self.config["password"],
                    database=self.config["database"],
                    charset=self.config["charset"],
                    autocommit=self.config["autocommit"],
                )
            if self._esta_conectado():
                self.ultimo_error = ""
                self._sincronizar_esquema_mysql()
                return True
        except MySQLError as err:
            self.ultimo_error = str(err)
        except Exception as exc:
            self.ultimo_error = str(exc)
        return False

    def _ejecutar_ddl_seguro(self, sentencias):
        if not self._esta_conectado():
            return
        cursor = self._obtener_cursor(diccionario=False)
        try:
            for stmt in sentencias:
                cursor.execute(stmt)
                try:
                    while cursor.nextset():
                        pass
                except Exception:
                    pass
            self.conn.commit()
        except Exception:
            try:
                self.conn.rollback()
            except Exception:
                pass
            raise
        finally:
            cursor.close()

    def _sincronizar_esquema_mysql(self):
        """Sincroniza de forma idempotente columnas, vistas, triggers y SPs con 03_sistema_horarios_pro.sql."""
        try:
            if self.consultar_df("SHOW TABLES LIKE 'empleado';").empty or self.consultar_df("SHOW TABLES LIKE 'horario';").empty:
                return
            try:
                self._ejecutar_ddl_seguro(["SET SQL_SAFE_UPDATES = 0"])
            except Exception:
                pass
            try:
                self._ejecutar_ddl_seguro(["SET GLOBAL event_scheduler = ON"])
            except Exception:
                pass

            # 1. Asegurar columna empleado.vivienda y direcciones reales de los 23 empleados
            try:
                if self.consultar_df("SHOW COLUMNS FROM empleado LIKE 'vivienda';").empty:
                    self._ejecutar_ddl_seguro([
                        "ALTER TABLE empleado ADD COLUMN vivienda VARCHAR(200) NOT NULL DEFAULT 'C/ Alcala 142, 28009 Madrid' AFTER nombre_completo"
                    ])
                    viviendas_base = [
                        (1,  "C/ Alcala 142, 3º B, 28009 Madrid"),
                        (2,  "Av. de America 48, 5º A, 28028 Madrid"),
                        (3,  "C/ Bravo Murillo 215, 2º C, 28020 Madrid"),
                        (4,  "C/ Arturo Soria 89, 1º D, 28027 Madrid"),
                        (5,  "Paseo de Extremadura 74, 4º A, 28011 Madrid"),
                        (6,  "C/ Lopez de Hoyos 118, 2º B, 28002 Madrid"),
                        (7,  "Av. de la Albufera 62, 6º C, 28038 Madrid"),
                        (8,  "C/ Fuencarral 95, 3º Izq, 28004 Madrid"),
                        (9,  "C/ Doctor Esquerdo 33, 5º D, 28028 Madrid"),
                        (10, "Av. Ciudad de Barcelona 29, 1º A, 28007 Madrid"),
                        (11, "C/ Oca 51, 4º B, 28025 Madrid"),
                        (12, "C/ Marcelo Usera 84, 2º D, 28026 Madrid"),
                        (13, "C/ Atocha 67, 3º C, 28012 Madrid"),
                        (14, "C/ Cartagena 105, 5º B, 28002 Madrid"),
                        (15, "C/ Aragó 280, 3º 1ª, 08007 Barcelona"),
                        (16, "Av. Diagonal 412, 4º 2ª, 08037 Barcelona"),
                        (17, "Gran Via de les Corts 510, 2º, 08015 Barcelona"),
                        (18, "C/ Velazquez 38, 1º B, 28001 Madrid"),
                        (19, "C/ Princesa 72, 6º A, 28008 Madrid"),
                        (20, "C/ Serrano 154, 2º C, 28002 Madrid"),
                        (21, "C/ Goya 81, 4º D, 28001 Madrid"),
                        (22, "Av. Reina Victoria 24, 3º A, 28003 Madrid"),
                        (23, "C/ Embajadores 110, 1º C, 28045 Madrid"),
                    ]
                    cur_v = self._obtener_cursor(diccionario=False)
                    try:
                        for eid, dir_v in viviendas_base:
                            cur_v.execute("UPDATE empleado SET vivienda = %s WHERE id_empleado = %s;", (dir_v, eid))
                        self.conn.commit()
                    finally:
                        cur_v.close()
            except Exception:
                pass

            # 1B. Asegurar ENUM 'ACCESO_ADMIN' en acceso_zona y Administrador RR.HH. (ID 24, Sucursal 16)
            try:
                df_ori = self.consultar_df("SHOW COLUMNS FROM acceso_zona LIKE 'origen';")
                if not df_ori.empty and "acceso_admin" not in str(df_ori.iloc[0]["Type"]).lower():
                    self._ejecutar_ddl_seguro([
                        "ALTER TABLE acceso_zona MODIFY COLUMN origen ENUM('ZONA_COMUN', 'ACCESO_ADMIN', 'SEGUN_HORARIO', 'EXCEPCION_AUTORIZADA', 'FUERA_DE_HORARIO') NOT NULL DEFAULT 'FUERA_DE_HORARIO'"
                    ])
            except Exception:
                pass
            for stmt_1b in [
                "INSERT IGNORE INTO empresa (id_empresa, nombre, cif) VALUES (16, 'Grupo Industrial Iberica - Sede Corporativa Toledo', 'A45016016')",
                "INSERT IGNORE INTO empleado (id_empleado, dni, nombre_completo, vivienda, fecha_registro) VALUES (24, '00000024A', 'Administrador RR.HH. (Dirección)', 'Sede Corporativa - Dpto. Recursos Humanos, Madrid', '2019-01-01')",
                "INSERT INTO contrato_empresa (id_empleado, id_empresa, fecha_alta, fecha_baja, motivo_baja) SELECT 24, 16, '2019-01-01', NULL, 'ACTIVO' FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM contrato_empresa WHERE id_empleado = 24)",
                "INSERT INTO salario_historico (id_empleado, precio_hora, fecha_inicio, fecha_fin) SELECT 24, 22.00, '2025-01-01', NULL FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM salario_historico WHERE id_empleado = 24)",
            ]:
                try:
                    self._ejecutar_ddl_seguro([stmt_1b])
                except Exception:
                    pass

            # 2. Asegurar retención 1 año -> historial y unificación ASIGNADO/RECOLOCADO/AUSENTE en horario
            try:
                if self.consultar_df("SHOW COLUMNS FROM horario LIKE 'en_historial';").empty:
                    self._ejecutar_ddl_seguro([
                        "ALTER TABLE horario ADD COLUMN en_historial BOOLEAN NOT NULL DEFAULT FALSE AFTER estado"
                    ])
                if self.consultar_df("SHOW COLUMNS FROM horario LIKE 'fecha_envio_historial';").empty:
                    self._ejecutar_ddl_seguro([
                        "ALTER TABLE horario ADD COLUMN fecha_envio_historial DATETIME NULL AFTER en_historial"
                    ])
                if self.consultar_df("SHOW INDEX FROM horario WHERE Key_name = 'idx_horario_retencion_anual';").empty:
                    self._ejecutar_ddl_seguro([
                        "CREATE INDEX idx_horario_retencion_anual ON horario (en_historial, fecha)"
                    ])
                df_est = self.consultar_df("SHOW COLUMNS FROM horario LIKE 'estado';")
                if not df_est.empty and "completado" in str(df_est.iloc[0]["Type"]).lower():
                    self._ejecutar_ddl_seguro([
                        "UPDATE horario SET estado = 'ASIGNADO' WHERE estado = 'COMPLETADO'",
                        "ALTER TABLE horario MODIFY COLUMN estado ENUM('ASIGNADO', 'AUSENTE', 'RECOLOCADO') NOT NULL DEFAULT 'ASIGNADO'",
                    ])
                # 2B. Migración idempotente de PK compuesta (id_horario, id_empleado) en horario y FK compuesta en fichaje
                df_pk_h = self.consultar_df("SHOW KEYS FROM horario WHERE Key_name = 'PRIMARY';")
                if len(df_pk_h) == 1:
                    df_fk_f = self.consultar_df(
                        """
                        SELECT DISTINCT CONSTRAINT_NAME
                          FROM information_schema.KEY_COLUMN_USAGE
                         WHERE TABLE_SCHEMA = %s
                           AND TABLE_NAME = 'fichaje'
                           AND REFERENCED_TABLE_NAME = 'horario';
                        """,
                        (self.config["database"],),
                    )
                    stmts_pk = ["SET FOREIGN_KEY_CHECKS = 0"]
                    if not df_fk_f.empty:
                        for _, rf in df_fk_f.iterrows():
                            fk_n = _validar_identificador_sql(str(rf["CONSTRAINT_NAME"]))
                            stmts_pk.append("ALTER TABLE fichaje DROP FOREIGN KEY `{0}`".format(fk_n))
                    stmts_pk.extend([
                        "ALTER TABLE horario MODIFY COLUMN id_horario INT NOT NULL DEFAULT 0",
                        "ALTER TABLE horario DROP PRIMARY KEY, ADD PRIMARY KEY (id_horario, id_empleado)",
                        "UPDATE horario SET id_horario = CAST(DATE_FORMAT(fecha, '%Y%m%d') AS UNSIGNED)",
                        "UPDATE fichaje f LEFT JOIN horario h ON h.id_empleado = f.id_empleado AND h.fecha = DATE(f.hora_entrada) SET f.id_horario = h.id_horario",
                    ])
                    if self.consultar_df("SHOW INDEX FROM fichaje WHERE Key_name = 'idx_fichaje_horario_emp';").empty:
                        stmts_pk.append("ALTER TABLE fichaje ADD INDEX idx_fichaje_horario_emp (id_horario, id_empleado)")
                    stmts_pk.extend([
                        "ALTER TABLE fichaje ADD CONSTRAINT fk_fichaje_horario FOREIGN KEY (id_horario, id_empleado) REFERENCES horario(id_horario, id_empleado) ON UPDATE CASCADE ON DELETE RESTRICT",
                        "SET FOREIGN_KEY_CHECKS = 1",
                    ])
                    self._ejecutar_ddl_seguro(stmts_pk)
                # 2C. Migración idempotente de PK compuesta (id_fichaje, id_empleado) en fichaje (mismo id YYYYMMDD por día)
                df_pk_f = self.consultar_df("SHOW KEYS FROM fichaje WHERE Key_name = 'PRIMARY';")
                if len(df_pk_f) == 1:
                    self._ejecutar_ddl_seguro([
                        "DELETE f1 FROM fichaje f1 INNER JOIN fichaje f2 ON f1.id_empleado = f2.id_empleado AND DATE(f1.hora_entrada) = DATE(f2.hora_entrada) AND f1.id_fichaje < f2.id_fichaje",
                        "SET FOREIGN_KEY_CHECKS = 0",
                        "ALTER TABLE fichaje MODIFY COLUMN id_fichaje INT NOT NULL DEFAULT 0",
                        "ALTER TABLE fichaje DROP PRIMARY KEY, ADD PRIMARY KEY (id_fichaje, id_empleado)",
                        "UPDATE fichaje SET id_fichaje = CAST(DATE_FORMAT(DATE(hora_entrada), '%Y%m%d') AS UNSIGNED) WHERE id_fichaje <> CAST(DATE_FORMAT(DATE(hora_entrada), '%Y%m%d') AS UNSIGNED)",
                        "SET FOREIGN_KEY_CHECKS = 1",
                    ])
                else:
                    df_bad_f = self.consultar_df(
                        "SELECT COUNT(*) AS c FROM fichaje WHERE id_fichaje <> (YEAR(hora_entrada) * 10000 + MONTH(hora_entrada) * 100 + DAY(hora_entrada));"
                    )
                    if not df_bad_f.empty and int(df_bad_f.iloc[0]["c"]) > 0:
                        self._ejecutar_ddl_seguro([
                            "DELETE f1 FROM fichaje f1 INNER JOIN fichaje f2 ON f1.id_empleado = f2.id_empleado AND DATE(f1.hora_entrada) = DATE(f2.hora_entrada) AND f1.id_fichaje < f2.id_fichaje",
                            "UPDATE fichaje SET id_fichaje = CAST(DATE_FORMAT(DATE(hora_entrada), '%Y%m%d') AS UNSIGNED) WHERE id_fichaje <> CAST(DATE_FORMAT(DATE(hora_entrada), '%Y%m%d') AS UNSIGNED)",
                        ])
            except Exception:
                try:
                    self._ejecutar_ddl_seguro(["SET FOREIGN_KEY_CHECKS = 1"])
                except Exception:
                    pass

            # 3. Triggers de id_horario por día + archivado >= 1 año, UDF fn_horas_trabajadas(2 args) y cierre Septiembre 2026 / muestra 2025-10-15
            try:
                self._ejecutar_ddl_seguro([
                    "DROP TRIGGER IF EXISTS trg_asignar_id_horario_fecha",
                    """
                    CREATE TRIGGER trg_asignar_id_horario_fecha
                    BEFORE INSERT ON horario
                    FOR EACH ROW
                    BEGIN
                        SET NEW.id_horario = CAST(DATE_FORMAT(NEW.fecha, '%Y%m%d') AS UNSIGNED);
                        IF NEW.fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) THEN
                            SET NEW.en_historial = TRUE;
                            SET NEW.fecha_envio_historial = COALESCE(NEW.fecha_envio_historial, NOW());
                        END IF;
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_historial_cambio_horario",
                    """
                    CREATE TRIGGER trg_historial_cambio_horario
                    BEFORE UPDATE ON horario
                    FOR EACH ROW
                    BEGIN
                        IF OLD.fecha <> NEW.fecha THEN
                            SET NEW.id_horario = CAST(DATE_FORMAT(NEW.fecha, '%Y%m%d') AS UNSIGNED);
                            IF NEW.fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) THEN
                                SET NEW.en_historial = TRUE;
                                SET NEW.fecha_envio_historial = COALESCE(NEW.fecha_envio_historial, NOW());
                            ELSE
                                SET NEW.en_historial = FALSE;
                                SET NEW.fecha_envio_historial = NULL;
                            END IF;
                        ELSEIF NEW.fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) AND NEW.en_historial = FALSE THEN
                            SET NEW.en_historial = TRUE;
                            SET NEW.fecha_envio_historial = COALESCE(NEW.fecha_envio_historial, NOW());
                        END IF;
                        IF OLD.id_departamento <> NEW.id_departamento THEN
                            SET NEW.id_departamento_anterior = OLD.id_departamento;
                        END IF;
                    END
                    """,
                    "DROP FUNCTION IF EXISTS fn_horas_trabajadas",
                    """
                    CREATE FUNCTION fn_horas_trabajadas(p_id_fichaje INT, p_id_empleado INT)
                    RETURNS DECIMAL(8,2)
                    READS SQL DATA
                    DETERMINISTIC
                    BEGIN
                        DECLARE v_entrada DATETIME;
                        DECLARE v_salida DATETIME;
                        DECLARE v_minutos INT DEFAULT 0;
                        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_entrada = NULL;

                        SELECT hora_entrada, hora_salida
                          INTO v_entrada, v_salida
                          FROM fichaje
                         WHERE id_fichaje = p_id_fichaje
                           AND id_empleado = p_id_empleado
                         LIMIT 1;

                        IF v_entrada IS NULL OR v_salida IS NULL THEN
                            RETURN 0.00;
                        END IF;

                        SET v_minutos = TIMESTAMPDIFF(MINUTE, v_entrada, v_salida);
                        IF v_minutos < 0 THEN
                            RETURN 0.00;
                        END IF;

                        RETURN ROUND(v_minutos / 60.0, 2);
                    END
                    """,
                    "DELETE FROM horario WHERE WEEKDAY(fecha) >= 5",
                    """
                    INSERT IGNORE INTO horario (id_horario, id_empleado, id_departamento, id_departamento_anterior, id_turno, fecha, estado) VALUES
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
                    (20260930, 15, 1, NULL, 2, '2026-09-30', 'ASIGNADO'),
                    (20260930, 16, 3, NULL, 2, '2026-09-30', 'ASIGNADO'),
                    (20260930, 17, 5, NULL, 2, '2026-09-30', 'ASIGNADO'),
                    (20260930, 18, 7, NULL, 2, '2026-09-30', 'ASIGNADO'),
                    (20260930, 19, 9, NULL, 2, '2026-09-30', 'ASIGNADO'),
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
                    (20251015, 19, 9, NULL, 2, '2025-10-15', 'ASIGNADO')
                    """,
                    """
                    UPDATE horario
                       SET en_historial = TRUE,
                           fecha_envio_historial = COALESCE(fecha_envio_historial, NOW())
                     WHERE en_historial = FALSE
                       AND fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
                    """,
                ])
            except Exception:
                pass

            # 3B. Asegurar tabla 17 usuario_sesion (autenticación segura SHA-256 + salt) y sus cuentas base
            try:
                self._ejecutar_ddl_seguro([
                    """
                    CREATE TABLE IF NOT EXISTS usuario_sesion (
                        id_usuario_sesion INT AUTO_INCREMENT PRIMARY KEY,
                        id_empleado INT NOT NULL,
                        username VARCHAR(60) NOT NULL,
                        password_hash CHAR(64) NOT NULL,
                        salt CHAR(32) NOT NULL,
                        rol_app ENUM('USUARIO', 'ADMIN') NOT NULL DEFAULT 'USUARIO',
                        activo BOOLEAN NOT NULL DEFAULT TRUE,
                        intentos_fallidos TINYINT UNSIGNED NOT NULL DEFAULT 0,
                        bloqueado BOOLEAN NOT NULL DEFAULT FALSE,
                        ultimo_acceso DATETIME NULL,
                        fecha_creacion DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        CONSTRAINT uq_usuario_sesion_empleado UNIQUE (id_empleado),
                        CONSTRAINT uq_usuario_sesion_username UNIQUE (username),
                        CONSTRAINT chk_usuario_sesion_intentos CHECK (intentos_fallidos <= 10),
                        CONSTRAINT fk_usuario_sesion_empleado
                            FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
                            ON UPDATE CASCADE ON DELETE CASCADE,
                        INDEX idx_usuario_sesion_login (username, activo, bloqueado)
                    ) ENGINE=InnoDB
                    """
                ])
                cur_us = self._obtener_cursor(diccionario=False)
                try:
                    for eid_u, _, _, usr_u, salt_u, rol_u, act_u in EMPLEADOS_LOGIN_BASE:
                        cur_us.execute(
                            """
                            INSERT IGNORE INTO usuario_sesion (
                                id_empleado, username, password_hash, salt, rol_app, activo, intentos_fallidos, bloqueado
                            ) VALUES (
                                %s, %s, SHA2(CONCAT(%s, 'Emp2026!'), 256), %s, %s, %s, 0, FALSE
                            )
                            """,
                            (eid_u, usr_u, salt_u, salt_u, rol_u, 1 if act_u else 0),
                        )
                    cur_us.execute(
                        """
                        INSERT INTO usuario_sesion (
                            id_empleado, username, password_hash, salt, rol_app, activo, intentos_fallidos, bloqueado
                        ) VALUES (
                            24, 'admin.rrhh', SHA2(CONCAT('9f86d081884c7d659a2feaa0c55ad018', 'Emp2026!'), 256),
                            '9f86d081884c7d659a2feaa0c55ad018', 'ADMIN', TRUE, 0, FALSE
                        )
                        ON DUPLICATE KEY UPDATE
                            rol_app = 'ADMIN',
                            activo = TRUE,
                            bloqueado = FALSE
                        """
                    )
                    self.conn.commit()
                finally:
                    cur_us.close()
            except Exception:
                pass

            # 4. Actualizar las vistas del esquema de forma independiente (para que ningún fallo en una bloquee las demás)
            vistas_ddl = [
                    """
                    CREATE OR REPLACE SQL SECURITY DEFINER VIEW registros_tablas AS
                    SELECT 'empresa'                  AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM empresa
                    UNION ALL
                    SELECT 'departamento'             AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM departamento
                    UNION ALL
                    SELECT 'zona'                     AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM zona
                    UNION ALL
                    SELECT 'turno'                    AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM turno
                    UNION ALL
                    SELECT 'necesidad_turno'          AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM necesidad_turno
                    UNION ALL
                    SELECT 'empleado'                 AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM empleado
                    UNION ALL
                    SELECT 'contrato_empresa'         AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM contrato_empresa
                    UNION ALL
                    SELECT 'ausencia'                 AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM ausencia
                    UNION ALL
                    SELECT 'permiso_departamento'     AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM permiso_departamento
                    UNION ALL
                    SELECT 'contabilizacion_rotacion' AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM contabilizacion_rotacion
                    UNION ALL
                    SELECT 'horario'                  AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM horario
                    UNION ALL
                    SELECT 'fichaje'                  AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM fichaje
                    UNION ALL
                    SELECT 'salario_historico'        AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM salario_historico
                    UNION ALL
                    SELECT 'nomina'                   AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM nomina
                    UNION ALL
                    SELECT 'excepcion_acceso'         AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM excepcion_acceso
                    UNION ALL
                    SELECT 'acceso_zona'              AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM acceso_zona
                    UNION ALL
                    SELECT 'usuario_sesion'           AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM usuario_sesion
                    """,
                    """
                    CREATE OR REPLACE VIEW v_huecos_sin_cubrir AS
                    WITH RECURSIVE calendario_operativo AS (
                        SELECT CAST('2026-10-01' AS DATE) AS fecha
                        UNION ALL
                        SELECT DATE_ADD(fecha, INTERVAL 1 DAY)
                          FROM calendario_operativo
                         WHERE fecha < '2026-10-31'
                    )
                    SELECT
                        cal.fecha,
                        e.nombre AS sucursal,
                        d.id_departamento,
                        d.nombre AS departamento,
                        t.id_turno,
                        t.nombre_turno,
                        nt.empleados_necesarios,
                        COUNT(h.id_empleado) AS empleados_asignados_activos,
                        (nt.empleados_necesarios - COUNT(h.id_empleado)) AS huecos_pendientes
                    FROM calendario_operativo cal
                    CROSS JOIN necesidad_turno nt
                    INNER JOIN departamento d ON nt.id_departamento = d.id_departamento
                    INNER JOIN empresa e      ON d.id_empresa = e.id_empresa
                    INNER JOIN turno t        ON nt.id_turno = t.id_turno
                    LEFT JOIN horario h
                           ON h.id_departamento = nt.id_departamento
                          AND h.id_turno = nt.id_turno
                          AND h.fecha = cal.fecha
                          AND h.estado IN ('ASIGNADO', 'RECOLOCADO')
                    WHERE WEEKDAY(cal.fecha) < 5
                    GROUP BY
                        cal.fecha, e.nombre, d.id_departamento, d.nombre,
                        t.id_turno, t.nombre_turno, nt.empleados_necesarios
                    HAVING COUNT(h.id_empleado) < nt.empleados_necesarios
                    ORDER BY cal.fecha ASC, d.id_departamento ASC, t.id_turno ASC
                    """,
                    """
                    CREATE OR REPLACE VIEW v_matriz_puestos_plano AS
                    SELECT
                        e.id_empleado,
                        e.dni,
                        e.nombre_completo,
                        e.vivienda,
                        MAX(CASE WHEN pd.id_departamento = 1 THEN IF(pd.puede_trabajar, 'SI', 'NO') ELSE 'NO' END) AS sec_1_oficinas,
                        MAX(CASE WHEN pd.id_departamento = 2 THEN IF(pd.puede_trabajar, 'SI', 'NO') ELSE 'NO' END) AS sec_2_produccion,
                        MAX(CASE WHEN pd.id_departamento = 3 THEN IF(pd.puede_trabajar, 'SI', 'NO') ELSE 'NO' END) AS sec_3_maquinaria,
                        MAX(CASE WHEN pd.id_departamento = 4 THEN IF(pd.puede_trabajar, 'SI', 'NO') ELSE 'NO' END) AS sec_4_almacen_materias_primas,
                        MAX(CASE WHEN pd.id_departamento = 5 THEN IF(pd.puede_trabajar, 'SI', 'NO') ELSE 'NO' END) AS sec_5_almacen_prod_terminado,
                        MAX(CASE WHEN pd.id_departamento = 6 THEN IF(pd.puede_trabajar, 'SI', 'NO') ELSE 'NO' END) AS sec_6_mantenimiento,
                        MAX(CASE WHEN pd.id_departamento = 7 THEN IF(pd.puede_trabajar, 'SI', 'NO') ELSE 'NO' END) AS sec_7_laboratorio_calidad,
                        MAX(CASE WHEN pd.id_departamento = 8 THEN IF(pd.puede_trabajar, 'SI', 'NO') ELSE 'NO' END) AS sec_8_residuos,
                        MAX(CASE WHEN pd.id_departamento = 9 THEN IF(pd.puede_trabajar, 'SI', 'NO') ELSE 'NO' END) AS sec_9_sala_calderas,
                        SUM(CASE WHEN pd.id_departamento BETWEEN 1 AND 9 AND pd.puede_trabajar = TRUE THEN 1 ELSE 0 END) AS total_secciones_habilitadas,
                        ROUND((SUM(CASE WHEN pd.id_departamento BETWEEN 1 AND 9 AND pd.puede_trabajar = TRUE THEN 1 ELSE 0 END) / 9.0) * 100.0, 2) AS polivalencia_pct
                    FROM empleado e
                    INNER JOIN permiso_departamento pd ON e.id_empleado = pd.id_empleado
                    WHERE pd.id_departamento BETWEEN 1 AND 9
                      AND EXISTS (
                          SELECT 1
                            FROM contrato_empresa ce
                           WHERE ce.id_empleado = e.id_empleado
                             AND ce.id_empresa = 1
                             AND ce.motivo_baja = 'ACTIVO'
                             AND ce.fecha_baja IS NULL
                      )
                    GROUP BY e.id_empleado, e.dni, e.nombre_completo, e.vivienda
                    ORDER BY e.id_empleado ASC
                    """,
                    """
                    CREATE OR REPLACE VIEW v_historial_horarios AS
                    SELECT
                        h.id_horario,
                        h.fecha,
                        e.id_empleado,
                        e.dni,
                        e.nombre_completo,
                        d_act.nombre AS seccion_asignada_actual,
                        COALESCE(d_ant.nombre, 'SIN CAMBIO (SECCION ORIGINAL)') AS seccion_anterior_recolocacion,
                        t.nombre_turno,
                        t.hora_inicio,
                        t.hora_fin,
                        h.estado,
                        h.en_historial,
                        IF(h.en_historial, 'HISTORIAL (>1 AÑO)', 'ACTIVO (<1 AÑO)') AS ciclo_retencion,
                        h.fecha_envio_historial,
                        h.fecha_asignacion,
                        h.ultima_modificacion
                    FROM horario h
                    INNER JOIN empleado e          ON h.id_empleado = e.id_empleado
                    INNER JOIN departamento d_act  ON h.id_departamento = d_act.id_departamento
                    LEFT JOIN departamento d_ant   ON h.id_departamento_anterior = d_ant.id_departamento
                    INNER JOIN turno t             ON h.id_turno = t.id_turno
                    WHERE h.en_historial = TRUE
                    ORDER BY h.fecha DESC, t.id_turno ASC, e.id_empleado ASC
                    """,
                    """
                    CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_usuario_mi_ficha AS
                    SELECT
                        e.id_empleado,
                        e.dni,
                        e.nombre_completo,
                        e.vivienda,
                        e.fecha_registro,
                        TIMESTAMPDIFF(YEAR, e.fecha_registro, CURDATE()) AS `años_antiguedad`,
                        COALESCE(
                            (SELECT sh.precio_hora
                               FROM salario_historico sh
                              WHERE sh.id_empleado = e.id_empleado
                              ORDER BY (sh.fecha_fin IS NULL) DESC, sh.fecha_inicio DESC
                              LIMIT 1),
                            13.00
                        ) AS precio_hora,
                        COALESCE(
                            (SELECT ce.id_empresa
                               FROM contrato_empresa ce
                              WHERE ce.id_empleado = e.id_empleado
                              ORDER BY (ce.motivo_baja = 'ACTIVO' AND ce.fecha_baja IS NULL) DESC, ce.fecha_alta DESC
                              LIMIT 1),
                            1
                        ) AS id_empresa,
                        COALESCE(
                            (SELECT emp.nombre
                               FROM contrato_empresa ce
                               INNER JOIN empresa emp ON ce.id_empresa = emp.id_empresa
                              WHERE ce.id_empleado = e.id_empleado
                              ORDER BY (ce.motivo_baja = 'ACTIVO' AND ce.fecha_baja IS NULL) DESC, ce.fecha_alta DESC
                              LIMIT 1),
                            'Sin contrato'
                        ) AS sucursal,
                        COALESCE(
                            (SELECT ce.motivo_baja
                               FROM contrato_empresa ce
                              WHERE ce.id_empleado = e.id_empleado
                              ORDER BY (ce.motivo_baja = 'ACTIVO' AND ce.fecha_baja IS NULL) DESC, ce.fecha_alta DESC
                              LIMIT 1),
                            'SIN_CONTRATO'
                        ) AS estado_contrato,
                        COALESCE(us.username, '') AS username,
                        COALESCE(us.rol_app, 'USUARIO') AS rol_app,
                        COALESCE(us.activo, FALSE) AS cuenta_activa,
                        COALESCE(us.bloqueado, FALSE) AS cuenta_bloqueada
                    FROM empleado e
                    LEFT JOIN usuario_sesion us ON us.id_empleado = e.id_empleado
                    ORDER BY e.id_empleado ASC
                    """,
                    """
                    CREATE OR REPLACE VIEW v_usuario_mi_horario AS
                    SELECT
                        h.id_horario,
                        h.id_empleado,
                        e.dni,
                        e.nombre_completo,
                        h.fecha,
                        d_act.nombre AS seccion_asignada_actual,
                        t.nombre_turno,
                        t.hora_inicio,
                        t.hora_fin,
                        h.estado,
                        COALESCE(d_ant.nombre, 'SIN CAMBIO (SECCION ORIGINAL)') AS seccion_anterior_recolocacion,
                        IF(h.en_historial, 'HISTORIAL (>1 AÑO)', 'ACTIVO (<1 AÑO)') AS ciclo_retencion
                    FROM horario h
                    INNER JOIN empleado e          ON h.id_empleado = e.id_empleado
                    INNER JOIN departamento d_act  ON h.id_departamento = d_act.id_departamento
                    LEFT JOIN departamento d_ant   ON h.id_departamento_anterior = d_ant.id_departamento
                    INNER JOIN turno t             ON h.id_turno = t.id_turno
                    ORDER BY h.fecha ASC, t.id_turno ASC
                    """,
                    """
                    CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_usuario_mis_fichajes AS
                    SELECT
                        f.id_fichaje,
                        f.id_empleado,
                        e.dni,
                        e.nombre_completo,
                        f.id_empresa,
                        emp.nombre AS sucursal,
                        f.hora_entrada,
                        f.hora_salida,
                        fn_horas_trabajadas(f.id_fichaje, f.id_empleado) AS horas_fichadas,
                        f.minutos_extra,
                        COALESCE(sh.precio_hora, 13.00) AS precio_hora,
                        ROUND(fn_horas_trabajadas(f.id_fichaje, f.id_empleado) * COALESCE(sh.precio_hora, 13.00), 2) AS sueldo_horas_eur,
                        ROUND((f.minutos_extra / 60.0) * COALESCE(sh.precio_hora, 13.00) * 0.25, 2) AS plus_extra_25_eur,
                        ROUND(
                            (fn_horas_trabajadas(f.id_fichaje, f.id_empleado) * COALESCE(sh.precio_hora, 13.00))
                            + ((f.minutos_extra / 60.0) * COALESCE(sh.precio_hora, 13.00) * 0.25),
                            2
                        ) AS total_fichaje_eur
                    FROM fichaje f
                    INNER JOIN empleado e  ON f.id_empleado = e.id_empleado
                    INNER JOIN empresa emp ON f.id_empresa = emp.id_empresa
                    LEFT JOIN salario_historico sh
                           ON sh.id_empleado = f.id_empleado
                          AND DATE(f.hora_entrada) >= sh.fecha_inicio
                          AND (sh.fecha_fin IS NULL OR DATE(f.hora_entrada) <= sh.fecha_fin)
                    ORDER BY f.hora_entrada DESC, f.id_fichaje DESC, f.id_empleado ASC
                    """,
                    """
                    CREATE OR REPLACE VIEW v_usuario_mis_accesos AS
                    SELECT
                        az.id_acceso,
                        az.id_empleado,
                        e.dni,
                        e.nombre_completo,
                        az.fecha_hora,
                        z.id_zona,
                        z.nombre_zona AS sala_plano,
                        COALESCE(d.nombre, 'ZONA COMUN (LIBRE PASO)') AS seccion_requerida,
                        az.validacion_horario AS estado_enum_horario,
                        IF(az.permitido, 'SI', 'NO') AS permitido,
                        az.origen,
                        COALESCE(jefe.nombre_completo, '') AS autorizado_por_jefe,
                        COALESCE(ex.tipo, '') AS explicacion_autorizacion
                    FROM acceso_zona az
                    INNER JOIN empleado e         ON az.id_empleado = e.id_empleado
                    INNER JOIN zona z             ON az.id_zona = z.id_zona
                    LEFT JOIN departamento d      ON z.id_departamento = d.id_departamento
                    LEFT JOIN excepcion_acceso ex ON az.id_excepcion = ex.id_excepcion
                    LEFT JOIN empleado jefe       ON ex.autorizado_por = jefe.id_empleado
                    ORDER BY az.fecha_hora DESC, az.id_acceso DESC
                    """,
                    """
                    CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_resumen_sueldo_mensual AS
                    SELECT
                        per.id_empresa,
                        per.anio,
                        per.mes,
                        e.id_empleado,
                        e.nombre_completo,
                        COUNT(vmf.id_fichaje) AS num_fichajes,
                        ROUND(COALESCE(SUM(vmf.horas_fichadas), 0.00), 2) AS total_horas_fichadas,
                        COALESCE(SUM(vmf.minutos_extra), 0) AS total_minutos_extra,
                        ROUND(COALESCE(SUM(vmf.total_fichaje_eur), 0.00), 2) AS sueldo_horas_fichadas_eur,
                        ROUND(COALESCE(MAX(n.importe_bruto), SUM(vmf.total_fichaje_eur), 0.00), 2) AS nomina_total_mes_eur
                    FROM (
                        SELECT DISTINCT f.id_empresa, YEAR(f.hora_entrada) AS anio, MONTH(f.hora_entrada) AS mes, f.id_empleado
                          FROM fichaje f
                        UNION
                        SELECT DISTINCT nm.id_empresa, nm.anio, nm.mes, nm.id_empleado
                          FROM nomina nm
                    ) AS per
                    INNER JOIN empleado e ON per.id_empleado = e.id_empleado
                    LEFT JOIN v_usuario_mis_fichajes vmf
                           ON vmf.id_empleado = per.id_empleado
                          AND vmf.id_empresa = per.id_empresa
                          AND YEAR(vmf.hora_entrada) = per.anio
                          AND MONTH(vmf.hora_entrada) = per.mes
                    LEFT JOIN nomina n
                           ON n.id_empleado = per.id_empleado
                          AND n.id_empresa = per.id_empresa
                          AND n.anio = per.anio
                          AND n.mes = per.mes
                    GROUP BY
                        per.id_empresa,
                        per.anio,
                        per.mes,
                        e.id_empleado,
                        e.nombre_completo
                    ORDER BY per.anio DESC, per.mes DESC, e.id_empleado ASC
                    """,
                    """
                    CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_historico_trabajadores AS
                    SELECT
                        ce.id_contrato,
                        e.id_empleado,
                        e.dni,
                        e.nombre_completo,
                        emp.id_empresa,
                        emp.nombre AS sucursal,
                        ce.fecha_alta,
                        ce.fecha_baja,
                        ce.motivo_baja AS estado_movimiento,
                        e.fecha_registro AS fecha_alta_grupo,
                        TIMESTAMPDIFF(YEAR, e.fecha_registro, COALESCE(ce.fecha_baja, CURDATE())) AS `años_antiguedad`,
                        DATEDIFF(COALESCE(ce.fecha_baja, CURDATE()), ce.fecha_alta) AS dias_en_sucursal
                    FROM contrato_empresa ce
                    INNER JOIN empleado e   ON ce.id_empleado = e.id_empleado
                    INNER JOIN empresa emp  ON ce.id_empresa = emp.id_empresa
                    ORDER BY (ce.motivo_baja = 'ACTIVO' AND ce.fecha_baja IS NULL) DESC,
                             COALESCE(ce.fecha_baja, ce.fecha_alta) DESC,
                             ce.id_contrato DESC
                    """,
            ]
            for stmt_v in vistas_ddl:
                try:
                    self._ejecutar_ddl_seguro([stmt_v])
                except Exception:
                    if "SQL SECURITY DEFINER " in stmt_v:
                        try:
                            self._ejecutar_ddl_seguro([stmt_v.replace("SQL SECURITY DEFINER ", "")])
                        except Exception:
                            pass

            # 5. Actualizar triggers y procedimientos almacenados (por pares DROP+CREATE independientes) y asegurar cobertura L-V de Octubre 2026
            rutinas_ddl = [
                    "DROP PROCEDURE IF EXISTS sp_recolocar_rango_ausencia",
                    """
                    CREATE PROCEDURE sp_recolocar_rango_ausencia(
                        IN p_id_empleado INT,
                        IN p_fecha_inicio DATE,
                        IN p_fecha_fin DATE
                    )
                    BEGIN
                        DECLARE v_fecha DATE;
                        DECLARE v_sin_datos INT DEFAULT 0;
                        DECLARE v_id_horario_baja INT DEFAULT NULL;
                        DECLARE v_id_depto_afectado INT DEFAULT NULL;
                        DECLARE v_id_turno_afectado INT DEFAULT NULL;
                        DECLARE v_quedan_en_puesto INT DEFAULT 0;
                        DECLARE v_id_horario_recolocar INT DEFAULT NULL;
                        DECLARE v_id_emp_recolocado INT DEFAULT NULL;
                        DECLARE v_fecha_manana DATE;
                        DECLARE v_id_horario_manana INT DEFAULT NULL;
                        DECLARE v_id_turno_manana INT DEFAULT NULL;
                        DECLARE v_id_horario_swap INT DEFAULT NULL;
                        DECLARE v_id_emp_swap INT DEFAULT NULL;
                        DECLARE v_depto_swap INT DEFAULT NULL;

                        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_sin_datos = 1;

                        SET v_fecha = p_fecha_inicio;

                        WHILE v_fecha <= p_fecha_fin DO
                            SET v_sin_datos = 0;
                            SET v_id_horario_baja = NULL;
                            SET v_id_depto_afectado = NULL;
                            SET v_id_turno_afectado = NULL;

                            SELECT h.id_horario, h.id_departamento, h.id_turno
                              INTO v_id_horario_baja, v_id_depto_afectado, v_id_turno_afectado
                              FROM horario h
                             WHERE h.id_empleado = p_id_empleado
                               AND h.fecha = v_fecha
                               AND h.estado IN ('ASIGNADO', 'RECOLOCADO')
                             LIMIT 1;

                            IF v_sin_datos = 0 AND v_id_horario_baja IS NOT NULL THEN
                                UPDATE horario
                                   SET estado = 'AUSENTE'
                                 WHERE id_horario = v_id_horario_baja
                                   AND id_empleado = p_id_empleado;

                                SELECT COUNT(*)
                                  INTO v_quedan_en_puesto
                                  FROM horario h
                                 WHERE h.fecha = v_fecha
                                   AND h.id_departamento = v_id_depto_afectado
                                   AND h.id_turno = v_id_turno_afectado
                                   AND h.estado IN ('ASIGNADO', 'RECOLOCADO');

                                IF v_quedan_en_puesto = 0 THEN
                                    SET v_sin_datos = 0;
                                    SET v_id_horario_recolocar = NULL;
                                    SET v_id_emp_recolocado = NULL;

                                    SELECT h_cand.id_horario, h_cand.id_empleado
                                      INTO v_id_horario_recolocar, v_id_emp_recolocado
                                      FROM horario h_cand
                                      INNER JOIN permiso_departamento pd
                                              ON pd.id_empleado = h_cand.id_empleado
                                             AND pd.id_departamento = v_id_depto_afectado
                                      LEFT JOIN contabilizacion_rotacion cr
                                             ON cr.id_empleado = h_cand.id_empleado
                                            AND cr.id_departamento = v_id_depto_afectado
                                     WHERE h_cand.fecha = v_fecha
                                       AND h_cand.id_turno = v_id_turno_afectado
                                       AND h_cand.id_departamento <> v_id_depto_afectado
                                       AND h_cand.estado = 'ASIGNADO'
                                       AND pd.puede_trabajar = TRUE
                                       AND COALESCE((
                                           SELECT h_ayer.id_departamento
                                             FROM horario h_ayer
                                            WHERE h_ayer.id_empleado = h_cand.id_empleado
                                              AND h_ayer.fecha < v_fecha
                                              AND h_ayer.estado IN ('ASIGNADO', 'RECOLOCADO')
                                            ORDER BY h_ayer.fecha DESC
                                            LIMIT 1
                                       ), -1) <> v_id_depto_afectado
                                       AND (
                                           SELECT COUNT(*)
                                             FROM horario h_cnt
                                            WHERE h_cnt.fecha = v_fecha
                                              AND h_cnt.id_turno = v_id_turno_afectado
                                              AND h_cnt.id_departamento = h_cand.id_departamento
                                              AND h_cnt.estado IN ('ASIGNADO', 'RECOLOCADO')
                                       ) >= 2
                                     ORDER BY
                                         (
                                             SELECT COUNT(*)
                                               FROM horario h_disp
                                              WHERE h_disp.fecha = v_fecha
                                                AND h_disp.id_turno = v_id_turno_afectado
                                                AND h_disp.id_departamento = h_cand.id_departamento
                                                AND h_disp.estado IN ('ASIGNADO', 'RECOLOCADO')
                                         ) DESC,
                                         COALESCE(cr.veces_realizadas, 0) ASC,
                                         h_cand.id_empleado ASC
                                     LIMIT 1;

                                    IF v_id_horario_recolocar IS NOT NULL THEN
                                        UPDATE horario
                                           SET id_departamento = v_id_depto_afectado,
                                               estado = 'RECOLOCADO'
                                         WHERE id_horario = v_id_horario_recolocar
                                           AND id_empleado = v_id_emp_recolocado;

                                        SET v_fecha_manana = (
                                            SELECT MIN(h_sig.fecha)
                                              FROM horario h_sig
                                             WHERE h_sig.id_empleado = v_id_emp_recolocado
                                               AND h_sig.fecha > v_fecha
                                               AND h_sig.estado IN ('ASIGNADO', 'RECOLOCADO')
                                        );
                                        SET v_sin_datos = 0;
                                        SET v_id_horario_manana = NULL;
                                        SET v_id_turno_manana = NULL;

                                        IF v_fecha_manana IS NOT NULL THEN
                                            SELECT h_m.id_horario, h_m.id_turno
                                              INTO v_id_horario_manana, v_id_turno_manana
                                              FROM horario h_m
                                             WHERE h_m.id_empleado = v_id_emp_recolocado
                                               AND h_m.fecha = v_fecha_manana
                                               AND h_m.id_departamento = v_id_depto_afectado
                                               AND h_m.estado IN ('ASIGNADO', 'RECOLOCADO')
                                             LIMIT 1;
                                        END IF;

                                        IF v_fecha_manana IS NOT NULL AND v_sin_datos = 0 AND v_id_horario_manana IS NOT NULL THEN
                                            SET v_sin_datos = 0;
                                            SET v_id_horario_swap = NULL;
                                            SET v_id_emp_swap = NULL;
                                            SET v_depto_swap = NULL;

                                            SELECT h_sw.id_horario, h_sw.id_empleado, h_sw.id_departamento
                                              INTO v_id_horario_swap, v_id_emp_swap, v_depto_swap
                                              FROM horario h_sw
                                              INNER JOIN permiso_departamento pd_rec
                                                      ON pd_rec.id_empleado = v_id_emp_recolocado
                                                     AND pd_rec.id_departamento = h_sw.id_departamento
                                                     AND pd_rec.puede_trabajar = TRUE
                                              INNER JOIN permiso_departamento pd_sw
                                                      ON pd_sw.id_empleado = h_sw.id_empleado
                                                     AND pd_sw.id_departamento = v_id_depto_afectado
                                                     AND pd_sw.puede_trabajar = TRUE
                                             WHERE h_sw.fecha = v_fecha_manana
                                               AND h_sw.id_turno = v_id_turno_manana
                                               AND h_sw.id_empleado <> v_id_emp_recolocado
                                               AND h_sw.id_departamento <> v_id_depto_afectado
                                               AND h_sw.estado IN ('ASIGNADO', 'RECOLOCADO')
                                               AND COALESCE((
                                                   SELECT ha1.id_departamento FROM horario ha1
                                                    WHERE ha1.id_empleado = h_sw.id_empleado
                                                      AND ha1.fecha < v_fecha_manana
                                                      AND ha1.estado IN ('ASIGNADO', 'RECOLOCADO')
                                                    ORDER BY ha1.fecha DESC LIMIT 1
                                               ), -1) <> v_id_depto_afectado
                                               AND COALESCE((
                                                   SELECT ha2.id_departamento FROM horario ha2
                                                    WHERE ha2.id_empleado = h_sw.id_empleado
                                                      AND ha2.fecha > v_fecha_manana
                                                      AND ha2.estado IN ('ASIGNADO', 'RECOLOCADO')
                                                    ORDER BY ha2.fecha ASC LIMIT 1
                                               ), -1) <> v_id_depto_afectado
                                               AND COALESCE((
                                                   SELECT hr2.id_departamento FROM horario hr2
                                                    WHERE hr2.id_empleado = v_id_emp_recolocado
                                                      AND hr2.fecha > v_fecha_manana
                                                      AND hr2.estado IN ('ASIGNADO', 'RECOLOCADO')
                                                    ORDER BY hr2.fecha ASC LIMIT 1
                                               ), -1) <> h_sw.id_departamento
                                             ORDER BY h_sw.id_empleado ASC
                                             LIMIT 1;

                                            IF v_sin_datos = 0 AND v_id_horario_swap IS NOT NULL AND v_id_emp_swap IS NOT NULL AND v_depto_swap IS NOT NULL THEN
                                                UPDATE horario
                                                   SET id_departamento = v_depto_swap,
                                                       estado = 'RECOLOCADO'
                                                 WHERE id_horario = v_id_horario_manana
                                                   AND id_empleado = v_id_emp_recolocado;
                                                UPDATE horario
                                                   SET id_departamento = v_id_depto_afectado,
                                                       estado = 'RECOLOCADO'
                                                 WHERE id_horario = v_id_horario_swap
                                                   AND id_empleado = v_id_emp_swap;
                                            ELSE
                                                SET v_sin_datos = 0;
                                                SET v_depto_swap = NULL;

                                                SELECT pd_alt.id_departamento
                                                  INTO v_depto_swap
                                                  FROM permiso_departamento pd_alt
                                                 WHERE pd_alt.id_empleado = v_id_emp_recolocado
                                                   AND pd_alt.puede_trabajar = TRUE
                                                   AND pd_alt.id_departamento <> v_id_depto_afectado
                                                   AND COALESCE((
                                                       SELECT hrp.id_departamento FROM horario hrp
                                                        WHERE hrp.id_empleado = v_id_emp_recolocado
                                                          AND hrp.fecha > v_fecha_manana
                                                          AND hrp.estado IN ('ASIGNADO', 'RECOLOCADO')
                                                        ORDER BY hrp.fecha ASC LIMIT 1
                                                   ), -1) <> pd_alt.id_departamento
                                                 ORDER BY pd_alt.id_departamento ASC
                                                 LIMIT 1;

                                                IF v_depto_swap IS NOT NULL THEN
                                                    UPDATE horario
                                                       SET id_departamento = v_depto_swap,
                                                           estado = 'RECOLOCADO'
                                                     WHERE id_horario = v_id_horario_manana
                                                       AND id_empleado = v_id_emp_recolocado;
                                                END IF;
                                            END IF;
                                        END IF;
                                    END IF;
                                END IF;
                            END IF;

                            SET v_fecha = DATE_ADD(v_fecha, INTERVAL 1 DAY);
                        END WHILE;
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_sincronizar_puestos_rotacion_upd",
                    """
                    CREATE TRIGGER trg_sincronizar_puestos_rotacion_upd
                    AFTER UPDATE ON permiso_departamento
                    FOR EACH ROW
                    BEGIN
                        IF NEW.puede_trabajar = TRUE AND OLD.puede_trabajar = FALSE THEN
                            INSERT IGNORE INTO contabilizacion_rotacion (
                                id_empleado, id_departamento, le_corresponde, veces_realizadas, completado_en_ciclo
                            ) VALUES (
                                NEW.id_empleado, NEW.id_departamento, TRUE, 0, FALSE
                            );
                        END IF;
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_asignar_id_fichaje_fecha",
                    """
                    CREATE TRIGGER trg_asignar_id_fichaje_fecha
                    BEFORE INSERT ON fichaje
                    FOR EACH ROW
                    BEGIN
                        DECLARE v_minutos_trabajados INT DEFAULT 0;
                        DECLARE v_id_horario_auto INT DEFAULT NULL;
                        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_id_horario_auto = NULL;

                        SET NEW.id_fichaje = CAST(DATE_FORMAT(DATE(NEW.hora_entrada), '%Y%m%d') AS UNSIGNED);

                        IF NEW.id_horario IS NULL THEN
                            SELECT id_horario
                              INTO v_id_horario_auto
                              FROM horario
                             WHERE id_empleado = NEW.id_empleado
                               AND fecha = DATE(NEW.hora_entrada)
                             LIMIT 1;
                            SET NEW.id_horario = v_id_horario_auto;
                        END IF;

                        IF NEW.hora_salida IS NOT NULL THEN
                            IF NEW.hora_salida <= NEW.hora_entrada THEN
                                SIGNAL SQLSTATE '45000'
                                    SET MESSAGE_TEXT = 'Error: La hora de salida debe ser posterior a la hora de entrada.';
                            END IF;
                            SET v_minutos_trabajados = TIMESTAMPDIFF(MINUTE, NEW.hora_entrada, NEW.hora_salida);
                            IF v_minutos_trabajados > 480 THEN
                                SET NEW.minutos_extra = v_minutos_trabajados - 480;
                            ELSE
                                SET NEW.minutos_extra = 0;
                            END IF;
                        ELSE
                            SET NEW.minutos_extra = 0;
                        END IF;
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_salida_fichaje_y_nomina",
                    """
                    CREATE TRIGGER trg_salida_fichaje_y_nomina
                    BEFORE UPDATE ON fichaje
                    FOR EACH ROW
                    BEGIN
                        DECLARE v_minutos_trabajados INT DEFAULT 0;
                        DECLARE v_id_horario_auto INT DEFAULT NULL;
                        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_id_horario_auto = NULL;

                        IF DATE(OLD.hora_entrada) <> DATE(NEW.hora_entrada) THEN
                            SET NEW.id_fichaje = CAST(DATE_FORMAT(DATE(NEW.hora_entrada), '%Y%m%d') AS UNSIGNED);
                            SET NEW.id_horario = NULL;
                        END IF;

                        IF NEW.hora_salida IS NOT NULL THEN
                            IF NEW.hora_salida <= NEW.hora_entrada THEN
                                SIGNAL SQLSTATE '45000'
                                    SET MESSAGE_TEXT = 'Error: La hora de salida debe ser posterior a la hora de entrada.';
                            END IF;
                            SET v_minutos_trabajados = TIMESTAMPDIFF(MINUTE, NEW.hora_entrada, NEW.hora_salida);
                            IF v_minutos_trabajados > 480 THEN
                                SET NEW.minutos_extra = v_minutos_trabajados - 480;
                            ELSE
                                SET NEW.minutos_extra = 0;
                            END IF;
                        ELSE
                            SET NEW.minutos_extra = 0;
                        END IF;

                        IF NEW.id_horario IS NULL THEN
                            SELECT id_horario
                              INTO v_id_horario_auto
                              FROM horario
                             WHERE id_empleado = NEW.id_empleado
                               AND fecha = DATE(NEW.hora_entrada)
                             LIMIT 1;
                            SET NEW.id_horario = v_id_horario_auto;
                        END IF;
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_validar_acceso_zona",
                    """
                    CREATE TRIGGER trg_validar_acceso_zona
                    BEFORE INSERT ON acceso_zona
                    FOR EACH ROW
                    BEGIN
                        DECLARE v_id_depto_zona INT DEFAULT NULL;
                        DECLARE v_es_admin INT DEFAULT 0;
                        DECLARE v_tiene_horario INT DEFAULT 0;
                        DECLARE v_id_excepcion_hoy INT DEFAULT NULL;
                        DECLARE v_fecha_acceso DATE;
                        DECLARE v_hora_acceso TIME;

                        SET v_fecha_acceso = DATE(NEW.fecha_hora);
                        SET v_hora_acceso  = TIME(NEW.fecha_hora);

                        SELECT id_departamento
                          INTO v_id_depto_zona
                          FROM zona
                         WHERE id_zona = NEW.id_zona
                         LIMIT 1;

                        IF v_id_depto_zona IS NULL THEN
                            SET NEW.permitido          = TRUE;
                            SET NEW.validacion_horario = 'CORRECTO';
                            SET NEW.origen             = 'ZONA_COMUN';
                            SET NEW.id_excepcion       = NULL;
                        ELSE
                            SELECT COUNT(*)
                              INTO v_es_admin
                              FROM usuario_sesion us
                             WHERE us.id_empleado = NEW.id_empleado
                               AND us.rol_app = 'ADMIN'
                               AND us.activo = TRUE
                               AND us.bloqueado = FALSE;

                            IF v_es_admin > 0 THEN
                                SET NEW.permitido          = TRUE;
                                SET NEW.validacion_horario = 'CORRECTO';
                                SET NEW.origen             = 'ACCESO_ADMIN';
                                SET NEW.id_excepcion       = NULL;
                            ELSE
                                SELECT COUNT(*)
                                  INTO v_tiene_horario
                                  FROM horario h
                                  INNER JOIN turno t ON h.id_turno = t.id_turno
                                 WHERE h.id_empleado = NEW.id_empleado
                                   AND h.id_departamento = v_id_depto_zona
                                   AND h.fecha = v_fecha_acceso
                                   AND h.estado IN ('ASIGNADO', 'RECOLOCADO')
                                   AND (
                                        (t.hora_inicio < t.hora_fin AND v_hora_acceso BETWEEN t.hora_inicio AND t.hora_fin)
                                        OR
                                        (t.hora_inicio > t.hora_fin AND (v_hora_acceso >= t.hora_inicio OR v_hora_acceso <= t.hora_fin))
                                   );

                                IF v_tiene_horario > 0 THEN
                                    SET NEW.permitido          = TRUE;
                                    SET NEW.validacion_horario = 'CORRECTO';
                                    SET NEW.origen             = 'SEGUN_HORARIO';
                                    SET NEW.id_excepcion       = NULL;
                                ELSE
                                    SELECT id_excepcion
                                      INTO v_id_excepcion_hoy
                                      FROM excepcion_acceso
                                     WHERE id_empleado = NEW.id_empleado
                                       AND id_zona = NEW.id_zona
                                       AND fecha_validez = v_fecha_acceso
                                     ORDER BY id_excepcion DESC
                                     LIMIT 1;

                                    IF v_id_excepcion_hoy IS NOT NULL THEN
                                        SET NEW.permitido          = TRUE;
                                        SET NEW.validacion_horario = 'CORRECTO';
                                        SET NEW.origen             = 'EXCEPCION_AUTORIZADA';
                                        SET NEW.id_excepcion       = v_id_excepcion_hoy;
                                    ELSE
                                        SET NEW.permitido          = FALSE;
                                        SET NEW.validacion_horario = 'INCORRECTO';
                                        SET NEW.origen             = 'FUERA_DE_HORARIO';
                                        SET NEW.id_excepcion       = NULL;
                                    END IF;
                                END IF;
                            END IF;
                        END IF;
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_validar_excepcion_jefe",
                    """
                    CREATE TRIGGER trg_validar_excepcion_jefe
                    BEFORE INSERT ON excepcion_acceso
                    FOR EACH ROW
                    BEGIN
                        IF NEW.id_empleado = NEW.autorizado_por THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Un empleado no puede autoautorizarse una excepcion de acceso.';
                        END IF;
                        IF TRIM(COALESCE(NEW.tipo, '')) = '' THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Debe indicar obligatoriamente una explicacion o motivo de acceso.';
                        END IF;
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_validar_excepcion_jefe_upd",
                    """
                    CREATE TRIGGER trg_validar_excepcion_jefe_upd
                    BEFORE UPDATE ON excepcion_acceso
                    FOR EACH ROW
                    BEGIN
                        IF NEW.id_empleado = NEW.autorizado_por THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Un empleado no puede autoautorizarse una excepcion de acceso.';
                        END IF;
                        IF TRIM(COALESCE(NEW.tipo, '')) = '' THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Debe indicar obligatoriamente una explicacion o motivo de acceso.';
                        END IF;
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_excepcion_regularizar_accesos",
                    """
                    CREATE TRIGGER trg_excepcion_regularizar_accesos
                    AFTER INSERT ON excepcion_acceso
                    FOR EACH ROW
                    BEGIN
                        UPDATE acceso_zona
                           SET permitido          = TRUE,
                               validacion_horario = 'CORRECTO',
                               origen             = 'EXCEPCION_AUTORIZADA',
                               id_excepcion       = NEW.id_excepcion
                         WHERE id_empleado = NEW.id_empleado
                           AND id_zona = NEW.id_zona
                           AND DATE(fecha_hora) = NEW.fecha_validez
                           AND (permitido = FALSE OR origen = 'FUERA_DE_HORARIO');
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_excepcion_regularizar_accesos_upd",
                    """
                    CREATE TRIGGER trg_excepcion_regularizar_accesos_upd
                    AFTER UPDATE ON excepcion_acceso
                    FOR EACH ROW
                    BEGIN
                        UPDATE acceso_zona
                           SET permitido          = TRUE,
                               validacion_horario = 'CORRECTO',
                               origen             = 'EXCEPCION_AUTORIZADA',
                               id_excepcion       = NEW.id_excepcion
                         WHERE id_empleado = NEW.id_empleado
                           AND id_zona = NEW.id_zona
                           AND DATE(fecha_hora) = NEW.fecha_validez
                           AND (permitido = FALSE OR origen = 'FUERA_DE_HORARIO');
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_ausencia_recolocar_horario",
                    """
                    CREATE TRIGGER trg_ausencia_recolocar_horario
                    AFTER INSERT ON ausencia
                    FOR EACH ROW
                    BEGIN
                        CALL sp_recolocar_rango_ausencia(NEW.id_empleado, NEW.fecha_inicio, NEW.fecha_fin);
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_ausencia_update_recolocar",
                    """
                    CREATE TRIGGER trg_ausencia_update_recolocar
                    AFTER UPDATE ON ausencia
                    FOR EACH ROW
                    BEGIN
                        CALL sp_recolocar_rango_ausencia(NEW.id_empleado, NEW.fecha_inicio, NEW.fecha_fin);
                    END
                    """,
                    "DROP TRIGGER IF EXISTS trg_crear_usuario_sesion_empleado",
                    """
                    CREATE TRIGGER trg_crear_usuario_sesion_empleado
                    AFTER INSERT ON empleado
                    FOR EACH ROW
                    BEGIN
                        DECLARE v_salt CHAR(32);
                        DECLARE v_user_base VARCHAR(60);

                        SET v_salt = LOWER(HEX(RANDOM_BYTES(16)));
                        SET v_user_base = LOWER(CONCAT('emp_', NEW.id_empleado, '_', LEFT(REGEXP_REPLACE(NEW.dni, '[^A-Za-z0-9]', ''), 6)));

                        INSERT IGNORE INTO usuario_sesion (
                            id_empleado, username, password_hash, salt, rol_app, activo, intentos_fallidos, bloqueado
                        ) VALUES (
                            NEW.id_empleado, v_user_base, SHA2(CONCAT(v_salt, NEW.dni), 256), v_salt, 'USUARIO', TRUE, 0, FALSE
                        );
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_mantenimiento_anual_y_rotacion",
                    """
                    CREATE PROCEDURE sp_mantenimiento_anual_y_rotacion()
                    BEGIN
                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        START TRANSACTION;

                        DROP TEMPORARY TABLE IF EXISTS tmp_revision_salarial;
                        CREATE TEMPORARY TABLE tmp_revision_salarial AS
                        SELECT id_salario, id_empleado, precio_hora
                          FROM salario_historico
                         WHERE fecha_fin IS NULL
                           AND fecha_inicio <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR);

                        UPDATE salario_historico sh
                        INNER JOIN tmp_revision_salarial tmp ON sh.id_salario = tmp.id_salario
                           SET sh.fecha_fin = DATE_SUB(CURDATE(), INTERVAL 1 DAY);

                        INSERT INTO salario_historico (id_empleado, precio_hora, fecha_inicio, fecha_fin)
                        SELECT id_empleado,
                               ROUND(precio_hora * 1.03, 2),
                               CURDATE(),
                               NULL
                          FROM tmp_revision_salarial;

                        DROP TEMPORARY TABLE IF EXISTS tmp_revision_salarial;

                        DROP TEMPORARY TABLE IF EXISTS tmp_empleados_ciclo_completo;
                        CREATE TEMPORARY TABLE tmp_empleados_ciclo_completo AS
                        SELECT cr.id_empleado
                          FROM contabilizacion_rotacion cr
                          INNER JOIN departamento d ON cr.id_departamento = d.id_departamento
                         WHERE d.es_rotativo = TRUE
                           AND cr.le_corresponde = TRUE
                         GROUP BY cr.id_empleado
                        HAVING SUM(CASE WHEN cr.completado_en_ciclo = FALSE THEN 1 ELSE 0 END) = 0;

                        UPDATE contabilizacion_rotacion cr
                        INNER JOIN tmp_empleados_ciclo_completo tmp
                                ON cr.id_empleado = tmp.id_empleado
                           SET cr.completado_en_ciclo = FALSE;

                        DROP TEMPORARY TABLE IF EXISTS tmp_empleados_ciclo_completo;

                        UPDATE horario
                           SET en_historial = TRUE,
                               fecha_envio_historial = NOW()
                         WHERE en_historial = FALSE
                           AND fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR);

                        COMMIT;
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_generar_horario_mes_completo",
                    """
                    CREATE PROCEDURE sp_generar_horario_mes_completo(
                        IN p_id_empresa INT,
                        IN p_anio INT,
                        IN p_mes INT
                    )
                    BEGIN
                        DECLARE v_fecha_actual DATE;
                        DECLARE v_fecha_fin_mes DATE;
                        DECLARE v_id_empleado INT;
                        DECLARE v_id_depto INT;
                        DECLARE v_id_turno INT;
                        DECLARE v_id_depto_ayer INT DEFAULT NULL;
                        DECLARE v_id_depto_siguiente INT DEFAULT NULL;
                        DECLARE v_pendientes INT DEFAULT 0;
                        DECLARE v_total_rot INT DEFAULT 0;
                        DECLARE v_fin_cursor INT DEFAULT 0;

                        DECLARE cur_empleados CURSOR FOR
                            SELECT ce.id_empleado
                              FROM contrato_empresa ce
                             WHERE ce.id_empresa = p_id_empresa
                               AND ce.motivo_baja = 'ACTIVO'
                               AND ce.fecha_baja IS NULL
                               AND NOT EXISTS (
                                   SELECT 1
                                     FROM ausencia a
                                    WHERE a.id_empleado = ce.id_empleado
                                      AND v_fecha_actual BETWEEN a.fecha_inicio AND a.fecha_fin
                               )
                               AND NOT EXISTS (
                                   SELECT 1
                                     FROM horario h
                                    WHERE h.id_empleado = ce.id_empleado
                                      AND h.fecha = v_fecha_actual
                               )
                             ORDER BY (
                                 SELECT COUNT(*)
                                   FROM permiso_departamento pd_ord
                                   INNER JOIN departamento d_ord ON pd_ord.id_departamento = d_ord.id_departamento
                                  WHERE pd_ord.id_empleado = ce.id_empleado
                                    AND d_ord.id_empresa = p_id_empresa
                                    AND pd_ord.puede_trabajar = TRUE
                             ) ASC, ce.id_empleado ASC;

                        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_fin_cursor = 1;

                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        START TRANSACTION;

                        SET v_fecha_actual  = STR_TO_DATE(CONCAT(p_anio, '-', LPAD(p_mes, 2, '0'), '-01'), '%Y-%m-%d');
                        SET v_fecha_fin_mes = LAST_DAY(v_fecha_actual);

                        WHILE v_fecha_actual <= v_fecha_fin_mes DO
                            IF WEEKDAY(v_fecha_actual) < 5 THEN
                                SET v_fin_cursor = 0;
                                OPEN cur_empleados;

                                bucle_emp: LOOP
                                    FETCH cur_empleados INTO v_id_empleado;
                                    IF v_fin_cursor = 1 THEN
                                        LEAVE bucle_emp;
                                    END IF;

                                    SET v_id_depto = NULL;
                                    SET v_id_turno = NULL;
                                    SET v_id_depto_ayer = (
                                        SELECT h_ay.id_departamento
                                          FROM horario h_ay
                                         WHERE h_ay.id_empleado = v_id_empleado
                                           AND h_ay.fecha < v_fecha_actual
                                           AND h_ay.estado IN ('ASIGNADO', 'RECOLOCADO')
                                         ORDER BY h_ay.fecha DESC
                                         LIMIT 1
                                    );
                                    SET v_id_depto_siguiente = (
                                        SELECT h_sg.id_departamento
                                          FROM horario h_sg
                                         WHERE h_sg.id_empleado = v_id_empleado
                                           AND h_sg.fecha > v_fecha_actual
                                           AND h_sg.estado IN ('ASIGNADO', 'RECOLOCADO')
                                         ORDER BY h_sg.fecha ASC
                                         LIMIT 1
                                    );

                                    SELECT nt.id_departamento, nt.id_turno
                                      INTO v_id_depto, v_id_turno
                                      FROM permiso_departamento pd
                                      INNER JOIN departamento d
                                              ON pd.id_departamento = d.id_departamento
                                      INNER JOIN necesidad_turno nt
                                              ON nt.id_departamento = d.id_departamento
                                      LEFT JOIN contabilizacion_rotacion cr
                                             ON cr.id_empleado = pd.id_empleado
                                            AND cr.id_departamento = d.id_departamento
                                     WHERE pd.id_empleado = v_id_empleado
                                       AND pd.puede_trabajar = TRUE
                                       AND d.id_empresa = p_id_empresa
                                       AND (v_id_depto_ayer IS NULL OR nt.id_departamento <> v_id_depto_ayer)
                                       AND (v_id_depto_siguiente IS NULL OR nt.id_departamento <> v_id_depto_siguiente)
                                       AND (
                                           SELECT COUNT(*)
                                             FROM horario h
                                            WHERE h.id_departamento = nt.id_departamento
                                              AND h.id_turno = nt.id_turno
                                              AND h.fecha = v_fecha_actual
                                              AND h.estado IN ('ASIGNADO', 'RECOLOCADO')
                                       ) < nt.empleados_necesarios
                                     ORDER BY
                                         CASE
                                             WHEN (
                                                 SELECT COUNT(*)
                                                   FROM horario h0
                                                  WHERE h0.id_departamento = nt.id_departamento
                                                    AND h0.fecha = v_fecha_actual
                                                    AND h0.estado IN ('ASIGNADO', 'RECOLOCADO')
                                             ) = 0 THEN 0
                                             ELSE 1
                                         END ASC,
                                         nt.id_turno ASC,
                                         (
                                             SELECT COUNT(*)
                                               FROM permiso_departamento pd_escasez
                                              WHERE pd_escasez.id_departamento = d.id_departamento
                                                AND pd_escasez.puede_trabajar = TRUE
                                         ) ASC,
                                         CASE WHEN d.id_departamento = fn_obtener_depto_rotacion(v_id_empleado) THEN 0 ELSE 1 END ASC,
                                         COALESCE(cr.completado_en_ciclo, FALSE) ASC,
                                         COALESCE(cr.veces_realizadas, 0) ASC,
                                         d.id_departamento ASC
                                     LIMIT 1;

                                    IF v_id_depto IS NULL THEN
                                        SET v_id_depto = (
                                            SELECT pd_res.id_departamento
                                              FROM permiso_departamento pd_res
                                              INNER JOIN departamento d_res ON pd_res.id_departamento = d_res.id_departamento
                                              LEFT JOIN contabilizacion_rotacion cr_res
                                                     ON cr_res.id_empleado = pd_res.id_empleado
                                                    AND cr_res.id_departamento = pd_res.id_departamento
                                             WHERE pd_res.id_empleado = v_id_empleado
                                               AND pd_res.puede_trabajar = TRUE
                                               AND d_res.id_empresa = p_id_empresa
                                               AND (v_id_depto_ayer IS NULL OR pd_res.id_departamento <> v_id_depto_ayer)
                                               AND (v_id_depto_siguiente IS NULL OR pd_res.id_departamento <> v_id_depto_siguiente)
                                             ORDER BY COALESCE(cr_res.veces_realizadas, 0) ASC, pd_res.id_departamento ASC
                                             LIMIT 1
                                        );
                                        IF v_id_depto IS NULL THEN
                                            SET v_id_depto = fn_obtener_depto_rotacion(v_id_empleado);
                                        END IF;
                                        SET v_id_turno = 1;
                                    END IF;

                                    IF v_id_depto IS NOT NULL AND v_id_turno IS NOT NULL THEN
                                        INSERT INTO horario (id_horario, id_empleado, id_departamento, id_turno, fecha, estado)
                                        VALUES (CAST(DATE_FORMAT(v_fecha_actual, '%Y%m%d') AS UNSIGNED), v_id_empleado, v_id_depto, v_id_turno, v_fecha_actual, 'ASIGNADO');

                                        INSERT INTO contabilizacion_rotacion (
                                            id_empleado, id_departamento, le_corresponde, veces_realizadas, completado_en_ciclo
                                        ) VALUES (
                                            v_id_empleado, v_id_depto, TRUE, 1, TRUE
                                        )
                                        ON DUPLICATE KEY UPDATE
                                            veces_realizadas = veces_realizadas + 1,
                                            completado_en_ciclo = TRUE;

                                        SELECT COUNT(*)
                                          INTO v_total_rot
                                          FROM permiso_departamento pd_rot
                                          INNER JOIN departamento d_rot ON pd_rot.id_departamento = d_rot.id_departamento
                                         WHERE pd_rot.id_empleado = v_id_empleado
                                           AND pd_rot.puede_trabajar = TRUE
                                           AND d_rot.id_empresa = p_id_empresa
                                           AND d_rot.es_rotativo = TRUE;

                                        IF v_total_rot > 0 THEN
                                            SELECT COUNT(*)
                                              INTO v_pendientes
                                              FROM contabilizacion_rotacion cr
                                              INNER JOIN departamento d ON cr.id_departamento = d.id_departamento
                                              INNER JOIN permiso_departamento pd
                                                      ON pd.id_empleado = cr.id_empleado
                                                     AND pd.id_departamento = cr.id_departamento
                                             WHERE cr.id_empleado = v_id_empleado
                                               AND d.id_empresa = p_id_empresa
                                               AND d.es_rotativo = TRUE
                                               AND pd.puede_trabajar = TRUE
                                               AND cr.completado_en_ciclo = FALSE;

                                            IF v_pendientes = 0 THEN
                                                UPDATE contabilizacion_rotacion cr
                                                INNER JOIN departamento d ON cr.id_departamento = d.id_departamento
                                                   SET cr.completado_en_ciclo = FALSE
                                                 WHERE cr.id_empleado = v_id_empleado
                                                   AND d.id_empresa = p_id_empresa;
                                            END IF;
                                        END IF;
                                    END IF;

                                    SET v_fin_cursor = 0;
                                END LOOP bucle_emp;

                                CLOSE cur_empleados;
                            END IF;

                            SET v_fecha_actual = DATE_ADD(v_fecha_actual, INTERVAL 1 DAY);
                        END WHILE;

                        COMMIT;
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_cambiar_horario_sin_repetir",
                    """
                    CREATE PROCEDURE sp_cambiar_horario_sin_repetir(
                        IN p_id_empleado INT,
                        IN p_id_depto_nuevo INT,
                        IN p_id_turno_nuevo INT,
                        IN p_fecha DATE,
                        IN p_estado VARCHAR(20)
                    )
                    BEGIN
                        DECLARE v_puede INT DEFAULT 0;
                        DECLARE v_depto_ayer INT DEFAULT NULL;
                        DECLARE v_fecha_manana DATE;
                        DECLARE v_id_horario_manana INT DEFAULT NULL;
                        DECLARE v_id_turno_manana INT DEFAULT NULL;
                        DECLARE v_id_horario_swap INT DEFAULT NULL;
                        DECLARE v_id_emp_swap INT DEFAULT NULL;
                        DECLARE v_depto_swap INT DEFAULT NULL;
                        DECLARE v_sin_datos INT DEFAULT 0;

                        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_sin_datos = 1;

                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        START TRANSACTION;

                        IF WEEKDAY(p_fecha) >= 5 THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Los fines de semana (sabado y domingo) no se trabajan.';
                        END IF;

                        SELECT COUNT(*)
                          INTO v_puede
                          FROM permiso_departamento
                         WHERE id_empleado = p_id_empleado
                           AND id_departamento = p_id_depto_nuevo
                           AND puede_trabajar = TRUE;

                        IF v_puede = 0 THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: El trabajador no esta habilitado en su matriz para esa seccion.';
                        END IF;

                        SET v_sin_datos = 0;
                        SELECT h.id_departamento
                          INTO v_depto_ayer
                          FROM horario h
                         WHERE h.id_empleado = p_id_empleado
                           AND h.fecha < p_fecha
                           AND h.estado IN ('ASIGNADO', 'RECOLOCADO')
                         ORDER BY h.fecha DESC
                         LIMIT 1;

                        IF v_sin_datos = 0 AND v_depto_ayer IS NOT NULL AND v_depto_ayer = p_id_depto_nuevo THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Un trabajador no puede repetir el mismo puesto dos dias laborables seguidos (ya trabajo alli el dia laborable previo).';
                        END IF;

                        INSERT INTO horario (id_horario, id_empleado, id_departamento, id_turno, fecha, estado)
                        VALUES (
                            CAST(DATE_FORMAT(p_fecha, '%Y%m%d') AS UNSIGNED),
                            p_id_empleado,
                            p_id_depto_nuevo,
                            p_id_turno_nuevo,
                            p_fecha,
                            CASE WHEN UPPER(COALESCE(p_estado, '')) IN ('RECOLOCADO', 'AUSENTE') THEN UPPER(p_estado) ELSE 'ASIGNADO' END
                        )
                        ON DUPLICATE KEY UPDATE
                            id_departamento = VALUES(id_departamento),
                            id_turno        = VALUES(id_turno),
                            estado          = VALUES(estado);

                        SET v_fecha_manana = (
                            SELECT MIN(hm_sig.fecha)
                              FROM horario hm_sig
                             WHERE hm_sig.id_empleado = p_id_empleado
                               AND hm_sig.fecha > p_fecha
                               AND hm_sig.estado IN ('ASIGNADO', 'RECOLOCADO')
                        );
                        SET v_sin_datos = 0;
                        SET v_id_horario_manana = NULL;
                        SET v_id_turno_manana = NULL;

                        IF v_fecha_manana IS NOT NULL THEN
                            SELECT hm.id_horario, hm.id_turno
                              INTO v_id_horario_manana, v_id_turno_manana
                              FROM horario hm
                             WHERE hm.id_empleado = p_id_empleado
                               AND hm.fecha = v_fecha_manana
                               AND hm.id_departamento = p_id_depto_nuevo
                               AND hm.estado IN ('ASIGNADO', 'RECOLOCADO')
                             LIMIT 1;
                        END IF;

                        IF v_fecha_manana IS NOT NULL AND v_sin_datos = 0 AND v_id_horario_manana IS NOT NULL THEN
                            SET v_sin_datos = 0;
                            SET v_id_horario_swap = NULL;
                            SET v_id_emp_swap = NULL;
                            SET v_depto_swap = NULL;

                            SELECT h_sw.id_horario, h_sw.id_empleado, h_sw.id_departamento
                              INTO v_id_horario_swap, v_id_emp_swap, v_depto_swap
                              FROM horario h_sw
                              INNER JOIN permiso_departamento pd_emp
                                      ON pd_emp.id_empleado = p_id_empleado
                                     AND pd_emp.id_departamento = h_sw.id_departamento
                                     AND pd_emp.puede_trabajar = TRUE
                              INNER JOIN permiso_departamento pd_sw
                                      ON pd_sw.id_empleado = h_sw.id_empleado
                                     AND pd_sw.id_departamento = p_id_depto_nuevo
                                     AND pd_sw.puede_trabajar = TRUE
                             WHERE h_sw.fecha = v_fecha_manana
                               AND h_sw.id_turno = v_id_turno_manana
                               AND h_sw.id_empleado <> p_id_empleado
                               AND h_sw.id_departamento <> p_id_depto_nuevo
                               AND h_sw.estado IN ('ASIGNADO', 'RECOLOCADO')
                               AND COALESCE((
                                   SELECT h1.id_departamento FROM horario h1
                                    WHERE h1.id_empleado = h_sw.id_empleado
                                      AND h1.fecha < v_fecha_manana
                                      AND h1.estado IN ('ASIGNADO', 'RECOLOCADO')
                                    ORDER BY h1.fecha DESC LIMIT 1
                               ), -1) <> p_id_depto_nuevo
                               AND COALESCE((
                                   SELECT h2.id_departamento FROM horario h2
                                    WHERE h2.id_empleado = h_sw.id_empleado
                                      AND h2.fecha > v_fecha_manana
                                      AND h2.estado IN ('ASIGNADO', 'RECOLOCADO')
                                    ORDER BY h2.fecha ASC LIMIT 1
                               ), -1) <> p_id_depto_nuevo
                               AND COALESCE((
                                   SELECT h3.id_departamento FROM horario h3
                                    WHERE h3.id_empleado = p_id_empleado
                                      AND h3.fecha > v_fecha_manana
                                      AND h3.estado IN ('ASIGNADO', 'RECOLOCADO')
                                    ORDER BY h3.fecha ASC LIMIT 1
                               ), -1) <> h_sw.id_departamento
                             ORDER BY h_sw.id_empleado ASC
                             LIMIT 1;

                            IF v_sin_datos = 0 AND v_id_horario_swap IS NOT NULL AND v_id_emp_swap IS NOT NULL AND v_depto_swap IS NOT NULL THEN
                                UPDATE horario
                                   SET id_departamento = v_depto_swap,
                                       estado = 'RECOLOCADO'
                                 WHERE id_horario = v_id_horario_manana
                                   AND id_empleado = p_id_empleado;
                                UPDATE horario
                                   SET id_departamento = p_id_depto_nuevo,
                                       estado = 'RECOLOCADO'
                                 WHERE id_horario = v_id_horario_swap
                                   AND id_empleado = v_id_emp_swap;
                            ELSE
                                SET v_sin_datos = 0;
                                SET v_depto_swap = NULL;

                                SELECT pd_alt.id_departamento
                                  INTO v_depto_swap
                                  FROM permiso_departamento pd_alt
                                 WHERE pd_alt.id_empleado = p_id_empleado
                                   AND pd_alt.puede_trabajar = TRUE
                                   AND pd_alt.id_departamento <> p_id_depto_nuevo
                                   AND COALESCE((
                                       SELECT h_pas.id_departamento FROM horario h_pas
                                        WHERE h_pas.id_empleado = p_id_empleado
                                          AND h_pas.fecha > v_fecha_manana
                                          AND h_pas.estado IN ('ASIGNADO', 'RECOLOCADO')
                                        ORDER BY h_pas.fecha ASC LIMIT 1
                                   ), -1) <> pd_alt.id_departamento
                                 ORDER BY pd_alt.id_departamento ASC
                                 LIMIT 1;

                                IF v_depto_swap IS NOT NULL THEN
                                    UPDATE horario
                                       SET id_departamento = v_depto_swap,
                                           estado = 'RECOLOCADO'
                                     WHERE id_horario = v_id_horario_manana
                                       AND id_empleado = p_id_empleado;
                                END IF;
                            END IF;
                        END IF;

                        COMMIT;
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_notificar_baja_y_recolocar",
                    """
                    CREATE PROCEDURE sp_notificar_baja_y_recolocar(
                        IN p_id_empleado_baja INT,
                        IN p_tipo_ausencia VARCHAR(30),
                        IN p_fecha_baja DATE,
                        IN p_fecha_hora_aviso DATETIME
                    )
                    BEGIN
                        DECLARE v_id_horario_baja INT DEFAULT NULL;
                        DECLARE v_id_depto_afectado INT DEFAULT NULL;
                        DECLARE v_id_turno_afectado INT DEFAULT NULL;
                        DECLARE v_hora_inicio_turno TIME DEFAULT NULL;
                        DECLARE v_fecha_hora_inicio_turno DATETIME;
                        DECLARE v_minutos_antelacion INT DEFAULT 0;
                        DECLARE v_porcentaje DECIMAL(5,2) DEFAULT 0.00;
                        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_id_horario_baja = NULL;

                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        START TRANSACTION;

                        IF WEEKDAY(p_fecha_baja) >= 5 THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Sabados y domingos son descanso; no hay turnos activos.';
                        END IF;

                        SELECT h.id_horario, h.id_departamento, h.id_turno, t.hora_inicio
                          INTO v_id_horario_baja, v_id_depto_afectado, v_id_turno_afectado, v_hora_inicio_turno
                          FROM horario h
                          INNER JOIN turno t ON h.id_turno = t.id_turno
                         WHERE h.id_empleado = p_id_empleado_baja
                           AND h.fecha = p_fecha_baja
                         LIMIT 1;

                        IF v_id_horario_baja IS NULL THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: El empleado no tiene un turno asignado en la fecha indicada.';
                        END IF;

                        SET v_fecha_hora_inicio_turno = TIMESTAMP(p_fecha_baja, v_hora_inicio_turno);
                        SET v_minutos_antelacion = TIMESTAMPDIFF(MINUTE, p_fecha_hora_aviso, v_fecha_hora_inicio_turno);

                        IF p_tipo_ausencia = 'JUSTIFICADA' THEN
                            IF v_minutos_antelacion < 240 THEN
                                SIGNAL SQLSTATE '45000'
                                    SET MESSAGE_TEXT = 'Error: Las bajas JUSTIFICADAS requieren al menos 4 horas de antelacion.';
                            END IF;
                            SET v_porcentaje = 75.00;
                        ELSEIF p_tipo_ausencia = 'MOTIVOS_PERSONALES' THEN
                            IF v_minutos_antelacion < 240 THEN
                                SIGNAL SQLSTATE '45000'
                                    SET MESSAGE_TEXT = 'Error: Las bajas por MOTIVOS_PERSONALES requieren al menos 4 horas de antelacion.';
                            END IF;
                            SET v_porcentaje = 100.00;
                        ELSEIF p_tipo_ausencia = 'NO_JUSTIFICADA' THEN
                            SET v_porcentaje = 0.00;
                        ELSE
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Tipo de ausencia no valido.';
                        END IF;

                        INSERT INTO ausencia (
                            id_empleado, tipo, fecha_inicio, fecha_fin, fecha_notificacion, porcentaje_cobro
                        ) VALUES (
                            p_id_empleado_baja, p_tipo_ausencia, p_fecha_baja, p_fecha_baja, p_fecha_hora_aviso, v_porcentaje
                        );

                        COMMIT;
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_calcular_nomina_mensual",
                    """
                    CREATE PROCEDURE sp_calcular_nomina_mensual(
                        IN p_id_empresa INT,
                        IN p_anio INT,
                        IN p_mes INT
                    )
                    SQL SECURITY DEFINER
                    BEGIN
                        DECLARE v_fecha_inicio_mes DATE;
                        DECLARE v_fecha_fin_mes DATE;

                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        START TRANSACTION;

                        SET v_fecha_inicio_mes = STR_TO_DATE(CONCAT(p_anio, '-', LPAD(p_mes, 2, '0'), '-01'), '%Y-%m-%d');
                        SET v_fecha_fin_mes    = LAST_DAY(v_fecha_inicio_mes);

                        INSERT INTO nomina (id_empleado, id_empresa, anio, mes, importe_bruto)
                        SELECT
                            emp_suc.id_empleado,
                            p_id_empresa AS id_empresa,
                            p_anio AS anio,
                            p_mes AS mes,
                            ROUND(
                                COALESCE(presencial.importe_presencial, 0.00) +
                                COALESCE(bajas.importe_ausencias, 0.00),
                                2
                            ) AS importe_bruto
                        FROM (
                            SELECT DISTINCT id_empleado
                              FROM contrato_empresa
                             WHERE id_empresa = p_id_empresa
                               AND fecha_alta <= v_fecha_fin_mes
                               AND (fecha_baja IS NULL OR fecha_baja >= v_fecha_inicio_mes)
                            UNION
                            SELECT DISTINCT id_empleado
                              FROM fichaje
                             WHERE id_empresa = p_id_empresa
                               AND YEAR(hora_entrada) = p_anio
                               AND MONTH(hora_entrada) = p_mes
                        ) AS emp_suc
                        LEFT JOIN (
                            SELECT
                                f.id_empleado,
                                SUM(
                                    (fn_horas_trabajadas(f.id_fichaje, f.id_empleado) * sh.precio_hora)
                                    + ((f.minutos_extra / 60.0) * sh.precio_hora * 0.25)
                                ) AS importe_presencial
                              FROM fichaje f
                              INNER JOIN salario_historico sh
                                      ON sh.id_empleado = f.id_empleado
                                     AND DATE(f.hora_entrada) >= sh.fecha_inicio
                                     AND (sh.fecha_fin IS NULL OR DATE(f.hora_entrada) <= sh.fecha_fin)
                             WHERE f.id_empresa = p_id_empresa
                               AND f.hora_salida IS NOT NULL
                               AND YEAR(f.hora_entrada) = p_anio
                               AND MONTH(f.hora_entrada) = p_mes
                             GROUP BY f.id_empleado
                        ) AS presencial ON presencial.id_empleado = emp_suc.id_empleado
                        LEFT JOIN (
                            SELECT
                                a.id_empleado,
                                SUM(
                                    (DATEDIFF(
                                        LEAST(a.fecha_fin, v_fecha_fin_mes),
                                        GREATEST(a.fecha_inicio, v_fecha_inicio_mes)
                                    ) + 1)
                                    * 8.0
                                    * sh.precio_hora
                                    * (a.porcentaje_cobro / 100.0)
                                ) AS importe_ausencias
                              FROM ausencia a
                              INNER JOIN salario_historico sh
                                      ON sh.id_empleado = a.id_empleado
                                     AND a.fecha_inicio >= sh.fecha_inicio
                                     AND (sh.fecha_fin IS NULL OR a.fecha_inicio <= sh.fecha_fin)
                             WHERE a.fecha_inicio <= v_fecha_fin_mes
                               AND a.fecha_fin >= v_fecha_inicio_mes
                             GROUP BY a.id_empleado
                        ) AS bajas ON bajas.id_empleado = emp_suc.id_empleado
                        ON DUPLICATE KEY UPDATE
                            importe_bruto = VALUES(importe_bruto);

                        COMMIT;
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_gestionar_baja_o_traslado",
                    """
                    CREATE PROCEDURE sp_gestionar_baja_o_traslado(
                        IN p_id_empleado INT,
                        IN p_accion VARCHAR(30),
                        IN p_id_nueva_sucursal INT
                    )
                    BEGIN
                        DECLARE v_id_contrato_activo INT DEFAULT NULL;
                        DECLARE v_id_empresa_anterior INT DEFAULT NULL;
                        DECLARE v_deptos_nuevos INT DEFAULT 0;
                        DECLARE v_id_horario_fut INT DEFAULT NULL;
                        DECLARE v_id_depto_fut INT DEFAULT NULL;
                        DECLARE v_id_turno_fut INT DEFAULT NULL;
                        DECLARE v_fecha_fut DATE DEFAULT NULL;
                        DECLARE v_tiene_fichaje INT DEFAULT 0;
                        DECLARE v_quedan_en_puesto INT DEFAULT 0;
                        DECLARE v_id_hor_rec INT DEFAULT NULL;
                        DECLARE v_id_emp_rec INT DEFAULT NULL;
                        DECLARE v_fin_cur INT DEFAULT 0;

                        DECLARE cur_futuros CURSOR FOR
                            SELECT h.id_horario, h.id_departamento, h.id_turno, h.fecha
                              FROM horario h
                              INNER JOIN departamento d ON h.id_departamento = d.id_departamento
                             WHERE h.id_empleado = p_id_empleado
                               AND d.id_empresa = v_id_empresa_anterior
                               AND h.fecha >= CURDATE()
                               AND h.estado IN ('ASIGNADO', 'RECOLOCADO')
                             ORDER BY h.fecha ASC;

                        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_fin_cur = 1;

                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        START TRANSACTION;

                        IF p_accion NOT IN ('DESPIDO', 'BAJA_VOLUNTARIA', 'TRASLADO_SUCURSAL') THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Accion no valida. Use DESPIDO, BAJA_VOLUNTARIA o TRASLADO_SUCURSAL.';
                        END IF;

                        SET v_fin_cur = 0;
                        SELECT id_contrato, id_empresa
                          INTO v_id_contrato_activo, v_id_empresa_anterior
                          FROM contrato_empresa
                         WHERE id_empleado = p_id_empleado
                           AND motivo_baja = 'ACTIVO'
                           AND fecha_baja IS NULL
                         ORDER BY fecha_alta DESC
                         LIMIT 1;

                        IF v_fin_cur = 1 OR v_id_contrato_activo IS NULL THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: El empleado no dispone de ningun contrato ACTIVO actualmente.';
                        END IF;

                        IF p_accion = 'TRASLADO_SUCURSAL' THEN
                            IF p_id_nueva_sucursal IS NULL THEN
                                SIGNAL SQLSTATE '45000'
                                    SET MESSAGE_TEXT = 'Error: Debe indicar p_id_nueva_sucursal para realizar un TRASLADO_SUCURSAL.';
                            END IF;
                            IF p_id_nueva_sucursal = v_id_empresa_anterior THEN
                                SIGNAL SQLSTATE '45000'
                                    SET MESSAGE_TEXT = 'Error: El trabajador ya pertenece a esa misma sucursal activa.';
                            END IF;
                        END IF;

                        UPDATE contrato_empresa
                           SET fecha_baja = CURDATE(),
                               motivo_baja = p_accion
                         WHERE id_contrato = v_id_contrato_activo;

                        UPDATE permiso_departamento pd
                        INNER JOIN departamento d ON pd.id_departamento = d.id_departamento
                           SET pd.puede_trabajar = FALSE
                         WHERE pd.id_empleado = p_id_empleado
                           AND d.id_empresa = v_id_empresa_anterior;

                        IF p_accion = 'TRASLADO_SUCURSAL' THEN
                            INSERT INTO contrato_empresa (
                                id_empleado, id_empresa, fecha_alta, fecha_baja, motivo_baja
                            ) VALUES (
                                p_id_empleado, p_id_nueva_sucursal, CURDATE(), NULL, 'ACTIVO'
                            );

                            SELECT COUNT(*) INTO v_deptos_nuevos FROM departamento WHERE id_empresa = p_id_nueva_sucursal;
                            IF v_deptos_nuevos > 0 THEN
                                INSERT INTO permiso_departamento (id_empleado, id_departamento, puede_trabajar)
                                SELECT p_id_empleado,
                                       d_ord.id_departamento,
                                       IF(d_ord.rn <= 4, TRUE, FALSE)
                                  FROM (
                                      SELECT id_departamento,
                                             ROW_NUMBER() OVER (ORDER BY id_departamento ASC) AS rn
                                        FROM departamento
                                       WHERE id_empresa = p_id_nueva_sucursal
                                  ) AS d_ord
                                ON DUPLICATE KEY UPDATE
                                    puede_trabajar = VALUES(puede_trabajar);
                            END IF;
                        ELSE
                            UPDATE usuario_sesion
                               SET activo = FALSE
                             WHERE id_empleado = p_id_empleado;
                        END IF;

                        SET v_fin_cur = 0;
                        OPEN cur_futuros;
                        bucle_futuros: LOOP
                            FETCH cur_futuros INTO v_id_horario_fut, v_id_depto_fut, v_id_turno_fut, v_fecha_fut;
                            IF v_fin_cur = 1 THEN
                                LEAVE bucle_futuros;
                            END IF;

                            SELECT COUNT(*)
                              INTO v_tiene_fichaje
                              FROM fichaje f
                             WHERE f.id_horario = v_id_horario_fut
                               AND f.id_empleado = p_id_empleado;

                            IF v_tiene_fichaje > 0 THEN
                                UPDATE horario
                                   SET estado = 'AUSENTE'
                                 WHERE id_horario = v_id_horario_fut
                                   AND id_empleado = p_id_empleado;
                            ELSE
                                DELETE FROM horario
                                 WHERE id_horario = v_id_horario_fut
                                   AND id_empleado = p_id_empleado;
                            END IF;

                            SELECT COUNT(*)
                              INTO v_quedan_en_puesto
                              FROM horario h
                             WHERE h.fecha = v_fecha_fut
                               AND h.id_departamento = v_id_depto_fut
                               AND h.id_turno = v_id_turno_fut
                               AND h.estado IN ('ASIGNADO', 'RECOLOCADO');

                            IF v_quedan_en_puesto = 0 THEN
                                SET v_fin_cur = 0;
                                SET v_id_hor_rec = NULL;
                                SET v_id_emp_rec = NULL;

                                SELECT h_cand.id_horario, h_cand.id_empleado
                                  INTO v_id_hor_rec, v_id_emp_rec
                                  FROM horario h_cand
                                  INNER JOIN permiso_departamento pd
                                          ON pd.id_empleado = h_cand.id_empleado
                                         AND pd.id_departamento = v_id_depto_fut
                                  LEFT JOIN contabilizacion_rotacion cr
                                         ON cr.id_empleado = h_cand.id_empleado
                                        AND cr.id_departamento = v_id_depto_fut
                                 WHERE h_cand.fecha = v_fecha_fut
                                   AND h_cand.id_turno = v_id_turno_fut
                                   AND h_cand.id_departamento <> v_id_depto_fut
                                   AND h_cand.estado = 'ASIGNADO'
                                   AND pd.puede_trabajar = TRUE
                                   AND COALESCE((
                                       SELECT h_ayer.id_departamento
                                         FROM horario h_ayer
                                        WHERE h_ayer.id_empleado = h_cand.id_empleado
                                          AND h_ayer.fecha < v_fecha_fut
                                          AND h_ayer.estado IN ('ASIGNADO', 'RECOLOCADO')
                                        ORDER BY h_ayer.fecha DESC
                                        LIMIT 1
                                   ), -1) <> v_id_depto_fut
                                   AND (
                                       SELECT COUNT(*)
                                         FROM horario h_cnt
                                        WHERE h_cnt.fecha = v_fecha_fut
                                          AND h_cnt.id_turno = v_id_turno_fut
                                          AND h_cnt.id_departamento = h_cand.id_departamento
                                          AND h_cnt.estado IN ('ASIGNADO', 'RECOLOCADO')
                                   ) >= 2
                                 ORDER BY
                                     (
                                         SELECT COUNT(*)
                                           FROM horario h_disp
                                          WHERE h_disp.fecha = v_fecha_fut
                                            AND h_disp.id_turno = v_id_turno_fut
                                            AND h_disp.id_departamento = h_cand.id_departamento
                                            AND h_disp.estado IN ('ASIGNADO', 'RECOLOCADO')
                                     ) DESC,
                                     COALESCE(cr.veces_realizadas, 0) ASC,
                                     h_cand.id_empleado ASC
                                 LIMIT 1;

                                IF v_fin_cur = 0 AND v_id_hor_rec IS NOT NULL THEN
                                    UPDATE horario
                                       SET id_departamento = v_id_depto_fut,
                                           estado = 'RECOLOCADO'
                                     WHERE id_horario = v_id_hor_rec
                                       AND id_empleado = v_id_emp_rec;
                                END IF;
                                SET v_fin_cur = 0;
                            END IF;
                        END LOOP bucle_futuros;
                        CLOSE cur_futuros;

                        COMMIT;
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_verificar_login_usuario",
                    """
                    CREATE PROCEDURE sp_verificar_login_usuario(
                        IN p_identificador VARCHAR(60),
                        IN p_password VARCHAR(128)
                    )
                    SQL SECURITY DEFINER
                    BEGIN
                        DECLARE v_id_emp INT DEFAULT NULL;
                        DECLARE v_username VARCHAR(60) DEFAULT '';
                        DECLARE v_dni VARCHAR(20) DEFAULT '';
                        DECLARE v_nombre VARCHAR(150) DEFAULT '';
                        DECLARE v_hash CHAR(64) DEFAULT '';
                        DECLARE v_salt CHAR(32) DEFAULT '';
                        DECLARE v_rol VARCHAR(10) DEFAULT 'USUARIO';
                        DECLARE v_activo BOOLEAN DEFAULT FALSE;
                        DECLARE v_bloqueado BOOLEAN DEFAULT FALSE;
                        DECLARE v_intentos TINYINT UNSIGNED DEFAULT 0;
                        DECLARE v_ident_limpio VARCHAR(60);
                        DECLARE v_sin_datos INT DEFAULT 0;

                        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_sin_datos = 1;

                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        START TRANSACTION;

                        SET v_ident_limpio = TRIM(COALESCE(p_identificador, ''));

                        IF v_ident_limpio = '' OR COALESCE(p_password, '') = '' THEN
                            ROLLBACK;
                            SELECT 0 AS autorizado, NULL AS id_empleado, '' AS username, '' AS dni,
                                   '' AS nombre_completo, '' AS rol_app,
                                   'Debe indicar usuario/DNI y contraseña válidos.' AS mensaje;
                        ELSE
                            SELECT us.id_empleado, us.username, e.dni, e.nombre_completo,
                                   us.password_hash, us.salt, us.rol_app, us.activo,
                                   us.bloqueado, us.intentos_fallidos
                              INTO v_id_emp, v_username, v_dni, v_nombre,
                                   v_hash, v_salt, v_rol, v_activo,
                                   v_bloqueado, v_intentos
                              FROM usuario_sesion us
                              INNER JOIN empleado e ON us.id_empleado = e.id_empleado
                             WHERE LOWER(us.username) = LOWER(v_ident_limpio)
                                OR UPPER(e.dni) = UPPER(v_ident_limpio)
                             LIMIT 1;

                            IF v_sin_datos = 1 OR v_id_emp IS NULL THEN
                                ROLLBACK;
                                SELECT 0 AS autorizado, NULL AS id_empleado, '' AS username, '' AS dni,
                                       '' AS nombre_completo, '' AS rol_app,
                                       'Usuario o DNI no registrado en usuario_sesion.' AS mensaje;
                            ELSEIF v_activo = FALSE THEN
                                ROLLBACK;
                                SELECT 0 AS autorizado, v_id_emp AS id_empleado, v_username AS username, v_dni AS dni,
                                       v_nombre AS nombre_completo, v_rol AS rol_app,
                                       'Cuenta desactivada por baja o despido.' AS mensaje;
                            ELSEIF v_bloqueado = TRUE THEN
                                ROLLBACK;
                                SELECT 0 AS autorizado, v_id_emp AS id_empleado, v_username AS username, v_dni AS dni,
                                       v_nombre AS nombre_completo, v_rol AS rol_app,
                                       'Cuenta bloqueada tras 5 intentos fallidos. Contacta con RR.HH.' AS mensaje;
                            ELSEIF SHA2(CONCAT(v_salt, p_password), 256) = v_hash THEN
                                UPDATE usuario_sesion
                                   SET intentos_fallidos = 0,
                                       ultimo_acceso = NOW()
                                 WHERE id_empleado = v_id_emp;
                                COMMIT;
                                SELECT 1 AS autorizado, v_id_emp AS id_empleado, v_username AS username, v_dni AS dni,
                                       v_nombre AS nombre_completo, v_rol AS rol_app,
                                       'Acceso concedido y verificado por MySQL.' AS mensaje;
                            ELSE
                                SET v_intentos = LEAST(10, v_intentos + 1);
                                UPDATE usuario_sesion
                                   SET intentos_fallidos = v_intentos,
                                       bloqueado = IF(v_intentos >= 5, TRUE, FALSE)
                                 WHERE id_empleado = v_id_emp;
                                COMMIT;
                                SELECT 0 AS autorizado, v_id_emp AS id_empleado, v_username AS username, v_dni AS dni,
                                       v_nombre AS nombre_completo, v_rol AS rol_app,
                                       IF(v_intentos >= 5,
                                          'Contraseña incorrecta. Cuenta bloqueada tras 5 intentos fallidos.',
                                          CONCAT('Contraseña incorrecta. Intento fallido ', v_intentos, ' de 5.')
                                       ) AS mensaje;
                            END IF;
                        END IF;
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_crear_empleado_completo",
                    """
                    CREATE PROCEDURE sp_crear_empleado_completo(
                        IN p_dni VARCHAR(20),
                        IN p_nombre_completo VARCHAR(150),
                        IN p_vivienda VARCHAR(200),
                        IN p_fecha_registro DATE,
                        IN p_id_empresa INT,
                        IN p_precio_hora DECIMAL(10,2),
                        IN p_username VARCHAR(60),
                        IN p_password_inicial VARCHAR(128)
                    )
                    SQL SECURITY DEFINER
                    BEGIN
                        DECLARE v_nuevo_id INT DEFAULT NULL;
                        DECLARE v_deptos_emp INT DEFAULT 0;
                        DECLARE v_salt CHAR(32);
                        DECLARE v_pass_efec VARCHAR(128);
                        DECLARE v_user_limpio VARCHAR(60);

                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        START TRANSACTION;

                        IF TRIM(COALESCE(p_dni, '')) = ''
                           OR TRIM(COALESCE(p_nombre_completo, '')) = ''
                           OR TRIM(COALESCE(p_vivienda, '')) = '' THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: DNI, nombre_completo y vivienda son obligatorios.';
                        END IF;

                        IF p_precio_hora IS NULL OR p_precio_hora < 10.00 THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: El precio_hora minimo permitido por convenio es 10.00 EUR.';
                        END IF;

                        INSERT INTO empleado (dni, nombre_completo, vivienda, fecha_registro)
                        VALUES (TRIM(p_dni), TRIM(p_nombre_completo), TRIM(p_vivienda), p_fecha_registro);

                        SET v_nuevo_id = LAST_INSERT_ID();

                        INSERT INTO contrato_empresa (id_empleado, id_empresa, fecha_alta, fecha_baja, motivo_baja)
                        VALUES (v_nuevo_id, p_id_empresa, p_fecha_registro, NULL, 'ACTIVO');

                        INSERT INTO salario_historico (id_empleado, precio_hora, fecha_inicio, fecha_fin)
                        VALUES (v_nuevo_id, ROUND(p_precio_hora, 2), p_fecha_registro, NULL);

                        SELECT COUNT(*) INTO v_deptos_emp FROM departamento WHERE id_empresa = p_id_empresa;

                        IF v_deptos_emp > 0 THEN
                            INSERT IGNORE INTO permiso_departamento (id_empleado, id_departamento, puede_trabajar)
                            SELECT v_nuevo_id, d_ord.id_departamento, IF(d_ord.rn <= 4, TRUE, FALSE)
                              FROM (
                                  SELECT id_departamento, ROW_NUMBER() OVER (ORDER BY id_departamento ASC) AS rn
                                    FROM departamento WHERE id_empresa = p_id_empresa
                              ) AS d_ord;
                        ELSE
                            INSERT IGNORE INTO permiso_departamento (id_empleado, id_departamento, puede_trabajar)
                            SELECT v_nuevo_id, d_ord.id_departamento, IF(d_ord.rn <= 4, TRUE, FALSE)
                              FROM (
                                  SELECT id_departamento, ROW_NUMBER() OVER (ORDER BY id_departamento ASC) AS rn
                                    FROM departamento WHERE id_departamento BETWEEN 1 AND 9
                              ) AS d_ord;
                        END IF;

                        SET v_user_limpio = NULLIF(LOWER(TRIM(COALESCE(p_username, ''))), '');
                        SET v_pass_efec   = NULLIF(COALESCE(p_password_inicial, ''), '');

                        IF v_user_limpio IS NOT NULL OR v_pass_efec IS NOT NULL THEN
                            SET v_salt = LOWER(HEX(RANDOM_BYTES(16)));
                            UPDATE usuario_sesion
                               SET username = COALESCE(v_user_limpio, username),
                                   salt = v_salt,
                                   password_hash = SHA2(CONCAT(v_salt, COALESCE(v_pass_efec, 'Emp2026!')), 256),
                                   intentos_fallidos = 0,
                                   bloqueado = FALSE,
                                   activo = TRUE
                             WHERE id_empleado = v_nuevo_id;
                        END IF;

                        COMMIT;

                        SELECT v_nuevo_id AS id_empleado;
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_registrar_o_actualizar_fichaje",
                    """
                    CREATE PROCEDURE sp_registrar_o_actualizar_fichaje(
                        IN p_id_fichaje INT,
                        IN p_id_empleado INT,
                        IN p_id_empresa INT,
                        IN p_hora_entrada DATETIME,
                        IN p_hora_salida DATETIME
                    )
                    SQL SECURITY DEFINER
                    BEGIN
                        DECLARE v_id_fich_dia INT DEFAULT 0;
                        DECLARE v_existe INT DEFAULT 0;

                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        IF p_hora_entrada IS NULL OR p_hora_salida IS NULL THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: Debe indicar hora_entrada y hora_salida.';
                        END IF;

                        IF p_hora_salida <= p_hora_entrada THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: La hora de salida debe ser posterior a la hora de entrada.';
                        END IF;

                        START TRANSACTION;

                        IF p_id_fichaje IS NOT NULL AND p_id_fichaje > 0 THEN
                            SELECT COUNT(*)
                              INTO v_existe
                              FROM fichaje
                             WHERE id_fichaje = p_id_fichaje
                               AND id_empleado = p_id_empleado;

                            IF v_existe = 0 THEN
                                SIGNAL SQLSTATE '45000'
                                    SET MESSAGE_TEXT = 'Error: No se encontro el fichaje indicado para actualizar.';
                            END IF;

                            UPDATE fichaje
                               SET hora_entrada = p_hora_entrada,
                                   hora_salida  = p_hora_salida
                             WHERE id_fichaje = p_id_fichaje
                               AND id_empleado = p_id_empleado;
                        ELSE
                            SET v_id_fich_dia = CAST(DATE_FORMAT(DATE(p_hora_entrada), '%Y%m%d') AS UNSIGNED);

                            INSERT INTO fichaje (id_fichaje, id_empleado, id_empresa, id_horario, hora_entrada, hora_salida, minutos_extra)
                            VALUES (v_id_fich_dia, p_id_empleado, p_id_empresa, NULL, p_hora_entrada, p_hora_salida, 0)
                            ON DUPLICATE KEY UPDATE
                                id_empresa   = VALUES(id_empresa),
                                hora_entrada = VALUES(hora_entrada),
                                hora_salida  = VALUES(hora_salida);
                        END IF;

                        COMMIT;

                        CALL sp_calcular_nomina_mensual(p_id_empresa, YEAR(p_hora_entrada), MONTH(p_hora_entrada));
                    END
                    """,
                    "DROP PROCEDURE IF EXISTS sp_gestionar_cuenta_usuario",
                    """
                    CREATE PROCEDURE sp_gestionar_cuenta_usuario(
                        IN p_id_empleado INT,
                        IN p_nueva_password VARCHAR(128),
                        IN p_desbloquear BOOLEAN,
                        IN p_activo BOOLEAN
                    )
                    SQL SECURITY DEFINER
                    BEGIN
                        DECLARE v_salt CHAR(32);
                        DECLARE v_existe INT DEFAULT 0;

                        DECLARE EXIT HANDLER FOR SQLEXCEPTION
                        BEGIN
                            ROLLBACK;
                            RESIGNAL;
                        END;

                        START TRANSACTION;

                        SELECT COUNT(*) INTO v_existe FROM usuario_sesion WHERE id_empleado = p_id_empleado;
                        IF v_existe = 0 THEN
                            SIGNAL SQLSTATE '45000'
                                SET MESSAGE_TEXT = 'Error: El trabajador no tiene cuenta registrada en usuario_sesion.';
                        END IF;

                        UPDATE usuario_sesion
                           SET activo = COALESCE(p_activo, activo),
                               intentos_fallidos = IF(COALESCE(p_desbloquear, FALSE) = TRUE, 0, intentos_fallidos),
                               bloqueado = IF(COALESCE(p_desbloquear, FALSE) = TRUE, FALSE, bloqueado)
                         WHERE id_empleado = p_id_empleado;

                        IF NULLIF(COALESCE(p_nueva_password, ''), '') IS NOT NULL THEN
                            SET v_salt = LOWER(HEX(RANDOM_BYTES(16)));
                            UPDATE usuario_sesion
                               SET salt = v_salt,
                                   password_hash = SHA2(CONCAT(v_salt, p_nueva_password), 256)
                             WHERE id_empleado = p_id_empleado;
                        END IF;

                        COMMIT;
                    END
                    """,
            ]
            idx_r = 0
            total_r = len(rutinas_ddl)
            while idx_r < total_r:
                stmt_r = rutinas_ddl[idx_r]
                if stmt_r.strip().upper().startswith("DROP ") and (idx_r + 1) < total_r:
                    grupo_r = [stmt_r, rutinas_ddl[idx_r + 1]]
                    idx_r += 2
                else:
                    grupo_r = [stmt_r]
                    idx_r += 1
                try:
                    self._ejecutar_ddl_seguro(grupo_r)
                except Exception:
                    pass
            try:
                df_oct = self.consultar_df("SELECT COUNT(*) AS c FROM horario WHERE fecha BETWEEN '2026-10-01' AND '2026-10-31';")
                if not df_oct.empty and int(df_oct.iloc[0]["c"]) == 0:
                    self._ejecutar_ddl_seguro(["CALL sp_generar_horario_mes_completo(1, 2026, 10)"])
            except Exception:
                pass

            # 6. Seguridad DCL de mínimo privilegio para 'usuario' y 'empleado_terminal'
            sentencias_dcl = [
                "REVOKE SELECT ON sistema_horarios_pro.* FROM 'usuario'",
                "REVOKE SELECT ON sistema_horarios_pro.* FROM 'empleado_terminal'@'localhost'",
            ]
            tablas_usr = [
                "empresa", "departamento", "zona", "turno", "necesidad_turno",
                "empleado", "contrato_empresa", "ausencia", "permiso_departamento",
                "contabilizacion_rotacion", "horario", "fichaje", "salario_historico",
                "nomina", "excepcion_acceso", "acceso_zona",
                "info_tablas", "registros_tablas", "estructura_bbdd",
                "v_huecos_sin_cubrir", "v_matriz_puestos_plano", "v_historial_horarios",
                "v_usuario_mi_ficha", "v_usuario_mi_horario", "v_usuario_mis_fichajes",
                "v_usuario_mis_accesos", "v_resumen_sueldo_mensual", "v_historico_trabajadores",
            ]
            for dest_u in ("'usuario'", "'empleado_terminal'@'localhost'"):
                for t_u in tablas_usr:
                    sentencias_dcl.append("GRANT SELECT ON sistema_horarios_pro.{0} TO {1}".format(t_u, dest_u))
                sentencias_dcl.append("GRANT INSERT, UPDATE ON sistema_horarios_pro.fichaje TO {0}".format(dest_u))
                sentencias_dcl.append("GRANT INSERT ON sistema_horarios_pro.acceso_zona TO {0}".format(dest_u))
                sentencias_dcl.append("GRANT EXECUTE ON FUNCTION sistema_horarios_pro.fn_horas_trabajadas TO {0}".format(dest_u))
                sentencias_dcl.append("GRANT EXECUTE ON FUNCTION sistema_horarios_pro.fn_porcentaje_accesos_permitidos TO {0}".format(dest_u))
                sentencias_dcl.append("GRANT EXECUTE ON FUNCTION sistema_horarios_pro.fn_obtener_depto_rotacion TO {0}".format(dest_u))
                sentencias_dcl.append("GRANT EXECUTE ON PROCEDURE sistema_horarios_pro.sp_verificar_login_usuario TO {0}".format(dest_u))
                sentencias_dcl.append("GRANT EXECUTE ON PROCEDURE sistema_horarios_pro.sp_registrar_o_actualizar_fichaje TO {0}".format(dest_u))
            sentencias_dcl.append("FLUSH PRIVILEGES")
            for stmt_dcl in sentencias_dcl:
                try:
                    self._ejecutar_ddl_seguro([stmt_dcl])
                except Exception:
                    pass
        except Exception:
            pass

    def cerrar(self):
        if self._esta_conectado():
            try:
                self.conn.close()
            except Exception:
                pass
            self.conn = None

    def consultar_df(self, sql, params=None):
        if not self._esta_conectado():
            raise RuntimeError("No hay conexión activa con el servidor MySQL.")
        cursor = self._obtener_cursor(diccionario=True)
        try:
            cursor.execute(sql, params or ())
            filas = cursor.fetchall()
            if not filas and cursor.description:
                cols = [desc[0] for desc in cursor.description]
                return pd.DataFrame(columns=cols)
            return pd.DataFrame(filas)
        finally:
            cursor.close()

    def ejecutar_dml(self, sql, params=None):
        if not self._esta_conectado():
            raise RuntimeError("No hay conexión activa con el servidor MySQL.")
        cursor = self._obtener_cursor(diccionario=False)
        try:
            cursor.execute(sql, params or ())
            try:
                while cursor.nextset():
                    pass
            except Exception:
                pass
            self.conn.commit()
            return cursor.rowcount
        except Exception:
            self.conn.rollback()
            raise
        finally:
            cursor.close()

    def llamar_sp_consulta(self, nombre_sp, params=(), ocultar_ultimo_indice=None):
        """Invoca un Stored Procedure con parámetros vinculados y devuelve su resultset como DataFrame."""
        if not self._esta_conectado():
            raise RuntimeError("No hay conexión activa con el servidor MySQL.")
        sp_ok = _validar_identificador_sql(nombre_sp)
        params_t = tuple(params or ())
        args_vis = []
        for idx_p, val_p in enumerate(params_t):
            if ocultar_ultimo_indice is not None and idx_p in ocultar_ultimo_indice:
                args_vis.append("'***'")
            else:
                args_vis.append(_formatear_valor_sql(val_p))
        self.ultimo_sql_ejecutado = "CALL `{0}`({1});".format(sp_ok, ", ".join(args_vis))

        cursor = self._obtener_cursor(diccionario=True)
        try:
            filas = []
            cols = []
            if CONECTOR_NOMBRE == "mysql-connector-python":
                cursor.callproc(sp_ok, params_t)
                for res in cursor.stored_results():
                    filas = res.fetchall()
                    if res.description:
                        cols = [desc[0] for desc in res.description]
            else:
                placeholders = ", ".join(["%s"] * len(params_t))
                cursor.execute("CALL `{0}`({1});".format(sp_ok, placeholders), params_t)
                filas = cursor.fetchall()
                cols = [desc[0] for desc in cursor.description] if cursor.description else []
                try:
                    while cursor.nextset():
                        pass
                except Exception:
                    pass
            self.conn.commit()
            if not filas:
                return pd.DataFrame(columns=cols) if cols else pd.DataFrame()
            if isinstance(filas[0], dict):
                return pd.DataFrame(filas)
            return pd.DataFrame(filas, columns=cols if cols else None)
        except Exception:
            self.conn.rollback()
            raise
        finally:
            cursor.close()

    def _validar_nombre_objeto(self, nombre_objeto):
        _validar_identificador_sql(nombre_objeto)
        df_objs = self.listar_tablas_y_vistas()
        nombres = set(df_objs["nombre"].tolist())
        if nombre_objeto not in nombres:
            raise ValueError("La tabla o vista '{0}' no existe en {1}.".format(
                nombre_objeto, self.config["database"]
            ))

    def listar_tablas_y_vistas(self):
        sql = """
            SELECT TABLE_NAME AS nombre, TABLE_TYPE AS tipo, TABLE_ROWS AS filas_aprox
              FROM information_schema.TABLES
             WHERE TABLE_SCHEMA = %s
             ORDER BY TABLE_TYPE ASC, TABLE_NAME ASC;
        """
        return self.consultar_df(sql, (self.config["database"],))

    def obtener_columnas_tabla(self, nombre_tabla):
        self._validar_nombre_objeto(nombre_tabla)
        return self.consultar_df("SHOW COLUMNS FROM `{0}`;".format(nombre_tabla))

    def ver_tabla(self, nombre_tabla, limite=500):
        self._validar_nombre_objeto(nombre_tabla)
        sql = "SELECT * FROM `{0}` LIMIT %s;".format(nombre_tabla)
        self.ultimo_sql_ejecutado = "SELECT * FROM `{0}` LIMIT {1};".format(nombre_tabla, int(limite))
        return self.consultar_df(sql, (int(limite),))

    def actualizar_fila_por_pk(self, nombre_tabla, pk_pares, col_objetivo, nuevo_valor):
        return self.actualizar_fila_completa_por_pk(nombre_tabla, pk_pares, {col_objetivo: nuevo_valor})

    def actualizar_fila_completa_por_pk(self, nombre_tabla, pk_pares, dict_cambios):
        self._validar_nombre_objeto(nombre_tabla)
        df_cols = self.obtener_columnas_tabla(nombre_tabla)
        cols_info = {}
        pks_set = set()
        for _, row in df_cols.iterrows():
            c_nom = str(row["Field"])
            cols_info[c_nom] = row
            if str(row["Key"]) == "PRI":
                pks_set.add(c_nom)
        cols_validas = set(cols_info.keys())

        if not pk_pares:
            raise ValueError("No se ha identificado la clave primaria de la fila.")

        set_partes = []
        set_vals = []
        set_legibles = []
        for col_obj, val_obj in dict_cambios.items():
            if col_obj in pks_set:
                continue
            if col_obj not in cols_validas:
                raise ValueError("Columna objetivo '{0}' no válida.".format(col_obj))
            es_nula = str(cols_info[col_obj]["Null"]).upper() == "YES"
            texto_v = "" if val_obj is None else str(val_obj).strip()
            if val_obj is None or texto_v.upper() == "NULL" or (texto_v == "" and es_nula):
                v_param = None
            else:
                v_param = texto_v
            set_partes.append("`{0}` = %s".format(col_obj))
            set_vals.append(v_param)
            set_legibles.append("`{0}` = {1}".format(col_obj, _formatear_valor_sql(v_param)))

        if not set_partes:
            raise ValueError("No hay cambios editables (el identificador PK está bloqueado).")

        where_partes = []
        where_vals = []
        where_legibles = []
        for col_pk, val_pk in pk_pares:
            if col_pk not in cols_validas:
                raise ValueError("Columna PK no válida.")
            where_partes.append("`{0}` = %s".format(col_pk))
            where_vals.append(val_pk)
            where_legibles.append("`{0}` = {1}".format(col_pk, _formatear_valor_sql(val_pk)))

        sql = "UPDATE `{0}` SET {1} WHERE {2};".format(
            nombre_tabla, ", ".join(set_partes), " AND ".join(where_partes)
        )
        self.ultimo_sql_ejecutado = "UPDATE `{0}` SET {1} WHERE {2};".format(
            nombre_tabla, ", ".join(set_legibles), " AND ".join(where_legibles)
        )
        return self.ejecutar_dml(sql, tuple(set_vals + where_vals))

    def insertar_fila_tabla(self, nombre_tabla, dict_valores):
        self._validar_nombre_objeto(nombre_tabla)
        df_cols = self.obtener_columnas_tabla(nombre_tabla)
        cols_info = {}
        for _, row in df_cols.iterrows():
            cols_info[str(row["Field"])] = row

        cols_insert = []
        vals_insert = []
        vals_legibles = []
        for col, val in dict_valores.items():
            if col not in cols_info:
                continue
            extra = str(cols_info[col]["Extra"]).lower()
            es_nula = str(cols_info[col]["Null"]).upper() == "YES"
            texto_val = str(val).strip()
            if "auto_increment" in extra and texto_val == "":
                continue
            if texto_val == "" and str(cols_info[col]["Default"]) != "None" and not _es_nulo(cols_info[col]["Default"]):
                continue
            if texto_val.upper() == "NULL" or (texto_val == "" and es_nula):
                cols_insert.append("`{0}`".format(col))
                vals_insert.append(None)
                vals_legibles.append("NULL")
            else:
                cols_insert.append("`{0}`".format(col))
                vals_insert.append(texto_val)
                vals_legibles.append(_formatear_valor_sql(texto_val))

        if not cols_insert:
            raise ValueError("Debes rellenar al menos un campo válido para insertar.")

        placeholders = ", ".join(["%s"] * len(cols_insert))
        sql = "INSERT INTO `{0}` ({1}) VALUES ({2});".format(
            nombre_tabla, ", ".join(cols_insert), placeholders
        )
        self.ultimo_sql_ejecutado = "INSERT INTO `{0}` ({1}) VALUES ({2});".format(
            nombre_tabla, ", ".join(cols_insert), ", ".join(vals_legibles)
        )
        return self.ejecutar_dml(sql, tuple(vals_insert))

    def eliminar_fila_por_pk(self, nombre_tabla, pk_pares):
        self._validar_nombre_objeto(nombre_tabla)
        df_cols = self.obtener_columnas_tabla(nombre_tabla)
        cols_validas = set(df_cols["Field"].tolist())
        if not pk_pares:
            raise ValueError("No se encontró clave primaria para eliminar.")
        where_partes = []
        where_vals = []
        where_legibles = []
        for col_pk, val_pk in pk_pares:
            if col_pk not in cols_validas:
                raise ValueError("Columna PK no válida.")
            where_partes.append("`{0}` = %s".format(col_pk))
            where_vals.append(val_pk)
            where_legibles.append("`{0}` = {1}".format(col_pk, _formatear_valor_sql(val_pk)))
        sql = "DELETE FROM `{0}` WHERE {1};".format(nombre_tabla, " AND ".join(where_partes))
        self.ultimo_sql_ejecutado = "DELETE FROM `{0}` WHERE {1};".format(nombre_tabla, " AND ".join(where_legibles))
        return self.ejecutar_dml(sql, tuple(where_vals))

    def obtener_empleados_lista(self):
        df = self.consultar_df("SELECT id_empleado, nombre_completo FROM empleado ORDER BY id_empleado ASC;")
        if df.empty:
            return []
        return [(int(row["id_empleado"]), str(row["nombre_completo"])) for _, row in df.iterrows()]

    def obtener_empleados_con_rol(self):
        try:
            df = self.consultar_df(
                """
                SELECT id_empleado,
                       nombre_completo,
                       rol_app
                  FROM v_usuario_mi_ficha
                 ORDER BY (rol_app = 'ADMIN') DESC, id_empleado ASC;
                """
            )
            if not df.empty:
                return [
                    (int(row["id_empleado"]), str(row["nombre_completo"]), str(row["rol_app"]))
                    for _, row in df.iterrows()
                ]
        except Exception:
            pass
        return [(eid, nom, "ADMIN" if eid == 24 else "USUARIO") for eid, nom in self.obtener_empleados_lista()]

    def obtener_empresas_lista(self):
        df = self.consultar_df("SELECT id_empresa, nombre FROM empresa ORDER BY id_empresa ASC;")
        if df.empty:
            return [(1, "Sucursal Principal")]
        return [(int(row["id_empresa"]), str(row["nombre"])) for _, row in df.iterrows()]

    def obtener_ficha_empleados(self):
        sql = "SELECT * FROM v_usuario_mi_ficha ORDER BY id_empleado ASC;"
        self.ultimo_sql_ejecutado = sql
        return self.consultar_df(sql)

    def obtener_historico_trabajadores(self):
        sql_vista = "SELECT * FROM v_historico_trabajadores;"
        sql_select_directo = """
            SELECT
                ce.id_contrato,
                e.id_empleado,
                e.dni,
                e.nombre_completo,
                emp.id_empresa,
                emp.nombre AS sucursal,
                ce.fecha_alta,
                ce.fecha_baja,
                ce.motivo_baja AS estado_movimiento,
                e.fecha_registro AS fecha_alta_grupo,
                TIMESTAMPDIFF(YEAR, e.fecha_registro, COALESCE(ce.fecha_baja, CURDATE())) AS `años_antiguedad`,
                DATEDIFF(COALESCE(ce.fecha_baja, CURDATE()), ce.fecha_alta) AS dias_en_sucursal
            FROM contrato_empresa ce
            INNER JOIN empleado e   ON ce.id_empleado = e.id_empleado
            INNER JOIN empresa emp  ON ce.id_empresa = emp.id_empresa
            ORDER BY (ce.motivo_baja = 'ACTIVO' AND ce.fecha_baja IS NULL) DESC,
                     COALESCE(ce.fecha_baja, ce.fecha_alta) DESC,
                     ce.id_contrato DESC;
        """
        self.ultimo_sql_ejecutado = sql_vista
        try:
            return self.consultar_df(sql_vista)
        except Exception:
            try:
                self._ejecutar_ddl_seguro([
                    "CREATE OR REPLACE VIEW v_historico_trabajadores AS " + sql_select_directo.strip().rstrip(";")
                ])
                return self.consultar_df(sql_vista)
            except Exception:
                self.ultimo_sql_ejecutado = sql_select_directo.strip()
                return self.consultar_df(sql_select_directo)

    def crear_empleado(self, dni, nombre_completo, vivienda, fecha_registro, id_empresa, precio_hora, username="", password_inicial=""):
        df_res = self.llamar_sp_consulta(
            "sp_crear_empleado_completo",
            (
                str(dni or "").strip(),
                str(nombre_completo or "").strip(),
                str(vivienda or "").strip(),
                str(fecha_registro or "").strip(),
                int(id_empresa),
                round(float(precio_hora), 2),
                str(username or "").strip(),
                "" if password_inicial is None else str(password_inicial),
            ),
            ocultar_ultimo_indice=(7,),
        )
        if df_res is None or df_res.empty:
            raise RuntimeError("MySQL no devolvió el identificador del nuevo empleado.")
        return int(df_res.iloc[0]["id_empleado"])

    def gestionar_cuenta_usuario(self, id_empleado, nueva_password="", desbloquear=False, activo=True):
        pwd_l = "" if nueva_password is None else str(nueva_password)
        self.ultimo_sql_ejecutado = "CALL `sp_gestionar_cuenta_usuario`({0}, '***', {1}, {2});".format(
            int(id_empleado), 1 if desbloquear else 0, 1 if activo else 0
        )
        return self.ejecutar_dml(
            "CALL sp_gestionar_cuenta_usuario(%s, %s, %s, %s);",
            (int(id_empleado), pwd_l, 1 if desbloquear else 0, 1 if activo else 0),
        )

    def actualizar_datos_empleado(self, id_empleado, dni, nombre_completo, vivienda, fecha_registro, precio_hora=None):
        id_e = int(id_empleado)
        dni_l = str(dni).strip()
        nom_l = str(nombre_completo).strip()
        viv_l = str(vivienda).strip()
        fch_l = str(fecha_registro).strip()
        if not dni_l or not nom_l or not viv_l:
            raise ValueError("DNI, Nombre completo y Vivienda son obligatorios.")

        if not self._esta_conectado():
            raise RuntimeError("No hay conexión activa con MySQL.")
        cursor = self._obtener_cursor(diccionario=False)
        try:
            cursor.execute(
                "UPDATE empleado SET dni = %s, nombre_completo = %s, vivienda = %s, fecha_registro = %s WHERE id_empleado = %s;",
                (dni_l, nom_l, viv_l, fch_l, id_e),
            )
            if precio_hora is not None and str(precio_hora).strip() != "":
                p_f = round(float(precio_hora), 2)
                if p_f < 10.00:
                    raise ValueError("El precio/hora mínimo es 10.00 EUR.")
                cursor.execute(
                    "UPDATE salario_historico SET precio_hora = %s WHERE id_empleado = %s AND fecha_fin IS NULL;",
                    (p_f, id_e),
                )
            self.conn.commit()
            return 1
        except Exception:
            self.conn.rollback()
            raise
        finally:
            cursor.close()

    def obtener_matriz_puestos_plano(self):
        sql = "SELECT * FROM v_matriz_puestos_plano ORDER BY id_empleado ASC;"
        self.ultimo_sql_ejecutado = sql
        df = self.consultar_df(sql)
        if df.empty:
            return df
        mapa_cols = {
            "sec_1_oficinas": SECCIONES_9_PLANO[1][0],
            "sec_2_produccion": SECCIONES_9_PLANO[2][0],
            "sec_3_maquinaria": SECCIONES_9_PLANO[3][0],
            "sec_4_almacen_materias_primas": SECCIONES_9_PLANO[4][0],
            "sec_5_almacen_prod_terminado": SECCIONES_9_PLANO[5][0],
            "sec_6_mantenimiento": SECCIONES_9_PLANO[6][0],
            "sec_7_laboratorio_calidad": SECCIONES_9_PLANO[7][0],
            "sec_8_residuos": SECCIONES_9_PLANO[8][0],
            "sec_9_sala_calderas": SECCIONES_9_PLANO[9][0],
            "total_secciones_habilitadas": "TOTAL_SECCIONES_SI",
            "polivalencia_pct": "POLIVALENCIA_%",
        }
        return df.rename(columns=mapa_cols)

    def obtener_historial_horarios(self, id_empleado=None, fecha=None, fecha_inicio=None, fecha_fin=None, solo_historial=None):
        if solo_historial is True:
            sql = "SELECT * FROM v_historial_horarios WHERE 1=1"
            params = []
            if id_empleado is not None:
                sql += " AND id_empleado = %s"
                params.append(int(id_empleado))
            if fecha is not None and str(fecha).strip() != "":
                sql += " AND fecha = %s"
                params.append(str(fecha).strip())
            if fecha_inicio is not None and fecha_fin is not None:
                sql += " AND fecha BETWEEN %s AND %s"
                params.append(str(fecha_inicio))
                params.append(str(fecha_fin))
            sql += " ORDER BY fecha DESC, id_empleado ASC;"
        else:
            sql = """
                SELECT
                    h.id_horario,
                    h.fecha,
                    e.id_empleado,
                    e.dni,
                    e.nombre_completo,
                    d_act.nombre AS seccion_asignada_actual,
                    COALESCE(d_ant.nombre, 'SIN CAMBIO (SECCION ORIGINAL)') AS seccion_anterior_recolocacion,
                    t.nombre_turno,
                    t.hora_inicio,
                    t.hora_fin,
                    h.estado,
                    h.en_historial,
                    IF(h.en_historial, 'HISTORIAL (>1 AÑO)', 'ACTIVO (<1 AÑO)') AS ciclo_retencion,
                    h.fecha_envio_historial,
                    h.fecha_asignacion,
                    h.ultima_modificacion
                FROM horario h
                INNER JOIN empleado e          ON h.id_empleado = e.id_empleado
                INNER JOIN departamento d_act  ON h.id_departamento = d_act.id_departamento
                LEFT JOIN departamento d_ant   ON h.id_departamento_anterior = d_ant.id_departamento
                INNER JOIN turno t             ON h.id_turno = t.id_turno
                WHERE 1=1
            """
            params = []
            if id_empleado is not None:
                sql += " AND e.id_empleado = %s"
                params.append(int(id_empleado))
            if fecha is not None and str(fecha).strip() != "":
                sql += " AND h.fecha = %s"
                params.append(str(fecha).strip())
            if fecha_inicio is not None and fecha_fin is not None:
                sql += " AND h.fecha BETWEEN %s AND %s"
                params.append(str(fecha_inicio))
                params.append(str(fecha_fin))
            if solo_historial is False:
                sql += " AND h.en_historial = 0"
            sql += " ORDER BY h.fecha DESC, h.id_empleado ASC;"

        self.ultimo_sql_ejecutado = sql.strip()
        try:
            df = self.consultar_df(sql, tuple(params))
        except Exception:
            sql_fb = """
                SELECT
                    h.id_horario,
                    h.fecha,
                    e.id_empleado,
                    e.dni,
                    e.nombre_completo,
                    d_act.nombre AS seccion_asignada_actual,
                    COALESCE(d_ant.nombre, 'SIN CAMBIO (SECCION ORIGINAL)') AS seccion_anterior_recolocacion,
                    t.nombre_turno,
                    t.hora_inicio,
                    t.hora_fin,
                    CASE WHEN h.estado = 'COMPLETADO' THEN 'ASIGNADO' ELSE h.estado END AS estado,
                    IF(h.fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR), 1, 0) AS en_historial,
                    IF(h.fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR), 'HISTORIAL (>1 AÑO)', 'ACTIVO (<1 AÑO)') AS ciclo_retencion,
                    NULL AS fecha_envio_historial,
                    h.fecha_asignacion,
                    h.ultima_modificacion
                FROM horario h
                INNER JOIN empleado e          ON h.id_empleado = e.id_empleado
                INNER JOIN departamento d_act  ON h.id_departamento = d_act.id_departamento
                LEFT JOIN departamento d_ant   ON h.id_departamento_anterior = d_ant.id_departamento
                INNER JOIN turno t             ON h.id_turno = t.id_turno
                WHERE 1=1
            """
            params_fb = []
            if id_empleado is not None:
                sql_fb += " AND e.id_empleado = %s"
                params_fb.append(int(id_empleado))
            if fecha is not None and str(fecha).strip() != "":
                sql_fb += " AND h.fecha = %s"
                params_fb.append(str(fecha).strip())
            if fecha_inicio is not None and fecha_fin is not None:
                sql_fb += " AND h.fecha BETWEEN %s AND %s"
                params_fb.append(str(fecha_inicio))
                params_fb.append(str(fecha_fin))
            if solo_historial is True:
                sql_fb += " AND h.fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)"
            elif solo_historial is False:
                sql_fb += " AND h.fecha > DATE_SUB(CURDATE(), INTERVAL 1 YEAR)"
            sql_fb += " ORDER BY h.fecha DESC, h.id_empleado ASC;"
            df = self.consultar_df(sql_fb, tuple(params_fb))

        if df is not None and not df.empty and "estado" in df.columns:
            df["estado"] = df["estado"].replace({"COMPLETADO": "ASIGNADO"})
        return df

    def archivar_horarios_antiguos(self):
        return self.ejecutar_dml("CALL sp_mantenimiento_anual_y_rotacion();")

    def auditar_accesos_salas(self):
        sql = "SELECT * FROM v_usuario_mis_accesos ORDER BY fecha_hora DESC, id_acceso DESC;"
        self.ultimo_sql_ejecutado = sql
        return self.consultar_df(sql)

    def listar_excepciones_autorizadas(self):
        sql = """
            SELECT
                ex.id_excepcion,
                ex.fecha_validez,
                ex.id_empleado,
                trab.nombre_completo AS empleado_autorizado,
                z.nombre_zona AS sala_plano,
                ex.autorizado_por,
                jefe.nombre_completo AS jefe_autorizador,
                ex.tipo AS explicacion_guardada
            FROM excepcion_acceso ex
            INNER JOIN empleado trab ON ex.id_empleado = trab.id_empleado
            INNER JOIN empleado jefe ON ex.autorizado_por = jefe.id_empleado
            INNER JOIN zona z        ON ex.id_zona = z.id_zona
            ORDER BY ex.fecha_validez DESC, ex.id_excepcion DESC;
        """
        return self.consultar_df(sql)

    def autorizar_excepcion_sala(self, id_empleado, id_zona, autorizado_por, fecha_validez, explicacion, registrar_paso_ahora=True, fecha_hora_paso=None):
        id_emp = int(id_empleado)
        id_z = int(id_zona)
        id_jefe = int(autorizado_por)
        exp_txt = str(explicacion or "").strip()
        fch_val = str(fecha_validez or "").strip()[:10]
        self.ultimo_sql_ejecutado = (
            "INSERT INTO excepcion_acceso (id_empleado, id_zona, tipo, autorizado_por, fecha_validez) "
            "VALUES ({0}, {1}, {2}, {3}, '{4}');"
        ).format(id_emp, id_z, _formatear_valor_sql(exp_txt[:150]), id_jefe, fch_val)
        self.ejecutar_dml(
            "INSERT INTO excepcion_acceso (id_empleado, id_zona, tipo, autorizado_por, fecha_validez) VALUES (%s, %s, %s, %s, %s);",
            (id_emp, id_z, exp_txt[:150], id_jefe, fch_val),
        )
        if registrar_paso_ahora:
            fh = fecha_hora_paso or "{0} 10:00:00".format(fch_val)
            return self.registrar_entrada_sala(id_emp, id_z, fh)
        return self.listar_excepciones_autorizadas()

    def actualizar_motivo_excepcion(self, id_excepcion, nuevo_motivo):
        id_exc = int(id_excepcion)
        motivo_l = str(nuevo_motivo or "").strip()[:150]
        self.ultimo_sql_ejecutado = "UPDATE excepcion_acceso SET tipo = {0} WHERE id_excepcion = {1};".format(
            _formatear_valor_sql(motivo_l), id_exc
        )
        return self.ejecutar_dml(
            "UPDATE excepcion_acceso SET tipo = %s WHERE id_excepcion = %s;",
            (motivo_l, id_exc),
        )

    def actualizar_excepcion_sala(self, id_excepcion, id_empleado, id_zona, autorizado_por, fecha_validez, explicacion):
        id_exc = int(id_excepcion)
        id_emp = int(id_empleado)
        id_z = int(id_zona)
        id_jefe = int(autorizado_por)
        exp_txt = str(explicacion or "").strip()[:150]
        fch_val = str(fecha_validez or "").strip()[:10]
        self.ultimo_sql_ejecutado = (
            "UPDATE excepcion_acceso SET id_empleado = {0}, id_zona = {1}, autorizado_por = {2}, "
            "fecha_validez = '{3}', tipo = {4} WHERE id_excepcion = {5};"
        ).format(id_emp, id_z, id_jefe, fch_val, _formatear_valor_sql(exp_txt), id_exc)
        return self.ejecutar_dml(
            "UPDATE excepcion_acceso SET id_empleado = %s, id_zona = %s, autorizado_por = %s, fecha_validez = %s, tipo = %s WHERE id_excepcion = %s;",
            (id_emp, id_z, id_jefe, fch_val, exp_txt, id_exc),
        )

    def registrar_entrada_sala(self, id_empleado, id_zona, fecha_hora=None):
        if not fecha_hora:
            fecha_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.ejecutar_dml(
            "INSERT INTO acceso_zona (id_empleado, id_zona, fecha_hora) VALUES (%s, %s, %s);",
            (int(id_empleado), int(id_zona), fecha_hora),
        )
        sql_check = """
            SELECT
                az.id_acceso,
                e.nombre_completo AS empleado,
                z.nombre_zona AS sala_del_plano,
                az.fecha_hora,
                az.validacion_horario AS enum_detectado,
                az.origen,
                IF(az.permitido, 'SI', 'NO') AS permitido,
                COALESCE(ex.tipo, '') AS explicacion_autorizacion
            FROM acceso_zona az
            INNER JOIN empleado e         ON az.id_empleado = e.id_empleado
            INNER JOIN zona z             ON az.id_zona = z.id_zona
            LEFT JOIN excepcion_acceso ex ON az.id_excepcion = ex.id_excepcion
            WHERE az.id_empleado = %s AND az.id_zona = %s AND az.fecha_hora = %s
            ORDER BY az.id_acceso DESC
            LIMIT 1;
        """
        return self.consultar_df(sql_check, (int(id_empleado), int(id_zona), fecha_hora))

    def obtener_fichajes_detallados(self, id_empresa=None, anio=None, mes=None):
        sql = """
            SELECT
                id_fichaje, id_empleado, nombre_completo, sucursal,
                hora_entrada, hora_salida, horas_fichadas, minutos_extra,
                precio_hora, sueldo_horas_eur, plus_extra_25_eur, total_fichaje_eur
              FROM v_usuario_mis_fichajes
             WHERE 1=1
        """
        params = []
        if id_empresa is not None:
            sql += " AND id_empresa = %s"
            params.append(int(id_empresa))
        if anio is not None:
            sql += " AND YEAR(hora_entrada) = %s"
            params.append(int(anio))
        if mes is not None:
            sql += " AND MONTH(hora_entrada) = %s"
            params.append(int(mes))
        sql += " ORDER BY hora_entrada DESC, id_fichaje DESC, id_empleado ASC;"
        self.ultimo_sql_ejecutado = sql.strip()
        return self.consultar_df(sql, tuple(params))

    def resumen_sueldo_por_horas(self, id_empresa, anio, mes):
        sql = """
            SELECT
                id_empleado, nombre_completo, num_fichajes,
                total_horas_fichadas, total_minutos_extra,
                sueldo_horas_fichadas_eur, nomina_total_mes_eur
              FROM v_resumen_sueldo_mensual
             WHERE id_empresa = %s AND anio = %s AND mes = %s
             ORDER BY id_empleado ASC;
        """
        self.ultimo_sql_ejecutado = sql.strip()
        return self.consultar_df(sql, (int(id_empresa), int(anio), int(mes)))

    def registrar_fichaje_y_recalcular(self, id_empleado, id_empresa, hora_entrada, hora_salida, id_fichaje=None):
        id_emp = int(id_empleado)
        id_suc = int(id_empresa)
        ent_s = str(hora_entrada or "").strip()
        sal_s = str(hora_salida or "").strip()
        fid = int(id_fichaje) if (id_fichaje is not None and str(id_fichaje).strip().isdigit()) else None

        self.ultimo_sql_ejecutado = "CALL `sp_registrar_o_actualizar_fichaje`({0}, {1}, {2}, {3}, {4});".format(
            fid if fid is not None else "NULL",
            id_emp,
            id_suc,
            _formatear_valor_sql(ent_s),
            _formatear_valor_sql(sal_s),
        )
        self.ejecutar_dml(
            "CALL sp_registrar_o_actualizar_fichaje(%s, %s, %s, %s, %s);",
            (fid, id_emp, id_suc, ent_s, sal_s),
        )
        dt_ent = datetime.strptime(ent_s[:19], "%Y-%m-%d %H:%M:%S")
        return self.obtener_fichajes_detallados(id_empresa=id_suc, anio=dt_ent.year, mes=dt_ent.month)

    def autenticar_usuario_portal(self, identificador, password):
        ident_l, pwd_l = _validar_credenciales_login_anti_sqli(identificador, password)
        df_res = self.llamar_sp_consulta(
            "sp_verificar_login_usuario",
            (ident_l, pwd_l),
            ocultar_ultimo_indice=(1,),
        )
        if df_res is None or df_res.empty:
            raise ValueError("El servidor MySQL no devolvió respuesta de autenticación.")
        fila = df_res.iloc[0]
        if int(fila.get("autorizado", 0)) != 1:
            raise ValueError(str(fila.get("mensaje", "Acceso denegado por MySQL.")))
        return (
            int(fila["id_empleado"]),
            str(fila["nombre_completo"]),
            str(fila["dni"]),
            str(fila["username"]),
            str(fila["rol_app"]),
        )

    def obtener_ficha_usuario_individual(self, id_empleado):
        eid = int(id_empleado)
        try:
            df = self.consultar_df("SELECT * FROM v_usuario_mi_ficha WHERE id_empleado = %s LIMIT 1;", (eid,))
            if not df.empty:
                return df
        except Exception:
            pass
        df_all = self.obtener_ficha_empleados()
        if df_all.empty:
            return df_all
        return df_all[df_all["id_empleado"] == eid].copy()

    def obtener_horario_usuario_individual(self, id_empleado, fecha_inicio=None, fecha_fin=None):
        eid = int(id_empleado)
        sql = "SELECT * FROM v_usuario_mi_horario WHERE id_empleado = %s"
        params = [eid]
        if fecha_inicio is not None and fecha_fin is not None:
            sql += " AND fecha BETWEEN %s AND %s"
            params.append(str(fecha_inicio))
            params.append(str(fecha_fin))
        sql += " ORDER BY fecha ASC;"
        try:
            df = self.consultar_df(sql, tuple(params))
        except Exception:
            df = self.obtener_historial_horarios(id_empleado=eid, fecha_inicio=fecha_inicio, fecha_fin=fecha_fin)
        if df is not None and not df.empty and "estado" in df.columns:
            df["estado"] = df["estado"].replace({"COMPLETADO": "ASIGNADO"})
        return df

    def obtener_fichajes_usuario_individual(self, id_empleado, anio=None, mes=None):
        eid = int(id_empleado)
        sql = "SELECT * FROM v_usuario_mis_fichajes WHERE id_empleado = %s"
        params = [eid]
        if anio is not None:
            sql += " AND YEAR(hora_entrada) = %s"
            params.append(int(anio))
        if mes is not None:
            sql += " AND MONTH(hora_entrada) = %s"
            params.append(int(mes))
        sql += " ORDER BY hora_entrada DESC, id_fichaje DESC, id_empleado ASC;"
        try:
            return self.consultar_df(sql, tuple(params))
        except Exception:
            df_all = self.obtener_fichajes_detallados(anio=anio, mes=mes)
            if df_all.empty:
                return df_all
            return df_all[df_all["id_empleado"] == eid].copy()

    def obtener_accesos_usuario_individual(self, id_empleado):
        eid = int(id_empleado)
        try:
            return self.consultar_df(
                "SELECT * FROM v_usuario_mis_accesos WHERE id_empleado = %s ORDER BY fecha_hora DESC, id_acceso DESC;",
                (eid,),
            )
        except Exception:
            df_all = self.auditar_accesos_salas()
            if df_all.empty:
                return df_all
            return df_all[df_all["id_empleado"] == eid].copy()

    def guardar_o_modificar_horario(self, id_empleado, id_departamento, id_turno, fecha, estado="ASIGNADO", tipo_falta="NO_JUSTIFICADA", fecha_aviso=None):
        est_norm = str(estado).strip().upper()
        if est_norm == "AUSENTE":
            aviso_final = fecha_aviso or "{0} 01:00:00".format(fecha)
            return self.registrar_falta_y_recolocar(id_empleado, tipo_falta, fecha, aviso_final)
        if est_norm not in ("ASIGNADO", "RECOLOCADO"):
            est_norm = "ASIGNADO"

        id_emp = int(id_empleado)
        id_dep = int(id_departamento)
        id_tur = int(id_turno)

        df_sig = self.consultar_df(
            "SELECT fecha, id_departamento FROM horario WHERE id_empleado = %s AND fecha > %s AND estado IN ('ASIGNADO', 'RECOLOCADO') ORDER BY fecha ASC LIMIT 1;",
            (id_emp, str(fecha)),
        )
        f_sig = str(df_sig.iloc[0]["fecha"]) if not df_sig.empty else None
        dep_sig_antes = int(df_sig.iloc[0]["id_departamento"]) if not df_sig.empty else None

        self.ejecutar_dml(
            "CALL sp_cambiar_horario_sin_repetir(%s, %s, %s, %s, %s);",
            (id_emp, id_dep, id_tur, str(fecha), est_norm),
        )

        if f_sig is not None and dep_sig_antes == id_dep:
            df_despues = self.consultar_df(
                "SELECT h.id_departamento, d.nombre AS seccion FROM horario h INNER JOIN departamento d ON h.id_departamento = d.id_departamento WHERE h.id_empleado = %s AND h.fecha = %s LIMIT 1;",
                (id_emp, f_sig),
            )
            if not df_despues.empty and int(df_despues.iloc[0]["id_departamento"]) != id_dep:
                self.ultimo_resumen_falta = (
                    "Turno guardado en {0}. Se reajustó automáticamente el siguiente día laborable ({1}) a '{2}' para no repetir trabajo."
                ).format(fecha, f_sig, df_despues.iloc[0]["seccion"])
                return self.obtener_historial_horarios(id_empleado=id_emp, fecha=str(fecha))

        self.ultimo_resumen_falta = "Horario actualizado en {0} sin repetir el último día laborable.".format(fecha)
        return self.obtener_historial_horarios(id_empleado=id_emp, fecha=str(fecha))

    def actualizar_permiso_matriz(self, id_empleado, id_departamento, puede_trabajar):
        sql = """
            INSERT INTO permiso_departamento (id_empleado, id_departamento, puede_trabajar)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE puede_trabajar = VALUES(puede_trabajar);
        """
        return self.ejecutar_dml(sql, (int(id_empleado), int(id_departamento), int(bool(puede_trabajar))))

    def generar_horario_mes(self, id_empresa, anio, mes):
        self.ejecutar_dml(
            "CALL sp_generar_horario_mes_completo(%s, %s, %s);",
            (int(id_empresa), int(anio), int(mes)),
        )
        return self.obtener_historial_horarios()

    def registrar_falta_y_recolocar(self, id_empleado, tipo_ausencia, fecha_baja, fecha_hora_aviso):
        id_emp = int(id_empleado)
        df_antes = self.consultar_df(
            "SELECT id_departamento, id_turno FROM horario WHERE id_empleado = %s AND fecha = %s LIMIT 1;",
            (id_emp, str(fecha_baja)),
        )
        dep_afectado = int(df_antes.iloc[0]["id_departamento"]) if not df_antes.empty else None
        tur_afectado = int(df_antes.iloc[0]["id_turno"]) if not df_antes.empty else None

        self.ejecutar_dml(
            "CALL sp_notificar_baja_y_recolocar(%s, %s, %s, %s);",
            (id_emp, str(tipo_ausencia), str(fecha_baja), str(fecha_hora_aviso)),
        )

        if dep_afectado is not None and tur_afectado is not None:
            df_quedan = self.consultar_df(
                """
                SELECT COUNT(*) AS activos,
                       SUM(CASE WHEN estado = 'RECOLOCADO' THEN 1 ELSE 0 END) AS recolocados
                  FROM horario
                 WHERE fecha = %s AND id_departamento = %s AND id_turno = %s
                   AND estado IN ('ASIGNADO', 'RECOLOCADO');
                """,
                (str(fecha_baja), dep_afectado, tur_afectado),
            )
            activos = int(df_quedan.iloc[0]["activos"]) if not df_quedan.empty else 0
            recolocados = int(df_quedan.iloc[0]["recolocados"] or 0) if not df_quedan.empty else 0
            sec_nom = SECCIONES_9_PLANO.get(dep_afectado, ("Sección " + str(dep_afectado), False))[0]
            if recolocados > 0:
                self.ultimo_resumen_falta = (
                    "Faltaron las 2 personas en '{0}' ({1}). El trigger cubrió el puesto recolocando a un compañero "
                    "habilitado que no trabajó ahí el día laborable previo, reajustando el siguiente día laborable si repetía."
                ).format(sec_nom, fecha_baja)
            elif activos >= 1:
                self.ultimo_resumen_falta = (
                    "Solo faltó 1 persona en '{0}' ({1}); quedan {2} activa(s). Se deja el puesto como está sin mover a nadie."
                ).format(sec_nom, fecha_baja, activos)
            else:
                self.ultimo_resumen_falta = (
                    "Faltaron las 2 personas en '{0}' ({1}), pero ningún compañero cumple matriz, holgura >= 2 y no repetición."
                ).format(sec_nom, fecha_baja)
        else:
            self.ultimo_resumen_falta = "Ausencia registrada en {0}.".format(fecha_baja)

        return self.obtener_historial_horarios(fecha=str(fecha_baja))

    def calcular_nominas_mes(self, id_empresa, anio, mes):
        return self.ejecutar_dml(
            "CALL sp_calcular_nomina_mensual(%s, %s, %s);",
            (int(id_empresa), int(anio), int(mes)),
        )

    def gestionar_baja_o_traslado(self, id_empleado, accion, id_nueva_sucursal):
        suc = int(id_nueva_sucursal) if (id_nueva_sucursal is not None and str(id_nueva_sucursal).strip() != "") else None
        return self.ejecutar_dml(
            "CALL sp_gestionar_baja_o_traslado(%s, %s, %s);",
            (int(id_empleado), str(accion), suc),
        )

    def mantenimiento_anual(self):
        return self.ejecutar_dml("CALL sp_mantenimiento_anual_y_rotacion();")

    def resumen_estadistico_numpy(self):
        df_nom = self.consultar_df("SELECT importe_bruto FROM nomina;")
        df_fich = self.consultar_df("SELECT minutos_extra FROM fichaje WHERE hora_salida IS NOT NULL;")
        df_rot = self.consultar_df("SELECT veces_realizadas FROM contabilizacion_rotacion;")
        df_acc = self.consultar_df("SELECT validacion_horario FROM acceso_zona;")

        importes = _a_numpy(df_nom["importe_bruto"], dtype=np.float64) if not df_nom.empty else np.array([0.0])
        extras = _a_numpy(df_fich["minutos_extra"], dtype=np.float64) if not df_fich.empty else np.array([0.0])
        rotaciones = _a_numpy(df_rot["veces_realizadas"], dtype=np.float64) if not df_rot.empty else np.array([0.0])

        if not df_acc.empty:
            arr_val = _a_numpy(df_acc["validacion_horario"])
            tasa_correctos = float(np.round(np.mean(arr_val == "CORRECTO") * 100.0, 2))
        else:
            tasa_correctos = 100.0

        return {
            "nomina_media_eur": float(np.round(np.mean(importes), 2)),
            "nomina_mediana_eur": float(np.round(np.median(importes), 2)),
            "nomina_std_eur": float(np.round(np.std(importes), 2)),
            "nomina_p90_eur": float(np.round(np.percentile(importes, 90), 2)),
            "minutos_extra_media": float(np.round(np.mean(extras), 2)),
            "minutos_extra_max": int(np.max(extras)),
            "rotacion_media_veces": float(np.round(np.mean(rotaciones), 2)),
            "rotacion_desviacion": float(np.round(np.std(rotaciones), 2)),
            "porcentaje_accesos_correctos": tasa_correctos,
        }


# =============================================================================
# GESTOR DEMO EN MEMORIA (PANDAS + NUMPY) ALINEADO CON MYSQL
# =============================================================================
class GestorDemoMemoria(object):
    """Simulador completo en memoria: L-V, retención 1 año, DNI/vivienda, autorizaciones y sueldo por horas."""

    def __init__(self):
        self.es_demo = True
        self.config = {"host": "memoria", "port": 0, "user": "demo_offline", "database": "demo_en_memoria"}
        self.ultimo_sql_ejecutado = ""
        self.ultimo_resumen_falta = ""

        # Todos los 23 empleados con DNI, Nombre y Vivienda ACTIVOS por defecto en Sucursal 1
        self.empleados_todos = [
            (1,  "Carlos Mendoza Rivera",    "10000001A", "C/ Alcala 142, 3º B, 28009 Madrid",              "2019-03-15"),
            (2,  "Laura Gomez Santamaria",   "10000002B", "Av. de America 48, 5º A, 28028 Madrid",          "2020-06-01"),
            (3,  "Miguel Angel Torres Ruiz", "10000003C", "C/ Bravo Murillo 215, 2º C, 28020 Madrid",       "2021-01-10"),
            (4,  "Elena Navarro Castillo",   "10000004D", "C/ Arturo Soria 89, 1º D, 28027 Madrid",         "2021-05-20"),
            (5,  "David Serrano Molina",     "10000005E", "Paseo de Extremadura 74, 4º A, 28011 Madrid",    "2021-09-12"),
            (6,  "Patricia Morales Ortega",  "10000006F", "C/ Lopez de Hoyos 118, 2º B, 28002 Madrid",      "2022-02-01"),
            (7,  "Javier Dominguez Castro",  "10000007G", "Av. de la Albufera 62, 6º C, 28038 Madrid",      "2022-04-18"),
            (8,  "Sofia Romero Vazquez",     "10000008H", "C/ Fuencarral 95, 3º Izq, 28004 Madrid",         "2022-07-25"),
            (9,  "Alejandro Gil Blanco",     "10000009J", "C/ Doctor Esquerdo 33, 5º D, 28028 Madrid",      "2022-11-03"),
            (10, "Carmen Suarez Delgado",    "10000010K", "Av. Ciudad de Barcelona 29, 1º A, 28007 Madrid", "2023-01-15"),
            (11, "Ruben Marin Aguirre",      "10000011L", "C/ Oca 51, 4º B, 28025 Madrid",                  "2023-03-22"),
            (12, "Lucia Alonso Cano",        "10000012M", "C/ Marcelo Usera 84, 2º D, 28026 Madrid",        "2023-06-10"),
            (13, "Daniel Prieto Garrido",    "10000013N", "C/ Atocha 67, 3º C, 28012 Madrid",               "2023-09-01"),
            (14, "Paula Calvo Peña",         "10000014P", "C/ Cartagena 105, 5º B, 28002 Madrid",           "2024-01-08"),
            (15, "Adrian Gallego Soto",      "10000015Q", "C/ Aragó 280, 3º 1ª, 08007 Barcelona",           "2024-02-19"),
            (16, "Marta León Pascual",       "10000016R", "Av. Diagonal 412, 4º 2ª, 08037 Barcelona",       "2024-04-05"),
            (17, "Sergio Herrera Campos",    "10000017S", "Gran Via de les Corts 510, 2º, 08015 Barcelona", "2024-06-15"),
            (18, "Beatriz Vega Fuentes",     "10000018T", "C/ Velazquez 38, 1º B, 28001 Madrid",            "2024-08-20"),
            (19, "Fernando Reyes Cabrera",   "10000019V", "C/ Princesa 72, 6º A, 28008 Madrid",             "2024-10-01"),
            (20, "Natalia Cortes Nieto",     "10000020W", "C/ Serrano 154, 2º C, 28002 Madrid",             "2025-01-10"),
            (21, "Andres Lozano Vega",       "10000021X", "C/ Goya 81, 4º D, 28001 Madrid",                 "2025-03-01"),
            (22, "Marta Serrano Pardo",      "10000022Y", "Av. Reina Victoria 24, 3º A, 28003 Madrid",      "2025-05-15"),
            (23, "Raul Gimenez Ortiz",       "10000023Z", "C/ Embajadores 110, 1º C, 28045 Madrid",         "2025-07-01"),
            (24, "Administrador RR.HH. (Dirección)", "00000024A", "Sede Corporativa - Dpto. Recursos Humanos, Madrid", "2019-01-01"),
        ]
        self.empleados = list(self.empleados_todos)

        # Matriz cíclica 23 operarios Sucursal 1 + fila vacía para Admin RR.HH. (Sucursal 16)
        self.matriz_np = np.array([
            [1, 1, 1, 1, 0, 0, 0, 0, 0],  # 1 Carlos
            [0, 0, 0, 0, 0, 1, 1, 1, 1],  # 2 Laura
            [0, 1, 1, 1, 1, 0, 0, 0, 0],  # 3 Miguel
            [0, 1, 1, 1, 1, 0, 0, 0, 0],  # 4 Elena
            [0, 0, 1, 1, 1, 1, 0, 0, 0],  # 5 David
            [0, 0, 0, 0, 1, 1, 1, 1, 0],  # 6 Patricia
            [0, 0, 1, 1, 1, 1, 0, 0, 0],  # 7 Javier
            [0, 0, 0, 1, 1, 1, 1, 0, 0],  # 8 Sofia
            [1, 0, 0, 0, 0, 0, 1, 1, 1],  # 9 Alejandro
            [0, 0, 0, 1, 1, 1, 1, 0, 0],  # 10 Carmen
            [0, 0, 0, 0, 1, 1, 1, 1, 0],  # 11 Ruben
            [1, 0, 0, 0, 0, 0, 1, 1, 1],  # 12 Lucia
            [1, 1, 0, 0, 0, 0, 0, 1, 1],  # 13 Daniel
            [1, 1, 0, 0, 0, 0, 0, 1, 1],  # 14 Paula
            [1, 1, 1, 1, 0, 0, 0, 0, 0],  # 15 Adrian
            [0, 0, 1, 1, 1, 1, 0, 0, 0],  # 16 Marta Leon
            [0, 0, 0, 0, 1, 1, 1, 1, 0],  # 17 Sergio
            [1, 0, 0, 0, 0, 0, 1, 1, 1],  # 18 Beatriz
            [1, 1, 0, 0, 1, 0, 0, 0, 1],  # 19 Fernando
            [1, 1, 1, 0, 0, 0, 0, 0, 1],  # 20 Natalia
            [1, 1, 1, 1, 0, 0, 0, 0, 0],  # 21 Andres
            [0, 0, 0, 0, 0, 1, 1, 1, 1],  # 22 Marta Serrano
            [1, 1, 1, 0, 0, 0, 0, 0, 1],  # 23 Raul
            [0, 0, 0, 0, 0, 0, 0, 0, 0],  # 24 Admin RR.HH. (Sucursal 16)
        ], dtype=np.int32)

        def _row_h(hid, fecha, emp_tuple, dep_id, dep_ant, est, en_hist=0, f_hist=None, tur_id=1):
            eid, nom, dni, _, _ = emp_tuple
            nom_tur, hi_t, hf_t = TURNOS_CATALOGO[tur_id]
            return {
                "id_horario": hid,
                "fecha": fecha,
                "id_empleado": eid,
                "dni": dni,
                "nombre_completo": nom,
                "id_departamento": dep_id,
                "seccion_asignada_actual": SECCIONES_9_PLANO[dep_id][0],
                "id_departamento_anterior": dep_ant,
                "seccion_anterior_recolocacion": SECCIONES_9_PLANO[dep_ant][0] if dep_ant else "SIN CAMBIO (SECCION ORIGINAL)",
                "id_turno": tur_id,
                "nombre_turno": nom_tur,
                "hora_inicio": hi_t,
                "hora_fin": hf_t,
                "estado": est,
                "en_historial": en_hist,
                "ciclo_retencion": "HISTORIAL (>1 AÑO)" if en_hist else "ACTIVO (<1 AÑO)",
                "fecha_envio_historial": f_hist,
                "fecha_asignacion": "{0} 00:00:00".format(fecha),
                "ultima_modificacion": "{0} 06:15:00".format(fecha),
            }

        emp_map = dict([(e[0], e) for e in self.empleados])
        self.horarios_rows = [
            # Cierre mes anterior Miércoles 2026-09-30 (los 23 activos comparten id_horario = 20260930)
            _row_h(20260930, "2026-09-30", emp_map[1],  1, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[21], 1, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[4],  2, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[14], 2, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[3],  3, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[23], 3, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[5],  4, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[8],  4, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[7],  5, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[10], 5, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[2],  6, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[11], 6, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[6],  7, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[22], 7, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[12], 8, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[13], 8, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[9],  9, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[20], 9, None, "ASIGNADO", tur_id=1),
            _row_h(20260930, "2026-09-30", emp_map[15], 1, None, "ASIGNADO", tur_id=2),
            _row_h(20260930, "2026-09-30", emp_map[16], 3, None, "ASIGNADO", tur_id=2),
            _row_h(20260930, "2026-09-30", emp_map[17], 5, None, "ASIGNADO", tur_id=2),
            _row_h(20260930, "2026-09-30", emp_map[18], 7, None, "ASIGNADO", tur_id=2),
            _row_h(20260930, "2026-09-30", emp_map[19], 9, None, "ASIGNADO", tur_id=2),
            # Muestra archivada (> 1 año de antigüedad: 2025-10-15, los 23 empleados)
            _row_h(20251015, "2025-10-15", emp_map[1],  1, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[21], 1, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[3],  2, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[4],  2, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[5],  3, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[7],  3, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[8],  4, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[10], 4, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[6],  5, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[11], 5, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[2],  6, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[22], 6, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[9],  7, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[12], 7, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[13], 8, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[14], 8, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[20], 9, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[23], 9, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=1),
            _row_h(20251015, "2025-10-15", emp_map[15], 1, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=2),
            _row_h(20251015, "2025-10-15", emp_map[16], 3, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=2),
            _row_h(20251015, "2025-10-15", emp_map[17], 5, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=2),
            _row_h(20251015, "2025-10-15", emp_map[18], 7, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=2),
            _row_h(20251015, "2025-10-15", emp_map[19], 9, None, "ASIGNADO", 1, "2026-10-16 01:00:00", tur_id=2),
        ]

        self.accesos_rows = []

        self.extras_demo = np.array([30, 60, 0, 45, 20, 15, 10, 40], dtype=np.float64)
        self.rotaciones_demo = np.array([14, 11, 9, 12, 10, 8, 15, 7], dtype=np.float64)
        self.veces_demo_np = np.zeros((len(self.empleados), 9), dtype=np.int32)
        self.ciclo_demo_np = np.zeros((len(self.empleados), 9), dtype=np.int32)

        self.pk_demo = {
            "empresa": ["id_empresa"],
            "departamento": ["id_departamento"],
            "zona": ["id_zona"],
            "turno": ["id_turno"],
            "necesidad_turno": ["id_departamento", "id_turno"],
            "empleado": ["id_empleado"],
            "contrato_empresa": ["id_contrato"],
            "ausencia": ["id_ausencia"],
            "permiso_departamento": ["id_empleado", "id_departamento"],
            "contabilizacion_rotacion": ["id_empleado", "id_departamento"],
            "horario": ["id_horario", "id_empleado"],
            "fichaje": ["id_fichaje", "id_empleado"],
            "salario_historico": ["id_salario"],
            "nomina": ["id_nomina"],
            "excepcion_acceso": ["id_excepcion"],
            "acceso_zona": ["id_acceso"],
            "usuario_sesion": ["id_usuario_sesion"],
        }

        login_base_map = dict([(int(row[0]), row) for row in EMPLEADOS_LOGIN_BASE])
        usuarios_demo = []
        for idx_u, e_tup in enumerate(self.empleados, start=1):
            eid_u = int(e_tup[0])
            info_u = login_base_map.get(eid_u)
            if info_u is not None:
                uname_u = info_u[3]
                salt_u = info_u[4]
                rol_u = info_u[5]
                act_u = 1 if info_u[6] else 0
            else:
                uname_u = "emp_{0}".format(eid_u)
                salt_u = "9f86d081884c7d659a2feaa0c55ad{0:03d}".format(eid_u)
                rol_u = "USUARIO"
                act_u = 1
            usuarios_demo.append({
                "id_usuario_sesion": idx_u,
                "id_empleado": eid_u,
                "username": uname_u,
                "password_hash": hashlib.sha256((salt_u + "Emp2026!").encode("utf-8")).hexdigest(),
                "salt": salt_u,
                "rol_app": rol_u,
                "activo": act_u,
                "intentos_fallidos": 0,
                "bloqueado": 0,
                "ultimo_acceso": "2026-10-30 06:00:00",
                "fecha_creacion": "2026-10-01 00:00:00",
            })

        tarifas_base = {
            1: 16.97, 2: 15.97, 3: 14.00, 4: 14.20, 5: 14.50, 6: 13.80,
            7: 13.90, 8: 13.60, 9: 14.10, 10: 13.50, 11: 13.40, 12: 13.75,
            13: 13.25, 14: 12.80, 15: 13.00, 16: 12.90, 17: 13.10, 18: 12.50,
            19: 12.20, 20: 12.00, 21: 13.50, 22: 13.80, 23: 13.40, 24: 22.00,
        }
        contratos_seed = [
            {"id_contrato": 1, "id_empleado": 1,  "id_empresa": 2, "fecha_alta": "2019-03-15", "fecha_baja": "2021-06-30", "motivo_baja": "TRASLADO_SUCURSAL"},
            {"id_contrato": 2, "id_empleado": 2,  "id_empresa": 3, "fecha_alta": "2020-06-01", "fecha_baja": "2022-12-31", "motivo_baja": "TRASLADO_SUCURSAL"},
            {"id_contrato": 3, "id_empleado": 15, "id_empresa": 2, "fecha_alta": "2024-02-19", "fecha_baja": "2025-12-31", "motivo_baja": "TRASLADO_SUCURSAL"},
            {"id_contrato": 4, "id_empleado": 16, "id_empresa": 2, "fecha_alta": "2024-04-05", "fecha_baja": "2025-12-31", "motivo_baja": "TRASLADO_SUCURSAL"},
            {"id_contrato": 5, "id_empleado": 17, "id_empresa": 2, "fecha_alta": "2024-06-15", "fecha_baja": "2025-12-31", "motivo_baja": "TRASLADO_SUCURSAL"},
        ]
        cid_seq = 6
        for e in self.empleados:
            id_suc_e = 16 if e[0] == 24 else 1
            f_alta = "2019-01-01" if e[0] == 24 else ("2021-07-01" if e[0] == 1 else ("2023-01-01" if e[0] == 2 else ("2026-01-01" if e[0] in (15, 16, 17) else e[4])))
            contratos_seed.append({
                "id_contrato": cid_seq, "id_empleado": e[0], "id_empresa": id_suc_e,
                "fecha_alta": f_alta, "fecha_baja": None, "motivo_baja": "ACTIVO",
            })
            cid_seq += 1

        nominas_hist = [
            {"id_nomina": 1, "id_empleado": 1, "id_empresa": 2, "anio": 2021, "mes": 6,  "importe_bruto": 2450.00},
            {"id_nomina": 2, "id_empleado": 2, "id_empresa": 3, "anio": 2022, "mes": 12, "importe_bruto": 2380.00},
        ]
        ago_brutos = {
            1: 2876.42, 2: 2702.92, 3: 2369.50, 4: 2403.35, 5: 2463.19, 6: 2335.65,
            7: 2352.58, 8: 2301.80, 9: 2395.24, 10: 2284.88, 11: 2267.95, 12: 2327.19,
            13: 2242.56, 14: 2166.40, 15: 2200.25, 16: 2183.33, 17: 2217.18, 18: 2115.63,
            19: 2064.85, 20: 2031.00, 21: 2293.31, 22: 2344.28, 23: 2267.95,
        }
        sep_brutos = {
            1: 3020.66, 2: 2840.66, 3: 2481.50, 4: 2525.83, 5: 2579.19, 6: 2446.05,
            7: 2463.78, 8: 2419.10, 9: 2499.23, 10: 2392.88, 11: 2375.15, 12: 2437.19,
            13: 2356.84, 14: 2268.80, 15: 2304.25, 16: 2286.53, 17: 2321.98, 18: 2215.63,
            19: 2162.45, 20: 2127.00, 21: 2401.31, 22: 2454.68, 23: 2375.15,
        }
        nid_seq = 3
        for mes_h, mapa_h in ((8, ago_brutos), (9, sep_brutos)):
            for e in self.empleados:
                if e[0] in mapa_h:
                    nominas_hist.append({
                        "id_nomina": nid_seq, "id_empleado": e[0], "id_empresa": 1,
                        "anio": 2026, "mes": mes_h, "importe_bruto": mapa_h[e[0]],
                    })
                    nid_seq += 1

        self.tablas_demo = {
            "empresa": [
                {"id_empresa": 1, "nombre": "Grupo Industrial Iberica - Fabrica Principal Madrid", "cif": "A28001001"},
                {"id_empresa": 2, "nombre": "Grupo Industrial Iberica - Planta Logistica Barcelona", "cif": "A08002002"},
                {"id_empresa": 3, "nombre": "Grupo Industrial Iberica - Factoria Norte Bilbao", "cif": "A48003003"},
                {"id_empresa": 16, "nombre": "Grupo Industrial Iberica - Sede Corporativa Toledo", "cif": "A45016016"},
            ],
            "departamento": [
                {"id_departamento": k, "id_empresa": 1, "nombre": v[0], "es_rotativo": 1 if v[1] else 0}
                for k, v in sorted(SECCIONES_9_PLANO.items())
            ],
            "zona": [
                {"id_zona": z[0], "id_empresa": 1, "id_departamento": z[1], "nombre_zona": z[2]}
                for z in SALAS_PLANO_FABRICA
            ],
            "turno": [
                {"id_turno": k, "nombre_turno": v[0], "hora_inicio": v[1], "hora_fin": v[2]}
                for k, v in sorted(TURNOS_CATALOGO.items())
            ],
            "necesidad_turno": [
                {"id_departamento": d_id, "id_turno": t_id, "empleados_necesarios": 2}
                for d_id in range(1, 10) for t_id in (1, 2, 3)
            ],
            "empleado": [
                {"id_empleado": e[0], "dni": e[2], "nombre_completo": e[1], "vivienda": e[3], "fecha_registro": e[4]}
                for e in self.empleados
            ],
            "contrato_empresa": contratos_seed,
            "ausencia": [],
            "fichaje": [],
            "salario_historico": [
                {"id_salario": i + 1, "id_empleado": e[0], "precio_hora": tarifas_base.get(e[0], 13.50), "fecha_inicio": "2025-01-01", "fecha_fin": None}
                for i, e in enumerate(self.empleados)
            ],
            "nomina": nominas_hist,
            "excepcion_acceso": [
                {"id_excepcion": 1,  "id_empleado": 1,  "id_zona": 10, "tipo": "Supervision extraordinaria de lote urgente en Laboratorio de Calidad",     "autorizado_por": 2, "fecha_validez": "2026-10-05"},
                {"id_excepcion": 2,  "id_empleado": 2,  "id_zona": 4,  "tipo": "Reunion de coordinacion tecnica de turnos en Oficinas Centrales",         "autorizado_por": 1, "fecha_validez": "2026-10-05"},
                {"id_excepcion": 3,  "id_empleado": 3,  "id_zona": 9,  "tipo": "Recogida de utillaje de prensa en Taller de Mantenimiento",                "autorizado_por": 1, "fecha_validez": "2026-10-06"},
                {"id_excepcion": 4,  "id_empleado": 4,  "id_zona": 10, "tipo": "Entrega urgente de muestras de linea en Laboratorio de Calidad",           "autorizado_por": 1, "fecha_validez": "2026-10-07"},
                {"id_excepcion": 5,  "id_empleado": 5,  "id_zona": 10, "tipo": "Verificacion de viscosidad de compuesto en Laboratorio",                   "autorizado_por": 2, "fecha_validez": "2026-10-08"},
                {"id_excepcion": 6,  "id_empleado": 6,  "id_zona": 7,  "tipo": "Comprobacion de albaran de entrada en Almacen Materias Primas",            "autorizado_por": 1, "fecha_validez": "2026-10-09"},
                {"id_excepcion": 7,  "id_empleado": 7,  "id_zona": 11, "tipo": "Retirada de envases no conformes al Area de Residuos",                     "autorizado_por": 2, "fecha_validez": "2026-10-12"},
                {"id_excepcion": 8,  "id_empleado": 8,  "id_zona": 6,  "tipo": "Inspeccion conjunta de cinta transportadora en Maquinaria",                "autorizado_por": 1, "fecha_validez": "2026-10-13"},
                {"id_excepcion": 9,  "id_empleado": 9,  "id_zona": 5,  "tipo": "Toma de muestras de control en linea de Produccion",                       "autorizado_por": 1, "fecha_validez": "2026-10-14"},
                {"id_excepcion": 10, "id_empleado": 10, "id_zona": 11, "tipo": "Traslado de mermas calibradas a Area de Residuos",                         "autorizado_por": 2, "fecha_validez": "2026-10-15"},
                {"id_excepcion": 11, "id_empleado": 11, "id_zona": 6,  "tipo": "Apoyo puntual en reajuste de troquel en Maquinaria",                       "autorizado_por": 2, "fecha_validez": "2026-10-16"},
                {"id_excepcion": 12, "id_empleado": 12, "id_zona": 7,  "tipo": "Inventario cruzado de lotes en Almacen Materias Primas",                   "autorizado_por": 1, "fecha_validez": "2026-10-19"},
                {"id_excepcion": 13, "id_empleado": 13, "id_zona": 9,  "tipo": "Solicitud de repuesto urgente en Taller de Mantenimiento",                 "autorizado_por": 2, "fecha_validez": "2026-10-20"},
                {"id_excepcion": 14, "id_empleado": 14, "id_zona": 7,  "tipo": "Descarga auxiliar de emergencia en Almacen Materias Primas",               "autorizado_por": 1, "fecha_validez": "2026-10-21"},
                {"id_excepcion": 15, "id_empleado": 15, "id_zona": 8,  "tipo": "Verificacion de palets preparados en Producto Terminado",                  "autorizado_por": 1, "fecha_validez": "2026-10-22"},
                {"id_excepcion": 16, "id_empleado": 16, "id_zona": 12, "tipo": "Acompanamiento a revision de valvulas en Sala de Calderas",                "autorizado_por": 2, "fecha_validez": "2026-10-23"},
                {"id_excepcion": 17, "id_empleado": 17, "id_zona": 4,  "tipo": "Firma de certificacion de calidad autorizada por RR.HH. en Oficinas",      "autorizado_por": 24, "fecha_validez": "2026-10-26"},
                {"id_excepcion": 18, "id_empleado": 18, "id_zona": 6,  "tipo": "Calibracion puntual de sensores autorizada por RR.HH. en Maquinaria",      "autorizado_por": 24, "fecha_validez": "2026-10-27"},
            ],
            "usuario_sesion": usuarios_demo,
        }

        # 1) Generar cuadrante L-V completo de Octubre 2026 (23 operarios x 22 días)
        self.generar_horario_mes(1, 2026, 10)

        # 2) Seed de ausencias L-V en Octubre 2026 + doble falta el 2026-10-28 en Producción [2]
        aus_oct = [
            (3,  "JUSTIFICADA",        "2026-10-05", "2026-10-04 18:00:00"),
            (4,  "MOTIVOS_PERSONALES", "2026-10-07", "2026-10-06 19:00:00"),
            (7,  "NO_JUSTIFICADA",     "2026-10-08", "2026-10-08 06:15:00"),
            (6,  "JUSTIFICADA",        "2026-10-12", "2026-10-11 12:30:00"),
            (8,  "MOTIVOS_PERSONALES", "2026-10-14", "2026-10-13 17:00:00"),
            (9,  "JUSTIFICADA",        "2026-10-15", "2026-10-14 09:00:00"),
            (10, "NO_JUSTIFICADA",     "2026-10-15", "2026-10-15 06:20:00"),
            (11, "MOTIVOS_PERSONALES", "2026-10-16", "2026-10-15 15:00:00"),
            (12, "JUSTIFICADA",        "2026-10-19", "2026-10-18 11:00:00"),
            (13, "MOTIVOS_PERSONALES", "2026-10-21", "2026-10-20 14:00:00"),
            (14, "NO_JUSTIFICADA",     "2026-10-22", "2026-10-22 06:10:00"),
            (15, "JUSTIFICADA",        "2026-10-23", "2026-10-22 08:30:00"),
            (17, "JUSTIFICADA",        "2026-10-26", "2026-10-25 12:00:00"),
            (20, "JUSTIFICADA",        "2026-10-27", "2026-10-26 10:00:00"),
        ]
        for aid_e, atipo, afch, aav in aus_oct:
            try:
                self.registrar_falta_y_recolocar(aid_e, atipo, afch, aav)
            except Exception:
                pass

        p2_28 = [
            r["id_empleado"] for r in self.horarios_rows
            if r["fecha"] == "2026-10-28" and r["id_departamento"] == 2 and r["id_turno"] == 1 and r["estado"] == "ASIGNADO"
        ]
        if len(p2_28) >= 2:
            try:
                self.registrar_falta_y_recolocar(p2_28[0], "JUSTIFICADA", "2026-10-28", "2026-10-27 18:00:00")
                self.registrar_falta_y_recolocar(p2_28[-1], "NO_JUSTIFICADA", "2026-10-28", "2026-10-28 06:05:00")
            except Exception:
                pass

        # 3) Fichajes reales completos de todo Octubre 2026 (mismo id_fichaje YYYYMMDD por día para todos + id_empleado)
        for r in sorted(self.horarios_rows, key=lambda x: (x["fecha"], x["id_empleado"])):
            if "2026-10-01" <= r["fecha"] <= "2026-10-30" and r["estado"] in ("ASIGNADO", "RECOLOCADO"):
                dt_ent = datetime.strptime("{0} {1}".format(r["fecha"], r["hora_inicio"]), "%Y-%m-%d %H:%M:%S")
                ext_m = ((int(r["id_empleado"]) * 7 + int(r["fecha"][-2:]) * 3) % 5) * 10
                dt_sal = dt_ent + timedelta(minutes=480 + ext_m)
                self.tablas_demo["fichaje"].append({
                    "id_fichaje": int(r["fecha"].replace("-", "")[:8]),
                    "id_empleado": r["id_empleado"],
                    "id_empresa": 1,
                    "id_horario": r["id_horario"],
                    "hora_entrada": dt_ent.strftime("%Y-%m-%d %H:%M:%S"),
                    "hora_salida": dt_sal.strftime("%Y-%m-%d %H:%M:%S"),
                    "minutos_extra": ext_m,
                })

        self.calcular_nominas_mes(1, 2026, 10)

        # 4) Accesos y autorizaciones reales de Octubre 2026 (Zonas Comunes, Según Horario, Excepción y Alertas)
        depto_a_zona = dict([(z[1], z[0]) for z in SALAS_PLANO_FABRICA if z[1] is not None])
        for z_emp, z_id, z_fh in [
            (1,  1,  "2026-10-05 05:50:00"),
            (5,  2,  "2026-10-05 10:15:00"),
            (6,  3,  "2026-10-05 05:55:00"),
            (15, 13, "2026-10-05 13:50:00"),
            (19, 14, "2026-10-06 13:52:00"),
        ]:
            self.registrar_entrada_sala(z_emp, z_id, z_fh)

        cnt_seg = 0
        for r in self.horarios_rows:
            if r["fecha"] in ("2026-10-05", "2026-10-15", "2026-10-28") and r["estado"] in ("ASIGNADO", "RECOLOCADO"):
                z_dest = depto_a_zona.get(r["id_departamento"])
                if z_dest:
                    dt_paso = datetime.strptime("{0} {1}".format(r["fecha"], r["hora_inicio"]), "%Y-%m-%d %H:%M:%S") + timedelta(minutes=25)
                    self.registrar_entrada_sala(r["id_empleado"], z_dest, dt_paso.strftime("%Y-%m-%d %H:%M:%S"))
                    cnt_seg += 1
                    if cnt_seg >= 25:
                        break

        for ex in self.tablas_demo["excepcion_acceso"][:10]:
            self.registrar_entrada_sala(ex["id_empleado"], ex["id_zona"], "{0} 10:30:00".format(ex["fecha_validez"]))

        for f_emp, f_zona, f_fh in [
            (4,  12, "2026-10-06 11:45:00"),
            (8,  12, "2026-10-07 12:30:00"),
            (3,  10, "2026-10-12 09:20:00"),
            (6,  4,  "2026-10-16 11:10:00"),
        ]:
            self.registrar_entrada_sala(f_emp, f_zona, f_fh)
        for ad_emp, ad_zona, ad_fh in [
            (24, 5,  "2026-10-05 08:15:00"),
            (24, 10, "2026-10-12 11:00:00"),
            (24, 12, "2026-10-20 16:45:00"),
        ]:
            self.registrar_entrada_sala(ad_emp, ad_zona, ad_fh)
        self.ultimo_resumen_falta = ""

    def conectar(self):
        return True

    def cerrar(self):
        pass

    def obtener_empleados_lista(self):
        return [(r["id_empleado"], r["nombre_completo"]) for r in self.tablas_demo["empleado"]]

    def obtener_empleados_con_rol(self):
        roles_map = dict([
            (int(u["id_empleado"]), str(u.get("rol_app", "USUARIO")))
            for u in self.tablas_demo.get("usuario_sesion", [])
        ])
        lista = [(r["id_empleado"], r["nombre_completo"], roles_map.get(int(r["id_empleado"]), "USUARIO")) for r in self.tablas_demo["empleado"]]
        lista.sort(key=lambda item: (0 if item[2] == "ADMIN" else 1, int(item[0])))
        return lista

    def obtener_empresas_lista(self):
        return [(e["id_empresa"], e["nombre"]) for e in self.tablas_demo["empresa"]]

    def _idx_empleado(self, id_emp):
        for idx, emp in enumerate(self.tablas_demo["empleado"]):
            if emp["id_empleado"] == int(id_emp):
                return idx
        return None

    def _precio_hora_demo(self, id_emp):
        for s in reversed(self.tablas_demo["salario_historico"]):
            if s["id_empleado"] == int(id_emp) and s["fecha_fin"] is None:
                return float(s["precio_hora"])
        for s in reversed(self.tablas_demo["salario_historico"]):
            if s["id_empleado"] == int(id_emp):
                return float(s["precio_hora"])
        return 13.50

    def _buscar_horario(self, id_emp, fecha_str):
        for r in self.horarios_rows:
            if r["id_empleado"] == int(id_emp) and r["fecha"] == str(fecha_str):
                return r
        return None

    def _ultimo_trabajo_previo(self, id_emp, fecha_str):
        candidatos = [
            r for r in self.horarios_rows
            if r["id_empleado"] == int(id_emp)
            and r["fecha"] < str(fecha_str)
            and r["estado"] in ("ASIGNADO", "RECOLOCADO")
        ]
        if not candidatos:
            return None
        candidatos.sort(key=lambda r: r["fecha"], reverse=True)
        return candidatos[0]

    def _siguiente_trabajo_futuro(self, id_emp, fecha_str):
        candidatos = [
            r for r in self.horarios_rows
            if r["id_empleado"] == int(id_emp)
            and r["fecha"] > str(fecha_str)
            and r["estado"] in ("ASIGNADO", "RECOLOCADO")
        ]
        if not candidatos:
            return None
        candidatos.sort(key=lambda r: r["fecha"])
        return candidatos[0]

    def _reajustar_dia_siguiente_demo(self, id_emp, depto_hoy, fecha_hoy):
        """Si id_emp repite depto_hoy en su siguiente día laborable (incluye lunes o mes siguiente), intercambia/reasigna."""
        fila_man = self._siguiente_trabajo_futuro(id_emp, fecha_hoy)
        if fila_man is None or fila_man["id_departamento"] != int(depto_hoy):
            return None

        f_manana = fila_man["fecha"]
        idx_emp = self._idx_empleado(id_emp)
        if idx_emp is None:
            return None

        tur_man = fila_man["id_turno"]
        fila_pas_emp = self._siguiente_trabajo_futuro(id_emp, f_manana)
        depto_pas_emp = fila_pas_emp["id_departamento"] if fila_pas_emp else None
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for r_sw in self.horarios_rows:
            if (
                r_sw["fecha"] != f_manana
                or r_sw["id_turno"] != tur_man
                or r_sw["id_empleado"] == int(id_emp)
                or r_sw["id_departamento"] == int(depto_hoy)
                or r_sw["estado"] not in ("ASIGNADO", "RECOLOCADO")
            ):
                continue
            idx_sw = self._idx_empleado(r_sw["id_empleado"])
            if idx_sw is None:
                continue
            depto_sw = r_sw["id_departamento"]
            if int(self.matriz_np[idx_emp, depto_sw - 1]) != 1:
                continue
            if int(self.matriz_np[idx_sw, int(depto_hoy) - 1]) != 1:
                continue
            if depto_pas_emp is not None and depto_sw == depto_pas_emp:
                continue

            f_prev_sw = self._ultimo_trabajo_previo(r_sw["id_empleado"], f_manana)
            if f_prev_sw is not None and f_prev_sw["id_departamento"] == int(depto_hoy):
                continue
            f_pas_sw = self._siguiente_trabajo_futuro(r_sw["id_empleado"], f_manana)
            if f_pas_sw is not None and f_pas_sw["id_departamento"] == int(depto_hoy):
                continue

            sec_sw_nom = SECCIONES_9_PLANO[depto_sw][0]
            sec_hoy_nom = SECCIONES_9_PLANO[int(depto_hoy)][0]

            fila_man["id_departamento_anterior"] = fila_man["id_departamento"]
            fila_man["seccion_anterior_recolocacion"] = fila_man["seccion_asignada_actual"]
            fila_man["id_departamento"] = depto_sw
            fila_man["seccion_asignada_actual"] = sec_sw_nom
            fila_man["estado"] = "RECOLOCADO"
            fila_man["ultima_modificacion"] = ahora

            r_sw["id_departamento_anterior"] = r_sw["id_departamento"]
            r_sw["seccion_anterior_recolocacion"] = r_sw["seccion_asignada_actual"]
            r_sw["id_departamento"] = int(depto_hoy)
            r_sw["seccion_asignada_actual"] = sec_hoy_nom
            r_sw["estado"] = "RECOLOCADO"
            r_sw["ultima_modificacion"] = ahora
            return "El siguiente día laborable ({0}) se intercambió automáticamente con '{1}' hacia '{2}'.".format(
                f_manana, r_sw["nombre_completo"], sec_sw_nom
            )

        for sec_alt in range(1, 10):
            if sec_alt != int(depto_hoy) and int(self.matriz_np[idx_emp, sec_alt - 1]) == 1:
                if depto_pas_emp is not None and sec_alt == depto_pas_emp:
                    continue
                sec_alt_nom = SECCIONES_9_PLANO[sec_alt][0]
                fila_man["id_departamento_anterior"] = fila_man["id_departamento"]
                fila_man["seccion_anterior_recolocacion"] = fila_man["seccion_asignada_actual"]
                fila_man["id_departamento"] = sec_alt
                fila_man["seccion_asignada_actual"] = sec_alt_nom
                fila_man["estado"] = "RECOLOCADO"
                fila_man["ultima_modificacion"] = ahora
                return "El siguiente día laborable ({0}) se reajustó automáticamente a '{1}'.".format(f_manana, sec_alt_nom)
        return None

    def obtener_ficha_empleados(self):
        emp_noms = dict([(e["id_empresa"], e["nombre"]) for e in self.tablas_demo["empresa"]])
        ses_por_emp = dict([(int(u["id_empleado"]), u) for u in self.tablas_demo.get("usuario_sesion", [])])
        filas = []
        for e in self.tablas_demo["empleado"]:
            eid = e["id_empleado"]
            contratos = [c for c in self.tablas_demo["contrato_empresa"] if c["id_empleado"] == eid]
            activos = [c for c in contratos if c["motivo_baja"] == "ACTIVO" and not c["fecha_baja"]]
            c_ref = activos[-1] if activos else (contratos[-1] if contratos else None)
            id_suc = c_ref["id_empresa"] if c_ref else 1
            estado_c = c_ref["motivo_baja"] if c_ref else "SIN_CONTRATO"
            us = ses_por_emp.get(int(eid))
            try:
                f_reg = datetime.strptime(str(e["fecha_registro"])[:10], "%Y-%m-%d")
                hoy_dt = datetime.now()
                antig_e = hoy_dt.year - f_reg.year - ((hoy_dt.month, hoy_dt.day) < (f_reg.month, f_reg.day))
                if antig_e < 0:
                    antig_e = 0
            except Exception:
                antig_e = 0
            filas.append({
                "id_empleado": eid,
                "dni": e["dni"],
                "nombre_completo": e["nombre_completo"],
                "vivienda": e["vivienda"],
                "fecha_registro": e["fecha_registro"],
                "años_antiguedad": antig_e,
                "precio_hora": self._precio_hora_demo(eid),
                "id_empresa": id_suc,
                "sucursal": emp_noms.get(id_suc, "Sucursal " + str(id_suc)),
                "estado_contrato": estado_c,
                "username": us.get("username", "") if us else "",
                "rol_app": us.get("rol_app", "USUARIO") if us else "USUARIO",
                "cuenta_activa": int(us.get("activo", 0)) if us else 0,
                "cuenta_bloqueada": int(us.get("bloqueado", 0)) if us else 0,
            })
        return pd.DataFrame(filas)

    def obtener_historico_trabajadores(self):
        emp_map = dict([(int(e["id_empleado"]), e) for e in self.tablas_demo["empleado"]])
        suc_map = dict([(int(s["id_empresa"]), str(s["nombre"])) for s in self.tablas_demo["empresa"]])
        filas = []
        hoy_dt = datetime.now()
        for c in self.tablas_demo["contrato_empresa"]:
            eid = int(c["id_empleado"])
            e_row = emp_map.get(eid)
            if e_row is None:
                continue
            f_alta = str(c["fecha_alta"])[:10]
            f_baja = c.get("fecha_baja")
            f_fin_ref = datetime.strptime(str(f_baja)[:10], "%Y-%m-%d") if f_baja else hoy_dt
            try:
                f_reg_dt = datetime.strptime(str(e_row["fecha_registro"])[:10], "%Y-%m-%d")
                antig = f_fin_ref.year - f_reg_dt.year - ((f_fin_ref.month, f_fin_ref.day) < (f_reg_dt.month, f_reg_dt.day))
                if antig < 0:
                    antig = 0
            except Exception:
                antig = 0
            try:
                f_alta_dt = datetime.strptime(f_alta, "%Y-%m-%d")
                dias_suc = max(0, (f_fin_ref - f_alta_dt).days)
            except Exception:
                dias_suc = 0
            filas.append({
                "id_contrato": c["id_contrato"],
                "id_empleado": eid,
                "dni": e_row["dni"],
                "nombre_completo": e_row["nombre_completo"],
                "id_empresa": c["id_empresa"],
                "sucursal": suc_map.get(int(c["id_empresa"]), "Sucursal " + str(c["id_empresa"])),
                "fecha_alta": f_alta,
                "fecha_baja": f_baja if f_baja else "NULL",
                "estado_movimiento": c["motivo_baja"],
                "fecha_alta_grupo": e_row["fecha_registro"],
                "años_antiguedad": antig,
                "dias_en_sucursal": dias_suc,
            })
        cols = [
            "id_contrato", "id_empleado", "dni", "nombre_completo", "id_empresa", "sucursal",
            "fecha_alta", "fecha_baja", "estado_movimiento", "fecha_alta_grupo",
            "años_antiguedad", "dias_en_sucursal",
        ]
        if not filas:
            return pd.DataFrame(columns=cols)
        df = pd.DataFrame(filas)
        df["_act"] = df["estado_movimiento"].apply(lambda x: 0 if x == "ACTIVO" else 1)
        df = df.sort_values(by=["_act", "id_contrato"], ascending=[True, False]).drop(columns=["_act"])
        return df

    def crear_empleado(self, dni, nombre_completo, vivienda, fecha_registro, id_empresa, precio_hora, username="", password_inicial=""):
        dni_l = str(dni).strip()
        nom_l = str(nombre_completo).strip()
        viv_l = str(vivienda).strip()
        fch_l = str(fecha_registro).strip()
        emp_l = int(id_empresa)
        precio_f = round(float(precio_hora), 2)
        if not dni_l or not nom_l or not viv_l:
            raise ValueError("DNI, Nombre completo y Vivienda son obligatorios.")
        if precio_f < 10.00:
            raise ValueError("El precio/hora mínimo permitido es 10.00 EUR.")
        for e in self.tablas_demo["empleado"]:
            if e["dni"] == dni_l:
                raise ValueError("Ya existe un trabajador con ese DNI.")

        nuevo_id = max([e["id_empleado"] for e in self.tablas_demo["empleado"]]) + 1 if self.tablas_demo["empleado"] else 1
        usr_in = str(username or "").strip().lower()
        pwd_in = "" if password_inicial is None else str(password_inicial)
        usr_final = usr_in if usr_in else "emp_{0}_{1}".format(nuevo_id, re.sub(r"[^A-Za-z0-9]", "", dni_l)[:6].lower())
        if not re.match(r"^[A-Za-z0-9._@-]+$", usr_final):
            raise ValueError("Nombre de usuario inválido (solo letras, números, '.', '_', '@' o '-').")
        for us in self.tablas_demo.get("usuario_sesion", []):
            if str(us.get("username", "")).lower() == usr_final:
                raise ValueError("Ya existe otra cuenta con ese nombre de usuario.")

        self.tablas_demo["empleado"].append({
            "id_empleado": nuevo_id, "dni": dni_l, "nombre_completo": nom_l, "vivienda": viv_l, "fecha_registro": fch_l
        })
        self.empleados.append((nuevo_id, nom_l, dni_l, viv_l, fch_l))
        nuevo_c = max([c["id_contrato"] for c in self.tablas_demo["contrato_empresa"]]) + 1 if self.tablas_demo["contrato_empresa"] else 1
        self.tablas_demo["contrato_empresa"].append({
            "id_contrato": nuevo_c, "id_empleado": nuevo_id, "id_empresa": emp_l,
            "fecha_alta": fch_l, "fecha_baja": None, "motivo_baja": "ACTIVO",
        })
        nuevo_s = max([s["id_salario"] for s in self.tablas_demo["salario_historico"]]) + 1 if self.tablas_demo["salario_historico"] else 1
        self.tablas_demo["salario_historico"].append({
            "id_salario": nuevo_s, "id_empleado": nuevo_id, "precio_hora": precio_f,
            "fecha_inicio": fch_l, "fecha_fin": None,
        })
        self.matriz_np = np.vstack([self.matriz_np, np.array([[1, 1, 1, 1, 0, 0, 0, 0, 0]], dtype=np.int32)])
        self.veces_demo_np = np.vstack([self.veces_demo_np, np.zeros((1, 9), dtype=np.int32)])
        self.ciclo_demo_np = np.vstack([self.ciclo_demo_np, np.zeros((1, 9), dtype=np.int32)])

        if pwd_in:
            pwd_final = pwd_in
        elif usr_in:
            pwd_final = "Emp2026!"
        else:
            pwd_final = dni_l
        ahora_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        salt_gen = hashlib.sha256(("{0}:{1}:{2}".format(nuevo_id, dni_l, ahora_s)).encode("utf-8")).hexdigest()[:32]
        hash_gen = hashlib.sha256((salt_gen + pwd_final).encode("utf-8")).hexdigest()
        nuevo_u = max([u["id_usuario_sesion"] for u in self.tablas_demo["usuario_sesion"]]) + 1 if self.tablas_demo.get("usuario_sesion") else 1
        self.tablas_demo.setdefault("usuario_sesion", []).append({
            "id_usuario_sesion": nuevo_u,
            "id_empleado": nuevo_id,
            "username": usr_final,
            "password_hash": hash_gen,
            "salt": salt_gen,
            "rol_app": "USUARIO",
            "activo": 1,
            "intentos_fallidos": 0,
            "bloqueado": 0,
            "ultimo_acceso": None,
            "fecha_creacion": ahora_s,
        })
        return nuevo_id

    def gestionar_cuenta_usuario(self, id_empleado, nueva_password="", desbloquear=False, activo=True):
        id_e = int(id_empleado)
        pwd_l = "" if nueva_password is None else str(nueva_password)
        objetivo = None
        for u in self.tablas_demo.get("usuario_sesion", []):
            if int(u["id_empleado"]) == id_e:
                objetivo = u
                break
        if objetivo is None:
            raise ValueError("El trabajador no tiene cuenta registrada en usuario_sesion.")
        if activo is not None:
            objetivo["activo"] = 1 if bool(activo) else 0
        if desbloquear:
            objetivo["intentos_fallidos"] = 0
            objetivo["bloqueado"] = 0
        if pwd_l != "":
            salt_gen = hashlib.sha256(("{0}:{1}".format(id_e, datetime.now().strftime("%Y%m%d%H%M%S%f"))).encode("utf-8")).hexdigest()[:32]
            objetivo["salt"] = salt_gen
            objetivo["password_hash"] = hashlib.sha256((salt_gen + pwd_l).encode("utf-8")).hexdigest()
        return 1

    def actualizar_datos_empleado(self, id_empleado, dni, nombre_completo, vivienda, fecha_registro, precio_hora=None):
        id_e = int(id_empleado)
        dni_l = str(dni).strip()
        nom_l = str(nombre_completo).strip()
        viv_l = str(vivienda).strip()
        fch_l = str(fecha_registro).strip()
        if not dni_l or not nom_l or not viv_l:
            raise ValueError("DNI, Nombre completo y Vivienda son obligatorios.")
        for e in self.tablas_demo["empleado"]:
            if e["dni"] == dni_l and e["id_empleado"] != id_e:
                raise ValueError("Otro trabajador ya tiene ese DNI.")

        objetivo = None
        for e in self.tablas_demo["empleado"]:
            if e["id_empleado"] == id_e:
                objetivo = e
                break
        if objetivo is None:
            raise ValueError("Empleado no encontrado.")
        objetivo["dni"] = dni_l
        objetivo["nombre_completo"] = nom_l
        objetivo["vivienda"] = viv_l
        objetivo["fecha_registro"] = fch_l

        for idx, tup in enumerate(self.empleados):
            if tup[0] == id_e:
                self.empleados[idx] = (id_e, nom_l, dni_l, viv_l, fch_l)
                break
        for h in self.horarios_rows:
            if h["id_empleado"] == id_e:
                h["dni"] = dni_l
                h["nombre_completo"] = nom_l
        if precio_hora is not None and str(precio_hora).strip() != "":
            p_f = round(float(precio_hora), 2)
            if p_f < 10.00:
                raise ValueError("El precio/hora mínimo es 10.00 EUR.")
            for s in self.tablas_demo["salario_historico"]:
                if s["id_empleado"] == id_e and s["fecha_fin"] is None:
                    s["precio_hora"] = p_f
        return 1

    def gestionar_baja_o_traslado(self, id_empleado, accion, id_nueva_sucursal):
        id_e = int(id_empleado)
        acc = str(accion).strip().upper()
        if acc not in ("TRASLADO_SUCURSAL", "BAJA_VOLUNTARIA", "DESPIDO"):
            raise ValueError("Acción no válida.")
        hoy = datetime.now().strftime("%Y-%m-%d")
        contrato_activo = None
        for c in self.tablas_demo["contrato_empresa"]:
            if c["id_empleado"] == id_e and c["motivo_baja"] == "ACTIVO" and not c["fecha_baja"]:
                contrato_activo = c
        if contrato_activo is None:
            raise ValueError("El empleado no tiene contrato ACTIVO actualmente.")

        id_emp_anterior = int(contrato_activo["id_empresa"])
        if acc == "TRASLADO_SUCURSAL":
            if id_nueva_sucursal is None or str(id_nueva_sucursal).strip() == "":
                raise ValueError("Indica la nueva sucursal de destino.")
            if int(id_nueva_sucursal) == id_emp_anterior:
                raise ValueError("El trabajador ya pertenece a esa misma sucursal activa.")

        contrato_activo["fecha_baja"] = hoy
        contrato_activo["motivo_baja"] = acc

        idx_e = self._idx_empleado(id_e)
        if idx_e is not None and id_emp_anterior == 1:
            self.matriz_np[idx_e, :] = 0

        if acc == "TRASLADO_SUCURSAL":
            nueva_suc = int(id_nueva_sucursal)
            nuevo_c = max([c["id_contrato"] for c in self.tablas_demo["contrato_empresa"]]) + 1
            self.tablas_demo["contrato_empresa"].append({
                "id_contrato": nuevo_c, "id_empleado": id_e, "id_empresa": nueva_suc,
                "fecha_alta": hoy, "fecha_baja": None, "motivo_baja": "ACTIVO",
            })
            if idx_e is not None and nueva_suc == 1:
                self.matriz_np[idx_e, :] = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0], dtype=np.int32)
        else:
            for u in self.tablas_demo.get("usuario_sesion", []):
                if int(u["id_empleado"]) == id_e:
                    u["activo"] = 0

        if id_emp_anterior == 1:
            fich_pares = set([
                (f.get("id_horario"), int(f["id_empleado"]))
                for f in self.tablas_demo["fichaje"]
                if f.get("id_horario") is not None
            ])
            huecos_recolocar = []
            nuevas_filas_h = []
            for r in self.horarios_rows:
                if int(r["id_empleado"]) == id_e and str(r["fecha"]) >= hoy and r["estado"] in ("ASIGNADO", "RECOLOCADO"):
                    huecos_recolocar.append((str(r["fecha"]), int(r["id_departamento"]), int(r["id_turno"])))
                    if (r.get("id_horario"), id_e) in fich_pares:
                        r["estado"] = "AUSENTE"
                        r["ultima_modificacion"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        nuevas_filas_h.append(r)
                else:
                    nuevas_filas_h.append(r)
            self.horarios_rows = nuevas_filas_h

            ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for fch_h, dep_h, tur_h in huecos_recolocar:
                quedan = sum(
                    1 for r in self.horarios_rows
                    if r["fecha"] == fch_h and r["id_departamento"] == dep_h
                    and r["id_turno"] == tur_h and r["estado"] in ("ASIGNADO", "RECOLOCADO")
                )
                if quedan == 0:
                    sec_nombre = SECCIONES_9_PLANO[dep_h][0]
                    cands = []
                    for r in self.horarios_rows:
                        if r["fecha"] == fch_h and r["id_turno"] == tur_h and r["id_departamento"] != dep_h and r["estado"] == "ASIGNADO":
                            idx_c = self._idx_empleado(r["id_empleado"])
                            if idx_c is None or int(self.matriz_np[idx_c, dep_h - 1]) != 1:
                                continue
                            f_prev = self._ultimo_trabajo_previo(r["id_empleado"], fch_h)
                            if f_prev is not None and f_prev["id_departamento"] == dep_h:
                                continue
                            en_orig = sum(
                                1 for rc in self.horarios_rows
                                if rc["fecha"] == fch_h and rc["id_turno"] == tur_h
                                and rc["id_departamento"] == r["id_departamento"]
                                and rc["estado"] in ("ASIGNADO", "RECOLOCADO")
                            )
                            if en_orig >= 2:
                                cands.append((-en_orig, int(self.veces_demo_np[idx_c, dep_h - 1]), r["id_empleado"], r))
                    if cands:
                        cands.sort(key=lambda item: (item[0], item[1], item[2]))
                        el = cands[0][3]
                        el["id_departamento_anterior"] = el["id_departamento"]
                        el["seccion_anterior_recolocacion"] = el["seccion_asignada_actual"]
                        el["id_departamento"] = dep_h
                        el["seccion_asignada_actual"] = sec_nombre
                        el["estado"] = "RECOLOCADO"
                        el["ultima_modificacion"] = ahora
        return 1

    def _rows_permisos_demo(self):
        filas = []
        for idx_e, emp in enumerate(self.tablas_demo["empleado"]):
            for sec_id in range(1, 10):
                filas.append({
                    "id_empleado": emp["id_empleado"],
                    "id_departamento": sec_id,
                    "puede_trabajar": int(self.matriz_np[idx_e, sec_id - 1]),
                })
        return filas

    def _rows_rotacion_demo(self):
        filas = []
        for idx_e, emp in enumerate(self.tablas_demo["empleado"]):
            for sec_id in range(1, 10):
                if int(self.matriz_np[idx_e, sec_id - 1]) == 1:
                    filas.append({
                        "id_empleado": emp["id_empleado"],
                        "id_departamento": sec_id,
                        "le_corresponde": 1,
                        "veces_realizadas": int(self.veces_demo_np[idx_e, sec_id - 1]),
                        "completado_en_ciclo": int(self.ciclo_demo_np[idx_e, sec_id - 1]),
                    })
        return filas

    def _obtener_lista_tabla_demo(self, nombre_tabla):
        if nombre_tabla == "permiso_departamento":
            return self._rows_permisos_demo()
        if nombre_tabla == "contabilizacion_rotacion":
            return self._rows_rotacion_demo()
        if nombre_tabla == "horario":
            return self.horarios_rows
        if nombre_tabla == "acceso_zona":
            return self.accesos_rows
        if nombre_tabla in self.tablas_demo:
            return self.tablas_demo[nombre_tabla]
        return None

    def listar_tablas_y_vistas(self):
        datos = []
        orden_tablas = [
            "empresa", "departamento", "zona", "turno", "necesidad_turno",
            "empleado", "contrato_empresa", "ausencia", "permiso_departamento",
            "contabilizacion_rotacion", "horario", "fichaje", "salario_historico",
            "nomina", "excepcion_acceso", "acceso_zona", "usuario_sesion",
        ]
        for nom in orden_tablas:
            lista = self._obtener_lista_tabla_demo(nom)
            datos.append({"nombre": nom, "tipo": "BASE TABLE (DEMO)", "filas_aprox": len(lista or [])})
        datos.append({"nombre": "v_historial_horarios", "tipo": "VIEW (DEMO)", "filas_aprox": len(self.obtener_historial_horarios(solo_historial=True))})
        datos.append({"nombre": "v_matriz_puestos_plano", "tipo": "VIEW (DEMO)", "filas_aprox": len(self.obtener_matriz_puestos_plano())})
        datos.append({"nombre": "v_huecos_sin_cubrir", "tipo": "VIEW (DEMO)", "filas_aprox": len(self._huecos_sin_cubrir_demo())})
        datos.append({"nombre": "v_usuario_mi_ficha", "tipo": "VIEW (DEMO)", "filas_aprox": len(self.tablas_demo["empleado"])})
        datos.append({"nombre": "v_usuario_mi_horario", "tipo": "VIEW (DEMO)", "filas_aprox": len(self.horarios_rows)})
        datos.append({"nombre": "v_usuario_mis_fichajes", "tipo": "VIEW (DEMO)", "filas_aprox": len(self.tablas_demo["fichaje"])})
        datos.append({"nombre": "v_usuario_mis_accesos", "tipo": "VIEW (DEMO)", "filas_aprox": len(self.accesos_rows)})
        datos.append({"nombre": "v_resumen_sueldo_mensual", "tipo": "VIEW (DEMO)", "filas_aprox": len(self.tablas_demo["empleado"])})
        datos.append({"nombre": "v_historico_trabajadores", "tipo": "VIEW (DEMO)", "filas_aprox": len(self.tablas_demo["contrato_empresa"])})
        datos.append({"nombre": "info_tablas", "tipo": "VIEW (DEMO)", "filas_aprox": 17})
        datos.append({"nombre": "registros_tablas", "tipo": "VIEW (DEMO)", "filas_aprox": 17})
        datos.append({"nombre": "estructura_bbdd", "tipo": "VIEW (DEMO)", "filas_aprox": 98})
        return pd.DataFrame(datos)

    def obtener_columnas_tabla(self, nombre_tabla):
        df = self.ver_tabla(nombre_tabla, limite=1)
        pks = set(self.pk_demo.get(nombre_tabla, []))
        filas = []
        for idx, col in enumerate(df.columns.tolist()):
            col_str = str(col)
            tipo = "varchar(150)"
            if col_str in OPCIONES_COLUMNAS_CONOCIDAS:
                ops = OPCIONES_COLUMNAS_CONOCIDAS[col_str]
                if ops == ["1", "0"] or ops == ["0", "1"]:
                    tipo = "tinyint(1)"
                else:
                    tipo = "enum(" + ",".join(["'" + o + "'" for o in ops]) + ")"
            filas.append({
                "Field": col_str,
                "Type": tipo,
                "Null": "NO" if col_str in pks else "YES",
                "Key": "PRI" if col_str in pks else "",
                "Default": None,
                "Extra": "auto_increment" if (len(pks) == 1 and col_str in pks) else "",
            })
        return pd.DataFrame(filas)

    def ver_tabla(self, nombre_tabla, limite=500):
        self.ultimo_sql_ejecutado = "SELECT * FROM `{0}` LIMIT {1};".format(nombre_tabla, int(limite))
        if nombre_tabla == "v_matriz_puestos_plano":
            return self.obtener_matriz_puestos_plano()
        if nombre_tabla == "v_historial_horarios":
            return self.obtener_historial_horarios(solo_historial=True).head(int(limite))
        if nombre_tabla == "v_usuario_mi_ficha":
            return self.obtener_ficha_empleados().head(int(limite))
        if nombre_tabla == "v_usuario_mi_horario":
            return self.obtener_historial_horarios().head(int(limite))
        if nombre_tabla == "v_usuario_mis_fichajes":
            return self.obtener_fichajes_detallados().head(int(limite))
        if nombre_tabla == "v_usuario_mis_accesos":
            return self.auditar_accesos_salas().head(int(limite))
        if nombre_tabla == "v_resumen_sueldo_mensual":
            return self.resumen_sueldo_por_horas(1, 2026, 10).head(int(limite))
        if nombre_tabla == "v_historico_trabajadores":
            return self.obtener_historico_trabajadores().head(int(limite))
        if nombre_tabla == "registros_tablas":
            df_t = self.listar_tablas_y_vistas()
            df_base = df_t[df_t["tipo"] == "BASE TABLE (DEMO)"].copy()
            return pd.DataFrame({
                "tabla": df_base["nombre"],
                "total_registros": df_base["filas_aprox"],
                "auditoria": ["DEMO EN MEMORIA" for _ in range(len(df_base))],
            }).head(int(limite))
        if nombre_tabla == "info_tablas":
            df_t = self.listar_tablas_y_vistas()
            df_base = df_t[df_t["tipo"] == "BASE TABLE (DEMO)"].copy()
            return pd.DataFrame({
                "nombre_tabla": df_base["nombre"],
                "motor_almacenamiento": ["InnoDB (DEMO)" for _ in range(len(df_base))],
                "filas_estimadas_estadistica": df_base["filas_aprox"],
                "colacion": ["utf8mb4_es_0900_ai_ci" for _ in range(len(df_base))],
            }).head(int(limite))
        if nombre_tabla == "estructura_bbdd":
            filas_est = []
            orden_tablas = [
                "empresa", "departamento", "zona", "turno", "necesidad_turno",
                "empleado", "contrato_empresa", "ausencia", "permiso_departamento",
                "contabilizacion_rotacion", "horario", "fichaje", "salario_historico",
                "nomina", "excepcion_acceso", "acceso_zona", "usuario_sesion",
            ]
            for nom_t in orden_tablas:
                df_c = self.obtener_columnas_tabla(nom_t)
                for pos, (_, r_c) in enumerate(df_c.iterrows(), start=1):
                    filas_est.append({
                        "tabla": nom_t,
                        "posicion": pos,
                        "columna": r_c["Field"],
                        "tipo_dato": r_c["Type"],
                        "admite_nulos": r_c["Null"],
                        "tipo_clave": r_c["Key"],
                        "extra": r_c["Extra"],
                    })
            return pd.DataFrame(filas_est).head(int(limite))
        if nombre_tabla == "v_huecos_sin_cubrir":
            return self._huecos_sin_cubrir_demo()
        if nombre_tabla == "horario":
            cols = [
                "id_horario", "id_empleado", "id_departamento", "id_departamento_anterior",
                "id_turno", "fecha", "estado", "en_historial", "fecha_envio_historial",
                "fecha_asignacion", "ultima_modificacion",
            ]
            return pd.DataFrame([{c: r.get(c) for c in cols} for r in self.horarios_rows]).head(int(limite))

        lista = self._obtener_lista_tabla_demo(nombre_tabla)
        if lista is None:
            raise ValueError("Objeto '{0}' no encontrado en Modo Demo.".format(nombre_tabla))
        return pd.DataFrame(lista).head(int(limite))

    def _huecos_sin_cubrir_demo(self):
        huecos = []
        fechas = sorted(list(set([
            r["fecha"] for r in self.horarios_rows
            if "2026-10-01" <= r["fecha"] <= "2026-10-31" and not _es_fin_de_semana(r["fecha"])
        ])))
        for fch in fechas:
            for d_id, (sec_nom, _) in SECCIONES_9_PLANO.items():
                cnt = sum(
                    1 for r in self.horarios_rows
                    if r["fecha"] == fch and r["id_departamento"] == d_id
                    and r["id_turno"] == 1 and r["estado"] in ("ASIGNADO", "RECOLOCADO")
                )
                if cnt < 2:
                    huecos.append({
                        "fecha": fch,
                        "departamento": sec_nom,
                        "turno": "MANANA",
                        "activos": cnt,
                        "faltan_para_2": 2 - cnt,
                    })
        if not huecos:
            return pd.DataFrame(columns=["fecha", "departamento", "turno", "activos", "faltan_para_2"])
        return pd.DataFrame(huecos)

    def _comparar_clave(self, val_fila, val_pk):
        return str(val_fila) == str(val_pk)

    def actualizar_fila_por_pk(self, nombre_tabla, pk_pares, col_objetivo, nuevo_valor):
        return self.actualizar_fila_completa_por_pk(nombre_tabla, pk_pares, {col_objetivo: nuevo_valor})

    def actualizar_fila_completa_por_pk(self, nombre_tabla, pk_pares, dict_cambios):
        if nombre_tabla.startswith("v_") or nombre_tabla in ("registros_tablas", "info_tablas", "estructura_bbdd"):
            raise RuntimeError("Las vistas son de solo lectura. Selecciona una tabla base.")
        pks_set = set(self.pk_demo.get(nombre_tabla, []))
        if nombre_tabla == "permiso_departamento":
            id_e = int([v for k, v in pk_pares if k == "id_empleado"][0])
            id_d = int([v for k, v in pk_pares if k == "id_departamento"][0])
            val = dict_cambios.get("puede_trabajar")
            if val is not None:
                self.actualizar_permiso_matriz(id_e, id_d, str(val).strip() in ("1", "True", "true", "SI"))
                self.ultimo_sql_ejecutado = "UPDATE `permiso_departamento` SET `puede_trabajar` = {0} WHERE `id_empleado` = {1} AND `id_departamento` = {2};".format(
                    1 if str(val).strip() in ("1", "True", "true", "SI") else 0, id_e, id_d
                )
            return 1

        lista = self._obtener_lista_tabla_demo(nombre_tabla)
        if lista is None:
            raise RuntimeError("Tabla no editable en Modo Demo.")

        objetivo = None
        for fila in lista:
            if all(self._comparar_clave(fila.get(k), v) for k, v in pk_pares):
                objetivo = fila
                break
        if objetivo is None:
            raise ValueError("No se encontró el registro en Demo.")

        set_legibles = []
        for col, val in dict_cambios.items():
            if col in pks_set:
                continue
            v_limpio = None if (val is None or str(val).strip().upper() == "NULL") else str(val).strip()
            if nombre_tabla == "horario" and col == "id_departamento" and v_limpio is not None:
                nuevo_d = int(v_limpio)
                if objetivo["id_departamento"] != nuevo_d:
                    objetivo["id_departamento_anterior"] = objetivo["id_departamento"]
                    objetivo["seccion_anterior_recolocacion"] = objetivo["seccion_asignada_actual"]
                objetivo["id_departamento"] = nuevo_d
                objetivo["seccion_asignada_actual"] = SECCIONES_9_PLANO.get(nuevo_d, ("Sección " + str(nuevo_d), False))[0]
                objetivo["ultima_modificacion"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._reajustar_dia_siguiente_demo(objetivo["id_empleado"], nuevo_d, objetivo["fecha"])
            elif nombre_tabla == "horario" and col == "id_turno" and v_limpio is not None:
                nuevo_t = int(v_limpio)
                objetivo["id_turno"] = nuevo_t
                nom_t, hi, hf = TURNOS_CATALOGO.get(nuevo_t, ("TURNO_" + str(nuevo_t), "06:00:00", "14:00:00"))
                objetivo["nombre_turno"] = nom_t
                objetivo["hora_inicio"] = hi
                objetivo["hora_fin"] = hf
                objetivo["ultima_modificacion"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            else:
                if col in objetivo and isinstance(objetivo[col], int) and v_limpio is not None and v_limpio.isdigit():
                    objetivo[col] = int(v_limpio)
                elif col in objetivo and isinstance(objetivo[col], float) and v_limpio is not None:
                    try:
                        objetivo[col] = float(v_limpio)
                    except Exception:
                        objetivo[col] = v_limpio
                else:
                    objetivo[col] = v_limpio
            set_legibles.append("`{0}` = {1}".format(col, _formatear_valor_sql(v_limpio)))

        if not set_legibles:
            raise ValueError("El identificador PK no puede modificarse.")
        where_legibles = ["`{0}` = {1}".format(k, _formatear_valor_sql(v)) for k, v in pk_pares]
        self.ultimo_sql_ejecutado = "UPDATE `{0}` SET {1} WHERE {2};".format(
            nombre_tabla, ", ".join(set_legibles), " AND ".join(where_legibles)
        )
        return 1

    def insertar_fila_tabla(self, nombre_tabla, dict_valores):
        if nombre_tabla.startswith("v_") or nombre_tabla in ("registros_tablas", "info_tablas", "estructura_bbdd"):
            raise RuntimeError("No se pueden insertar filas en una vista.")
        lista = self._obtener_lista_tabla_demo(nombre_tabla)
        if lista is None or nombre_tabla in ("permiso_departamento", "contabilizacion_rotacion"):
            raise RuntimeError("Usa la pestaña 'Matriz 9 Puestos' para gestionar permisos de secciones.")

        pks = self.pk_demo.get(nombre_tabla, [])
        nuevo = {}
        if len(pks) == 1 and str(dict_valores.get(pks[0], "")).strip() == "":
            pk_col = pks[0]
            nuevo[pk_col] = (max([int(r.get(pk_col, 0)) for r in lista]) + 1) if lista else 1

        for k, v in dict_valores.items():
            if k in nuevo:
                continue
            txt = str(v).strip()
            if txt == "" or txt.upper() == "NULL":
                nuevo[k] = None
            elif txt.isdigit() and k.startswith(("id_", "anio", "mes", "empleados_", "minutos_", "es_", "puede_", "permitido", "en_")):
                nuevo[k] = int(txt)
            else:
                nuevo[k] = txt

        if nombre_tabla == "horario":
            emp_id = int(nuevo.get("id_empleado", 1))
            dep_id = int(nuevo.get("id_departamento", 1))
            tur_id = int(nuevo.get("id_turno", 1))
            fch = str(nuevo.get("fecha", "2026-10-06"))
            est = str(nuevo.get("estado", "ASIGNADO"))
            self.guardar_o_modificar_horario(emp_id, dep_id, tur_id, fch, est)
        elif nombre_tabla == "fichaje":
            emp_id = int(nuevo.get("id_empleado", 1))
            suc_id = int(nuevo.get("id_empresa", 1))
            h_ent = str(nuevo.get("hora_entrada", "2026-10-06 06:00:00"))
            h_sal = str(nuevo.get("hora_salida") or "2026-10-06 14:00:00")
            self.registrar_fichaje_y_recalcular(emp_id, suc_id, h_ent, h_sal)
        elif nombre_tabla == "empleado":
            self.crear_empleado(
                nuevo.get("dni", ""),
                nuevo.get("nombre_completo", ""),
                nuevo.get("vivienda", "Sin dirección"),
                nuevo.get("fecha_registro", datetime.now().strftime("%Y-%m-%d")),
                1,
                13.50,
            )
        else:
            lista.append(nuevo)

        cols_s = ["`{0}`".format(k) for k in nuevo.keys()]
        vals_s = [_formatear_valor_sql(v) for v in nuevo.values()]
        self.ultimo_sql_ejecutado = "INSERT INTO `{0}` ({1}) VALUES ({2});".format(
            nombre_tabla, ", ".join(cols_s), ", ".join(vals_s)
        )
        return 1

    def eliminar_fila_por_pk(self, nombre_tabla, pk_pares):
        if nombre_tabla.startswith("v_") or nombre_tabla in ("registros_tablas", "info_tablas", "estructura_bbdd"):
            raise RuntimeError("Las vistas son de solo lectura.")
        lista = self._obtener_lista_tabla_demo(nombre_tabla)
        if lista is None or nombre_tabla in ("permiso_departamento", "contabilizacion_rotacion"):
            raise RuntimeError("Usa la pestaña 'Matriz 9 Puestos' para deshabilitar secciones.")
        for idx, fila in enumerate(lista):
            if all(self._comparar_clave(fila.get(k), v) for k, v in pk_pares):
                lista.pop(idx)
                where_legibles = ["`{0}` = {1}".format(k, _formatear_valor_sql(v)) for k, v in pk_pares]
                self.ultimo_sql_ejecutado = "DELETE FROM `{0}` WHERE {1};".format(nombre_tabla, " AND ".join(where_legibles))
                return 1
        raise ValueError("Registro no encontrado.")

    def obtener_matriz_puestos_plano(self):
        secciones = [datos[0] for _, datos in sorted(SECCIONES_9_PLANO.items())]
        activos_ids = set([
            c["id_empleado"] for c in self.tablas_demo["contrato_empresa"]
            if int(c["id_empresa"]) == 1 and c["motivo_baja"] == "ACTIVO" and not c["fecha_baja"]
        ])
        indices_act = []
        emp_ids = []
        emp_noms = []
        for idx_e, emp in enumerate(self.tablas_demo["empleado"]):
            if emp["id_empleado"] in activos_ids:
                indices_act.append(idx_e)
                emp_ids.append(emp["id_empleado"])
                emp_noms.append(emp["nombre_completo"])

        if not indices_act:
            return pd.DataFrame(columns=["id_empleado", "nombre_completo"] + secciones + ["TOTAL_SECCIONES_SI", "POLIVALENCIA_%"])

        mat_act = self.matriz_np[indices_act, :]
        df = pd.DataFrame(
            np.where(mat_act == 1, "SI", "NO"),
            columns=secciones,
        )
        df.insert(0, "id_empleado", emp_ids)
        df.insert(1, "nombre_completo", emp_noms)
        totales = np.sum(mat_act, axis=1)
        df["TOTAL_SECCIONES_SI"] = totales
        df["POLIVALENCIA_%"] = np.round((totales / 9.0) * 100.0, 2)
        return df

    def actualizar_permiso_matriz(self, id_empleado, id_departamento, puede_trabajar):
        idx_emp = self._idx_empleado(id_empleado)
        if idx_emp is None or not (1 <= int(id_departamento) <= 9):
            raise ValueError("Empleado o sección fuera de rango en Modo Demo.")
        self.matriz_np[idx_emp, int(id_departamento) - 1] = 1 if puede_trabajar else 0
        return 1

    def obtener_historial_horarios(self, id_empleado=None, fecha=None, fecha_inicio=None, fecha_fin=None, solo_historial=None):
        df = pd.DataFrame(self.horarios_rows)
        if id_empleado is not None:
            df = df[df["id_empleado"] == int(id_empleado)]
        if fecha is not None and str(fecha).strip() != "":
            df = df[df["fecha"] == str(fecha).strip()]
        if fecha_inicio is not None and fecha_fin is not None:
            df = df[(df["fecha"] >= str(fecha_inicio)) & (df["fecha"] <= str(fecha_fin))]
        if solo_historial is True:
            df = df[df["en_historial"] == 1]
        elif solo_historial is False:
            df = df[df["en_historial"] == 0]
        cols = [
            "id_horario", "fecha", "id_empleado", "dni", "nombre_completo",
            "seccion_asignada_actual", "seccion_anterior_recolocacion",
            "nombre_turno", "hora_inicio", "hora_fin", "estado",
            "en_historial", "ciclo_retencion", "fecha_envio_historial",
            "fecha_asignacion", "ultima_modificacion",
        ]
        if df.empty:
            return pd.DataFrame(columns=cols)
        return df[cols].sort_values(by=["fecha", "id_empleado"], ascending=[False, True])

    def archivar_horarios_antiguos(self):
        limite = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cnt = 0
        for r in self.horarios_rows:
            if int(r.get("en_historial", 0)) == 0 and str(r["fecha"]) <= limite:
                r["en_historial"] = 1
                r["ciclo_retencion"] = "HISTORIAL (>1 AÑO)"
                r["fecha_envio_historial"] = ahora
                cnt += 1
        return cnt

    def guardar_o_modificar_horario(self, id_empleado, id_departamento, id_turno, fecha, estado="ASIGNADO", tipo_falta="NO_JUSTIFICADA", fecha_aviso=None):
        if _es_fin_de_semana(fecha):
            raise ValueError("Los fines de semana (sábado y domingo) no se trabajan.")
        est_norm = str(estado).strip().upper()
        if est_norm == "AUSENTE":
            aviso_final = fecha_aviso or "{0} 01:00:00".format(fecha)
            return self.registrar_falta_y_recolocar(id_empleado, tipo_falta, fecha, aviso_final)
        if est_norm not in ("ASIGNADO", "RECOLOCADO"):
            est_norm = "ASIGNADO"

        id_emp = int(id_empleado)
        id_dep = int(id_departamento)
        id_tur = int(id_turno)
        idx_emp = self._idx_empleado(id_emp)
        if idx_emp is None:
            raise ValueError("Empleado no encontrado en Modo Demo.")
        if int(self.matriz_np[idx_emp, id_dep - 1]) != 1:
            raise ValueError("El empleado no está habilitado en su matriz PRL para '{0}'.".format(SECCIONES_9_PLANO[id_dep][0]))

        fila_prev = self._ultimo_trabajo_previo(id_emp, fecha)
        if fila_prev is not None and fila_prev["id_departamento"] == id_dep:
            raise ValueError("Un trabajador no puede repetir el mismo puesto dos días laborables seguidos (último previo {0} en '{1}').".format(
                fila_prev["fecha"], SECCIONES_9_PLANO[id_dep][0]
            ))

        emp_info = self.tablas_demo["empleado"][idx_emp]
        nombre_emp = emp_info["nombre_completo"]
        dni_emp = emp_info["dni"]
        nombre_sec = SECCIONES_9_PLANO[id_dep][0]
        nom_tur, h_ini, h_fin = TURNOS_CATALOGO[id_tur]
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        id_h_dia = int(str(fecha).strip().replace("-", "")[:8])
        existente = self._buscar_horario(id_emp, fecha)
        if existente is not None:
            existente["id_horario"] = id_h_dia
            if existente["id_departamento"] != id_dep:
                existente["id_departamento_anterior"] = existente["id_departamento"]
                existente["seccion_anterior_recolocacion"] = existente["seccion_asignada_actual"]
            existente["id_departamento"] = id_dep
            existente["seccion_asignada_actual"] = nombre_sec
            existente["id_turno"] = id_tur
            existente["nombre_turno"] = nom_tur
            existente["hora_inicio"] = h_ini
            existente["hora_fin"] = h_fin
            existente["estado"] = est_norm
            existente["ultima_modificacion"] = ahora
        else:
            self.horarios_rows.append({
                "id_horario": id_h_dia, "fecha": fecha, "id_empleado": id_emp, "dni": dni_emp,
                "nombre_completo": nombre_emp, "id_departamento": id_dep,
                "seccion_asignada_actual": nombre_sec, "id_departamento_anterior": None,
                "seccion_anterior_recolocacion": "SIN CAMBIO (SECCION ORIGINAL)",
                "id_turno": id_tur, "nombre_turno": nom_tur, "hora_inicio": h_ini,
                "hora_fin": h_fin, "estado": est_norm,
                "en_historial": 0, "ciclo_retencion": "ACTIVO (<1 AÑO)", "fecha_envio_historial": None,
                "fecha_asignacion": ahora, "ultima_modificacion": ahora,
            })

        aviso_reajuste = self._reajustar_dia_siguiente_demo(id_emp, id_dep, fecha)
        if aviso_reajuste:
            self.ultimo_resumen_falta = "Horario guardado en {0}. {1}".format(fecha, aviso_reajuste)
        else:
            self.ultimo_resumen_falta = "Horario actualizado en {0} sin repetir el último día laborable.".format(fecha)
        return self.obtener_historial_horarios(id_empleado=id_emp, fecha=fecha)

    def generar_horario_mes(self, id_empresa, anio, mes):
        anio_i = int(anio)
        mes_i = int(mes)
        num_dias = calendar.monthrange(anio_i, mes_i)[1]
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        activos_ids = set([
            c["id_empleado"] for c in self.tablas_demo["contrato_empresa"]
            if c["id_empresa"] == int(id_empresa) and c["motivo_baja"] == "ACTIVO" and not c["fecha_baja"]
        ])

        cualificados_por_sec = {}
        for sec_id in range(1, 10):
            cualificados_por_sec[sec_id] = int(np.sum(self.matriz_np[:, sec_id - 1]))

        orden_empleados = sorted(
            [idx for idx, emp in enumerate(self.tablas_demo["empleado"]) if emp["id_empleado"] in activos_ids],
            key=lambda idx: (int(np.sum(self.matriz_np[idx])), self.tablas_demo["empleado"][idx]["id_empleado"]),
        )

        for dia in range(1, num_dias + 1):
            if datetime(anio_i, mes_i, dia).weekday() >= 5:
                continue
            fecha_str = "{0:04d}-{1:02d}-{2:02d}".format(anio_i, mes_i, dia)
            id_h_dia = int("{0:04d}{1:02d}{2:02d}".format(anio_i, mes_i, dia))
            for idx_emp in orden_empleados:
                emp_d = self.tablas_demo["empleado"][idx_emp]
                id_emp = emp_d["id_empleado"]
                nombre_emp = emp_d["nombre_completo"]
                dni_emp = emp_d["dni"]
                if self._buscar_horario(id_emp, fecha_str) is not None:
                    continue

                fila_prev = self._ultimo_trabajo_previo(id_emp, fecha_str)
                depto_prev = fila_prev["id_departamento"] if fila_prev is not None else None
                fila_sig = self._siguiente_trabajo_futuro(id_emp, fecha_str)
                depto_sig = fila_sig["id_departamento"] if fila_sig is not None else None

                candidatos = []
                for sec_id in range(1, 10):
                    if int(self.matriz_np[idx_emp, sec_id - 1]) != 1:
                        continue
                    if depto_prev is not None and sec_id == depto_prev:
                        continue
                    if depto_sig is not None and sec_id == depto_sig:
                        continue
                    en_depto_hoy = sum(
                        1 for r in self.horarios_rows
                        if r["fecha"] == fecha_str
                        and r["id_departamento"] == sec_id
                        and r["estado"] in ("ASIGNADO", "RECOLOCADO")
                    )
                    for tur_id in (1, 2, 3):
                        en_slot_hoy = sum(
                            1 for r in self.horarios_rows
                            if r["fecha"] == fecha_str
                            and r["id_departamento"] == sec_id
                            and r["id_turno"] == tur_id
                            and r["estado"] in ("ASIGNADO", "RECOLOCADO")
                        )
                        if en_slot_hoy < 2:
                            prio_vacio = 0 if en_depto_hoy == 0 else 1
                            candidatos.append((
                                prio_vacio,
                                tur_id,
                                cualificados_por_sec[sec_id],
                                int(self.ciclo_demo_np[idx_emp, sec_id - 1]),
                                int(self.veces_demo_np[idx_emp, sec_id - 1]),
                                sec_id,
                            ))

                if not candidatos:
                    continue

                candidatos.sort()
                elegido = candidatos[0]
                tur_elegido = elegido[1]
                sec_elegida = elegido[5]
                nom_tur, h_ini, h_fin = TURNOS_CATALOGO[tur_elegido]

                self.horarios_rows.append({
                    "id_horario": id_h_dia,
                    "fecha": fecha_str,
                    "id_empleado": id_emp,
                    "dni": dni_emp,
                    "nombre_completo": nombre_emp,
                    "id_departamento": sec_elegida,
                    "seccion_asignada_actual": SECCIONES_9_PLANO[sec_elegida][0],
                    "id_departamento_anterior": None,
                    "seccion_anterior_recolocacion": "SIN CAMBIO (SECCION ORIGINAL)",
                    "id_turno": tur_elegido,
                    "nombre_turno": nom_tur,
                    "hora_inicio": h_ini,
                    "hora_fin": h_fin,
                    "estado": "ASIGNADO",
                    "en_historial": 0,
                    "ciclo_retencion": "ACTIVO (<1 AÑO)",
                    "fecha_envio_historial": None,
                    "fecha_asignacion": ahora,
                    "ultima_modificacion": ahora,
                })

                self.veces_demo_np[idx_emp, sec_elegida - 1] += 1
                self.ciclo_demo_np[idx_emp, sec_elegida - 1] = 1

                pendientes = 0
                for sec_chk in range(1, 10):
                    if int(self.matriz_np[idx_emp, sec_chk - 1]) == 1 and int(self.ciclo_demo_np[idx_emp, sec_chk - 1]) == 0:
                        pendientes += 1
                if pendientes == 0:
                    self.ciclo_demo_np[idx_emp, :] = 0

        return self.obtener_historial_horarios()

    def registrar_falta_y_recolocar(self, id_empleado, tipo_ausencia, fecha_baja, fecha_hora_aviso):
        if _es_fin_de_semana(fecha_baja):
            raise ValueError("Los sábados y domingos son días de descanso; no hay turnos que cubrir.")
        id_emp = int(id_empleado)
        fila_baja = None
        for r in self.horarios_rows:
            if r["id_empleado"] == id_emp and r["fecha"] == fecha_baja and r["estado"] in ("ASIGNADO", "RECOLOCADO"):
                fila_baja = r
                break
        if fila_baja is None:
            raise ValueError("El empleado no tiene un turno asignado activo en la fecha {0}.".format(fecha_baja))

        dt_aviso = datetime.strptime(str(fecha_hora_aviso).strip(), "%Y-%m-%d %H:%M:%S")
        dt_inicio = datetime.strptime("{0} {1}".format(fecha_baja, fila_baja["hora_inicio"]), "%Y-%m-%d %H:%M:%S")
        minutos_antelacion = _diff_minutos(dt_inicio, dt_aviso)
        if tipo_ausencia in ("JUSTIFICADA", "MOTIVOS_PERSONALES") and minutos_antelacion < 240:
            raise ValueError("Las bajas {0} requieren al menos 4 horas (240 min) de antelación al inicio del turno.".format(tipo_ausencia))

        porcentaje_map = {"JUSTIFICADA": 75.00, "MOTIVOS_PERSONALES": 100.00, "NO_JUSTIFICADA": 0.00}
        nuevo_id_aus = max([a["id_ausencia"] for a in self.tablas_demo["ausencia"]]) + 1 if self.tablas_demo["ausencia"] else 1
        self.tablas_demo["ausencia"].append({
            "id_ausencia": nuevo_id_aus,
            "id_empleado": id_emp,
            "tipo": str(tipo_ausencia),
            "fecha_inicio": fecha_baja,
            "fecha_fin": fecha_baja,
            "fecha_notificacion": str(fecha_hora_aviso).strip(),
            "porcentaje_cobro": porcentaje_map.get(str(tipo_ausencia), 0.00),
        })

        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fila_baja["estado"] = "AUSENTE"
        fila_baja["ultima_modificacion"] = ahora

        dep_afectado = fila_baja["id_departamento"]
        tur_afectado = fila_baja["id_turno"]
        sec_nombre = SECCIONES_9_PLANO[dep_afectado][0]

        quedan = sum(
            1 for r in self.horarios_rows
            if r["fecha"] == fecha_baja
            and r["id_departamento"] == dep_afectado
            and r["id_turno"] == tur_afectado
            and r["estado"] in ("ASIGNADO", "RECOLOCADO")
        )

        if quedan >= 1:
            self.ultimo_resumen_falta = (
                "Solo faltó 1 persona en '{0}' ({1}); todavía queda {2} trabajador activo cubriendo el puesto. Se deja como está sin mover a nadie."
            ).format(sec_nombre, fecha_baja, quedan)
            return self.obtener_historial_horarios(fecha=fecha_baja)

        sustitutos = []
        for r in self.horarios_rows:
            if (
                r["fecha"] == fecha_baja
                and r["id_turno"] == tur_afectado
                and r["id_departamento"] != dep_afectado
                and r["estado"] == "ASIGNADO"
            ):
                idx_cand = self._idx_empleado(r["id_empleado"])
                if idx_cand is None or int(self.matriz_np[idx_cand, dep_afectado - 1]) != 1:
                    continue
                fila_prev_cand = self._ultimo_trabajo_previo(r["id_empleado"], fecha_baja)
                if fila_prev_cand is not None and fila_prev_cand["id_departamento"] == dep_afectado:
                    continue
                en_origen = sum(
                    1 for rc in self.horarios_rows
                    if rc["fecha"] == fecha_baja
                    and rc["id_turno"] == tur_afectado
                    and rc["id_departamento"] == r["id_departamento"]
                    and rc["estado"] in ("ASIGNADO", "RECOLOCADO")
                )
                if en_origen >= 2:
                    veces_dest = int(self.veces_demo_np[idx_cand, dep_afectado - 1])
                    sustitutos.append((-en_origen, veces_dest, r["id_empleado"], r))

        if sustitutos:
            sustitutos.sort(key=lambda item: (item[0], item[1], item[2]))
            elegido_row = sustitutos[0][3]
            sec_orig_nom = elegido_row["seccion_asignada_actual"]
            elegido_row["id_departamento_anterior"] = elegido_row["id_departamento"]
            elegido_row["seccion_anterior_recolocacion"] = sec_orig_nom
            elegido_row["id_departamento"] = dep_afectado
            elegido_row["seccion_asignada_actual"] = sec_nombre
            elegido_row["estado"] = "RECOLOCADO"
            elegido_row["ultima_modificacion"] = ahora

            aviso_reajuste = self._reajustar_dia_siguiente_demo(elegido_row["id_empleado"], dep_afectado, fecha_baja)
            msg = (
                "Faltaban las 2 personas de '{0}' ({1}, 0 activas). Se recolocó automáticamente a '{2}' desde '{3}' "
                "(no trabajó ahí el día laborable previo y queda >= 1 persona en origen)."
            ).format(sec_nombre, fecha_baja, elegido_row["nombre_completo"], sec_orig_nom)
            if aviso_reajuste:
                msg += " " + aviso_reajuste
            self.ultimo_resumen_falta = msg
        else:
            self.ultimo_resumen_falta = (
                "Faltan las 2 personas de '{0}' ({1}), pero ningún compañero disponible cumple matriz PRL, "
                "holgura >= 2 en origen y no repetir días laborables seguidos."
            ).format(sec_nombre, fecha_baja)

        return self.obtener_historial_horarios(fecha=fecha_baja)

    def calcular_nominas_mes(self, id_empresa, anio, mes):
        df_res = self.resumen_sueldo_por_horas(id_empresa, anio, mes)
        mapa_totales = {}
        for _, row in df_res.iterrows():
            mapa_totales[int(row["id_empleado"])] = float(row["nomina_total_mes_eur"])

        for eid, bruto in mapa_totales.items():
            encontrado = False
            for n in self.tablas_demo["nomina"]:
                if n["id_empleado"] == eid and n["id_empresa"] == int(id_empresa) and n["anio"] == int(anio) and n["mes"] == int(mes):
                    n["importe_bruto"] = bruto
                    encontrado = True
                    break
            if not encontrado:
                nid = max([n["id_nomina"] for n in self.tablas_demo["nomina"]]) + 1 if self.tablas_demo["nomina"] else 1
                self.tablas_demo["nomina"].append({
                    "id_nomina": nid, "id_empleado": eid, "id_empresa": int(id_empresa),
                    "anio": int(anio), "mes": int(mes), "importe_bruto": bruto,
                })
        return len(mapa_totales)

    def obtener_fichajes_detallados(self, id_empresa=None, anio=None, mes=None):
        emp_noms = dict([(e["id_empleado"], e["nombre_completo"]) for e in self.tablas_demo["empleado"]])
        suc_noms = dict([(s["id_empresa"], s["nombre"]) for s in self.tablas_demo["empresa"]])
        filas = []
        for f in self.tablas_demo["fichaje"]:
            ent = str(f["hora_entrada"])
            if id_empresa is not None and f["id_empresa"] != int(id_empresa):
                continue
            if anio is not None and int(ent[:4]) != int(anio):
                continue
            if mes is not None and int(ent[5:7]) != int(mes):
                continue
            sal = f.get("hora_salida")
            precio = self._precio_hora_demo(f["id_empleado"])
            if sal:
                mins = _diff_minutos(
                    datetime.strptime(str(sal)[:19], "%Y-%m-%d %H:%M:%S"),
                    datetime.strptime(ent[:19], "%Y-%m-%d %H:%M:%S"),
                )
                horas = round(max(0.0, mins / 60.0), 2)
            else:
                horas = 0.0
            extra = int(f.get("minutos_extra", 0) or 0)
            base_eur = round(horas * precio, 2)
            plus_eur = round((extra / 60.0) * precio * 0.25, 2)
            filas.append({
                "id_fichaje": f["id_fichaje"],
                "id_empleado": f["id_empleado"],
                "nombre_completo": emp_noms.get(f["id_empleado"], "Emp " + str(f["id_empleado"])),
                "sucursal": suc_noms.get(f["id_empresa"], "Sucursal"),
                "hora_entrada": ent,
                "hora_salida": sal or "",
                "horas_fichadas": horas,
                "minutos_extra": extra,
                "precio_hora": precio,
                "sueldo_horas_eur": base_eur,
                "plus_extra_25_eur": plus_eur,
                "total_fichaje_eur": round(base_eur + plus_eur, 2),
            })
        cols = [
            "id_fichaje", "id_empleado", "nombre_completo", "sucursal", "hora_entrada", "hora_salida",
            "horas_fichadas", "minutos_extra", "precio_hora", "sueldo_horas_eur", "plus_extra_25_eur", "total_fichaje_eur",
        ]
        if not filas:
            return pd.DataFrame(columns=cols)
        return pd.DataFrame(filas).sort_values(by=["hora_entrada", "id_fichaje", "id_empleado"], ascending=[False, False, True])

    def resumen_sueldo_por_horas(self, id_empresa, anio, mes):
        df_f = self.obtener_fichajes_detallados(id_empresa=id_empresa, anio=anio, mes=mes)
        f_ini = "{0:04d}-{1:02d}-01".format(int(anio), int(mes))
        f_fin = "{0:04d}-{1:02d}-{2:02d}".format(int(anio), int(mes), calendar.monthrange(int(anio), int(mes))[1])
        nominas_mes = dict([
            (int(n["id_empleado"]), float(n["importe_bruto"]))
            for n in self.tablas_demo["nomina"]
            if int(n["id_empresa"]) == int(id_empresa)
            and int(n["anio"]) == int(anio)
            and int(n["mes"]) == int(mes)
        ])
        res = []
        for emp in self.tablas_demo["empleado"]:
            eid = emp["id_empleado"]
            precio = self._precio_hora_demo(eid)
            sub = df_f[df_f["id_empleado"] == eid] if not df_f.empty else pd.DataFrame()
            num_f = int(len(sub))
            horas_tot = float(round(sub["horas_fichadas"].sum(), 2)) if num_f > 0 else 0.0
            mins_ext = int(sub["minutos_extra"].sum()) if num_f > 0 else 0
            eur_horas = float(round(sub["total_fichaje_eur"].sum(), 2)) if num_f > 0 else 0.0
            eur_bajas = 0.0
            for a in self.tablas_demo["ausencia"]:
                if a["id_empleado"] == eid and a["fecha_inicio"] <= f_fin and a["fecha_fin"] >= f_ini:
                    d0 = datetime.strptime(max(a["fecha_inicio"], f_ini), "%Y-%m-%d")
                    d1 = datetime.strptime(min(a["fecha_fin"], f_fin), "%Y-%m-%d")
                    dias_a = (d1 - d0).days + 1
                    eur_bajas += dias_a * 8.0 * precio * (float(a["porcentaje_cobro"]) / 100.0)
            eur_bajas = round(eur_bajas, 2)
            if num_f == 0 and eur_bajas == 0.0 and eid in nominas_mes:
                total_nomina = round(nominas_mes[eid], 2)
            else:
                total_nomina = round(eur_horas + eur_bajas, 2)
            en_sucursal = any(
                c["id_empleado"] == eid and c["id_empresa"] == int(id_empresa)
                and str(c["fecha_alta"]) <= f_fin
                and (not c["fecha_baja"] or str(c["fecha_baja"]) >= f_ini)
                for c in self.tablas_demo["contrato_empresa"]
            )
            if en_sucursal or num_f > 0 or eid in nominas_mes:
                res.append({
                    "id_empleado": eid,
                    "nombre_completo": emp["nombre_completo"],
                    "num_fichajes": num_f,
                    "total_horas_fichadas": horas_tot,
                    "total_minutos_extra": mins_ext,
                    "sueldo_horas_fichadas_eur": eur_horas,
                    "importe_ausencias_eur": eur_bajas,
                    "nomina_total_mes_eur": total_nomina,
                })
        if not res:
            return pd.DataFrame(columns=[
                "id_empleado", "nombre_completo", "num_fichajes", "total_horas_fichadas",
                "total_minutos_extra", "sueldo_horas_fichadas_eur", "importe_ausencias_eur", "nomina_total_mes_eur",
            ])
        return pd.DataFrame(res).sort_values(by="id_empleado")

    def registrar_fichaje_y_recalcular(self, id_empleado, id_empresa, hora_entrada, hora_salida, id_fichaje=None):
        id_emp = int(id_empleado)
        id_suc = int(id_empresa)
        ent_s = str(hora_entrada).strip()
        sal_s = str(hora_salida).strip()
        dt_ent = datetime.strptime(ent_s, "%Y-%m-%d %H:%M:%S")
        dt_sal = datetime.strptime(sal_s, "%Y-%m-%d %H:%M:%S")
        if dt_sal <= dt_ent:
            raise ValueError("La hora de salida debe ser posterior a la hora de entrada.")

        mins = int(_diff_minutos(dt_sal, dt_ent))
        ext = max(0, mins - 480)
        id_f_dia = int(dt_ent.strftime("%Y%m%d"))
        hor = self._buscar_horario(id_emp, ent_s[:10])
        hid = hor["id_horario"] if hor is not None else None

        if id_fichaje is not None and str(id_fichaje).strip() != "":
            objetivo = None
            for f in self.tablas_demo["fichaje"]:
                if f["id_fichaje"] == int(id_fichaje) and f["id_empleado"] == id_emp:
                    objetivo = f
                    break
            if objetivo is None:
                raise ValueError("No se encontró el fichaje indicado para ese empleado.")
            if id_f_dia != int(id_fichaje):
                for f in self.tablas_demo["fichaje"]:
                    if f["id_fichaje"] == id_f_dia and f["id_empleado"] == id_emp:
                        raise ValueError("Ya existe un fichaje para este empleado en la fecha {0}.".format(ent_s[:10]))
            objetivo["id_fichaje"] = id_f_dia
            objetivo["id_horario"] = hid
            objetivo["hora_entrada"] = ent_s
            objetivo["hora_salida"] = sal_s
            objetivo["minutos_extra"] = ext
        else:
            existente = None
            for f in self.tablas_demo["fichaje"]:
                if f["id_fichaje"] == id_f_dia and f["id_empleado"] == id_emp:
                    existente = f
                    break
            if existente is not None:
                existente["id_empresa"] = id_suc
                existente["id_horario"] = hid
                existente["hora_entrada"] = ent_s
                existente["hora_salida"] = sal_s
                existente["minutos_extra"] = ext
            else:
                self.tablas_demo["fichaje"].append({
                    "id_fichaje": id_f_dia, "id_empleado": id_emp, "id_empresa": id_suc,
                    "id_horario": hid, "hora_entrada": ent_s, "hora_salida": sal_s, "minutos_extra": ext,
                })

        self.calcular_nominas_mes(id_suc, dt_ent.year, dt_ent.month)
        return self.obtener_fichajes_detallados(id_empresa=id_suc, anio=dt_ent.year, mes=dt_ent.month)

    def mantenimiento_anual(self):
        self.ciclo_demo_np[:, :] = 0
        self.archivar_horarios_antiguos()
        return 1

    def listar_excepciones_autorizadas(self):
        emp_noms = dict([(e["id_empleado"], e["nombre_completo"]) for e in self.tablas_demo["empleado"]])
        zona_noms = dict([(z[0], z[2]) for z in SALAS_PLANO_FABRICA])
        filas = []
        for ex in self.tablas_demo["excepcion_acceso"]:
            filas.append({
                "id_excepcion": ex["id_excepcion"],
                "fecha_validez": ex["fecha_validez"],
                "id_empleado": ex["id_empleado"],
                "empleado_autorizado": emp_noms.get(ex["id_empleado"], ""),
                "sala_plano": zona_noms.get(ex["id_zona"], ""),
                "autorizado_por": ex["autorizado_por"],
                "jefe_autorizador": emp_noms.get(ex["autorizado_por"], ""),
                "explicacion_guardada": ex["tipo"],
            })
        return pd.DataFrame(filas).sort_values(by=["fecha_validez", "id_excepcion"], ascending=[False, False])

    def autorizar_excepcion_sala(self, id_empleado, id_zona, autorizado_por, fecha_validez, explicacion, registrar_paso_ahora=True, fecha_hora_paso=None):
        id_emp = int(id_empleado)
        id_z = int(id_zona)
        id_jefe = int(autorizado_por)
        exp_txt = str(explicacion).strip()
        fch_val = str(fecha_validez).strip()[:10]
        if not exp_txt:
            raise ValueError("Debes escribir obligatoriamente una explicación para autorizar la entrada a la sala.")
        if id_emp == id_jefe:
            raise ValueError("Un empleado no puede autoautorizarse su propia entrada.")

        nuevo_ex = max([x["id_excepcion"] for x in self.tablas_demo["excepcion_acceso"]]) + 1 if self.tablas_demo["excepcion_acceso"] else 1
        self.tablas_demo["excepcion_acceso"].append({
            "id_excepcion": nuevo_ex,
            "id_empleado": id_emp,
            "id_zona": id_z,
            "tipo": exp_txt[:150],
            "autorizado_por": id_jefe,
            "fecha_validez": fch_val,
        })
        # Simula trg_excepcion_regularizar_accesos: regulariza retroactivamente accesos denegados de ese día y sala
        emp_noms = dict([(int(e["id_empleado"]), str(e["nombre_completo"])) for e in self.tablas_demo["empleado"]])
        jefe_nom = emp_noms.get(id_jefe, "Encargado")
        for ac in self.accesos_rows:
            if (
                int(ac.get("id_empleado", -1)) == id_emp
                and int(ac.get("id_zona", -1)) == id_z
                and str(ac.get("fecha_hora", ""))[:10] == fch_val
                and (str(ac.get("permitido", "")).upper() == "NO" or ac.get("origen") == "FUERA_DE_HORARIO")
            ):
                ac["permitido"] = "SI"
                ac["estado_enum_horario"] = "CORRECTO"
                ac["origen"] = "EXCEPCION_AUTORIZADA"
                ac["autorizado_por_jefe"] = jefe_nom
                ac["explicacion_autorizacion"] = exp_txt[:150]
        if registrar_paso_ahora:
            fh = fecha_hora_paso or "{0} 10:00:00".format(fch_val)
            return self.registrar_entrada_sala(id_emp, id_z, fh)
        return self.listar_excepciones_autorizadas()

    def actualizar_motivo_excepcion(self, id_excepcion, nuevo_motivo):
        id_exc = int(id_excepcion)
        motivo_l = str(nuevo_motivo or "").strip()[:150]
        if not motivo_l:
            raise ValueError("Debe indicar obligatoriamente una explicación o motivo de acceso.")
        for ex in self.tablas_demo["excepcion_acceso"]:
            if int(ex["id_excepcion"]) == id_exc:
                ex["tipo"] = motivo_l
                for ac in self.accesos_rows:
                    if ac.get("origen") == "EXCEPCION_AUTORIZADA" and int(ac.get("id_empleado", -1)) == int(ex["id_empleado"]):
                        if str(ac.get("fecha_hora", ""))[:10] == str(ex.get("fecha_validez", "")):
                            ac["explicacion_autorizacion"] = motivo_l
                self.ultimo_sql_ejecutado = "UPDATE excepcion_acceso SET tipo = {0} WHERE id_excepcion = {1};".format(
                    _formatear_valor_sql(motivo_l), id_exc
                )
                return 1
        raise ValueError("No se encontró la autorización indicada.")

    def actualizar_excepcion_sala(self, id_excepcion, id_empleado, id_zona, autorizado_por, fecha_validez, explicacion):
        id_exc = int(id_excepcion)
        id_emp = int(id_empleado)
        id_z = int(id_zona)
        id_jefe = int(autorizado_por)
        exp_txt = str(explicacion or "").strip()[:150]
        fch_val = str(fecha_validez or "").strip()[:10]
        if not exp_txt:
            raise ValueError("Debe indicar obligatoriamente una explicación o motivo de acceso.")
        if id_emp == id_jefe:
            raise ValueError("Un empleado no puede autoautorizarse su propia entrada.")
        emp_noms = dict([(int(e["id_empleado"]), str(e["nombre_completo"])) for e in self.tablas_demo["empleado"]])
        jefe_nom = emp_noms.get(id_jefe, "Encargado")
        for ex in self.tablas_demo["excepcion_acceso"]:
            if int(ex["id_excepcion"]) == id_exc:
                ex["id_empleado"] = id_emp
                ex["id_zona"] = id_z
                ex["autorizado_por"] = id_jefe
                ex["fecha_validez"] = fch_val
                ex["tipo"] = exp_txt
                for ac in self.accesos_rows:
                    if (
                        int(ac.get("id_empleado", -1)) == id_emp
                        and int(ac.get("id_zona", -1)) == id_z
                        and str(ac.get("fecha_hora", ""))[:10] == fch_val
                        and (
                            ac.get("origen") in ("EXCEPCION_AUTORIZADA", "FUERA_DE_HORARIO")
                            or str(ac.get("permitido", "")).upper() == "NO"
                        )
                    ):
                        ac["permitido"] = "SI"
                        ac["estado_enum_horario"] = "CORRECTO"
                        ac["origen"] = "EXCEPCION_AUTORIZADA"
                        ac["autorizado_por_jefe"] = jefe_nom
                        ac["explicacion_autorizacion"] = exp_txt
                self.ultimo_sql_ejecutado = (
                    "UPDATE excepcion_acceso SET id_empleado = {0}, id_zona = {1}, autorizado_por = {2}, "
                    "fecha_validez = '{3}', tipo = {4} WHERE id_excepcion = {5};"
                ).format(id_emp, id_z, id_jefe, fch_val, _formatear_valor_sql(exp_txt), id_exc)
                return 1
        raise ValueError("No se encontró la autorización indicada.")

    def auditar_accesos_salas(self):
        return pd.DataFrame(self.accesos_rows).sort_values(by=["fecha_hora", "id_acceso"], ascending=[False, False])

    def registrar_entrada_sala(self, id_empleado, id_zona, fecha_hora=None):
        if not fecha_hora:
            fecha_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        id_emp = int(id_empleado)
        id_z = int(id_zona)
        emp_noms = dict([(e["id_empleado"], e["nombre_completo"]) for e in self.tablas_demo["empleado"]])
        zona_info = [z for z in SALAS_PLANO_FABRICA if z[0] == id_z]
        if id_emp not in emp_noms or not zona_info:
            raise ValueError("Empleado o zona no válidos.")

        nombre_emp = emp_noms[id_emp]
        _, id_depto_sala, nombre_sala = zona_info[0]
        fecha_str = fecha_hora[:10]
        hora_str = fecha_hora[11:19] if len(fecha_hora) >= 19 else "09:00:00"
        jefe_nom = ""
        exp_txt = ""

        if id_depto_sala is None:
            validacion = "CORRECTO"
            origen = "ZONA_COMUN"
            permitido = "SI"
            sec_req = "ZONA COMUN (LIBRE PASO)"
        else:
            sec_req = SECCIONES_9_PLANO[id_depto_sala][0]
            es_admin = any(
                int(u.get("id_empleado", -1)) == id_emp
                and str(u.get("rol_app", "")).upper() == "ADMIN"
                and int(u.get("activo", 0)) == 1
                and int(u.get("bloqueado", 0)) == 0
                for u in self.tablas_demo.get("usuario_sesion", [])
            )
            if es_admin:
                validacion = "CORRECTO"
                origen = "ACCESO_ADMIN"
                permitido = "SI"
            else:
                tiene_turno = False
                for r in self.horarios_rows:
                    if (
                        r["id_empleado"] == id_emp
                        and r["fecha"] == fecha_str
                        and r["id_departamento"] == id_depto_sala
                        and r["estado"] in ("ASIGNADO", "RECOLOCADO")
                    ):
                        if r["hora_inicio"] < r["hora_fin"]:
                            if r["hora_inicio"] <= hora_str <= r["hora_fin"]:
                                tiene_turno = True
                        else:
                            if hora_str >= r["hora_inicio"] or hora_str <= r["hora_fin"]:
                                tiene_turno = True
                if tiene_turno:
                    validacion = "CORRECTO"
                    origen = "SEGUN_HORARIO"
                    permitido = "SI"
                else:
                    ex_hoy = None
                    for ex in reversed(self.tablas_demo["excepcion_acceso"]):
                        if ex["id_empleado"] == id_emp and ex["id_zona"] == id_z and ex["fecha_validez"] == fecha_str:
                            ex_hoy = ex
                            break
                    if ex_hoy is not None:
                        validacion = "CORRECTO"
                        origen = "EXCEPCION_AUTORIZADA"
                        permitido = "SI"
                        jefe_nom = emp_noms.get(ex_hoy["autorizado_por"], "Encargado")
                        exp_txt = ex_hoy["tipo"]
                    else:
                        validacion = "INCORRECTO"
                        origen = "FUERA_DE_HORARIO"
                        permitido = "NO"

        nuevo_id = max([a["id_acceso"] for a in self.accesos_rows]) + 1 if self.accesos_rows else 1
        registro = {
            "id_acceso": nuevo_id,
            "fecha_hora": fecha_hora,
            "id_empleado": id_emp,
            "empleado": nombre_emp,
            "id_zona": id_z,
            "sala_plano": nombre_sala,
            "seccion_requerida": sec_req,
            "estado_enum_horario": validacion,
            "permitido": permitido,
            "origen": origen,
            "autorizado_por_jefe": jefe_nom,
            "explicacion_autorizacion": exp_txt,
        }
        self.accesos_rows.append(registro)
        return pd.DataFrame([{
            "id_acceso": nuevo_id,
            "empleado": nombre_emp,
            "sala_del_plano": nombre_sala,
            "fecha_hora": fecha_hora,
            "enum_detectado": validacion,
            "origen": origen,
            "permitido": permitido,
            "explicacion_autorizacion": exp_txt,
        }])

    def resumen_estadistico_numpy(self):
        arr_val = np.array([a["estado_enum_horario"] for a in self.accesos_rows])
        tasa_correctos = float(np.round(np.mean(arr_val == "CORRECTO") * 100.0, 2))
        importes = np.array([float(n["importe_bruto"]) for n in self.tablas_demo["nomina"]] or [0.0], dtype=np.float64)
        extras = np.array([float(f["minutos_extra"]) for f in self.tablas_demo["fichaje"]] or [0.0], dtype=np.float64)
        return {
            "nomina_media_eur": float(np.round(np.mean(importes), 2)),
            "nomina_mediana_eur": float(np.round(np.median(importes), 2)),
            "nomina_std_eur": float(np.round(np.std(importes), 2)),
            "nomina_p90_eur": float(np.round(np.percentile(importes, 90), 2)),
            "minutos_extra_media": float(np.round(np.mean(extras), 2)),
            "minutos_extra_max": int(np.max(extras)),
            "rotacion_media_veces": float(np.round(np.mean(self.rotaciones_demo), 2)),
            "rotacion_desviacion": float(np.round(np.std(self.rotaciones_demo), 2)),
            "porcentaje_accesos_correctos": tasa_correctos,
        }

    def autenticar_usuario_portal(self, identificador, password):
        ident_l, pwd_l = _validar_credenciales_login_anti_sqli(identificador, password)
        emp_por_id = dict([(int(e["id_empleado"]), e) for e in self.tablas_demo["empleado"]])
        ident_low = ident_l.lower()
        ident_up = ident_l.upper()
        usr_row = None
        emp_row = None
        for us in self.tablas_demo.get("usuario_sesion", []):
            emp_cand = emp_por_id.get(int(us["id_empleado"]))
            if emp_cand is None:
                continue
            if str(us.get("username", "")).lower() == ident_low or str(emp_cand.get("dni", "")).upper() == ident_up:
                usr_row = us
                emp_row = emp_cand
                break
        if usr_row is None or emp_row is None:
            raise ValueError("Usuario o DNI no registrado en usuario_sesion.")
        if not int(usr_row.get("activo", 0)):
            raise ValueError("Cuenta desactivada por baja o despido.")
        if int(usr_row.get("bloqueado", 0)):
            raise ValueError("Cuenta bloqueada tras 5 intentos fallidos. Contacta con RR.HH.")

        cand_hash = hashlib.sha256((str(usr_row["salt"]) + pwd_l).encode("utf-8")).hexdigest()
        if cand_hash == str(usr_row["password_hash"]):
            usr_row["intentos_fallidos"] = 0
            usr_row["ultimo_acceso"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            return (
                int(emp_row["id_empleado"]),
                str(emp_row["nombre_completo"]),
                str(emp_row["dni"]),
                str(usr_row["username"]),
                str(usr_row["rol_app"]),
            )

        intentos = min(10, int(usr_row.get("intentos_fallidos", 0)) + 1)
        usr_row["intentos_fallidos"] = intentos
        if intentos >= 5:
            usr_row["bloqueado"] = 1
            raise ValueError("Contraseña incorrecta. Cuenta bloqueada tras 5 intentos fallidos.")
        raise ValueError("Contraseña incorrecta. Intento fallido {0} de 5.".format(intentos))

    def obtener_ficha_usuario_individual(self, id_empleado):
        df = self.obtener_ficha_empleados()
        if df.empty:
            return df
        return df[df["id_empleado"] == int(id_empleado)].copy()

    def obtener_horario_usuario_individual(self, id_empleado, fecha_inicio=None, fecha_fin=None):
        df = self.obtener_historial_horarios(id_empleado=id_empleado, fecha_inicio=fecha_inicio, fecha_fin=fecha_fin)
        if not df.empty:
            return df.sort_values(by="fecha", ascending=True)
        return df

    def obtener_fichajes_usuario_individual(self, id_empleado, anio=None, mes=None):
        df = self.obtener_fichajes_detallados(anio=anio, mes=mes)
        if df.empty:
            return df
        return df[df["id_empleado"] == int(id_empleado)].copy()

    def obtener_accesos_usuario_individual(self, id_empleado):
        df = self.auditar_accesos_salas()
        if df.empty:
            return df
        return df[df["id_empleado"] == int(id_empleado)].copy()


# =============================================================================
# UTILIDAD PARA TABLAS VISUALES TREEVIEW EN TKINTER
# =============================================================================
def _formatear_celda_tabla(valor):
    """Formatea celdas para Tkinter convirtiendo timedeltas ('0 days HH:MM:SS') a 'HH:MM:SS'."""
    if _es_nulo(valor):
        return "NULL"
    if isinstance(valor, timedelta):
        total_seg = int(valor.days * 86400 + valor.seconds)
        if total_seg < 0:
            total_seg = 0
        horas = total_seg // 3600
        mins = (total_seg % 3600) // 60
        segs = total_seg % 60
        return "{0:02d}:{1:02d}:{2:02d}".format(horas, mins, segs)
    texto = str(valor)
    if texto.startswith("0 days ") and len(texto) >= 15:
        return texto[7:15]
    return texto


def _poblar_treeview_desde_df(tree, df, filtro="", tag_col=None, cols_busqueda=None):
    for item in tree.get_children():
        tree.delete(item)

    if df is None or (df.empty and len(df.columns) == 0):
        tree["columns"] = ()
        return 0

    df_mostrar = df.copy()
    if filtro and str(filtro).strip() != "" and not df_mostrar.empty:
        texto = str(filtro).strip().lower()
        cols_ok = [c for c in cols_busqueda if c in df_mostrar.columns] if cols_busqueda else list(df_mostrar.columns)
        if not cols_ok:
            cols_ok = list(df_mostrar.columns)
        mascara = df_mostrar[cols_ok].apply(
            lambda fila: any(texto in _formatear_celda_tabla(val).lower() for val in fila), axis=1
        )
        df_mostrar = df_mostrar[mascara]

    columnas = [str(c) for c in df_mostrar.columns.tolist()]
    tree["columns"] = columnas
    tree["show"] = "headings"

    for col in columnas:
        tree.heading(col, text=col)
        ancho = min(max(len(col) * 10, 90), 250)
        tree.column(col, width=ancho, anchor="w", stretch=True)

    for idx_fila, (_, fila) in enumerate(df_mostrar.iterrows()):
        valores = [_formatear_celda_tabla(v) for v in fila.tolist()]
        tags = ()
        if tag_col and tag_col in df_mostrar.columns:
            val_tag = str(fila[tag_col])
            if val_tag in ("ASIGNADO", "ACTIVO"):
                tags = ("AZUL",)
            elif val_tag in ("RECOLOCADO", "TRASLADO_SUCURSAL"):
                tags = ("AMBAR",)
            elif val_tag in ("INCORRECTO", "AUSENTE", "DESPIDO", "BAJA_VOLUNTARIA", "NO"):
                tags = ("ROJO",)
            elif val_tag in ("CORRECTO", "SI", "ACCESO_ADMIN"):
                tags = ("VERDE",)
            elif "HISTORIAL" in val_tag or "CERRAD" in val_tag:
                tags = ("GRIS",)
        if not tags:
            tags = ("PAR" if idx_fila % 2 == 0 else "IMPAR",)
        tree.insert("", "end", values=valores, tags=tags)

    return len(df_mostrar)


# =============================================================================
# APLICACIÓN GRÁFICA PRINCIPAL (ADMIN 7 PESTAÑAS + PORTAL USUARIO 3 PESTAÑAS)
# =============================================================================
class AplicacionGraficaHorarios(object):
    """Interfaz gráfica principal con Login por Roles y Portal Personal de Usuario."""

    def __init__(self, root):
        self.root = root
        self.root.title("sistema_horarios_pro - Gestor SQL Gráfico Integral (MySQL + NumPy + Pandas)")
        self.root.geometry("1340x820")
        self.root.minsize(1100, 700)
        self.gestor = None
        self.contenedor_actual = None
        self.notebook = None
        self.lbl_exp_banner = None
        self._refrescar_matriz_cb = None
        self._refrescar_calendario_cb = None
        self.modo_explicacion = False
        self.modo_usuario = False
        self.id_empleado_sesion = None
        self.nombre_empleado_sesion = ""
        self.dni_empleado_sesion = ""
        self.username_sesion = ""
        self.df_explorador_actual = None
        self.tabla_explorador_actual = ""
        self.pk_cols_explorador = []
        self.pk_vals_sel_explorador = []

        try:
            estilo = ttk.Style()
            if "clam" in estilo.theme_names():
                estilo.theme_use("clam")
        except Exception:
            pass

        self.root.protocol("WM_DELETE_WINDOW", self._al_cerrar_ventana)
        self.mostrar_login()

    def _al_cerrar_ventana(self):
        if self.gestor is not None:
            try:
                self.gestor.cerrar()
            except Exception:
                pass
        self.root.destroy()

    def _limpiar_pantalla(self):
        if self.contenedor_actual is not None:
            self.contenedor_actual.destroy()
            self.contenedor_actual = None

    # =========================================================================
    # PANTALLA 1: SELECTOR DE INICIO DE SESIÓN MYSQL Y IDENTIFICACIÓN USUARIO
    # =========================================================================
    def mostrar_login(self):
        self._limpiar_pantalla()
        self.modo_explicacion = False
        self.modo_usuario = False
        self.id_empleado_sesion = None
        self.nombre_empleado_sesion = ""
        self.dni_empleado_sesion = ""
        self.username_sesion = ""
        self.notebook = None
        self.lbl_exp_banner = None
        self._refrescar_matriz_cb = None
        self._refrescar_calendario_cb = None
        if self.gestor is not None:
            try:
                self.gestor.cerrar()
            except Exception:
                pass
            self.gestor = None

        frame_fondo = ttk.Frame(self.root, padding=20)
        frame_fondo.pack(fill="both", expand=True)
        self.contenedor_actual = frame_fondo

        tarjeta = ttk.LabelFrame(
            frame_fondo,
            text="  Selector de Inicio de Sesión — Servidor MySQL 8.4 (sistema_horarios_pro)  ",
            padding=22,
        )
        tarjeta.place(relx=0.5, rely=0.5, anchor="center", width=780)

        ttk.Label(
            tarjeta,
            text="Sistema Integral de Horarios, Accesos, Empleados y Nóminas",
            font=("Arial", 14, "bold"),
        ).pack(anchor="w", pady=(0, 4))

        ttk.Label(
            tarjeta,
            text="Python {0}.{1}.{2} | NumPy: {3} | Pandas: {4} | MySQL Driver: {5}".format(
                sys.version_info[0], sys.version_info[1], sys.version_info[2],
                "OK" if NUMPY_DISPONIBLE else "NO INSTALADO",
                "OK" if PANDAS_DISPONIBLE else "NO INSTALADO",
                CONECTOR_NOMBRE if MYSQL_DISPONIBLE else "NO INSTALADO",
            ),
            font=("Arial", 9),
        ).pack(anchor="w", pady=(0, 12))

        ttk.Label(tarjeta, text="Perfil de acceso (Selector rápido):", font=("Arial", 10, "bold")).pack(anchor="w")
        self.var_perfil = tk.StringVar(value=PERFILES_LOGIN[0]["etiqueta"])
        combo_perfil = ttk.Combobox(
            tarjeta,
            textvariable=self.var_perfil,
            values=[p["etiqueta"] for p in PERFILES_LOGIN],
            state="readonly",
            width=74,
        )
        combo_perfil.pack(fill="x", pady=(4, 4))

        self.lbl_desc_perfil = ttk.Label(
            tarjeta,
            text=PERFILES_LOGIN[0]["descripcion"],
            font=("Arial", 9, "italic"),
            wraplength=720,
        )
        self.lbl_desc_perfil.pack(anchor="w", pady=(0, 10))

        grid_form = ttk.Frame(tarjeta)
        grid_form.pack(fill="x", pady=(2, 8))

        self.var_host = tk.StringVar(value="localhost")
        self.var_port = tk.StringVar(value="3306")
        self.var_user = tk.StringVar(value="root")
        self.var_pass = tk.StringVar(value="")
        self.var_db = tk.StringVar(value="sistema_horarios_pro")
        self.var_ver_pass = tk.BooleanVar(value=False)

        ttk.Label(grid_form, text="Host Servidor:").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.ent_host = ttk.Entry(grid_form, textvariable=self.var_host, width=32)
        self.ent_host.grid(row=0, column=1, sticky="ew", padx=(0, 16), pady=4)

        ttk.Label(grid_form, text="Puerto TCP:").grid(row=0, column=2, sticky="w", padx=(0, 8), pady=4)
        self.ent_port = ttk.Entry(grid_form, textvariable=self.var_port, width=12)
        self.ent_port.grid(row=0, column=3, sticky="ew", pady=4)

        ttk.Label(grid_form, text="Usuario MySQL:").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.ent_user = ttk.Entry(grid_form, textvariable=self.var_user, width=32)
        self.ent_user.grid(row=1, column=1, sticky="ew", padx=(0, 16), pady=4)

        ttk.Label(grid_form, text="Base de Datos:").grid(row=1, column=2, sticky="w", padx=(0, 8), pady=4)
        self.ent_db = ttk.Entry(grid_form, textvariable=self.var_db, width=22)
        self.ent_db.grid(row=1, column=3, sticky="ew", pady=4)

        ttk.Label(grid_form, text="Contraseña:").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        self.ent_pass = ttk.Entry(grid_form, textvariable=self.var_pass, show="*", width=32)
        self.ent_pass.grid(row=2, column=1, sticky="ew", padx=(0, 16), pady=4)

        def alternar_pass():
            self.ent_pass.config(show="" if self.var_ver_pass.get() else "*")

        ttk.Checkbutton(
            grid_form,
            text="Mostrar contraseña",
            variable=self.var_ver_pass,
            command=alternar_pass,
        ).grid(row=2, column=2, columnspan=2, sticky="w", pady=4)

        grid_form.columnconfigure(1, weight=1)
        grid_form.columnconfigure(3, weight=1)

        # Panel dinámico para identificación personal cuando se elige "Usuario / Empleado"
        frame_usr_slot = ttk.Frame(tarjeta)
        frame_usr_slot.pack(fill="x")
        frame_usr_login = ttk.LabelFrame(
            frame_usr_slot,
            text="  Inicio de Sesión de Usuario (Verificado en MySQL: usuario_sesion anti-SQLi)  ",
            padding=10,
        )

        self.var_login_ident = tk.StringVar(value="carlos.mendoza")
        self.var_login_usr_pass = tk.StringVar(value="")
        var_ver_usr_pwd = tk.BooleanVar(value=False)

        ttk.Label(frame_usr_login, text="Usuario o DNI:").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(frame_usr_login, textvariable=self.var_login_ident, width=28).grid(
            row=0, column=1, sticky="ew", padx=(0, 12), pady=4
        )

        ttk.Label(frame_usr_login, text="Contraseña:").grid(row=0, column=2, sticky="w", padx=(0, 8), pady=4)
        ent_usr_pwd = ttk.Entry(frame_usr_login, textvariable=self.var_login_usr_pass, show="*", width=22)
        ent_usr_pwd.grid(row=0, column=3, sticky="ew", padx=(0, 8), pady=4)

        def alternar_usr_pass():
            ent_usr_pwd.config(show="" if var_ver_usr_pwd.get() else "*")

        ttk.Checkbutton(
            frame_usr_login,
            text="Mostrar",
            variable=var_ver_usr_pwd,
            command=alternar_usr_pass,
        ).grid(row=0, column=4, sticky="w", pady=4)

        ttk.Label(
            frame_usr_login,
            text="Verificación en MySQL (usuario_sesion + sp_verificar_login_usuario anti-SQLi) — Ej.: carlos.mendoza o 10000001A | Clave inicial: Emp2026! (bloqueo tras 5 fallos)",
            font=("Arial", 8, "italic"),
            foreground="#1e40af",
            wraplength=700,
        ).grid(row=1, column=0, columnspan=5, sticky="w", pady=(2, 0))

        frame_usr_login.columnconfigure(1, weight=1)
        frame_usr_login.columnconfigure(3, weight=1)

        def al_cambiar_perfil(event=None):
            elegido = self.var_perfil.get()
            for p in PERFILES_LOGIN:
                if p["etiqueta"] == elegido:
                    for ent in (self.ent_host, self.ent_port, self.ent_user, self.ent_pass, self.ent_db):
                        ent.config(state="normal")
                    self.var_host.set(p["host"])
                    self.var_port.set(p["port"])
                    self.var_user.set(p["user"])
                    self.var_pass.set(p["password"])
                    self.var_db.set(p["database"])
                    self.lbl_desc_perfil.config(text=p["descripcion"])
                    if p.get("modo_demo"):
                        for ent in (self.ent_host, self.ent_port, self.ent_user, self.ent_pass, self.ent_db):
                            ent.config(state="disabled")
                    if p.get("modo_usuario"):
                        frame_usr_login.pack(fill="x", pady=(4, 8))
                    else:
                        frame_usr_login.pack_forget()
                    break

        combo_perfil.bind("<<ComboboxSelected>>", al_cambiar_perfil)

        self.lbl_estado_login = ttk.Label(tarjeta, text="", foreground="#b91c1c", wraplength=720)
        self.lbl_estado_login.pack(anchor="w", pady=(6, 6))

        frame_btns = ttk.Frame(tarjeta)
        frame_btns.pack(fill="x", pady=(4, 0))

        ttk.Button(frame_btns, text="Conectar al Servidor MySQL", command=self._intentar_login_mysql).pack(side="left", padx=(0, 8))
        ttk.Button(frame_btns, text="Entrar en Modo Demo (Offline)", command=self._entrar_modo_demo).pack(side="left", padx=(0, 8))
        ttk.Button(frame_btns, text="Instalar Librerías Python", command=self._instalar_dependencias_gui).pack(side="right")

    def _instalar_dependencias_gui(self):
        req_file = os.path.join(_directorio_base(), "requirements.txt")
        self.lbl_estado_login.config(
            text="Instalando NumPy, Pandas, mysql-connector-python y openpyxl...",
            foreground="#1d4ed8",
        )
        self.root.update()
        try:
            if os.path.exists(req_file):
                cmd = [sys.executable, "-m", "pip", "install", "-r", req_file]
            else:
                cmd = [sys.executable, "-m", "pip", "install", "numpy", "pandas", "mysql-connector-python", "openpyxl"]
            res = subprocess.call(cmd)
            cargar_librerias_datos()
            cargar_conectores_mysql()
            if res == 0 and NUMPY_DISPONIBLE and PANDAS_DISPONIBLE:
                messagebox.showinfo("Instalación completada", "Librerías instaladas correctamente.")
                self.mostrar_login()
            else:
                messagebox.showwarning("Revisión requerida", "pip terminó con código {0}.".format(res))
        except Exception as exc:
            messagebox.showerror("Error al instalar dependencias", str(exc))

    def _obtener_perfil_seleccionado(self):
        elegido = self.var_perfil.get()
        for p in PERFILES_LOGIN:
            if p["etiqueta"] == elegido:
                return p
        return {}

    def _autenticar_trabajador_en_gestor(self, gestor):
        ident = self.var_login_ident.get().strip()
        pwd = self.var_login_usr_pass.get()
        if not ident or not pwd:
            raise ValueError("Introduce tu Usuario (o DNI) y contraseña para verificar el inicio de sesión en MySQL.")
        datos = gestor.autenticar_usuario_portal(ident, pwd)
        if not datos:
            raise ValueError("No se pudo autenticar al usuario en la base de datos.")
        return datos

    def _intentar_login_mysql(self):
        perfil_sel = self._obtener_perfil_seleccionado()
        if perfil_sel.get("modo_demo"):
            self._entrar_modo_demo()
            return

        if not NUMPY_DISPONIBLE or not PANDAS_DISPONIBLE or not MYSQL_DISPONIBLE:
            self.lbl_estado_login.config(
                text="Faltan librerías (NumPy={0}, Pandas={1}, MySQL={2}). Pulsa 'Instalar Librerías Python' o usa Modo Demo.".format(
                    "OK" if NUMPY_DISPONIBLE else "NO",
                    "OK" if PANDAS_DISPONIBLE else "NO",
                    "OK" if MYSQL_DISPONIBLE else "NO",
                ),
                foreground="#b91c1c",
            )
            return

        try:
            puerto_int = int(self.var_port.get().strip() or "3306")
        except ValueError:
            self.lbl_estado_login.config(text="El puerto debe ser un número entero (ej. 3306).", foreground="#b91c1c")
            return

        user_txt = self.var_user.get().strip() or "root"
        gestor = GestorHorariosSQL(
            host=self.var_host.get().strip() or "localhost",
            port=puerto_int,
            user=user_txt,
            password=self.var_pass.get(),
            database=self.var_db.get().strip() or "sistema_horarios_pro",
        )
        self.lbl_estado_login.config(text="Conectando con el servidor MySQL...", foreground="#1d4ed8")
        self.root.update()

        if gestor.conectar():
            es_exp = bool(perfil_sel.get("modo_explicacion", False))
            es_usr = bool(perfil_sel.get("modo_usuario", False)) or (user_txt == "empleado_terminal")
            if es_usr:
                try:
                    eid, enom, edni, eusr, erol = self._autenticar_trabajador_en_gestor(gestor)
                except Exception as exc:
                    gestor.cerrar()
                    self.lbl_estado_login.config(text="Inicio de sesión rechazado: {0}".format(exc), foreground="#b91c1c")
                    return
                self.id_empleado_sesion = eid
                self.nombre_empleado_sesion = enom
                self.dni_empleado_sesion = edni
                self.username_sesion = eusr
                self.modo_explicacion = False
                self.modo_usuario = True
            else:
                self.id_empleado_sesion = None
                self.nombre_empleado_sesion = ""
                self.dni_empleado_sesion = ""
                self.username_sesion = ""
                self.modo_explicacion = es_exp
                self.modo_usuario = False
            self.gestor = gestor
            self.mostrar_panel_principal()
        else:
            self.lbl_estado_login.config(text="Error al conectar: {0}".format(gestor.ultimo_error), foreground="#b91c1c")

    def _entrar_modo_demo(self):
        if not NUMPY_DISPONIBLE or not PANDAS_DISPONIBLE:
            messagebox.showwarning("Faltan NumPy y Pandas", "Pulsa 'Instalar Librerías Python' primero.")
            return
        perfil_sel = self._obtener_perfil_seleccionado()
        gestor = GestorDemoMemoria()
        es_exp = bool(perfil_sel.get("modo_explicacion", False))
        es_usr = bool(perfil_sel.get("modo_usuario", False))

        if es_usr:
            try:
                eid, enom, edni, eusr, erol = self._autenticar_trabajador_en_gestor(gestor)
            except Exception as exc:
                self.lbl_estado_login.config(text="Inicio de sesión rechazado: {0}".format(exc), foreground="#b91c1c")
                return
            self.id_empleado_sesion = eid
            self.nombre_empleado_sesion = enom
            self.dni_empleado_sesion = edni
            self.username_sesion = eusr
            self.modo_explicacion = False
            self.modo_usuario = True
        else:
            self.id_empleado_sesion = None
            self.nombre_empleado_sesion = ""
            self.dni_empleado_sesion = ""
            self.username_sesion = ""
            self.modo_explicacion = es_exp
            self.modo_usuario = False

        self.gestor = gestor
        self.mostrar_panel_principal()

    # =========================================================================
    # PANTALLA 2: PANEL PRINCIPAL DE GESTIÓN (SEPARADO POR ROL ADMIN / USUARIO)
    # =========================================================================
    def _obtener_info_apartado(self, indice_tab):
        for item in EXPLICACIONES_MYSQL_APARTADOS:
            if item["indice_tab"] == int(indice_tab):
                return item
        return EXPLICACIONES_MYSQL_APARTADOS[0]

    def _al_cambiar_pestana_principal(self, event=None):
        if self.notebook is None:
            return
        try:
            idx = int(self.notebook.index("current"))
        except Exception:
            idx = 0
        if idx == 0 and getattr(self, "_refrescar_calendario_cb", None) is not None:
            try:
                self._refrescar_calendario_cb()
            except Exception:
                pass
        elif idx == 3 and getattr(self, "_refrescar_matriz_cb", None) is not None:
            try:
                self._refrescar_matriz_cb()
            except Exception:
                pass
        if self.lbl_exp_banner is not None and self.modo_explicacion:
            info = self._obtener_info_apartado(idx)
            self.lbl_exp_banner.config(
                text="APARTADO ACTUAL: {0}   |   TABLAS UTILIZADAS: {1}\nOBJETOS MYSQL APLICADOS: {2}".format(
                    info["titulo"], info["tablas"], info["objetos_sql"]
                )
            )

    def _mostrar_ventana_explicacion_sql(self, indice_tab=None):
        if indice_tab is None:
            if self.notebook is not None:
                try:
                    indice_tab = int(self.notebook.index("current"))
                except Exception:
                    indice_tab = 0
            else:
                indice_tab = 0

        dlg = tk.Toplevel(self.root)
        dlg.title("Modo Explicación Interactivo (RR.HH. / Encargados) — Código SQL y CRUD Python por Función")
        dlg.geometry("1160x780")
        dlg.minsize(980, 660)
        dlg.transient(self.root)

        marco = ttk.Frame(dlg, padding=12)
        marco.pack(fill="both", expand=True)

        # Cabecera de arquitectura clara para exposición
        banner_arq = tk.Label(
            marco,
            text=(
                "ARQUITECTURA DE EXPOSICIÓN (Para RR.HH. y Encargados de cada Zona):  "
                "MySQL 8.4 ejecuta el 100% de la lógica de negocio (Triggers, UDF, SP ACID, Eventos y 12 Vistas)  |  "
                "Python actúa únicamente como visor gráfico y capa CRUD parametrizada (%s)."
            ),
            bg="#0f172a",
            fg="#e2e8f0",
            font=("Arial", 9, "bold"),
            padx=10,
            pady=7,
            anchor="w",
            justify="left",
            wraplength=1110,
        )
        banner_arq.pack(fill="x", pady=(0, 8))

        top = ttk.Frame(marco)
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(top, text="Apartado del programa:", font=("Arial", 10, "bold")).pack(side="left", padx=(0, 8))
        ops_ap = [item["titulo"] for item in EXPLICACIONES_MYSQL_APARTADOS]
        info_ini = self._obtener_info_apartado(indice_tab)
        var_ap = tk.StringVar(value=info_ini["titulo"])
        cb_ap = ttk.Combobox(top, textvariable=var_ap, values=ops_ap, state="readonly", width=52)
        cb_ap.pack(side="left", padx=(0, 8))

        lbl_tablas = tk.Label(
            marco, text="", bg="#dbeafe", fg="#1e3a8a", font=("Arial", 9, "bold"),
            anchor="w", justify="left", padx=8, pady=5, relief="solid", bd=1, wraplength=1110,
        )
        lbl_tablas.pack(fill="x", pady=(0, 4))

        lbl_objs = tk.Label(
            marco, text="", bg="#fef3c7", fg="#92400e", font=("Arial", 9, "bold"),
            anchor="w", justify="left", padx=8, pady=5, relief="solid", bd=1, wraplength=1110,
        )
        lbl_objs.pack(fill="x", pady=(0, 8))

        paned_exp = tk.PanedWindow(marco, orient="horizontal", sashwidth=6, bg="#cbd5e1")
        paned_exp.pack(fill="both", expand=True)

        # Panel izquierdo: selector interactivo de funciones/botones de ese apartado
        panel_izq = ttk.LabelFrame(
            paned_exp,
            text=" Funciones / Botones de este Apartado (Haz clic) ",
            padding=8,
        )
        panel_der = ttk.Frame(paned_exp, padding=4)
        paned_exp.add(panel_izq, width=360)
        paned_exp.add(panel_der, width=760)

        ttk.Label(
            panel_izq,
            text="Selecciona cualquier acción del programa Python para ver exactamente qué CRUD envía y qué código MySQL se dispara:",
            font=("Arial", 8, "italic"),
            foreground="#475569",
            wraplength=330,
        ).pack(anchor="w", pady=(0, 6))

        lb_acciones = tk.Listbox(
            panel_izq,
            font=("Arial", 9, "bold"),
            bg="#ffffff",
            fg="#0f172a",
            selectbackground="#1d4ed8",
            selectforeground="#ffffff",
            activestyle="none",
            relief="solid",
            bd=1,
            height=12,
        )
        lb_acciones.pack(fill="both", expand=True, pady=(0, 8))

        f_resumen_ap = ttk.LabelFrame(panel_izq, text=" Resumen del Apartado ", padding=6)
        f_resumen_ap.pack(fill="x")
        lbl_res_ap = tk.Label(
            f_resumen_ap, text="", bg="#f8fafc", fg="#334155",
            font=("Arial", 8), anchor="w", justify="left", wraplength=325, padx=4, pady=4,
        )
        lbl_res_ap.pack(fill="x")

        # Panel derecho: tarjetas explicativas + código SQL y Python CRUD
        f_cab_acc = ttk.Frame(panel_der)
        f_cab_acc.pack(fill="x", pady=(0, 6))
        lbl_acc_titulo = ttk.Label(f_cab_acc, text="", font=("Arial", 10, "bold"), foreground="#0f172a")
        lbl_acc_titulo.pack(side="left")
        lbl_acc_crud = tk.Label(
            f_cab_acc, text=" CRUD ", bg="#dcfce7", fg="#166534",
            font=("Arial", 8, "bold"), padx=8, pady=3, relief="solid", bd=1,
        )
        lbl_acc_crud.pack(side="right")

        f_roles = ttk.Frame(panel_der)
        f_roles.pack(fill="x", pady=(0, 8))
        f_rol_py = ttk.LabelFrame(f_roles, text=" Qué hace Python (Solo CRUD / Visor) ", padding=6)
        f_rol_sql = ttk.LabelFrame(f_roles, text=" Qué hace MySQL 8.4 (100% Lógica de Negocio) ", padding=6)
        f_rol_py.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        f_rol_sql.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        f_roles.columnconfigure(0, weight=1)
        f_roles.columnconfigure(1, weight=1)

        txt_rol_py = tk.Text(f_rol_py, height=5, font=("Arial", 9), wrap="word", bg="#f0fdf4", fg="#14532d", relief="flat")
        txt_rol_py.pack(fill="both", expand=True)
        txt_rol_sql = tk.Text(f_rol_sql, height=5, font=("Arial", 9), wrap="word", bg="#eff6ff", fg="#1e3a8a", relief="flat")
        txt_rol_sql.pack(fill="both", expand=True)

        p_py = ttk.LabelFrame(panel_der, text=" Llamada CRUD en Python (08_gestor_horarios_pandas_numpy.py) ", padding=6)
        p_py.pack(fill="x", pady=(0, 6))
        txt_cod_py = tk.Text(p_py, height=3, font=("Consolas", 9), wrap="none", bg="#1e293b", fg="#a5f3fc", relief="flat")
        txt_cod_py.pack(fill="x")

        p_cod = ttk.LabelFrame(panel_der, text=" Código MySQL 8.4 Aplicado (+ Última Sentencia SQL en Vivo) ", padding=6)
        p_cod.pack(fill="both", expand=True)
        txt_cod = tk.Text(p_cod, font=("Consolas", 9), wrap="none", bg="#0f172a", fg="#e2e8f0", insertbackground="#ffffff")
        sy_c = ttk.Scrollbar(p_cod, orient="vertical", command=txt_cod.yview)
        sx_c = ttk.Scrollbar(p_cod, orient="horizontal", command=txt_cod.xview)
        txt_cod.configure(yscrollcommand=sy_c.set, xscrollcommand=sx_c.set)
        sy_c.pack(side="right", fill="y")
        sx_c.pack(side="bottom", fill="x")
        txt_cod.pack(side="left", fill="both", expand=True)

        estado_exp = {"item": info_ini, "acciones": [], "ultimo_sql_txt": ""}

        def _escribir_readonly(widget_txt, contenido):
            widget_txt.config(state="normal")
            widget_txt.delete("1.0", "end")
            widget_txt.insert("1.0", contenido)
            widget_txt.config(state="disabled")

        def mostrar_detalle_accion(event=None):
            acciones = estado_exp["acciones"]
            if not acciones:
                return
            sel = lb_acciones.curselection()
            idx_a = int(sel[0]) if sel else 0
            if idx_a < 0 or idx_a >= len(acciones):
                idx_a = 0
            acc = acciones[idx_a]

            lbl_acc_titulo.config(text=acc.get("nombre", ""))
            tipo_c = str(acc.get("tipo_crud", "CRUD"))
            if "READ" in tipo_c.upper():
                bg_p, fg_p = "#dbeafe", "#1e40af"
            elif "CALL" in tipo_c.upper():
                bg_p, fg_p = "#fef3c7", "#92400e"
            else:
                bg_p, fg_p = "#dcfce7", "#166534"
            lbl_acc_crud.config(text="  " + tipo_c + "  ", bg=bg_p, fg=fg_p)

            _escribir_readonly(txt_rol_py, acc.get("rol_python", ""))
            _escribir_readonly(txt_rol_sql, acc.get("rol_mysql", ""))
            _escribir_readonly(txt_cod_py, acc.get("codigo_python", ""))

            ult_sql = (getattr(self.gestor, "ultimo_sql_ejecutado", "") or "").strip()
            bloque_vivo = acc.get("codigo_sql", "")
            if ult_sql:
                bloque_vivo += "\n\n-- ÚLTIMA SENTENCIA SQL CAPTURADA EN VIVO EN ESTA SESIÓN:\n" + ult_sql
            estado_exp["ultimo_sql_txt"] = bloque_vivo
            _escribir_readonly(txt_cod, bloque_vivo)

        def cargar_apartado(event=None):
            elegido = var_ap.get()
            item_sel = EXPLICACIONES_MYSQL_APARTADOS[0]
            for it in EXPLICACIONES_MYSQL_APARTADOS:
                if it["titulo"] == elegido:
                    item_sel = it
                    break
            estado_exp["item"] = item_sel
            acciones = item_sel.get("acciones", [])
            estado_exp["acciones"] = acciones

            lbl_tablas.config(text="TABLAS UTILIZADAS (de las 17 en 3FN):  " + item_sel["tablas"])
            lbl_objs.config(text="OBJETOS MYSQL (Triggers / SP / UDF / Vistas / Eventos):  " + item_sel["objetos_sql"])
            lbl_res_ap.config(text=item_sel["explicacion"])

            lb_acciones.delete(0, "end")
            for acc in acciones:
                lb_acciones.insert("end", " " + acc.get("nombre", "Acción"))
            if acciones:
                lb_acciones.selection_set(0)
                lb_acciones.activate(0)
                mostrar_detalle_accion()

        def copiar_sql_portapapeles():
            try:
                dlg.clipboard_clear()
                dlg.clipboard_append(estado_exp["ultimo_sql_txt"])
                messagebox.showinfo("SQL Copiado", "El código SQL mostrado se ha copiado al portapapeles.", parent=dlg)
            except Exception:
                pass

        tk.Button(
            top, text="Copiar Código SQL", command=copiar_sql_portapapeles,
            bg="#1d4ed8", fg="#ffffff", activebackground="#1e40af", activeforeground="#ffffff",
            font=("Arial", 8, "bold"), relief="flat", padx=10, pady=4, cursor="hand2",
        ).pack(side="right", padx=(6, 0))
        ttk.Button(top, text="Refrescar Último SQL en Vivo", command=mostrar_detalle_accion).pack(side="right")

        cb_ap.bind("<<ComboboxSelected>>", cargar_apartado)
        lb_acciones.bind("<<ListboxSelect>>", mostrar_detalle_accion)
        cargar_apartado()

    def mostrar_panel_principal(self):
        self._limpiar_pantalla()

        contenedor = ttk.Frame(self.root, padding=10)
        contenedor.pack(fill="both", expand=True)
        self.contenedor_actual = contenedor

        barra_top = ttk.Frame(contenedor)
        barra_top.pack(fill="x", pady=(0, 8))

        if self.modo_usuario:
            modo_txt = "DEMO" if self.gestor.es_demo else self.gestor.config["user"]
            usr_lbl = (" | Usuario: " + self.username_sesion) if getattr(self, "username_sesion", "") else ""
            texto_sesion = "PORTAL PERSONAL USUARIO: [{0}] {1} (DNI: {2}{4}) | Sesión: {3} | Acceso exclusivo a tus vistas".format(
                self.id_empleado_sesion, self.nombre_empleado_sesion, self.dni_empleado_sesion, modo_txt, usr_lbl
            )
            ttk.Label(barra_top, text=texto_sesion, font=("Arial", 10, "bold"), foreground="#1e3a8a").pack(side="left")
            ttk.Button(barra_top, text="Cambiar Usuario / Cerrar Sesión", command=self.mostrar_login).pack(side="right")

            self.lbl_exp_banner = None
            notebook = ttk.Notebook(contenedor)
            notebook.pack(fill="both", expand=True)
            self.notebook = notebook
            self._construir_portal_usuario(notebook)
            return

        # Sesión de Administrador (7 pestañas de gestión; Explicación SQL SOLO si se eligió ese perfil)
        etiqueta_modo = " | MODO EXPLICACIÓN SQL" if self.modo_explicacion else ""
        if self.gestor.es_demo:
            texto_sesion = "SESIÓN ADMINISTRADOR: MODO DEMO (L-V sin findes | Retención 1 año -> Historial){0}".format(etiqueta_modo)
        else:
            texto_sesion = "CONECTADO: {0}@{1}:{2} | BD: {3} | Conector: {4}{5}".format(
                self.gestor.config["user"],
                self.gestor.config["host"],
                self.gestor.config["port"],
                self.gestor.config["database"],
                CONECTOR_NOMBRE,
                etiqueta_modo,
            )

        ttk.Label(barra_top, text=texto_sesion, font=("Arial", 10, "bold")).pack(side="left")
        ttk.Button(barra_top, text="Cambiar Usuario / Cerrar Sesión", command=self.mostrar_login).pack(side="right")

        self.lbl_exp_banner = None
        if self.modo_explicacion:
            ttk.Button(
                barra_top,
                text="Explicación MySQL: Qué Tablas y Código se Aplica",
                command=lambda: self._mostrar_ventana_explicacion_sql(),
            ).pack(side="right", padx=(0, 8))

            barra_exp = tk.Frame(contenedor, bg="#dbeafe", relief="solid", bd=1, padx=8, pady=6)
            barra_exp.pack(fill="x", pady=(0, 8))
            self.lbl_exp_banner = tk.Label(
                barra_exp, text="", bg="#dbeafe", fg="#1e3a8a",
                font=("Arial", 9, "bold"), anchor="w", justify="left", wraplength=890,
            )
            self.lbl_exp_banner.pack(side="left", fill="x", expand=True)
            ttk.Button(
                barra_exp,
                text="Ver Qué Tablas se Utilizan y Qué Código MySQL se Aplica Aquí",
                command=lambda: self._mostrar_ventana_explicacion_sql(
                    self.notebook.index("current") if self.notebook is not None else 0
                ),
            ).pack(side="right", padx=(8, 0))

        notebook = ttk.Notebook(contenedor)
        notebook.pack(fill="both", expand=True)
        self.notebook = notebook

        tab_cal = ttk.Frame(notebook, padding=8)
        tab_hist = ttk.Frame(notebook, padding=8)
        tab_emp = ttk.Frame(notebook, padding=8)
        tab_mat = ttk.Frame(notebook, padding=8)
        tab_acc = ttk.Frame(notebook, padding=8)
        tab_fich = ttk.Frame(notebook, padding=8)
        tab_expl = ttk.Frame(notebook, padding=8)

        notebook.add(tab_cal, text=" 1. Calendario Horarios ")
        notebook.add(tab_hist, text=" 2. Historial (1 Año) ")
        notebook.add(tab_emp, text=" 3. Empleados / Bajas / Traslados ")
        notebook.add(tab_mat, text=" 4. Matriz Colores SI/NO ")
        notebook.add(tab_acc, text=" 5. Accesos y Autorizaciones ")
        notebook.add(tab_fich, text=" 6. Fichajes y Sueldo ")
        notebook.add(tab_expl, text=" 7. Editor SQL y Consola ")

        self._construir_tab_calendario(tab_cal)
        self._construir_tab_historial(tab_hist)
        self._construir_tab_empleados(tab_emp)
        self._construir_tab_matriz(tab_mat)
        self._construir_tab_accesos(tab_acc)
        self._construir_tab_fichajes_sueldo(tab_fich)
        self._construir_tab_explorador_y_sql(tab_expl)

        notebook.bind("<<NotebookTabChanged>>", self._al_cambiar_pestana_principal)
        if self.modo_explicacion:
            self._al_cambiar_pestana_principal()

    def _crear_treeview_con_scrolls(self, padre):
        frame_tv = ttk.Frame(padre)
        frame_tv.pack(fill="both", expand=True)

        scroll_y = ttk.Scrollbar(frame_tv, orient="vertical")
        scroll_x = ttk.Scrollbar(frame_tv, orient="horizontal")
        tree = ttk.Treeview(
            frame_tv,
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set,
            selectmode="browse",
        )
        scroll_y.config(command=tree.yview)
        scroll_x.config(command=tree.xview)

        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        tree.pack(side="left", fill="both", expand=True)

        tree.tag_configure("VERDE", background="#dcfce7", foreground="#166534")
        tree.tag_configure("ROJO", background="#fee2e2", foreground="#991b1b")
        tree.tag_configure("AMBAR", background="#fef3c7", foreground="#92400e")
        tree.tag_configure("AZUL", background="#dbeafe", foreground="#1e40af")
        tree.tag_configure("GRIS", background="#e2e8f0", foreground="#334155")
        tree.tag_configure("PAR", background="#ffffff", foreground="#0f172a")
        tree.tag_configure("IMPAR", background="#f8fafc", foreground="#0f172a")
        return tree

    # -------------------------------------------------------------------------
    # PESTAÑA 1: CALENDARIO VISUAL (AZUL=ASIGNADO, AMARILLO=RECOLOCADO, ROJO=AUSENTE, L-V)
    # -------------------------------------------------------------------------
    def _construir_tab_calendario(self, tab):
        emps = self.gestor.obtener_empleados_lista()
        emp_vista_ops = ["0 - TODOS LOS EMPLEADOS (Resumen de Planta)"] + [
            "{0} - {1}".format(eid, nom) for eid, nom in emps
        ]
        emp_edit_ops = ["{0} - {1}".format(eid, nom) for eid, nom in emps]
        sec_ops = ["{0} - {1}".format(k, v[0]) for k, v in sorted(SECCIONES_9_PLANO.items())]
        tur_ops = ["{0} - {1} ({2}-{3})".format(k, v[0], v[1][:5], v[2][:5]) for k, v in sorted(TURNOS_CATALOGO.items())]
        mes_ops = [m[1] for m in MESES_ES]

        barra_cal = ttk.Frame(tab)
        barra_cal.pack(fill="x", pady=(0, 6))

        var_cal_anio = tk.StringVar(value="2026")
        var_cal_mes = tk.StringVar(value=mes_ops[9])
        var_cal_emp = tk.StringVar(value=emp_vista_ops[0])
        var_fecha_sel = tk.StringVar(value="2026-10-05")

        ttk.Label(barra_cal, text="Año:").pack(side="left", padx=(0, 4))
        ttk.Entry(barra_cal, textvariable=var_cal_anio, width=6).pack(side="left", padx=(0, 8))
        ttk.Label(barra_cal, text="Mes:").pack(side="left", padx=(0, 4))
        cb_mes = ttk.Combobox(barra_cal, textvariable=var_cal_mes, values=mes_ops, state="readonly", width=15)
        cb_mes.pack(side="left", padx=(0, 10))
        ttk.Label(barra_cal, text="Ver trabajador:").pack(side="left", padx=(0, 4))
        cb_emp = ttk.Combobox(barra_cal, textvariable=var_cal_emp, values=emp_vista_ops, state="readonly", width=36)
        cb_emp.pack(side="left", padx=(0, 10))

        lbl_info_mes = ttk.Label(barra_cal, text="", font=("Arial", 9, "bold"), foreground="#1e40af")

        leyenda = ttk.Frame(tab)
        leyenda.pack(fill="x", pady=(0, 6))
        for txt_ley, bg_c, fg_c in [
            ("ASIGNADO (Unificado)", "#dbeafe", "#1e40af"),
            ("RECOLOCADO (Amarillo)", "#fef3c7", "#92400e"),
            ("AUSENTE (Rojo)", "#fee2e2", "#991b1b"),
            ("Sábado / Domingo (Descanso L-V)", "#e2e8f0", "#475569"),
        ]:
            tk.Label(
                leyenda, text="  " + txt_ley + "  ", bg=bg_c, fg=fg_c,
                font=("Arial", 8, "bold"), relief="solid", bd=1,
            ).pack(side="left", padx=(0, 8))

        paned = tk.PanedWindow(tab, orient="horizontal", sashwidth=6, bg="#cbd5e1")
        paned.pack(fill="both", expand=True)

        panel_izq = ttk.Frame(paned, padding=4)
        panel_der = ttk.Frame(paned, padding=6)
        paned.add(panel_izq, width=680)
        paned.add(panel_der, width=590)

        for col_idx, nom_dia in enumerate(DIAS_SEMANA_ES):
            tk.Label(
                panel_izq,
                text=nom_dia,
                bg="#1e3a8a" if col_idx < 5 else "#64748b",
                fg="#ffffff",
                font=("Arial", 9, "bold"),
                pady=4,
            ).grid(row=0, column=col_idx, sticky="nsew", padx=2, pady=(0, 4))
            panel_izq.columnconfigure(col_idx, weight=1)

        celdas_grid = []
        for fila_idx in range(1, 7):
            panel_izq.rowconfigure(fila_idx, weight=1)
            for col_idx in range(7):
                btn = tk.Button(
                    panel_izq, text="", font=("Arial", 8), justify="left", anchor="nw",
                    relief="groove", bd=2, bg="#f8fafc", fg="#0f172a", wraplength=88,
                )
                btn.grid(row=fila_idx, column=col_idx, sticky="nsew", padx=2, pady=2)
                celdas_grid.append(btn)

        lbl_dia_titulo = ttk.Label(panel_der, text="Día seleccionado: 2026-10-05", font=("Arial", 11, "bold"))
        lbl_dia_titulo.pack(anchor="w", pady=(0, 2))

        lbl_cobertura_dia = ttk.Label(panel_der, text="", font=("Arial", 8), foreground="#334155", wraplength=560)
        lbl_cobertura_dia.pack(anchor="w", pady=(0, 6))

        frame_tv_dia = ttk.Frame(panel_der)
        frame_tv_dia.pack(fill="both", expand=True)
        tree_dia = self._crear_treeview_con_scrolls(frame_tv_dia)

        panel_acc_dia = ttk.LabelFrame(
            panel_der,
            text=" Edición L-V (No repite puesto dos días laborables seguidos ni entre meses) ",
            padding=8,
        )
        panel_acc_dia.pack(fill="x", pady=(8, 0))

        var_d_emp = tk.StringVar(value=emp_edit_ops[0] if emp_edit_ops else "")
        var_d_sec = tk.StringVar(value=sec_ops[1] if len(sec_ops) > 1 else "")
        var_d_tur = tk.StringVar(value=tur_ops[0] if tur_ops else "")
        var_d_est = tk.StringVar(value="ASIGNADO")
        var_d_falta_tipo = tk.StringVar(value="JUSTIFICADA")
        var_d_aviso = tk.StringVar(value="2026-10-05 01:00:00")

        ttk.Label(panel_acc_dia, text="Empleado:").grid(row=0, column=0, sticky="w", padx=3, pady=3)
        ttk.Combobox(panel_acc_dia, textvariable=var_d_emp, values=emp_edit_ops, state="readonly", width=26).grid(row=0, column=1, columnspan=2, sticky="ew", padx=3, pady=3)
        ttk.Label(panel_acc_dia, text="Estado:").grid(row=0, column=3, sticky="w", padx=3, pady=3)
        ttk.Combobox(
            panel_acc_dia, textvariable=var_d_est, values=["ASIGNADO", "RECOLOCADO", "AUSENTE"], state="readonly", width=14
        ).grid(row=0, column=4, sticky="ew", padx=3, pady=3)

        ttk.Label(panel_acc_dia, text="Sección:").grid(row=1, column=0, sticky="w", padx=3, pady=3)
        ttk.Combobox(panel_acc_dia, textvariable=var_d_sec, values=sec_ops, state="readonly", width=22).grid(row=1, column=1, sticky="ew", padx=3, pady=3)
        ttk.Label(panel_acc_dia, text="Turno:").grid(row=1, column=2, sticky="w", padx=3, pady=3)
        ttk.Combobox(panel_acc_dia, textvariable=var_d_tur, values=tur_ops, state="readonly", width=18).grid(row=1, column=3, columnspan=2, sticky="ew", padx=3, pady=3)

        ttk.Label(panel_acc_dia, text="Tipo falta:").grid(row=2, column=0, sticky="w", padx=3, pady=3)
        ttk.Combobox(
            panel_acc_dia, textvariable=var_d_falta_tipo, values=["JUSTIFICADA", "MOTIVOS_PERSONALES", "NO_JUSTIFICADA"], state="readonly", width=20
        ).grid(row=2, column=1, sticky="ew", padx=3, pady=3)
        ttk.Label(panel_acc_dia, text="Aviso:").grid(row=2, column=2, sticky="w", padx=3, pady=3)
        ttk.Entry(panel_acc_dia, textvariable=var_d_aviso, width=19).grid(row=2, column=3, columnspan=2, sticky="ew", padx=3, pady=3)

        estado_cal_cache = {"df_mes": None}

        def _seleccionar_dia(fecha_str):
            var_fecha_sel.set(fecha_str)
            var_d_aviso.set("{0} 01:00:00".format(fecha_str))
            dt_obj = datetime.strptime(fecha_str, "%Y-%m-%d")
            nom_dia_largo = DIAS_SEMANA_LARGO[dt_obj.weekday()]
            lbl_dia_titulo.config(text="Día seleccionado: {0} ({1})".format(fecha_str, nom_dia_largo))

            if dt_obj.weekday() >= 5:
                lbl_cobertura_dia.config(text="Sábado / Domingo -> FIN DE SEMANA (No se trabaja).")
                _poblar_treeview_desde_df(tree_dia, pd.DataFrame(columns=[
                    "id_horario", "id_empleado", "nombre_completo", "seccion_asignada_actual", "nombre_turno", "estado"
                ]))
                return

            df_mes = estado_cal_cache["df_mes"]
            if df_mes is not None and not df_mes.empty:
                df_dia = df_mes[df_mes["fecha"].astype(str) == fecha_str].copy()
            else:
                df_dia = self.gestor.obtener_historial_horarios(fecha=fecha_str)

            if not df_dia.empty:
                df_ver = df_dia[[
                    "id_horario", "id_empleado", "nombre_completo", "seccion_asignada_actual",
                    "nombre_turno", "estado", "seccion_anterior_recolocacion"
                ]].sort_values(by=["seccion_asignada_actual", "nombre_turno", "id_empleado"])
                conteo = df_dia[df_dia["estado"].isin(["ASIGNADO", "RECOLOCADO"])].groupby("seccion_asignada_actual")["id_empleado"].count()
                resumen_parts = ["{0}: {1}".format(SECCIONES_CORTO.get(sn, sn), int(ct)) for sn, ct in conteo.items()]
                lbl_cobertura_dia.config(text="Cobertura activa -> " + (" | ".join(resumen_parts) if resumen_parts else "Sin turnos activos"))
                _poblar_treeview_desde_df(tree_dia, df_ver, tag_col="estado")
            else:
                lbl_cobertura_dia.config(text="Sin turnos generados para este día laborable. Pulsa 'Generar Mes L-V'.")
                _poblar_treeview_desde_df(tree_dia, pd.DataFrame(columns=[
                    "id_horario", "id_empleado", "nombre_completo", "seccion_asignada_actual", "nombre_turno", "estado"
                ]))

        def _al_elegir_fila_dia(event=None):
            sel = tree_dia.selection()
            if not sel:
                return
            vals = tree_dia.item(sel[0], "values")
            cols = list(tree_dia["columns"])
            if not vals or len(vals) != len(cols):
                return
            row_map = dict(zip(cols, vals))
            id_e = str(row_map.get("id_empleado", ""))
            sec_e = str(row_map.get("seccion_asignada_actual", ""))
            tur_e = str(row_map.get("nombre_turno", ""))
            est_e = str(row_map.get("estado", ""))
            for op in emp_edit_ops:
                if op.startswith(id_e + " - "):
                    var_d_emp.set(op)
                    break
            for op in sec_ops:
                if op.endswith(" - " + sec_e):
                    var_d_sec.set(op)
                    break
            for op in tur_ops:
                if (" - " + tur_e + " ") in op:
                    var_d_tur.set(op)
                    break
            if est_e:
                var_d_est.set(est_e)

        tree_dia.bind("<<TreeviewSelect>>", _al_elegir_fila_dia)

        def pintar_calendario(event=None):
            try:
                anio_i = int(var_cal_anio.get().strip())
                mes_i = int(var_cal_mes.get().split(" - ")[0])
                emp_filtro = int(var_cal_emp.get().split(" - ")[0])
            except Exception as exc:
                messagebox.showerror("Parámetros inválidos", str(exc))
                return

            num_dias = calendar.monthrange(anio_i, mes_i)[1]
            f_ini = "{0:04d}-{1:02d}-01".format(anio_i, mes_i)
            f_fin = "{0:04d}-{1:02d}-{2:02d}".format(anio_i, mes_i, num_dias)
            lbl_info_mes.config(text="{0} días en el mes (solo L-V)".format(num_dias))

            try:
                df_mes = self.gestor.obtener_historial_horarios(fecha_inicio=f_ini, fecha_fin=f_fin)
                estado_cal_cache["df_mes"] = df_mes
            except Exception as exc:
                messagebox.showerror("Error al cargar calendario", str(exc))
                return

            primer_dia_semana, _ = calendar.monthrange(anio_i, mes_i)

            for idx_celda, btn in enumerate(celdas_grid):
                dia_num = idx_celda - primer_dia_semana + 1
                if dia_num < 1 or dia_num > num_dias:
                    btn.config(text="", state="disabled", bg="#f1f5f9", relief="flat", command=lambda: None)
                    continue

                fecha_celda = "{0:04d}-{1:02d}-{2:02d}".format(anio_i, mes_i, dia_num)
                if datetime(anio_i, mes_i, dia_num).weekday() >= 5:
                    btn.config(
                        text="{0:02d}\nFIN DE SEMANA\nDescanso".format(dia_num),
                        state="normal",
                        bg="#e2e8f0",
                        fg="#475569",
                        relief="solid" if fecha_celda == var_fecha_sel.get() else "groove",
                        command=lambda f=fecha_celda: (_seleccionar_dia(f), pintar_calendario()),
                    )
                    continue

                if df_mes is not None and not df_mes.empty:
                    df_d = df_mes[df_mes["fecha"].astype(str) == fecha_celda]
                else:
                    df_d = pd.DataFrame()

                bg_celda = "#f1f5f9"
                fg_celda = "#475569"
                texto_celda = "{0:02d}\nSin asignar".format(dia_num)

                if emp_filtro == 0:
                    if not df_d.empty:
                        tot = len(df_d)
                        aus = int((df_d["estado"] == "AUSENTE").sum())
                        rec = int((df_d["estado"] == "RECOLOCADO").sum())
                        secs_cub = int(df_d[df_d["estado"].isin(["ASIGNADO", "RECOLOCADO"])]["seccion_asignada_actual"].nunique())
                        texto_celda = "{0:02d}  ({1} turnos)\n{2} secciones\nAus:{3} | Rec:{4}".format(
                            dia_num, tot, secs_cub, aus, rec
                        )
                        if aus > 0 and rec == 0 and secs_cub < 9:
                            bg_celda, fg_celda = "#fee2e2", "#991b1b"
                        elif rec > 0:
                            bg_celda, fg_celda = "#fef3c7", "#92400e"
                        else:
                            bg_celda, fg_celda = "#dbeafe", "#1e40af"
                else:
                    if not df_d.empty:
                        df_e = df_d[df_d["id_empleado"] == emp_filtro]
                        if not df_e.empty:
                            fila = df_e.iloc[0]
                            sec_larga = str(fila["seccion_asignada_actual"])
                            sec_corta = SECCIONES_CORTO.get(sec_larga, sec_larga[:10])
                            tur_nom = str(fila["nombre_turno"])
                            est_nom = str(fila["estado"])
                            texto_celda = "{0:02d} [{1}]\n{2}\n{3}".format(dia_num, est_nom[:4], sec_corta, tur_nom)
                            if est_nom == "RECOLOCADO":
                                bg_celda, fg_celda = "#fef3c7", "#92400e"
                            elif est_nom == "AUSENTE":
                                bg_celda, fg_celda = "#fee2e2", "#991b1b"
                            else:
                                bg_celda, fg_celda = "#dbeafe", "#1e40af"

                borde = "solid" if fecha_celda == var_fecha_sel.get() else "groove"
                btn.config(
                    text=texto_celda, state="normal", bg=bg_celda, fg=fg_celda, relief=borde,
                    command=lambda f=fecha_celda: (_seleccionar_dia(f), pintar_calendario()),
                )

            f_actual_sel = var_fecha_sel.get()
            if not (f_ini <= f_actual_sel <= f_fin):
                f_actual_sel = f_ini
            _seleccionar_dia(f_actual_sel)

        def generar_mes_desde_calendario():
            try:
                anio_i = int(var_cal_anio.get().strip())
                mes_i = int(var_cal_mes.get().split(" - ")[0])
                self.gestor.generar_horario_mes(1, anio_i, mes_i)
                pintar_calendario()
                messagebox.showinfo(
                    "Cuadrante Automático Generado",
                    "Se generó el mes {0:02d}/{1} solo de Lunes a Viernes (sin sábados/domingos) enlazando el cierre del mes anterior sin repetir puestos.".format(
                        mes_i, anio_i
                    ),
                )
            except Exception as exc:
                messagebox.showerror("Error al generar mes", str(exc))

        def guardar_cambio_dia():
            try:
                id_emp = int(var_d_emp.get().split(" - ")[0])
                id_sec = int(var_d_sec.get().split(" - ")[0])
                id_tur = int(var_d_tur.get().split(" - ")[0])
                self.gestor.guardar_o_modificar_horario(
                    id_emp, id_sec, id_tur, var_fecha_sel.get(), var_d_est.get(),
                    tipo_falta=var_d_falta_tipo.get().strip(),
                    fecha_aviso=var_d_aviso.get().strip(),
                )
                pintar_calendario()
                messagebox.showinfo("Horario actualizado", self.gestor.ultimo_resumen_falta or "Cambio guardado.")
            except Exception as exc:
                messagebox.showerror("Regla de Horarios", str(exc))

        def falta_y_recolocar_dia():
            try:
                id_emp = int(var_d_emp.get().split(" - ")[0])
                self.gestor.registrar_falta_y_recolocar(
                    id_emp, var_d_falta_tipo.get().strip(), var_fecha_sel.get(), var_d_aviso.get().strip()
                )
                pintar_calendario()
                messagebox.showinfo("Control de Faltas", self.gestor.ultimo_resumen_falta or "Falta registrada.")
            except Exception as exc:
                messagebox.showerror("No se pudo registrar falta", str(exc))

        ttk.Button(panel_acc_dia, text="Guardar / Cambiar Turno", command=guardar_cambio_dia).grid(
            row=3, column=0, columnspan=2, sticky="ew", padx=3, pady=(6, 0)
        )
        ttk.Button(panel_acc_dia, text="Marcar Falta (Recoloca si faltan 2)", command=falta_y_recolocar_dia).grid(
            row=3, column=2, columnspan=3, sticky="ew", padx=3, pady=(6, 0)
        )
        panel_acc_dia.columnconfigure(1, weight=1)
        panel_acc_dia.columnconfigure(4, weight=1)

        ttk.Button(barra_cal, text="Actualizar Calendario", command=pintar_calendario).pack(side="left", padx=(0, 6))
        ttk.Button(barra_cal, text="Generar Mes L-V (00:00 Día 1)", command=generar_mes_desde_calendario).pack(side="left", padx=(0, 8))
        lbl_info_mes.pack(side="right")

        cb_mes.bind("<<ComboboxSelected>>", pintar_calendario)
        cb_emp.bind("<<ComboboxSelected>>", pintar_calendario)
        self._refrescar_calendario_cb = pintar_calendario
        pintar_calendario()

    # -------------------------------------------------------------------------
    # PESTAÑA 2: HISTORIAL DE HORARIOS Y RETENCIÓN DE 1 AÑO
    # -------------------------------------------------------------------------
    def _construir_tab_historial(self, tab):
        filtros = ttk.Frame(tab)
        filtros.pack(fill="x", pady=(0, 8))

        var_f_emp = tk.StringVar()
        var_f_fecha = tk.StringVar()
        var_f_ciclo = tk.StringVar(value="Historial (> 1 año)")

        ttk.Label(filtros, text="ID Empleado:").pack(side="left", padx=(0, 4))
        ttk.Entry(filtros, textvariable=var_f_emp, width=8).pack(side="left", padx=(0, 10))
        ttk.Label(filtros, text="Fecha (YYYY-MM-DD):").pack(side="left", padx=(0, 4))
        ttk.Entry(filtros, textvariable=var_f_fecha, width=13).pack(side="left", padx=(0, 10))
        ttk.Label(filtros, text="Retención 1 Año:").pack(side="left", padx=(0, 4))
        cb_ciclo = ttk.Combobox(
            filtros, textvariable=var_f_ciclo,
            values=["Historial (> 1 año)", "Activos (< 1 año)", "Todos (Activos + Historial)"],
            state="readonly", width=26,
        )
        cb_ciclo.pack(side="left", padx=(0, 10))

        tree_hist = self._crear_treeview_con_scrolls(tab)

        def cargar_hist(event=None):
            try:
                eid = int(var_f_emp.get().strip()) if var_f_emp.get().strip() else None
                fch = var_f_fecha.get().strip() or None
                modo = var_f_ciclo.get()
                solo_h = None
                if "Activos" in modo and "Historial" not in modo:
                    solo_h = False
                elif modo.startswith("Historial"):
                    solo_h = True
                df_h = self.gestor.obtener_historial_horarios(id_empleado=eid, fecha=fch, solo_historial=solo_h)
                _poblar_treeview_desde_df(tree_hist, df_h, tag_col="estado")
            except Exception as exc:
                messagebox.showerror("Error en Historial", str(exc))

        def ejecutar_archivado():
            try:
                self.gestor.archivar_horarios_antiguos()
                cargar_hist()
                messagebox.showinfo(
                    "Archivado Anual Ejecutado",
                    "Los horarios con 1 año o más de antigüedad se han enviado al Historial (en_historial = 1).",
                )
            except Exception as exc:
                messagebox.showerror("Error al archivar", str(exc))

        ttk.Button(filtros, text="Filtrar", command=cargar_hist).pack(side="left", padx=(0, 6))
        ttk.Button(
            filtros, text="Ver Historial (>1 Año)",
            command=lambda: (var_f_emp.set(""), var_f_fecha.set(""), var_f_ciclo.set("Historial (> 1 año)"), cargar_hist()),
        ).pack(side="left", padx=(0, 6))
        ttk.Button(filtros, text="Enviar Horarios > 1 Año al Historial", command=ejecutar_archivado).pack(side="right")

        cb_ciclo.bind("<<ComboboxSelected>>", cargar_hist)
        cargar_hist()

    # -------------------------------------------------------------------------
    # PESTAÑA 3: EDITOR DE EMPLEADOS (DNI, VIVIENDA, ALTA, BAJA, TRASLADO, ID BLOQUEADO)
    # -------------------------------------------------------------------------
    def _construir_tab_empleados(self, tab):
        paned = tk.PanedWindow(tab, orient="horizontal", sashwidth=6, bg="#cbd5e1")
        paned.pack(fill="both", expand=True)

        panel_izq = ttk.Frame(paned, padding=4)
        panel_ed = ttk.LabelFrame(
            paned, text=" Ficha Personal y Gestión Contractual (ID bloqueado para edición) ", padding=10
        )
        paned.add(panel_izq, width=760)
        paned.add(panel_ed, width=500)

        nb_emp = ttk.Notebook(panel_izq)
        nb_emp.pack(fill="both", expand=True)
        sub_emp_act = ttk.Frame(nb_emp, padding=4)
        sub_emp_hist = ttk.Frame(nb_emp, padding=4)
        nb_emp.add(sub_emp_act, text=" Plantilla Actual (v_usuario_mi_ficha) ")
        nb_emp.add(sub_emp_hist, text=" Histórico de Trabajadores (v_historico_trabajadores) ")

        barra_b = ttk.Frame(sub_emp_act)
        barra_b.pack(fill="x", pady=(0, 6))
        var_buscar_e = tk.StringVar()
        ttk.Label(barra_b, text="Buscar empleado (ID, Nombre o DNI):").pack(side="left", padx=(0, 6))
        ent_b = ttk.Entry(barra_b, textvariable=var_buscar_e, width=30)
        ent_b.pack(side="left", padx=(0, 8))

        tree_emp = self._crear_treeview_con_scrolls(sub_emp_act)

        ttk.Label(
            sub_emp_hist,
            text="Histórico completo de bajas, despidos, traslados de sucursal y altas en contrato_empresa (v_historico_trabajadores).",
            font=("Arial", 8, "italic"),
            foreground="#475569",
        ).pack(anchor="w", pady=(0, 4))
        barra_bh = ttk.Frame(sub_emp_hist)
        barra_bh.pack(fill="x", pady=(0, 6))
        var_buscar_hist = tk.StringVar()
        ttk.Label(barra_bh, text="Buscar en histórico (ID, Nombre, DNI, Estado o Sucursal):").pack(side="left", padx=(0, 6))
        ent_bh = ttk.Entry(barra_bh, textvariable=var_buscar_hist, width=28)
        ent_bh.pack(side="left", padx=(0, 8))

        tree_hist_emp = self._crear_treeview_con_scrolls(sub_emp_hist)

        empresas = self.gestor.obtener_empresas_lista()
        emp_suc_ops = ["{0} - {1}".format(sid, nom) for sid, nom in empresas]

        var_e_id = tk.StringVar(value="")
        var_e_dni = tk.StringVar(value="")
        var_e_nom = tk.StringVar(value="")
        var_e_viv = tk.StringVar(value="")
        var_e_fch = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        var_e_precio = tk.StringVar(value="14.00")
        var_e_suc = tk.StringVar(value=emp_suc_ops[0] if emp_suc_ops else "1")
        var_e_baja = tk.StringVar(value="BAJA_VOLUNTARIA")
        var_e_usr = tk.StringVar(value="")
        var_e_pwd = tk.StringVar(value="")

        f_form = ttk.Frame(panel_ed)
        f_form.pack(fill="x", pady=(4, 10))

        ttk.Label(f_form, text="ID Empleado (Bloqueado):", font=("Arial", 9, "bold")).grid(row=0, column=0, sticky="w", pady=4, padx=(0, 8))
        ent_id = ttk.Entry(f_form, textvariable=var_e_id, width=18, state="disabled")
        ent_id.grid(row=0, column=1, sticky="w", pady=4)

        ttk.Label(f_form, text="DNI (*):").grid(row=1, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(f_form, textvariable=var_e_dni, width=34).grid(row=1, column=1, sticky="ew", pady=4)

        ttk.Label(f_form, text="Nombre Completo (*):").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(f_form, textvariable=var_e_nom, width=34).grid(row=2, column=1, sticky="ew", pady=4)

        ttk.Label(f_form, text="Vivienda / Dirección (*):").grid(row=3, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(f_form, textvariable=var_e_viv, width=34).grid(row=3, column=1, sticky="ew", pady=4)

        ttk.Label(f_form, text="Fecha Alta / Registro:").grid(row=4, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(f_form, textvariable=var_e_fch, width=34).grid(row=4, column=1, sticky="ew", pady=4)

        ttk.Label(f_form, text="Precio / Hora (EUR):").grid(row=5, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(f_form, textvariable=var_e_precio, width=34).grid(row=5, column=1, sticky="ew", pady=4)

        ttk.Label(f_form, text="Sucursal / Traslado a:").grid(row=6, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Combobox(f_form, textvariable=var_e_suc, values=emp_suc_ops, state="readonly", width=32).grid(row=6, column=1, sticky="ew", pady=4)

        ttk.Label(f_form, text="Motivo si es Baja:").grid(row=7, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Combobox(f_form, textvariable=var_e_baja, values=["BAJA_VOLUNTARIA", "DESPIDO"], state="readonly", width=32).grid(row=7, column=1, sticky="ew", pady=4)

        ttk.Label(f_form, text="Usuario login (opcional):").grid(row=8, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(f_form, textvariable=var_e_usr, width=34).grid(row=8, column=1, sticky="ew", pady=4)

        ttk.Label(f_form, text="Clave acceso (alta/cambio):").grid(row=9, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(f_form, textvariable=var_e_pwd, show="*", width=34).grid(row=9, column=1, sticky="ew", pady=4)
        f_form.columnconfigure(1, weight=1)

        estado_cache_emp = {"df": pd.DataFrame(), "df_hist": pd.DataFrame()}
        cols_busq_emp = ["id_empleado", "dni", "nombre_completo"]

        def _cols_busq_sin_vivienda(df_src):
            if df_src is None or df_src.empty:
                return None
            return [c for c in df_src.columns if "vivienda" not in str(c).lower()]

        def _sincronizar_vistas_matriz_y_calendario():
            if getattr(self, "_refrescar_matriz_cb", None) is not None:
                try:
                    self._refrescar_matriz_cb()
                except Exception:
                    pass
            if getattr(self, "_refrescar_calendario_cb", None) is not None:
                try:
                    self._refrescar_calendario_cb()
                except Exception:
                    pass

        def recargar_empleados(event=None):
            try:
                df_e = self.gestor.obtener_ficha_empleados()
                estado_cache_emp["df"] = df_e
                _poblar_treeview_desde_df(tree_emp, df_e, var_buscar_e.get(), tag_col="estado_contrato", cols_busqueda=cols_busq_emp)

                df_h = self.gestor.obtener_historico_trabajadores()
                estado_cache_emp["df_hist"] = df_h
                tag_h = "estado_movimiento" if "estado_movimiento" in df_h.columns else ("motivo_baja" if "motivo_baja" in df_h.columns else None)
                _poblar_treeview_desde_df(
                    tree_hist_emp,
                    df_h,
                    var_buscar_hist.get(),
                    tag_col=tag_h,
                    cols_busqueda=_cols_busq_sin_vivienda(df_h),
                )
            except Exception as exc:
                messagebox.showerror("Error en Empleados", str(exc))

        def seleccionar_emp_fila(event=None):
            sel = tree_emp.selection()
            if not sel:
                return
            vals = tree_emp.item(sel[0], "values")
            if not vals:
                return
            cols = list(tree_emp["columns"])
            if len(vals) != len(cols):
                return
            row_map = dict(zip(cols, vals))
            var_e_id.set(str(row_map.get("id_empleado", "")))
            var_e_dni.set(str(row_map.get("dni", "")))
            var_e_nom.set(str(row_map.get("nombre_completo", "")))
            var_e_viv.set(str(row_map.get("vivienda", "")))
            var_e_fch.set(str(row_map.get("fecha_registro", ""))[:10])
            var_e_precio.set(str(row_map.get("precio_hora", "14.00")))
            id_suc = str(row_map.get("id_empresa", ""))
            for op in emp_suc_ops:
                if op.startswith(id_suc + " - "):
                    var_e_suc.set(op)
                    break
            usr_v = str(row_map.get("username", ""))
            var_e_usr.set("" if usr_v in ("NULL", "None") else usr_v)
            var_e_pwd.set("")

        def limpiar_emp():
            var_e_id.set("(Automático al crear)")
            var_e_dni.set("")
            var_e_nom.set("")
            var_e_viv.set("")
            var_e_fch.set(datetime.now().strftime("%Y-%m-%d"))
            var_e_precio.set("14.00")
            var_e_usr.set("")
            var_e_pwd.set("")

        def guardar_edicion_emp():
            eid_txt = var_e_id.get().strip()
            if not eid_txt or not eid_txt.isdigit():
                messagebox.showwarning("Selecciona un empleado", "Haz clic en un empleado de la lista para editar sus datos (sin cambiar el ID).")
                return
            try:
                self.gestor.actualizar_datos_empleado(
                    int(eid_txt), var_e_dni.get(), var_e_nom.get(),
                    var_e_viv.get(), var_e_fch.get(), var_e_precio.get(),
                )
                recargar_empleados()
                _sincronizar_vistas_matriz_y_calendario()
                messagebox.showinfo("Empleado actualizado", "DNI, nombre, vivienda y tarifa guardados manteniendo intacto el ID {0}.".format(eid_txt))
            except Exception as exc:
                messagebox.showerror("Error al actualizar empleado", str(exc))

        def alta_nuevo_emp():
            try:
                id_suc = int(var_e_suc.get().split(" - ")[0])
                nuevo_id = self.gestor.crear_empleado(
                    var_e_dni.get(), var_e_nom.get(), var_e_viv.get(),
                    var_e_fch.get(), id_suc, var_e_precio.get(),
                    username=var_e_usr.get(), password_inicial=var_e_pwd.get(),
                )
                recargar_empleados()
                _sincronizar_vistas_matriz_y_calendario()
                var_e_id.set(str(nuevo_id))
                var_e_pwd.set("")
                messagebox.showinfo(
                    "Empleado creado",
                    "Nuevo empleado dado de alta con ID {0}, DNI, vivienda y cuenta usuario_sesion creados en SQL.".format(nuevo_id),
                )
            except Exception as exc:
                messagebox.showerror("Error al añadir empleado", str(exc))

        def trasladar_emp():
            eid_txt = var_e_id.get().strip()
            if not eid_txt or not eid_txt.isdigit():
                messagebox.showwarning("Selecciona empleado", "Selecciona primero al trabajador que vas a trasladar.")
                return
            try:
                id_suc = int(var_e_suc.get().split(" - ")[0])
                self.gestor.gestionar_baja_o_traslado(int(eid_txt), "TRASLADO_SUCURSAL", id_suc)
                recargar_empleados()
                _sincronizar_vistas_matriz_y_calendario()
                messagebox.showinfo(
                    "Traslado completado",
                    "Empleado trasladado correctamente a sucursal {0} conservando su antigüedad.\n"
                    "MySQL cerró el contrato anterior en histórico (v_historico_trabajadores), desactivó permisos de la sucursal origen e inicializó la sucursal destino en permiso_departamento (v_matriz_puestos_plano), y recalculó sus turnos futuros en horario.".format(id_suc),
                )
            except Exception as exc:
                messagebox.showerror("Error al trasladar", str(exc))

        def dar_baja_emp():
            eid_txt = var_e_id.get().strip()
            if not eid_txt or not eid_txt.isdigit():
                messagebox.showwarning("Selecciona empleado", "Selecciona primero al trabajador al que deseas dar de baja.")
                return
            mot = var_e_baja.get().strip()
            if not messagebox.askyesno("Confirmar Baja", "¿Seguro que deseas registrar '{0}' para el empleado ID {1}?".format(mot, eid_txt)):
                return
            try:
                self.gestor.gestionar_baja_o_traslado(int(eid_txt), mot, None)
                recargar_empleados()
                _sincronizar_vistas_matriz_y_calendario()
                messagebox.showinfo(
                    "Baja registrada",
                    "Contrato cerrado con motivo '{0}' y acceso usuario_sesion desactivado.\n"
                    "MySQL desactivó sus permisos en la matriz (permiso_departamento -> NO), limpió/recolocó sus turnos futuros en horario y envió el registro a v_historico_trabajadores.".format(mot),
                )
            except Exception as exc:
                messagebox.showerror("Error al dar de baja", str(exc))

        def gestionar_cuenta_emp():
            eid_txt = var_e_id.get().strip()
            if not eid_txt or not eid_txt.isdigit():
                messagebox.showwarning("Selecciona empleado", "Selecciona primero al trabajador cuya cuenta deseas actualizar o desbloquear.")
                return
            try:
                self.gestor.gestionar_cuenta_usuario(
                    int(eid_txt), var_e_pwd.get(), desbloquear=True, activo=True,
                )
                recargar_empleados()
                var_e_pwd.set("")
                messagebox.showinfo(
                    "Cuenta Actualizada",
                    "Cuenta usuario_sesion del empleado ID {0} desbloqueada/reactivada (y clave actualizada si se indicó).".format(eid_txt),
                )
            except Exception as exc:
                messagebox.showerror("Error al gestionar cuenta", str(exc))

        f_btns = ttk.Frame(panel_ed)
        f_btns.pack(fill="x", pady=(6, 0))
        ttk.Button(f_btns, text="Guardar Cambios (sin tocar ID)", command=guardar_edicion_emp).grid(row=0, column=0, sticky="ew", padx=3, pady=3)
        ttk.Button(f_btns, text="Añadir Nuevo Empleado (Alta)", command=alta_nuevo_emp).grid(row=0, column=1, sticky="ew", padx=3, pady=3)
        ttk.Button(f_btns, text="Trasladar de Sucursal", command=trasladar_emp).grid(row=1, column=0, sticky="ew", padx=3, pady=3)
        ttk.Button(f_btns, text="Dar de Baja / Despido", command=dar_baja_emp).grid(row=1, column=1, sticky="ew", padx=3, pady=3)
        ttk.Button(f_btns, text="Actualizar Clave / Desbloquear Acceso", command=gestionar_cuenta_emp).grid(row=2, column=0, sticky="ew", padx=3, pady=3)
        ttk.Button(f_btns, text="Limpiar Ficha para Nuevo Alta", command=limpiar_emp).grid(row=2, column=1, sticky="ew", padx=3, pady=3)
        f_btns.columnconfigure(0, weight=1)
        f_btns.columnconfigure(1, weight=1)

        ttk.Button(barra_b, text="Refrescar", command=recargar_empleados).pack(side="right")
        ttk.Button(barra_bh, text="Refrescar Histórico", command=recargar_empleados).pack(side="right")
        tree_emp.bind("<<TreeviewSelect>>", seleccionar_emp_fila)
        ent_b.bind("<KeyRelease>", lambda e: _poblar_treeview_desde_df(tree_emp, estado_cache_emp["df"], var_buscar_e.get(), tag_col="estado_contrato", cols_busqueda=cols_busq_emp))
        ent_bh.bind(
            "<KeyRelease>",
            lambda e: _poblar_treeview_desde_df(
                tree_hist_emp,
                estado_cache_emp["df_hist"],
                var_buscar_hist.get(),
                tag_col="estado_movimiento" if "estado_movimiento" in estado_cache_emp["df_hist"].columns else ("motivo_baja" if "motivo_baja" in estado_cache_emp["df_hist"].columns else None),
                cols_busqueda=_cols_busq_sin_vivienda(estado_cache_emp["df_hist"]),
            ),
        )
        recargar_empleados()

    # -------------------------------------------------------------------------
    # PESTAÑA 4: MATRIZ 9 PUESTOS EN COLORES (VERDE = SI / ROJO = NO)
    # -------------------------------------------------------------------------
    def _construir_tab_matriz(self, tab):
        cab = ttk.Frame(tab)
        cab.pack(fill="x", pady=(0, 6))
        ttk.Label(
            cab,
            text="Matriz de los 9 Puestos: VERDE (SI puede trabajar) / ROJO (NO puede). Clic en cualquier celda para cambiar.",
            font=("Arial", 10, "bold"),
        ).pack(side="left")

        ley = ttk.Frame(tab)
        ley.pack(fill="x", pady=(0, 6))
        tk.Label(ley, text="  SI = PUEDE TRABAJAR  ", bg="#dcfce7", fg="#166534", font=("Arial", 8, "bold"), relief="solid", bd=1).pack(side="left", padx=(0, 8))
        tk.Label(ley, text="  NO = NO PUEDE (PRL)  ", bg="#fee2e2", fg="#991b1b", font=("Arial", 8, "bold"), relief="solid", bd=1).pack(side="left")

        marco_grid = ttk.Frame(tab)
        marco_grid.pack(fill="both", expand=True)

        canvas_m = tk.Canvas(marco_grid, highlightthickness=0, bg="#ffffff")
        sy = ttk.Scrollbar(marco_grid, orient="vertical", command=canvas_m.yview)
        sx = ttk.Scrollbar(marco_grid, orient="horizontal", command=canvas_m.xview)
        grid_inner = ttk.Frame(canvas_m, padding=4)
        canvas_m.create_window((0, 0), window=grid_inner, anchor="nw")
        canvas_m.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)

        sy.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        canvas_m.pack(side="left", fill="both", expand=True)
        grid_inner.bind("<Configure>", lambda e: canvas_m.configure(scrollregion=canvas_m.bbox("all")))

        def alternar_celda(id_emp, id_sec, nuevo_estado):
            try:
                self.gestor.actualizar_permiso_matriz(id_emp, id_sec, nuevo_estado)
                pintar_matriz_colores()
            except Exception as exc:
                messagebox.showerror("Error en Matriz", str(exc))

        panel_ed = ttk.LabelFrame(tab, text=" Editar permiso por selector (solo plantilla ACTIVA) ", padding=8)
        emps_ini = self.gestor.obtener_empleados_lista()
        emp_ops = ["{0} - {1}".format(eid, nom) for eid, nom in emps_ini]
        sec_ops = ["{0} - {1}".format(k, v[0]) for k, v in sorted(SECCIONES_9_PLANO.items())]

        var_emp_m = tk.StringVar(value=emp_ops[0] if emp_ops else "")
        var_sec_m = tk.StringVar(value=sec_ops[0] if sec_ops else "")
        var_hab_m = tk.StringVar(value="SI (Habilitado - Verde)")

        ttk.Label(panel_ed, text="Empleado:").pack(side="left", padx=(0, 6))
        cb_emp_m = ttk.Combobox(panel_ed, textvariable=var_emp_m, values=emp_ops, state="readonly", width=28)
        cb_emp_m.pack(side="left", padx=(0, 10))
        ttk.Label(panel_ed, text="Sección:").pack(side="left", padx=(0, 6))
        ttk.Combobox(panel_ed, textvariable=var_sec_m, values=sec_ops, state="readonly", width=26).pack(side="left", padx=(0, 10))
        ttk.Combobox(
            panel_ed, textvariable=var_hab_m,
            values=["SI (Habilitado - Verde)", "NO (Sin formación - Rojo)"], state="readonly", width=24
        ).pack(side="left", padx=(0, 10))
        ttk.Button(
            panel_ed, text="Guardar Permiso",
            command=lambda: alternar_celda(int(var_emp_m.get().split(" - ")[0]), int(var_sec_m.get().split(" - ")[0]), var_hab_m.get().startswith("SI")) if var_emp_m.get() else None,
        ).pack(side="left")

        def pintar_matriz_colores():
            for h in grid_inner.winfo_children():
                h.destroy()
            try:
                df_m = self.gestor.obtener_matriz_puestos_plano()
            except Exception as exc:
                ttk.Label(grid_inner, text="Error: {0}".format(exc)).pack()
                return

            ops_activos = [
                "{0} - {1}".format(int(fila["id_empleado"]), str(fila["nombre_completo"]))
                for _, fila in df_m.iterrows()
            ] if not df_m.empty else []
            cb_emp_m.config(values=ops_activos)
            if ops_activos and var_emp_m.get() not in ops_activos:
                var_emp_m.set(ops_activos[0])
            elif not ops_activos:
                var_emp_m.set("")

            encabezados = ["ID", "Empleado"] + [SECCIONES_CORTO[SECCIONES_9_PLANO[i][0]] for i in range(1, 10)] + ["Total", "Poliv.%"]
            for c_idx, tit in enumerate(encabezados):
                tk.Label(
                    grid_inner, text=tit, bg="#1e3a8a", fg="#ffffff",
                    font=("Arial", 8, "bold"), padx=6, pady=5, relief="ridge", bd=1,
                ).grid(row=0, column=c_idx, sticky="nsew", padx=1, pady=1)

            secciones_nombres = [SECCIONES_9_PLANO[i][0] for i in range(1, 10)]
            for r_idx, (_, fila) in enumerate(df_m.iterrows(), start=1):
                id_emp = int(fila["id_empleado"])
                nom_emp = str(fila["nombre_completo"])
                tk.Label(grid_inner, text=str(id_emp), bg="#f8fafc", font=("Arial", 8, "bold"), padx=5, relief="groove", bd=1).grid(row=r_idx, column=0, sticky="nsew", padx=1, pady=1)
                tk.Label(grid_inner, text=nom_emp, bg="#f8fafc", anchor="w", font=("Arial", 8), padx=6, relief="groove", bd=1).grid(row=r_idx, column=1, sticky="nsew", padx=1, pady=1)

                for sec_i, sec_nom in enumerate(secciones_nombres, start=1):
                    val_sn = str(fila.get(sec_nom, "NO"))
                    es_si = (val_sn == "SI")
                    bg_c = "#dcfce7" if es_si else "#fee2e2"
                    fg_c = "#166534" if es_si else "#991b1b"
                    btn_c = tk.Button(
                        grid_inner, text="SI" if es_si else "NO", bg=bg_c, fg=fg_c,
                        activebackground="#bbf7d0" if es_si else "#fecaca",
                        font=("Arial", 8, "bold"), width=8, relief="solid", bd=1,
                        command=lambda e_id=id_emp, s_id=sec_i, est=(not es_si): alternar_celda(e_id, s_id, est),
                    )
                    btn_c.grid(row=r_idx, column=1 + sec_i, sticky="nsew", padx=1, pady=1)

                tot = str(fila.get("TOTAL_SECCIONES_SI", 0))
                pol = str(fila.get("POLIVALENCIA_%", 0)) + "%"
                tk.Label(grid_inner, text=tot, bg="#e0f2fe", fg="#0369a1", font=("Arial", 8, "bold"), padx=6, relief="groove", bd=1).grid(row=r_idx, column=11, sticky="nsew", padx=1, pady=1)
                tk.Label(grid_inner, text=pol, bg="#f1f5f9", fg="#0f172a", font=("Arial", 8), padx=6, relief="groove", bd=1).grid(row=r_idx, column=12, sticky="nsew", padx=1, pady=1)

        ttk.Button(cab, text="Refrescar Matriz", command=pintar_matriz_colores).pack(side="right")
        panel_ed.pack(fill="x", pady=(6, 0))
        self._refrescar_matriz_cb = pintar_matriz_colores

        pintar_matriz_colores()

    # -------------------------------------------------------------------------
    # PESTAÑA 5: ACCESOS A SALAS Y AUTORIZACIONES CON EXPLICACIÓN GUARDADA
    # -------------------------------------------------------------------------
    def _construir_tab_accesos(self, tab):
        emps_rol = self.gestor.obtener_empleados_con_rol()
        emp_ops_aut = []
        jefe_ops = []
        sim_ops = []
        default_emp_aut = ""
        default_admin_sim = ""

        for eid, nom, rol in emps_rol:
            es_adm = (str(rol).upper() == "ADMIN")
            etq_aut = "{0} - {1}{2}".format(eid, nom, " [ADMIN]" if es_adm else "")
            etq_jefe = "{0} - {1}{2}".format(eid, nom, " [ADMIN / RR.HH.]" if es_adm else "")
            etq_sim = "{0} - {1}{2}".format(eid, nom, " [ADMIN - ACCESO TOTAL]" if es_adm else "")
            emp_ops_aut.append(etq_aut)
            jefe_ops.append(etq_jefe)
            sim_ops.append(etq_sim)
            if not es_adm and not default_emp_aut:
                default_emp_aut = etq_aut
            if es_adm and not default_admin_sim:
                default_admin_sim = etq_sim

        if not default_emp_aut and emp_ops_aut:
            default_emp_aut = emp_ops_aut[0]
        if not default_admin_sim and sim_ops:
            default_admin_sim = sim_ops[0]

        sala_ops = [
            "{0} - {1} [{2}]".format(z[0], z[2], "COMUN" if z[1] is None else "Depto " + str(z[1]))
            for z in SALAS_PLANO_FABRICA
        ]

        nb_acc = ttk.Notebook(tab)
        nb_acc.pack(fill="both", expand=True)

        sub_aut = ttk.Frame(nb_acc, padding=8)
        sub_sim = ttk.Frame(nb_acc, padding=8)
        sub_reg = ttk.Frame(nb_acc, padding=8)
        nb_acc.add(sub_aut, text=" 5.1 Autorizaciones de Salas (Crear y Editar) ")
        nb_acc.add(sub_sim, text=" 5.2 Simulador de Puerta (Lector RFID + Admin Total) ")
        nb_acc.add(sub_reg, text=" 5.3 Registro de Accesos (Auditoría Completa) ")

        # ---------------------------------------------------------------------
        # SUBPESTAÑA 5.1: AUTORIZACIONES DE SALAS (CREAR + EDITAR COMPLETO + RR.HH.)
        # ---------------------------------------------------------------------
        panel_aut = ttk.LabelFrame(
            sub_aut,
            text=" Alta y Edición Completa de Autorizaciones (excepcion_acceso) — RR.HH. o Encargados ",
            padding=10,
        )
        panel_aut.pack(fill="x", pady=(0, 8))

        var_au_id = tk.StringVar(value="(Automático)")
        var_au_emp = tk.StringVar(value=emp_ops_aut[4] if len(emp_ops_aut) > 4 else default_emp_aut)
        var_au_sala = tk.StringVar(value=sala_ops[9] if len(sala_ops) > 9 else (sala_ops[0] if sala_ops else ""))
        var_au_jefe = tk.StringVar(value=jefe_ops[0] if jefe_ops else "")
        var_au_fecha = tk.StringVar(value="2026-10-05")
        var_au_exp = tk.StringVar(value="Soporte autorizado por RR.HH. / Jefatura con trazabilidad en MySQL")
        var_au_paso = tk.BooleanVar(value=True)
        var_au_filtro = tk.StringVar(value="")

        ttk.Label(panel_aut, text="ID Autorización (Bloqueado):", font=("Arial", 9, "bold")).grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(panel_aut, textvariable=var_au_id, width=16, state="disabled").grid(row=0, column=1, sticky="w", padx=4, pady=4)

        ttk.Label(panel_aut, text="Empleado autorizado:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        ttk.Combobox(panel_aut, textvariable=var_au_emp, values=emp_ops_aut, state="readonly", width=28).grid(row=0, column=3, sticky="ew", padx=4, pady=4)

        ttk.Label(panel_aut, text="Autoriza (RR.HH. / Encargado):").grid(row=0, column=4, sticky="w", padx=4, pady=4)
        ttk.Combobox(panel_aut, textvariable=var_au_jefe, values=jefe_ops, state="readonly", width=32).grid(row=0, column=5, sticky="ew", padx=4, pady=4)

        ttk.Label(panel_aut, text="Sala autorizada:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Combobox(panel_aut, textvariable=var_au_sala, values=sala_ops, state="readonly", width=32).grid(row=1, column=1, columnspan=2, sticky="ew", padx=4, pady=4)

        ttk.Label(panel_aut, text="Fecha validez (AAAA-MM-DD):").grid(row=1, column=3, sticky="e", padx=4, pady=4)
        ttk.Entry(panel_aut, textvariable=var_au_fecha, width=14).grid(row=1, column=4, sticky="w", padx=4, pady=4)

        ttk.Label(panel_aut, text="Explicación / Motivo (se guarda):").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(panel_aut, textvariable=var_au_exp, width=70).grid(row=2, column=1, columnspan=5, sticky="ew", padx=4, pady=4)

        ttk.Checkbutton(
            panel_aut,
            text="Registrar entrada en el lector inmediatamente al crear (marcará EXCEPCION_AUTORIZADA -> CORRECTO)",
            variable=var_au_paso,
        ).grid(row=3, column=0, columnspan=4, sticky="w", padx=4, pady=4)

        lbl_aut_estado = ttk.Label(
            panel_aut,
            text="Modo: Nueva autorización (haz clic en cualquier fila inferior para editar todos sus datos salvo el ID).",
            font=("Arial", 8, "italic"),
            foreground="#1e40af",
        )
        lbl_aut_estado.grid(row=3, column=4, columnspan=2, sticky="e", padx=4, pady=4)

        f_btns_aut = ttk.Frame(panel_aut)
        f_btns_aut.grid(row=4, column=0, columnspan=6, sticky="ew", pady=(6, 0))
        panel_aut.columnconfigure(3, weight=1)
        panel_aut.columnconfigure(5, weight=1)

        f_list_exc = ttk.LabelFrame(
            sub_aut,
            text=" Historial de Autorizaciones Guardadas (clic para cargar y editar) ",
            padding=6,
        )
        f_list_exc.pack(fill="both", expand=True)

        barra_f_exc = ttk.Frame(f_list_exc)
        barra_f_exc.pack(fill="x", pady=(0, 6))
        ttk.Label(barra_f_exc, text="Buscar autorización (Empleado, Sala, RR.HH./Encargado o Explicación):").pack(side="left", padx=(0, 6))
        ent_f_exc = ttk.Entry(barra_f_exc, textvariable=var_au_filtro, width=36)
        ent_f_exc.pack(side="left", padx=(0, 8))
        lbl_cnt_exc = ttk.Label(barra_f_exc, text="Total: 0", font=("Arial", 9, "bold"), foreground="#334155")
        lbl_cnt_exc.pack(side="right")

        tree_exc = self._crear_treeview_con_scrolls(f_list_exc)

        # ---------------------------------------------------------------------
        # SUBPESTAÑA 5.2: SIMULADOR DE PUERTA RFID (+ ADMIN ACCESO TOTAL)
        # ---------------------------------------------------------------------
        banner_sim = tk.Label(
            sub_sim,
            text=(
                "LECTOR DE PUERTA MYSQL (Trigger BEFORE INSERT trg_validar_acceso_zona): "
                "1) ZONA_COMUN -> Libre paso  |  "
                "2) ACCESO_ADMIN (usuario_sesion.rol_app='ADMIN', ID 24 RR.HH.) -> CORRECTO SIEMPRE en cualquier sala restringida  |  "
                "3) SEGUN_HORARIO -> Turno asignado  |  "
                "4) EXCEPCION_AUTORIZADA -> Permiso vigente RR.HH./Jefe  |  5) FUERA_DE_HORARIO -> INCORRECTO."
            ),
            bg="#e0f2fe",
            fg="#0c4a6e",
            font=("Arial", 9, "bold"),
            padx=10,
            pady=8,
            relief="solid",
            bd=1,
            anchor="w",
            justify="left",
            wraplength=1160,
        )
        banner_sim.pack(fill="x", pady=(0, 8))

        panel_sim = ttk.LabelFrame(
            sub_sim,
            text=" Simulador de Lector de Puerta RFID (Evaluado en MySQL por trg_validar_acceso_zona) ",
            padding=10,
        )
        panel_sim.pack(fill="x", pady=(0, 8))

        var_a_emp = tk.StringVar(value=default_admin_sim)
        var_a_sala = tk.StringVar(value=sala_ops[4] if len(sala_ops) > 4 else (sala_ops[0] if sala_ops else ""))
        var_a_fh = tk.StringVar(value="2026-10-05 09:30:00")

        ttk.Label(panel_sim, text="Persona (Admin o Empleado):").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Combobox(panel_sim, textvariable=var_a_emp, values=sim_ops, state="readonly", width=36).grid(row=0, column=1, sticky="ew", padx=4, pady=4)

        ttk.Label(panel_sim, text="Sala / Puerta RFID:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        ttk.Combobox(panel_sim, textvariable=var_a_sala, values=sala_ops, state="readonly", width=36).grid(row=0, column=3, sticky="ew", padx=4, pady=4)

        ttk.Label(panel_sim, text="Fecha/Hora (AAAA-MM-DD HH:MM:SS):").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(panel_sim, textvariable=var_a_fh, width=22).grid(row=1, column=1, sticky="w", padx=4, pady=4)

        f_btns_sim = ttk.Frame(panel_sim)
        f_btns_sim.grid(row=1, column=2, columnspan=2, sticky="ew", padx=4, pady=4)
        panel_sim.columnconfigure(1, weight=1)
        panel_sim.columnconfigure(3, weight=1)

        lbl_resultado_acceso = tk.Label(
            sub_sim,
            text="DICTAMEN LECTOR RFID: Selecciona una persona (Admin RR.HH. o trabajador) y una sala y pulsa 'Probar Entrada'.",
            bg="#f1f5f9",
            fg="#334155",
            font=("Arial", 10, "bold"),
            padx=12,
            pady=10,
            relief="solid",
            bd=1,
            anchor="w",
        )
        lbl_resultado_acceso.pack(fill="x", pady=(0, 8))

        f_sim_log = ttk.LabelFrame(sub_sim, text=" Últimos Intentos de Puerta Registrados (v_usuario_mis_accesos) ", padding=6)
        f_sim_log.pack(fill="both", expand=True)
        tree_acc_sim = self._crear_treeview_con_scrolls(f_sim_log)

        # ---------------------------------------------------------------------
        # SUBPESTAÑA 5.3: REGISTRO DE ACCESOS (AUDITORÍA COMPLETA CON FILTROS)
        # ---------------------------------------------------------------------
        barra_reg = ttk.LabelFrame(sub_reg, text=" Filtros de Auditoría de Accesos (v_usuario_mis_accesos) ", padding=8)
        barra_reg.pack(fill="x", pady=(0, 8))

        var_reg_origen = tk.StringVar(value="Todos")
        var_reg_buscar = tk.StringVar(value="")
        origen_ops = ["Todos", "ACCESO_ADMIN", "ZONA_COMUN", "SEGUN_HORARIO", "EXCEPCION_AUTORIZADA", "FUERA_DE_HORARIO"]

        ttk.Label(barra_reg, text="Filtrar por Origen:").pack(side="left", padx=(0, 4))
        cb_reg_orig = ttk.Combobox(barra_reg, textvariable=var_reg_origen, values=origen_ops, state="readonly", width=24)
        cb_reg_orig.pack(side="left", padx=(0, 12))

        ttk.Label(barra_reg, text="Buscar (Empleado, Sala, Explicación...):").pack(side="left", padx=(0, 4))
        ent_reg_b = ttk.Entry(barra_reg, textvariable=var_reg_buscar, width=32)
        ent_reg_b.pack(side="left", padx=(0, 8))

        lbl_cnt_reg = ttk.Label(barra_reg, text="Accesos visibles: 0", font=("Arial", 9, "bold"), foreground="#334155")

        f_reg_t = ttk.LabelFrame(sub_reg, text=" Auditoría Completa de Entradas a Salas (Verde = CORRECTO / Rojo = INCORRECTO) ", padding=6)
        f_reg_t.pack(fill="both", expand=True)
        tree_acc = self._crear_treeview_con_scrolls(f_reg_t)

        estado_acc = {
            "id_exc": None,
            "df_acc": pd.DataFrame(),
            "df_exc": pd.DataFrame(),
        }

        def _seleccionar_combo_por_id(var_destino, opciones, id_val):
            pref = "{0} - ".format(str(id_val).strip())
            for op in opciones:
                if op.startswith(pref):
                    var_destino.set(op)
                    return

        def _seleccionar_sala_por_nombre(var_destino, sala_val):
            txt = str(sala_val or "").strip()
            for op in sala_ops:
                if txt and (txt == op or op.startswith(txt + " ") or txt in op):
                    var_destino.set(op)
                    return

        def _aplicar_filtro_registro(event=None):
            df_base = estado_acc["df_acc"]
            if df_base is None or df_base.empty:
                n = _poblar_treeview_desde_df(tree_acc, pd.DataFrame(), "")
                lbl_cnt_reg.config(text="Accesos visibles: {0}".format(n))
                return
            orig_sel = var_reg_origen.get().strip()
            if orig_sel and orig_sel != "Todos" and "origen" in df_base.columns:
                df_fil = df_base[df_base["origen"].astype(str) == orig_sel]
            else:
                df_fil = df_base
            n = _poblar_treeview_desde_df(tree_acc, df_fil, var_reg_buscar.get(), tag_col="estado_enum_horario")
            lbl_cnt_reg.config(text="Accesos visibles: {0}".format(n))

        def _aplicar_filtro_excepciones(event=None):
            df_ex = estado_acc["df_exc"]
            n_ex = _poblar_treeview_desde_df(tree_exc, df_ex, var_au_filtro.get())
            lbl_cnt_exc.config(text="Autorizaciones visibles: {0}".format(n_ex))

        def recargar_accesos(event=None):
            try:
                df_acc = self.gestor.auditar_accesos_salas()
                df_exc = self.gestor.listar_excepciones_autorizadas()
                estado_acc["df_acc"] = df_acc
                estado_acc["df_exc"] = df_exc
                _aplicar_filtro_registro()
                _aplicar_filtro_excepciones()
                _poblar_treeview_desde_df(tree_acc_sim, df_acc.head(80) if not df_acc.empty else df_acc, "", tag_col="estado_enum_horario")
            except Exception as exc:
                messagebox.showerror("Error en Accesos", str(exc))

        def seleccionar_exc_fila(event=None):
            sel = tree_exc.selection()
            if not sel:
                return
            vals = tree_exc.item(sel[0], "values")
            if not vals:
                return
            cols = list(tree_exc["columns"])
            if len(vals) != len(cols):
                return
            row_map = dict(zip(cols, vals))
            try:
                exc_id = int(row_map.get("id_excepcion"))
            except Exception:
                exc_id = None
            estado_acc["id_exc"] = exc_id
            var_au_id.set(str(exc_id) if exc_id is not None else "(Automático)")
            _seleccionar_combo_por_id(var_au_emp, emp_ops_aut, row_map.get("id_empleado", ""))
            _seleccionar_combo_por_id(var_au_jefe, jefe_ops, row_map.get("autorizado_por", ""))
            _seleccionar_sala_por_nombre(var_au_sala, row_map.get("sala_plano", ""))
            f_val = str(row_map.get("fecha_validez", "")).strip()
            if f_val and f_val not in ("None", "NULL", "NaT"):
                var_au_fecha.set(f_val[:10])
            var_au_exp.set(str(row_map.get("explicacion_guardada", "")))
            if exc_id is not None:
                lbl_aut_estado.config(
                    text="Editando autorización ID {0} (solo el ID está bloqueado; puedes cambiar empleado, sala, RR.HH./encargado, fecha y explicación).".format(exc_id),
                    foreground="#b45309",
                )

        def limpiar_autorizacion_gui():
            estado_acc["id_exc"] = None
            var_au_id.set("(Automático)")
            var_au_emp.set(emp_ops_aut[4] if len(emp_ops_aut) > 4 else default_emp_aut)
            if sala_ops:
                var_au_sala.set(sala_ops[9] if len(sala_ops) > 9 else sala_ops[0])
            if jefe_ops:
                var_au_jefe.set(jefe_ops[0])
            var_au_fecha.set("2026-10-05")
            var_au_exp.set("")
            lbl_aut_estado.config(
                text="Modo: Nueva autorización (RR.HH. seleccionado por defecto como autorizador).",
                foreground="#1e40af",
            )

        def guardar_autorizacion_gui():
            try:
                id_emp = int(var_au_emp.get().split(" - ")[0])
                id_z = int(var_au_sala.get().split(" - ")[0])
                id_jefe = int(var_au_jefe.get().split(" - ")[0])
                fch = var_au_fecha.get().strip()
                exp = var_au_exp.get().strip()
                self.gestor.autorizar_excepcion_sala(
                    id_emp, id_z, id_jefe, fch, exp,
                    registrar_paso_ahora=bool(var_au_paso.get()),
                    fecha_hora_paso="{0} 10:00:00".format(fch),
                )
                limpiar_autorizacion_gui()
                recargar_accesos()
                messagebox.showinfo(
                    "Autorización Guardada",
                    "Autorización y explicación guardadas permanentemente en excepcion_acceso.",
                )
            except Exception as exc:
                messagebox.showerror("Error al autorizar", str(exc))

        def guardar_edicion_exc_gui():
            if estado_acc["id_exc"] is None:
                messagebox.showwarning(
                    "Selecciona una autorización",
                    "Haz clic en una autorización de la tabla inferior para editar empleado, sala, autorizador (RR.HH./encargado), fecha o explicación.",
                )
                return
            exc_id = estado_acc["id_exc"]
            try:
                id_emp = int(var_au_emp.get().split(" - ")[0])
                id_z = int(var_au_sala.get().split(" - ")[0])
                id_jefe = int(var_au_jefe.get().split(" - ")[0])
                fch = var_au_fecha.get().strip()
                exp = var_au_exp.get().strip()
                self.gestor.actualizar_excepcion_sala(exc_id, id_emp, id_z, id_jefe, fch, exp)
                recargar_accesos()
                messagebox.showinfo(
                    "Autorización Actualizada",
                    "Autorización ID {0} actualizada mediante UPDATE en excepcion_acceso (ID mantenido intacto).".format(exc_id),
                )
            except Exception as exc:
                messagebox.showerror("Error al editar autorización", str(exc))

        def seleccionar_admin_sim_gui():
            if default_admin_sim:
                var_a_emp.set(default_admin_sim)

        def registrar_entrada_gui():
            try:
                id_emp = int(var_a_emp.get().split(" - ")[0])
                id_z = int(var_a_sala.get().split(" - ")[0])
                df_res = self.gestor.registrar_entrada_sala(id_emp, id_z, var_a_fh.get().strip() or None)
                recargar_accesos()
                if not df_res.empty:
                    fila = df_res.iloc[0]
                    enum_val = str(fila["enum_detectado"])
                    orig_val = str(fila["origen"])
                    nom_p = str(fila["empleado"])
                    sala_p = str(fila["sala_del_plano"])
                    exp_p = str(fila.get("explicacion_autorizacion", "") or "")
                    if enum_val == "CORRECTO":
                        bg_c, fg_c = "#dcfce7", "#166534"
                        if orig_val == "ACCESO_ADMIN":
                            txt_d = "ACCESO TOTAL CONCEDIDO (ADMIN): {0} -> {1} | Origen: ACCESO_ADMIN | Estado: CORRECTO. {2}".format(
                                nom_p, sala_p, exp_p
                            )
                        else:
                            txt_d = "ACCESO CONCEDIDO: {0} -> {1} | Origen: {2} | Estado: CORRECTO. {3}".format(
                                nom_p, sala_p, orig_val, exp_p
                            )
                    else:
                        bg_c, fg_c = "#fee2e2", "#991b1b"
                        txt_d = "ACCESO DENEGADO: {0} -> {1} | Origen: {2} | Estado: INCORRECTO (Sin turno ni autorización vigente).".format(
                            nom_p, sala_p, orig_val
                        )
                    lbl_resultado_acceso.config(text=txt_d, bg=bg_c, fg=fg_c)
            except Exception as exc:
                messagebox.showerror("Error al registrar entrada", str(exc))

        tk.Button(
            f_btns_aut, text="Autorizar y Guardar (INSERT)", command=guardar_autorizacion_gui,
            bg="#047857", fg="#ffffff", activebackground="#065f46", activeforeground="#ffffff",
            font=("Arial", 9, "bold"), relief="flat", padx=12, pady=5, cursor="hand2",
        ).pack(side="left", padx=(0, 6))
        tk.Button(
            f_btns_aut, text="Guardar Edición Completa (UPDATE)", command=guardar_edicion_exc_gui,
            bg="#1d4ed8", fg="#ffffff", activebackground="#1e40af", activeforeground="#ffffff",
            font=("Arial", 9, "bold"), relief="flat", padx=12, pady=5, cursor="hand2",
        ).pack(side="left", padx=(0, 6))
        ttk.Button(f_btns_aut, text="Limpiar para Nueva", command=limpiar_autorizacion_gui).pack(side="left", padx=(0, 6))
        ttk.Button(f_btns_aut, text="Refrescar Listado", command=recargar_accesos).pack(side="right")

        tk.Button(
            f_btns_sim, text="Probar Entrada (Lector RFID)", command=registrar_entrada_gui,
            bg="#0f766e", fg="#ffffff", activebackground="#115e59", activeforeground="#ffffff",
            font=("Arial", 9, "bold"), relief="flat", padx=14, pady=5, cursor="hand2",
        ).pack(side="left", padx=(0, 6))
        ttk.Button(f_btns_sim, text="Seleccionar Admin RR.HH. (Acceso Total)", command=seleccionar_admin_sim_gui).pack(side="left", padx=(0, 6))
        ttk.Button(f_btns_sim, text="Refrescar", command=recargar_accesos).pack(side="left")

        def regularizar_acceso_urgencia_gui():
            sel = tree_acc.selection()
            if not sel:
                messagebox.showwarning(
                    "Selecciona un acceso denegado",
                    "Haz clic primero en una fila en ROJO (FUERA_DE_HORARIO / INCORRECTO) de la tabla de auditoría.",
                )
                return
            vals = tree_acc.item(sel[0], "values")
            cols = list(tree_acc["columns"])
            if not vals or len(vals) != len(cols):
                return
            row_map = dict(zip(cols, vals))
            orig = str(row_map.get("origen", "")).strip()
            perm = str(row_map.get("permitido", "")).strip().upper()
            if perm == "SI" and orig != "FUERA_DE_HORARIO":
                messagebox.showinfo(
                    "Acceso ya autorizado",
                    "Este acceso ya figura como PERMITIDO ({0}). Selecciona un acceso en rojo (FUERA_DE_HORARIO) para regularizarlo por urgencia.".format(orig),
                )
                return
            estado_acc["id_exc"] = None
            var_au_id.set("(Automático)")
            _seleccionar_combo_por_id(var_au_emp, emp_ops_aut, row_map.get("id_empleado", ""))
            if row_map.get("id_zona") is not None and str(row_map.get("id_zona")).strip() != "":
                _seleccionar_combo_por_id(var_au_sala, sala_ops, row_map.get("id_zona", ""))
            else:
                _seleccionar_sala_por_nombre(var_au_sala, row_map.get("sala_plano", ""))
            if jefe_ops:
                var_au_jefe.set(jefe_ops[0])
            fh_txt = str(row_map.get("fecha_hora", "")).strip()
            if len(fh_txt) >= 10:
                var_au_fecha.set(fh_txt[:10])
            var_au_exp.set("URGENCIA JUSTIFICADA A POSTERIORI: ")
            var_au_paso.set(False)
            lbl_aut_estado.config(
                text="Modo REGULARIZACIÓN RETROACTIVA: completa el motivo de urgencia y pulsa 'Autorizar y Guardar (INSERT)' -> MySQL cambiará el acceso rojo a CORRECTO automáticamente.",
                foreground="#b45309",
            )
            nb_acc.select(sub_aut)

        tk.Button(
            barra_reg, text="Regularizar Acceso Denegado (Urgencia)", command=regularizar_acceso_urgencia_gui,
            bg="#d97706", fg="#ffffff", activebackground="#b45309", activeforeground="#ffffff",
            font=("Arial", 9, "bold"), relief="flat", padx=10, pady=4, cursor="hand2",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(barra_reg, text="Refrescar Auditoría", command=recargar_accesos).pack(side="left", padx=(0, 8))
        lbl_cnt_reg.pack(side="right")

        tree_exc.bind("<<TreeviewSelect>>", seleccionar_exc_fila)
        ent_f_exc.bind("<KeyRelease>", _aplicar_filtro_excepciones)
        cb_reg_orig.bind("<<ComboboxSelected>>", _aplicar_filtro_registro)
        ent_reg_b.bind("<KeyRelease>", _aplicar_filtro_registro)
        recargar_accesos()

    # -------------------------------------------------------------------------
    # PESTAÑA 6: FICHAJES Y RECÁLCULO DE SUELDO TOTAL POR HORAS FICHADAS
    # -------------------------------------------------------------------------
    def _construir_tab_fichajes_sueldo(self, tab):
        emps = self.gestor.obtener_empleados_lista()
        emp_ops = ["{0} - {1}".format(eid, nom) for eid, nom in emps]
        sucs = self.gestor.obtener_empresas_lista()
        suc_ops = ["{0} - {1}".format(sid, nom) for sid, nom in sucs]

        top_bar = ttk.Frame(tab)
        top_bar.pack(fill="x", pady=(0, 6))

        mes_ops_f = [m[1] for m in MESES_ES]
        var_f_suc = tk.StringVar(value=suc_ops[0] if suc_ops else "1")
        var_f_anio = tk.StringVar(value="2026")
        var_f_mes = tk.StringVar(value=mes_ops_f[9])

        ttk.Label(top_bar, text="Sucursal:").pack(side="left", padx=(0, 4))
        cb_f_suc = ttk.Combobox(top_bar, textvariable=var_f_suc, values=suc_ops, state="readonly", width=36)
        cb_f_suc.pack(side="left", padx=(0, 10))
        ttk.Label(top_bar, text="Año:").pack(side="left", padx=(0, 4))
        ttk.Entry(top_bar, textvariable=var_f_anio, width=6).pack(side="left", padx=(0, 8))
        ttk.Label(top_bar, text="Mes:").pack(side="left", padx=(0, 4))
        cb_f_mes = ttk.Combobox(top_bar, textvariable=var_f_mes, values=mes_ops_f, state="readonly", width=16)
        cb_f_mes.pack(side="left", padx=(0, 10))

        form_fich = ttk.LabelFrame(
            tab, text=" Registrar o Modificar Fichaje y Recalcular Sueldo Total por Horas ", padding=8
        )
        form_fich.pack(fill="x", pady=(0, 6))

        var_fi_id = tk.StringVar(value="")
        var_fi_emp = tk.StringVar(value=emp_ops[0] if emp_ops else "")
        var_fi_ent = tk.StringVar(value="2026-10-06 06:00:00")
        var_fi_sal = tk.StringVar(value="2026-10-06 14:30:00")

        ttk.Label(form_fich, text="ID Fichaje Día (vacío=auto):").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(form_fich, textvariable=var_fi_id, width=10, state="readonly").grid(row=0, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(form_fich, text="Empleado:").grid(row=0, column=2, sticky="w", padx=4, pady=3)
        ttk.Combobox(form_fich, textvariable=var_fi_emp, values=emp_ops, state="readonly", width=26).grid(row=0, column=3, sticky="ew", padx=4, pady=3)
        ttk.Label(form_fich, text="Entrada:").grid(row=1, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(form_fich, textvariable=var_fi_ent, width=20).grid(row=1, column=1, sticky="ew", padx=4, pady=3)
        ttk.Label(form_fich, text="Salida:").grid(row=1, column=2, sticky="w", padx=4, pady=3)
        ttk.Entry(form_fich, textvariable=var_fi_sal, width=20).grid(row=1, column=3, sticky="ew", padx=4, pady=3)
        form_fich.columnconfigure(3, weight=1)

        paned_f = tk.PanedWindow(tab, orient="vertical", sashwidth=6, bg="#cbd5e1")
        paned_f.pack(fill="both", expand=True)

        p_det = ttk.LabelFrame(paned_f, text=" Detalle de Fichajes (Horas Trabajadas, Minutos Extra y Pago por Jornada) ", padding=4)
        p_res = ttk.LabelFrame(paned_f, text=" Resumen Mensual de Sueldo Total Recalculado por Horas Fichadas ", padding=4)
        paned_f.add(p_det, height=230)
        paned_f.add(p_res, height=230)

        tree_fich = self._crear_treeview_con_scrolls(p_det)
        tree_res_s = self._crear_treeview_con_scrolls(p_res)

        def cargar_fichajes_y_sueldos():
            try:
                id_suc = int(var_f_suc.get().split(" - ")[0])
                anio_i = int(var_f_anio.get().strip())
                mes_i = int(var_f_mes.get().split(" - ")[0])
                df_d = self.gestor.obtener_fichajes_detallados(id_empresa=id_suc, anio=anio_i, mes=mes_i)
                df_r = self.gestor.resumen_sueldo_por_horas(id_suc, anio_i, mes_i)
                _poblar_treeview_desde_df(tree_fich, df_d)
                _poblar_treeview_desde_df(tree_res_s, df_r)
            except Exception as exc:
                messagebox.showerror("Error en Fichajes y Sueldo", str(exc))

        def sel_fichaje_fila(event=None):
            sel = tree_fich.selection()
            if not sel:
                return
            vals = tree_fich.item(sel[0], "values")
            if not vals:
                return
            cols = list(tree_fich["columns"])
            if len(vals) != len(cols):
                return
            row_map = dict(zip(cols, vals))
            var_fi_id.set(str(row_map.get("id_fichaje", "")))
            eid = str(row_map.get("id_empleado", ""))
            for op in emp_ops:
                if op.startswith(eid + " - "):
                    var_fi_emp.set(op)
                    break
            var_fi_ent.set(str(row_map.get("hora_entrada", "")))
            sal_v = str(row_map.get("hora_salida", ""))
            var_fi_sal.set("" if sal_v in ("NULL", "None") else sal_v)

        def recalcular_todo():
            try:
                id_suc = int(var_f_suc.get().split(" - ")[0])
                anio_i = int(var_f_anio.get().strip())
                mes_i = int(var_f_mes.get().split(" - ")[0])
                self.gestor.calcular_nominas_mes(id_suc, anio_i, mes_i)
                cargar_fichajes_y_sueldos()
                messagebox.showinfo("Sueldo Recalculado", "Sueldo total de la plantilla recalculado según todas las horas fichadas, plus +25% extra y bajas.")
            except Exception as exc:
                messagebox.showerror("Error al recalcular", str(exc))

        def guardar_fichaje_gui():
            try:
                id_suc = int(var_f_suc.get().split(" - ")[0])
                id_emp = int(var_fi_emp.get().split(" - ")[0])
                fid = var_fi_id.get().strip()
                self.gestor.registrar_fichaje_y_recalcular(
                    id_emp, id_suc, var_fi_ent.get(), var_fi_sal.get(),
                    id_fichaje=fid if fid.isdigit() else None,
                )
                cargar_fichajes_y_sueldos()
                messagebox.showinfo("Fichaje y Nómina Actualizados", "Fichaje guardado, horas extras calculadas y sueldo total recalculado.")
            except Exception as exc:
                messagebox.showerror("Error al guardar fichaje", str(exc))

        ttk.Button(top_bar, text="Actualizar Vista", command=cargar_fichajes_y_sueldos).pack(side="left", padx=(0, 6))
        ttk.Button(top_bar, text="Recalcular Sueldo Total por Horas Fichadas", command=recalcular_todo).pack(side="right")

        ttk.Button(form_fich, text="Nuevo (Limpiar ID)", command=lambda: var_fi_id.set("")).grid(row=0, column=4, padx=4, pady=3, sticky="ew")
        ttk.Button(form_fich, text="Guardar Fichaje y Recalcular Sueldo", command=guardar_fichaje_gui).grid(row=1, column=4, padx=4, pady=3, sticky="ew")

        cb_f_mes.bind("<<ComboboxSelected>>", lambda e: cargar_fichajes_y_sueldos())
        cb_f_suc.bind("<<ComboboxSelected>>", lambda e: cargar_fichajes_y_sueldos())
        tree_fich.bind("<<TreeviewSelect>>", sel_fichaje_fila)
        cargar_fichajes_y_sueldos()

    # -------------------------------------------------------------------------
    # PORTAL AISLADO PARA USUARIO / EMPLEADO (3 PESTAÑAS PRIVADAS SIN ACCESO ADMIN)
    # -------------------------------------------------------------------------
    def _construir_portal_usuario(self, notebook):
        eid = int(self.id_empleado_sesion if self.id_empleado_sesion is not None else 1)
        nombre_emp = self.nombre_empleado_sesion or ("Empleado " + str(eid))
        dni_emp = self.dni_empleado_sesion or "-"
        txt_badge_emp = "Trabajador conectado: {0} - {1} | DNI: {2}".format(eid, nombre_emp, dni_emp)

        mes_ops = [m[1] for m in MESES_ES]
        sala_ops = [
            "{0} - {1} [{2}]".format(z[0], z[2], "COMUN" if z[1] is None else "Depto " + str(z[1]))
            for z in SALAS_PLANO_FABRICA
        ]

        tab_hor = ttk.Frame(notebook, padding=8)
        tab_fich = ttk.Frame(notebook, padding=8)
        tab_ficha = ttk.Frame(notebook, padding=8)
        notebook.add(tab_hor, text=" 1. Mi Horario del Mes (Qué me toca cada día L-V) ")
        notebook.add(tab_fich, text=" 2. Mis Fichajes, Mi Sueldo y Control de Puertas ")
        notebook.add(tab_ficha, text=" 3. Mi Información Personal y Mi Matriz (9 Puestos) ")

        var_u_anio = tk.StringVar(value="2026")
        var_u_mes = tk.StringVar(value=mes_ops[9])
        emp_suc_actual = {"id": 1}
        estado_u_cache = {"df_h": pd.DataFrame(), "dia_sel": "2026-10-05"}

        # Variables Pestaña 2 (Resumen nómina/fichajes)
        var_u_suc_k = tk.StringVar(value="-")
        var_u_precio_k = tk.StringVar(value="-")
        var_u_horas = tk.StringVar(value="0.00 h")
        var_u_extra = tk.StringVar(value="0 min")
        var_u_sueldo = tk.StringVar(value="0.00 EUR")

        # Variables Pestaña 3 (Ficha personal y matriz 9 puestos)
        var_u_id = tk.StringVar(value=str(eid))
        var_u_dni = tk.StringVar(value=dni_emp)
        var_u_nom = tk.StringVar(value=nombre_emp)
        var_u_viv = tk.StringVar(value="-")
        var_u_alta = tk.StringVar(value="-")
        var_u_antig = tk.StringVar(value="-")
        var_u_suc = tk.StringVar(value="-")
        var_u_est_c = tk.StringVar(value="-")
        var_u_precio = tk.StringVar(value="-")
        var_u_poliv = tk.StringVar(value="Idoneidad individual: -")

        # ---------------------------------------------------------------------
        # PESTAÑA USUARIO 1: MI HORARIO DEL MES (CALENDARIO L-V + TABLA PRIVADA)
        # ---------------------------------------------------------------------
        barra_u1 = tk.Frame(tab_hor, bg="#eff6ff", bd=1, relief="solid", padx=10, pady=6)
        barra_u1.pack(fill="x", pady=(0, 6))
        tk.Label(barra_u1, text=txt_badge_emp, font=("Arial", 9, "bold"), bg="#eff6ff", fg="#1e3a8a").pack(side="left", padx=(0, 14))
        tk.Label(barra_u1, text="Año:", bg="#eff6ff", fg="#0f172a", font=("Arial", 9)).pack(side="left", padx=(0, 4))
        ttk.Entry(barra_u1, textvariable=var_u_anio, width=6).pack(side="left", padx=(0, 8))
        tk.Label(barra_u1, text="Mes:", bg="#eff6ff", fg="#0f172a", font=("Arial", 9)).pack(side="left", padx=(0, 4))
        cb_u_mes1 = ttk.Combobox(barra_u1, textvariable=var_u_mes, values=mes_ops, state="readonly", width=15)
        cb_u_mes1.pack(side="left", padx=(0, 8))
        btn_u_act1 = tk.Button(
            barra_u1, text="Actualizar Mi Portal", bg="#1d4ed8", fg="#ffffff",
            activebackground="#1e40af", activeforeground="#ffffff",
            font=("Arial", 8, "bold"), relief="flat", padx=10, pady=4, cursor="hand2",
        )
        btn_u_act1.pack(side="left", padx=(0, 10))
        lbl_u_mes_info = tk.Label(barra_u1, text="", font=("Arial", 9, "bold"), bg="#eff6ff", fg="#1e40af")
        lbl_u_mes_info.pack(side="right")

        leyenda_u = ttk.Frame(tab_hor)
        leyenda_u.pack(fill="x", pady=(0, 6))
        for txt_ley, bg_c, fg_c in [
            ("ASIGNADO (Mi turno normal)", "#dbeafe", "#1e40af"),
            ("RECOLOCADO (Cambio temporal)", "#fef3c7", "#92400e"),
            ("AUSENTE (Falta / Baja)", "#fee2e2", "#991b1b"),
            ("Sábado / Domingo (Descanso L-V)", "#e2e8f0", "#475569"),
        ]:
            tk.Label(
                leyenda_u, text="  " + txt_ley + "  ", bg=bg_c, fg=fg_c,
                font=("Arial", 8, "bold"), relief="solid", bd=1,
            ).pack(side="left", padx=(0, 8))

        paned_u1 = tk.PanedWindow(tab_hor, orient="horizontal", sashwidth=6, bg="#cbd5e1")
        paned_u1.pack(fill="both", expand=True)
        panel_u_cal = ttk.Frame(paned_u1, padding=4)
        panel_u_tbl = ttk.LabelFrame(paned_u1, text=" Qué me toca cada día del mes (Vista SQL: v_usuario_mi_horario) ", padding=6)
        paned_u1.add(panel_u_cal, width=650)
        paned_u1.add(panel_u_tbl, width=620)

        for col_idx, nom_dia in enumerate(DIAS_SEMANA_ES):
            tk.Label(
                panel_u_cal,
                text=nom_dia,
                bg="#1e3a8a" if col_idx < 5 else "#64748b",
                fg="#ffffff",
                font=("Arial", 9, "bold"),
                pady=4,
            ).grid(row=0, column=col_idx, sticky="nsew", padx=2, pady=(0, 4))
            panel_u_cal.columnconfigure(col_idx, weight=1)

        celdas_u_grid = []
        for fila_idx in range(1, 7):
            panel_u_cal.rowconfigure(fila_idx, weight=1)
            for col_idx in range(7):
                btn = tk.Button(
                    panel_u_cal, text="", font=("Arial", 8), justify="left", anchor="nw",
                    relief="groove", bd=2, bg="#f8fafc", fg="#0f172a", wraplength=86, cursor="hand2",
                )
                btn.grid(row=fila_idx, column=col_idx, sticky="nsew", padx=2, pady=2)
                celdas_u_grid.append(btn)

        lbl_u_dia_sel = tk.Label(
            panel_u_tbl,
            text="Pulsa un día del calendario para ver el detalle de tu puesto y turno.",
            font=("Arial", 9, "bold"),
            bg="#eff6ff",
            fg="#1e3a8a",
            padx=8,
            pady=6,
            relief="solid",
            bd=1,
            anchor="w",
            justify="left",
            wraplength=580,
        )
        lbl_u_dia_sel.pack(fill="x", pady=(0, 6))
        tree_u_hor = self._crear_treeview_con_scrolls(panel_u_tbl)

        # ---------------------------------------------------------------------
        # PESTAÑA USUARIO 2: MIS FICHAJES, MI SUELDO Y CONTROL DE PUERTAS
        # ---------------------------------------------------------------------
        barra_u2 = tk.Frame(tab_fich, bg="#eff6ff", bd=1, relief="solid", padx=10, pady=6)
        barra_u2.pack(fill="x", pady=(0, 6))
        tk.Label(barra_u2, text=txt_badge_emp, font=("Arial", 9, "bold"), bg="#eff6ff", fg="#1e3a8a").pack(side="left", padx=(0, 14))
        tk.Label(barra_u2, text="Año:", bg="#eff6ff", fg="#0f172a", font=("Arial", 9)).pack(side="left", padx=(0, 4))
        ttk.Entry(barra_u2, textvariable=var_u_anio, width=6).pack(side="left", padx=(0, 8))
        tk.Label(barra_u2, text="Mes:", bg="#eff6ff", fg="#0f172a", font=("Arial", 9)).pack(side="left", padx=(0, 4))
        cb_u_mes2 = ttk.Combobox(barra_u2, textvariable=var_u_mes, values=mes_ops, state="readonly", width=15)
        cb_u_mes2.pack(side="left", padx=(0, 8))
        btn_u_act2 = tk.Button(
            barra_u2, text="Actualizar Mis Fichajes y Accesos", bg="#1d4ed8", fg="#ffffff",
            activebackground="#1e40af", activeforeground="#ffffff",
            font=("Arial", 8, "bold"), relief="flat", padx=10, pady=4, cursor="hand2",
        )
        btn_u_act2.pack(side="left")

        panel_u_kpi = ttk.Frame(tab_fich)
        panel_u_kpi.pack(fill="x", pady=(0, 8))
        for col_k, (tit_k, var_k, bg_k, fg_k) in enumerate([
            ("SUCURSAL", var_u_suc_k, "#f8fafc", "#0f172a"),
            ("PRECIO / HORA", var_u_precio_k, "#eff6ff", "#1e40af"),
            ("HORAS FICHADAS (MES)", var_u_horas, "#eff6ff", "#1e40af"),
            ("MINUTOS EXTRA (+25%)", var_u_extra, "#fef3c7", "#92400e"),
            ("SUELDO TOTAL CALCULADO", var_u_sueldo, "#dcfce7", "#166534"),
        ]):
            card_k = tk.Frame(panel_u_kpi, bg=bg_k, bd=1, relief="solid", padx=10, pady=6)
            card_k.grid(row=0, column=col_k, sticky="nsew", padx=3)
            tk.Label(card_k, text=tit_k, bg=bg_k, fg="#475569", font=("Arial", 7, "bold"), anchor="w").pack(anchor="w")
            tk.Label(card_k, textvariable=var_k, bg=bg_k, fg=fg_k, font=("Arial", 10, "bold"), anchor="w").pack(anchor="w", pady=(2, 0))
            panel_u_kpi.columnconfigure(col_k, weight=1)

        form_u_fich = ttk.LabelFrame(
            tab_fich,
            text=" Terminal Personal (ID bloqueado a tu sesión: {0}) — Registrar Fichaje o Paso por Puerta ".format(eid),
            padding=8,
        )
        form_u_fich.pack(fill="x", pady=(0, 6))

        var_u_ent = tk.StringVar(value="2026-10-06 06:00:00")
        var_u_sal = tk.StringVar(value="2026-10-06 14:00:00")
        var_u_sala = tk.StringVar(value=sala_ops[4] if len(sala_ops) > 4 else (sala_ops[0] if sala_ops else ""))
        var_u_p_fh = tk.StringVar(value="2026-10-05 07:30:00")

        ttk.Label(form_u_fich, text="Entrada:").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(form_u_fich, textvariable=var_u_ent, width=21).grid(row=0, column=1, sticky="ew", padx=4, pady=3)
        ttk.Label(form_u_fich, text="Salida:").grid(row=0, column=2, sticky="w", padx=4, pady=3)
        ttk.Entry(form_u_fich, textvariable=var_u_sal, width=21).grid(row=0, column=3, sticky="ew", padx=4, pady=3)
        btn_u_fichar = tk.Button(
            form_u_fich, text="Fichar Entrada/Salida", bg="#047857", fg="#ffffff",
            activebackground="#065f46", activeforeground="#ffffff",
            font=("Arial", 8, "bold"), relief="flat", padx=10, pady=4, cursor="hand2",
        )
        btn_u_fichar.grid(row=0, column=4, sticky="ew", padx=6, pady=3)

        ttk.Label(form_u_fich, text="Sala puerta:").grid(row=1, column=0, sticky="w", padx=4, pady=3)
        ttk.Combobox(form_u_fich, textvariable=var_u_sala, values=sala_ops, state="readonly", width=32).grid(row=1, column=1, sticky="ew", padx=4, pady=3)
        ttk.Label(form_u_fich, text="Fecha/Hora:").grid(row=1, column=2, sticky="w", padx=4, pady=3)
        ttk.Entry(form_u_fich, textvariable=var_u_p_fh, width=21).grid(row=1, column=3, sticky="ew", padx=4, pady=3)
        btn_u_puerta = tk.Button(
            form_u_fich, text="Registrar Paso Puerta", bg="#0f766e", fg="#ffffff",
            activebackground="#115e59", activeforeground="#ffffff",
            font=("Arial", 8, "bold"), relief="flat", padx=10, pady=4, cursor="hand2",
        )
        btn_u_puerta.grid(row=1, column=4, sticky="ew", padx=6, pady=3)

        lbl_u_puerta = tk.Label(
            form_u_fich,
            text="Terminal autenticado exclusivamente para {0}. Los accesos y fichajes quedan registrados en tu historial SQL.".format(nombre_emp),
            font=("Arial", 9, "bold"),
            bg="#f1f5f9",
            fg="#334155",
            padx=8,
            pady=5,
            relief="solid",
            bd=1,
            anchor="w",
        )
        lbl_u_puerta.grid(row=2, column=0, columnspan=5, sticky="ew", padx=4, pady=(6, 0))
        form_u_fich.columnconfigure(1, weight=1)
        form_u_fich.columnconfigure(3, weight=1)

        nb_u2 = ttk.Notebook(tab_fich)
        nb_u2.pack(fill="both", expand=True)
        sub_u_fich = ttk.Frame(nb_u2, padding=4)
        sub_u_acc = ttk.Frame(nb_u2, padding=4)
        nb_u2.add(sub_u_fich, text=" Mis Fichajes y Desglose de Sueldo (v_usuario_mis_fichajes) ")
        nb_u2.add(sub_u_acc, text=" Mis Accesos a Salas y Puertas (v_usuario_mis_accesos) ")

        tree_u_fich = self._crear_treeview_con_scrolls(sub_u_fich)
        tree_u_acc = self._crear_treeview_con_scrolls(sub_u_acc)

        # ---------------------------------------------------------------------
        # PESTAÑA USUARIO 3: MI INFORMACIÓN PERSONAL Y MI MATRIZ (9 PUESTOS)
        # ---------------------------------------------------------------------
        barra_u3 = tk.Frame(tab_ficha, bg="#f8fafc", bd=1, relief="solid", padx=10, pady=6)
        barra_u3.pack(fill="x", pady=(0, 8))
        tk.Label(
            barra_u3,
            text="Vista personal de solo lectura (v_usuario_mi_ficha + v_matriz_puestos_plano). Para modificar domicilio o contrato contacta con RR.HH.",
            font=("Arial", 9, "italic"),
            bg="#f8fafc",
            fg="#334155",
        ).pack(side="left")
        btn_u_act3 = tk.Button(
            barra_u3, text="Recargar Mi Ficha", bg="#1d4ed8", fg="#ffffff",
            activebackground="#1e40af", activeforeground="#ffffff",
            font=("Arial", 8, "bold"), relief="flat", padx=10, pady=4, cursor="hand2",
        )
        btn_u_act3.pack(side="right")

        panel_info_u = ttk.LabelFrame(tab_ficha, text=" Mi Información Personal y Situación Contractual ", padding=12)
        panel_info_u.pack(fill="x", pady=(0, 10))

        campos_u = [
            (0, 0, "ID Trabajador:", var_u_id),
            (0, 2, "DNI:", var_u_dni),
            (0, 4, "Nombre Completo:", var_u_nom),
            (1, 0, "Vivienda / Domicilio:", var_u_viv),
            (1, 4, "Estado Contrato:", var_u_est_c),
            (2, 0, "Sucursal Actual:", var_u_suc),
            (2, 2, "Fecha Alta Grupo:", var_u_alta),
            (2, 4, "Antigüedad (Años):", var_u_antig),
            (3, 0, "Precio / Hora Actual:", var_u_precio),
        ]
        lbl_u_est_badge = None
        for r_i, c_i, tit_c, var_c in campos_u:
            ttk.Label(panel_info_u, text=tit_c, font=("Arial", 9, "bold")).grid(row=r_i, column=c_i, sticky="w", padx=(0, 6), pady=4)
            span_c = 3 if (r_i == 1 and c_i == 0) else 1
            if r_i == 1 and c_i == 4:
                lbl_u_est_badge = tk.Label(
                    panel_info_u, textvariable=var_c, font=("Arial", 9, "bold"),
                    bg="#dcfce7", fg="#166534", padx=8, pady=2, relief="solid", bd=1,
                )
                lbl_u_est_badge.grid(row=r_i, column=c_i + 1, sticky="w", padx=(0, 18), pady=4)
            else:
                ttk.Label(panel_info_u, textvariable=var_c, font=("Arial", 10), foreground="#1e3a8a").grid(
                    row=r_i, column=c_i + 1, columnspan=span_c, sticky="w", padx=(0, 18), pady=4
                )
        for col_w in (1, 3, 5):
            panel_info_u.columnconfigure(col_w, weight=1)

        panel_mat_u = ttk.LabelFrame(tab_ficha, text=" Mi Matriz de Habilitación e Idoneidad en los 9 Puestos ", padding=12)
        panel_mat_u.pack(fill="both", expand=True)

        ttk.Label(panel_mat_u, textvariable=var_u_poliv, font=("Arial", 10, "bold"), foreground="#1e40af").pack(anchor="w", pady=(0, 8))
        frame_grid_9 = ttk.Frame(panel_mat_u)
        frame_grid_9.pack(fill="both", expand=True)

        # ---------------------------------------------------------------------
        # FUNCIONES INTERNAS DEL PORTAL USUARIO (SIEMPRE FILTRADAS POR eid)
        # ---------------------------------------------------------------------
        def seleccionar_dia_u(fecha_str):
            estado_u_cache["dia_sel"] = fecha_str
            dt_obj = datetime.strptime(fecha_str, "%Y-%m-%d")
            nom_dia = DIAS_SEMANA_LARGO[dt_obj.weekday()]
            if dt_obj.weekday() >= 5:
                lbl_u_dia_sel.config(
                    text="Día {0} ({1}): FIN DE SEMANA — Descanso obligatorio (solo L-V).".format(fecha_str, nom_dia),
                    bg="#e2e8f0", fg="#475569",
                )
                return
            df_h = estado_u_cache["df_h"]
            if df_h is not None and not df_h.empty:
                sub = df_h[df_h["fecha"].astype(str) == fecha_str]
                if not sub.empty:
                    r = sub.iloc[0]
                    hi = _formatear_celda_tabla(r.get("hora_inicio", ""))
                    hf = _formatear_celda_tabla(r.get("hora_fin", ""))
                    est_d = str(r.get("estado", "ASIGNADO"))
                    if est_d == "RECOLOCADO":
                        bg_d, fg_d = "#fef3c7", "#92400e"
                    elif est_d == "AUSENTE":
                        bg_d, fg_d = "#fee2e2", "#991b1b"
                    else:
                        bg_d, fg_d = "#dbeafe", "#1e3a8a"
                    lbl_u_dia_sel.config(
                        text="Día {0} ({1}) -> Sección: {2} | Turno: {3} ({4} a {5}) | Estado: {6}".format(
                            fecha_str, nom_dia, r.get("seccion_asignada_actual", "-"),
                            r.get("nombre_turno", "-"), hi, hf, est_d,
                        ),
                        bg=bg_d, fg=fg_d,
                    )
                    return
            lbl_u_dia_sel.config(
                text="Día {0} ({1}): Sin turno asignado todavía para esta fecha.".format(fecha_str, nom_dia),
                bg="#f8fafc", fg="#475569",
            )

        def pintar_calendario_u(anio_i, mes_i, df_h):
            num_dias = calendar.monthrange(anio_i, mes_i)[1]
            lbl_u_mes_info.config(text="{0} días en el mes (solo L-V)".format(num_dias))
            primer_dia_semana, _ = calendar.monthrange(anio_i, mes_i)
            por_fecha = {}
            if df_h is not None and not df_h.empty:
                for _, fila in df_h.iterrows():
                    por_fecha[str(fila["fecha"])[:10]] = fila

            for idx_celda, btn in enumerate(celdas_u_grid):
                dia_num = idx_celda - primer_dia_semana + 1
                if dia_num < 1 or dia_num > num_dias:
                    btn.config(text="", state="disabled", bg="#f1f5f9", relief="flat", command=lambda: None)
                    continue
                fecha_celda = "{0:04d}-{1:02d}-{2:02d}".format(anio_i, mes_i, dia_num)
                if datetime(anio_i, mes_i, dia_num).weekday() >= 5:
                    btn.config(
                        text="{0:02d}\nFIN DE SEMANA\nDescanso".format(dia_num),
                        state="normal",
                        bg="#e2e8f0",
                        fg="#475569",
                        relief="solid" if fecha_celda == estado_u_cache["dia_sel"] else "groove",
                        command=lambda f=fecha_celda: (seleccionar_dia_u(f), pintar_calendario_u(anio_i, mes_i, estado_u_cache["df_h"])),
                    )
                    continue
                if fecha_celda in por_fecha:
                    fila = por_fecha[fecha_celda]
                    sec_larga = str(fila.get("seccion_asignada_actual", ""))
                    sec_corta = SECCIONES_CORTO.get(sec_larga, sec_larga[:11])
                    tur_nom = str(fila.get("nombre_turno", ""))
                    est_nom = str(fila.get("estado", "ASIGNADO"))
                    texto_c = "{0:02d} [{1}]\n{2}\n{3}".format(dia_num, est_nom[:4], sec_corta, tur_nom)
                    if est_nom == "RECOLOCADO":
                        bg_c, fg_c = "#fef3c7", "#92400e"
                    elif est_nom == "AUSENTE":
                        bg_c, fg_c = "#fee2e2", "#991b1b"
                    else:
                        bg_c, fg_c = "#dbeafe", "#1e40af"
                else:
                    texto_c = "{0:02d}\nSin asignar".format(dia_num)
                    bg_c, fg_c = "#f8fafc", "#64748b"

                btn.config(
                    text=texto_c,
                    state="normal",
                    bg=bg_c,
                    fg=fg_c,
                    relief="solid" if fecha_celda == estado_u_cache["dia_sel"] else "groove",
                    command=lambda f=fecha_celda: (seleccionar_dia_u(f), pintar_calendario_u(anio_i, mes_i, estado_u_cache["df_h"])),
                )

        def cargar_portal_usuario(event=None):
            try:
                anio_i = int(var_u_anio.get().strip())
                mes_i = int(var_u_mes.get().split(" - ")[0])
                num_dias = calendar.monthrange(anio_i, mes_i)[1]
                f_ini = "{0:04d}-{1:02d}-01".format(anio_i, mes_i)
                f_fin = "{0:04d}-{1:02d}-{2:02d}".format(anio_i, mes_i, num_dias)

                # 1. Ficha personal del trabajador autenticado (eid fijo)
                df_e = self.gestor.obtener_ficha_usuario_individual(eid)
                rol_u_actual = "USUARIO"
                if not df_e.empty:
                    fe = df_e.iloc[0]
                    emp_suc_actual["id"] = int(fe.get("id_empresa", 1) or 1)
                    rol_u_actual = str(fe.get("rol_app", "USUARIO")).upper()
                    precio_txt = "{0:.2f} EUR/h".format(float(fe.get("precio_hora", 13.0)))
                    var_u_id.set(str(fe.get("id_empleado", eid)))
                    var_u_dni.set(str(fe.get("dni", dni_emp)))
                    var_u_nom.set(str(fe.get("nombre_completo", nombre_emp)))
                    var_u_viv.set(str(fe.get("vivienda", "-")))
                    var_u_alta.set(str(fe.get("fecha_registro", "-"))[:10])
                    antig_val = fe.get("años_antiguedad", fe.get("anios_antiguedad", ""))
                    var_u_antig.set("{0} años".format(antig_val) if str(antig_val).strip() != "" else "-")
                    var_u_suc.set(str(fe.get("sucursal", "-")))
                    var_u_suc_k.set(str(fe.get("sucursal", "-")))
                    est_c_str = str(fe.get("estado_contrato", "-"))
                    var_u_est_c.set(est_c_str)
                    if lbl_u_est_badge is not None:
                        if est_c_str == "ACTIVO":
                            lbl_u_est_badge.config(bg="#dcfce7", fg="#166534")
                        else:
                            lbl_u_est_badge.config(bg="#fee2e2", fg="#991b1b")
                    var_u_precio.set(precio_txt)
                    var_u_precio_k.set(precio_txt)

                # 2. Matriz 9 puestos (solo fila de eid)
                for h_w in frame_grid_9.winfo_children():
                    h_w.destroy()
                df_m = self.gestor.obtener_matriz_puestos_plano()
                sub_m = df_m[df_m["id_empleado"] == eid] if not df_m.empty else pd.DataFrame()
                if not sub_m.empty:
                    fm = sub_m.iloc[0]
                    tot_si = int(fm.get("TOTAL_SECCIONES_SI", 0))
                    poliv = float(fm.get("POLIVALENCIA_%", 0.0))
                    var_u_poliv.set("Habilitado en {0} de 9 puestos de fábrica (Polivalencia personal: {1:.2f} %)".format(tot_si, poliv))
                    for idx_s in range(1, 10):
                        sec_larga = SECCIONES_9_PLANO[idx_s][0]
                        sn = str(fm.get(sec_larga, "NO"))
                        es_si = (sn == "SI")
                        r_g = (idx_s - 1) // 3
                        c_g = (idx_s - 1) % 3
                        tk.Label(
                            frame_grid_9,
                            text="{0}. {1}\nEstado: {2}".format(
                                idx_s, sec_larga, "SI — AUTORIZADO" if es_si else "NO — RESTRINGIDO"
                            ),
                            bg="#dcfce7" if es_si else "#fee2e2",
                            fg="#166534" if es_si else "#991b1b",
                            font=("Arial", 10, "bold"),
                            padx=12, pady=12, relief="solid", bd=1, justify="center",
                        ).grid(row=r_g, column=c_g, sticky="nsew", padx=6, pady=6)
                        frame_grid_9.columnconfigure(c_g, weight=1)
                        frame_grid_9.rowconfigure(r_g, weight=1)
                else:
                    if rol_u_actual == "ADMIN":
                        var_u_poliv.set("Perfil Administrador RR.HH. / Dirección — Acceso Total (ACCESO_ADMIN)")
                        msg_m = (
                            "Tu cuenta dispone de rol ADMIN (Sede Corporativa).\n"
                            "No participas en la rotación operativa de las 9 líneas de fábrica, "
                            "pero el trigger MySQL 'trg_validar_acceso_zona' te concede ACCESO TOTAL (ACCESO_ADMIN -> CORRECTO) "
                            "en todas las salas y puertas del plano."
                        )
                        bg_m, fg_m = "#dbeafe", "#1e3a8a"
                    else:
                        var_u_poliv.set("Sin matriz activa en la Fábrica Principal (Sucursal 1)")
                        msg_m = "Actualmente no figuras en la matriz operativa de Sucursal 1 (revisa tu sucursal activa o estado de contrato con RR.HH.)."
                        bg_m, fg_m = "#f1f5f9", "#475569"
                    tk.Label(
                        frame_grid_9, text=msg_m, bg=bg_m, fg=fg_m,
                        font=("Arial", 10, "bold"), padx=18, pady=24, relief="solid", bd=1,
                        justify="center", wraplength=760,
                    ).pack(fill="both", expand=True, padx=10, pady=10)

                # 3. Horario individual L-V y calendario
                df_h = self.gestor.obtener_horario_usuario_individual(eid, fecha_inicio=f_ini, fecha_fin=f_fin)
                estado_u_cache["df_h"] = df_h if df_h is not None else pd.DataFrame()
                if df_h is not None and not df_h.empty:
                    cols_h = [
                        "fecha", "seccion_asignada_actual", "nombre_turno",
                        "hora_inicio", "hora_fin", "estado", "seccion_anterior_recolocacion",
                    ]
                    df_h_ver = df_h[[c for c in cols_h if c in df_h.columns]].sort_values(by="fecha", ascending=True)
                    _poblar_treeview_desde_df(tree_u_hor, df_h_ver, tag_col="estado")
                else:
                    _poblar_treeview_desde_df(tree_u_hor, pd.DataFrame(columns=[
                        "fecha", "seccion_asignada_actual", "nombre_turno", "hora_inicio", "hora_fin", "estado"
                    ]))
                pintar_calendario_u(anio_i, mes_i, estado_u_cache["df_h"])
                if not estado_u_cache["dia_sel"].startswith("{0:04d}-{1:02d}".format(anio_i, mes_i)):
                    estado_u_cache["dia_sel"] = f_ini
                seleccionar_dia_u(estado_u_cache["dia_sel"])

                # 4. Fichajes y cálculo sueldo del trabajador en el mes
                df_f = self.gestor.obtener_fichajes_usuario_individual(eid, anio=anio_i, mes=mes_i)
                if df_f is not None and not df_f.empty:
                    cols_f = [
                        "id_fichaje", "sucursal", "hora_entrada", "hora_salida",
                        "horas_fichadas", "minutos_extra", "precio_hora",
                        "sueldo_horas_eur", "plus_extra_25_eur", "total_fichaje_eur",
                    ]
                    var_u_horas.set("{0:.2f} h".format(float(df_f["horas_fichadas"].fillna(0.0).astype(float).sum())))
                    var_u_extra.set("{0} min".format(int(df_f["minutos_extra"].fillna(0).astype(int).sum())))
                    var_u_sueldo.set("{0:.2f} EUR".format(float(df_f["total_fichaje_eur"].fillna(0.0).astype(float).sum())))
                    _poblar_treeview_desde_df(tree_u_fich, df_f[[c for c in cols_f if c in df_f.columns]])
                else:
                    var_u_horas.set("0.00 h")
                    var_u_extra.set("0 min")
                    var_u_sueldo.set("0.00 EUR")
                    _poblar_treeview_desde_df(tree_u_fich, pd.DataFrame(columns=[
                        "id_fichaje", "sucursal", "hora_entrada", "hora_salida",
                        "horas_fichadas", "minutos_extra", "precio_hora", "sueldo_horas_eur",
                        "plus_extra_25_eur", "total_fichaje_eur",
                    ]))

                # 5. Accesos a salas del trabajador
                df_acc = self.gestor.obtener_accesos_usuario_individual(eid)
                if df_acc is not None and not df_acc.empty:
                    cols_a = [
                        "id_acceso", "fecha_hora", "sala_plano", "seccion_requerida",
                        "estado_enum_horario", "permitido", "origen", "autorizado_por_jefe", "explicacion_autorizacion",
                    ]
                    _poblar_treeview_desde_df(tree_u_acc, df_acc[[c for c in cols_a if c in df_acc.columns]], tag_col="estado_enum_horario")
                else:
                    _poblar_treeview_desde_df(tree_u_acc, pd.DataFrame(columns=[
                        "id_acceso", "fecha_hora", "sala_plano", "seccion_requerida",
                        "estado_enum_horario", "permitido", "origen", "autorizado_por_jefe", "explicacion_autorizacion",
                    ]))
            except Exception as exc:
                messagebox.showerror("Error en Portal de Usuario", str(exc))

        def fichar_desde_usuario():
            try:
                self.gestor.registrar_fichaje_y_recalcular(
                    eid, emp_suc_actual["id"], var_u_ent.get(), var_u_sal.get()
                )
                cargar_portal_usuario()
                lbl_u_puerta.config(
                    text="FICHAJE GUARDADO EN MYSQL: Horas, minutos extra (+25%) y sueldo mensual recalculados automáticamente.",
                    bg="#dcfce7", fg="#166534",
                )
            except Exception as exc:
                messagebox.showerror("Error al fichar", str(exc))

        def probar_puerta_desde_usuario():
            try:
                id_z = int(var_u_sala.get().split(" - ")[0])
                df_r = self.gestor.registrar_entrada_sala(eid, id_z, var_u_p_fh.get().strip() or None)
                cargar_portal_usuario()
                if not df_r.empty:
                    fila = df_r.iloc[0]
                    est_e = str(fila["enum_detectado"])
                    if est_e == "CORRECTO":
                        bg_p, fg_p = "#dcfce7", "#166534"
                    else:
                        bg_p, fg_p = "#fee2e2", "#991b1b"
                    lbl_u_puerta.config(
                        text="LECTOR RFID MYSQL -> {0}  |  Origen: {1}  |  Permitido: {2}".format(
                            est_e, fila["origen"], fila["permitido"]
                        ),
                        bg=bg_p, fg=fg_p,
                    )
            except Exception as exc:
                messagebox.showerror("Error en control de puertas", str(exc))

        btn_u_act1.config(command=cargar_portal_usuario)
        btn_u_act2.config(command=cargar_portal_usuario)
        btn_u_act3.config(command=cargar_portal_usuario)
        btn_u_fichar.config(command=fichar_desde_usuario)
        btn_u_puerta.config(command=probar_puerta_desde_usuario)
        cb_u_mes1.bind("<<ComboboxSelected>>", cargar_portal_usuario)
        cb_u_mes2.bind("<<ComboboxSelected>>", cargar_portal_usuario)

        cargar_portal_usuario()

    # -------------------------------------------------------------------------
    # PESTAÑA 7: EDITOR VISUAL DE DATOS SQL (ID INEDITABLE) + CONSOLA SQL LIBRE
    # -------------------------------------------------------------------------
    def _construir_tab_explorador_y_sql(self, tab):
        nb_sub = ttk.Notebook(tab)
        nb_sub.pack(fill="both", expand=True)
        sub_expl = ttk.Frame(nb_sub, padding=8)
        sub_cons = ttk.Frame(nb_sub, padding=8)
        nb_sub.add(sub_expl, text=" Editor Visual de Tablas SQL (ID Ineditable) ")
        nb_sub.add(sub_cons, text=" Consola SQL Libre (MySQL) ")

        # --- Subpestaña 1: Editor Visual SQL ---
        barra_top = tk.Frame(sub_expl, bg="#f8fafc", bd=1, relief="solid", padx=8, pady=6)
        barra_top.pack(fill="x", pady=(0, 6))

        df_objs_init = self.gestor.listar_tablas_y_vistas()
        nombres_todos = df_objs_init["nombre"].tolist() if not df_objs_init.empty else []

        ttk.Label(barra_top, text="Filtrar por tipo:", font=("Arial", 9, "bold")).pack(side="left", padx=(0, 4))
        var_tipo_obj = tk.StringVar(value="Todas (Tablas + Vistas)")
        combo_tipo_obj = ttk.Combobox(
            barra_top,
            textvariable=var_tipo_obj,
            values=["Todas (Tablas + Vistas)", "Solo Tablas Base (17)", "Solo Vistas SQL (12)"],
            state="readonly",
            width=22,
        )
        combo_tipo_obj.pack(side="left", padx=(0, 10))

        ttk.Label(barra_top, text="Tabla / Vista:", font=("Arial", 9, "bold")).pack(side="left", padx=(0, 4))
        self.var_tabla_sel = tk.StringVar(value=nombres_todos[0] if nombres_todos else "")
        combo_tab = ttk.Combobox(barra_top, textvariable=self.var_tabla_sel, values=nombres_todos, state="readonly", width=26)
        combo_tab.pack(side="left", padx=(0, 8))

        lbl_badge_tipo = tk.Label(
            barra_top, text=" TABLA BASE ", bg="#dbeafe", fg="#1e40af",
            font=("Arial", 8, "bold"), padx=6, pady=2, relief="solid", bd=1,
        )
        lbl_badge_tipo.pack(side="left", padx=(0, 6))

        lbl_badge_pk = tk.Label(
            barra_top, text=" ID / PK BLOQUEADO ", bg="#fef3c7", fg="#92400e",
            font=("Arial", 8, "bold"), padx=6, pady=2, relief="solid", bd=1,
        )
        lbl_badge_pk.pack(side="left", padx=(0, 10))

        self.lbl_count_expl = ttk.Label(barra_top, text="Filas: 0", font=("Arial", 9, "bold"), foreground="#0f172a")

        barra_busq = ttk.Frame(sub_expl)
        barra_busq.pack(fill="x", pady=(0, 6))
        ttk.Label(barra_busq, text="Buscar en registros:", font=("Arial", 9)).pack(side="left", padx=(0, 6))
        self.var_filtro_expl = tk.StringVar()
        ent_filtro = ttk.Entry(barra_busq, textvariable=self.var_filtro_expl, width=28)
        ent_filtro.pack(side="left", padx=(0, 10))
        ttk.Label(
            barra_busq,
            text="Clic en una fila -> carga la ficha visual derecha (ID ineditable)  |  Doble clic en celda editable -> cambio rápido",
            font=("Arial", 8, "italic"),
            foreground="#1e40af",
        ).pack(side="left")

        paned = tk.PanedWindow(sub_expl, orient="horizontal", sashwidth=6, bg="#cbd5e1")
        paned.pack(fill="both", expand=True)

        panel_tabla = ttk.LabelFrame(paned, text=" Registros en Base de Datos (Doble clic para editar celda) ", padding=6)
        panel_ficha_ext = ttk.LabelFrame(
            paned, text=" Ficha Visual del Registro (Identificador PK Ineditable) ", padding=8
        )
        paned.add(panel_tabla, width=730)
        paned.add(panel_ficha_ext, width=510)

        tree_expl = self._crear_treeview_con_scrolls(panel_tabla)

        lbl_modo_ficha = tk.Label(
            panel_ficha_ext,
            text="Selecciona una fila de la tabla para editar o pulsa 'Limpiar Ficha (Nuevo)'.",
            bg="#fffbeb",
            fg="#92400e",
            font=("Arial", 9, "bold"),
            padx=8,
            pady=6,
            relief="solid",
            bd=1,
            anchor="w",
            justify="left",
            wraplength=460,
        )
        lbl_modo_ficha.pack(fill="x", pady=(0, 8))

        frame_canvas = ttk.Frame(panel_ficha_ext)
        frame_canvas.pack(fill="both", expand=True)

        canvas_ficha = tk.Canvas(frame_canvas, highlightthickness=0, bg="#ffffff")
        scroll_ficha = ttk.Scrollbar(frame_canvas, orient="vertical", command=canvas_ficha.yview)
        frame_campos = tk.Frame(canvas_ficha, bg="#ffffff", padx=6, pady=6)
        win_ficha = canvas_ficha.create_window((0, 0), window=frame_campos, anchor="nw")
        canvas_ficha.configure(yscrollcommand=scroll_ficha.set)
        canvas_ficha.pack(side="left", fill="both", expand=True)
        scroll_ficha.pack(side="right", fill="y")

        frame_campos.bind("<Configure>", lambda e=None: canvas_ficha.configure(scrollregion=canvas_ficha.bbox("all")))
        canvas_ficha.bind("<Configure>", lambda e: canvas_ficha.itemconfig(win_ficha, width=e.width))

        barra_acc_ficha = ttk.Frame(panel_ficha_ext)
        barra_acc_ficha.pack(fill="x", pady=(8, 0))

        barra_sql_live = tk.Frame(sub_expl, bg="#0f172a", padx=10, pady=6)
        barra_sql_live.pack(fill="x", pady=(6, 0))
        tk.Label(
            barra_sql_live, text="SQL EJECUTADO:", bg="#0f172a", fg="#94a3b8",
            font=("Consolas", 8, "bold"),
        ).pack(side="left", padx=(0, 8))
        var_sql_live = tk.StringVar(value="-- Selecciona una tabla o vista SQL --")
        tk.Entry(
            barra_sql_live,
            textvariable=var_sql_live,
            font=("Consolas", 9, "bold"),
            bg="#0f172a",
            fg="#38bdf8",
            readonlybackground="#0f172a",
            disabledbackground="#0f172a",
            relief="flat",
            state="readonly",
        ).pack(side="left", fill="x", expand=True)

        estado_ficha = {
            "vars": {},
            "widgets": {},
            "info_cols": {},
            "original_vals": {},
            "auto_pk": {},
            "es_vista": False,
        }

        def _filtrar_lista_objetos(event=None):
            df_all = self.gestor.listar_tablas_y_vistas()
            if df_all.empty:
                combo_tab["values"] = []
                return
            sel_t = var_tipo_obj.get()
            if "Tablas Base" in sel_t:
                df_f = df_all[~df_all["tipo"].astype(str).str.upper().str.contains("VIEW")]
            elif "Vistas SQL" in sel_t:
                df_f = df_all[df_all["tipo"].astype(str).str.upper().str.contains("VIEW")]
            else:
                df_f = df_all
            nuevos = df_f["nombre"].tolist()
            combo_tipo_obj["values"] = [
                "Todas (Tablas + Vistas)",
                "Solo Tablas Base ({0})".format(int((~df_all["tipo"].astype(str).str.upper().str.contains("VIEW")).sum())),
                "Solo Vistas SQL ({0})".format(int((df_all["tipo"].astype(str).str.upper().str.contains("VIEW")).sum())),
            ]
            combo_tab["values"] = nuevos
            if nuevos and self.var_tabla_sel.get() not in nuevos:
                self.var_tabla_sel.set(nuevos[0])
                recargar_tabla()

        def _ajustar_bloqueo_pk(bloquear_pk, modo_nuevo=False):
            pks_set = set(self.pk_cols_explorador)
            for col_c, wid in estado_ficha["widgets"].items():
                if estado_ficha["es_vista"]:
                    wid.config(state="disabled")
                    continue
                if col_c in pks_set:
                    if bloquear_pk or estado_ficha["auto_pk"].get(col_c, False):
                        wid.config(state="disabled")
                        if modo_nuevo and estado_ficha["auto_pk"].get(col_c, False):
                            estado_ficha["vars"][col_c].set("(Auto SQL)")
                    else:
                        if isinstance(wid, ttk.Combobox):
                            wid.config(state="readonly")
                        else:
                            wid.config(state="normal")
                else:
                    wid.config(state="normal")

        def _reconstruir_ficha(df_cols, pks):
            for hijo in frame_campos.winfo_children():
                hijo.destroy()
            estado_ficha["vars"] = {}
            estado_ficha["widgets"] = {}
            estado_ficha["info_cols"] = {}
            estado_ficha["original_vals"] = {}
            estado_ficha["auto_pk"] = {}

            pks_set = set(pks)
            for idx, row in df_cols.iterrows():
                campo = str(row["Field"])
                tipo_c = str(row["Type"])
                extra_c = str(row["Extra"])
                es_pk = campo in pks_set
                es_auto = ("auto_increment" in extra_c.lower())
                estado_ficha["info_cols"][campo] = row
                estado_ficha["auto_pk"][campo] = es_auto

                if es_pk:
                    pill_txt, pill_bg, pill_fg = ("PK AUTO" if es_auto else "PK ID"), "#fee2e2", "#991b1b"
                elif "enum(" in tipo_c.lower():
                    pill_txt, pill_bg, pill_fg = "ENUM", "#fef3c7", "#92400e"
                elif "tinyint(1)" in tipo_c.lower() or campo in ("activo", "bloqueado", "permitido", "puede_trabajar", "recolocado"):
                    pill_txt, pill_bg, pill_fg = "BOOL", "#e0e7ff", "#3730a3"
                elif str(row["Null"]).upper() == "YES":
                    pill_txt, pill_bg, pill_fg = "NULL", "#f1f5f9", "#475569"
                else:
                    pill_txt, pill_bg, pill_fg = "REQ", "#dcfce7", "#166534"

                tk.Label(
                    frame_campos, text=pill_txt, bg=pill_bg, fg=pill_fg,
                    font=("Arial", 7, "bold"), width=7, padx=3, pady=2, relief="solid", bd=1,
                ).grid(row=idx, column=0, sticky="w", padx=(0, 6), pady=4)

                lbl_nom = "{0}".format(campo)
                tk.Label(
                    frame_campos,
                    text=lbl_nom,
                    bg="#ffffff",
                    fg="#991b1b" if es_pk else "#0f172a",
                    font=("Arial", 9, "bold" if es_pk else "normal"),
                    anchor="w",
                ).grid(row=idx, column=1, sticky="w", padx=(0, 8), pady=4)

                v_campo = tk.StringVar()
                estado_ficha["vars"][campo] = v_campo
                opciones = _extraer_opciones_columna(campo, tipo_c)
                if opciones:
                    wid = ttk.Combobox(frame_campos, textvariable=v_campo, values=opciones + ["NULL"], width=24)
                else:
                    wid = ttk.Entry(frame_campos, textvariable=v_campo, width=26)
                wid.grid(row=idx, column=2, sticky="ew", pady=4)
                estado_ficha["widgets"][campo] = wid

            frame_campos.columnconfigure(2, weight=1)

        def recargar_tabla(event=None):
            nombre = self.var_tabla_sel.get()
            if not nombre:
                return
            try:
                df_info_obj = self.gestor.listar_tablas_y_vistas()
                fila_tipo = df_info_obj[df_info_obj["nombre"] == nombre]
                es_vista = ("VIEW" in str(fila_tipo.iloc[0]["tipo"]).upper()) if not fila_tipo.empty else nombre.startswith("v_")
                estado_ficha["es_vista"] = es_vista

                self.df_explorador_actual = self.gestor.ver_tabla(nombre, limite=500)
                self.tabla_explorador_actual = nombre
                var_sql_live.set(self.gestor.ultimo_sql_ejecutado or "SELECT * FROM `{0}` LIMIT 500;".format(nombre))

                df_cols = self.gestor.obtener_columnas_tabla(nombre)
                todas_cols = df_cols["Field"].tolist() if not df_cols.empty else self.df_explorador_actual.columns.tolist()
                pks = df_cols[df_cols["Key"] == "PRI"]["Field"].tolist() if not df_cols.empty else []
                if not pks and todas_cols:
                    pks = [todas_cols[0]]
                self.pk_cols_explorador = pks
                self.pk_vals_sel_explorador = []

                _reconstruir_ficha(df_cols, pks)
                _ajustar_bloqueo_pk(True, modo_nuevo=False)

                if es_vista:
                    lbl_badge_tipo.config(text=" VISTA SQL (SOLO LECTURA) ", bg="#e2e8f0", fg="#334155")
                    lbl_badge_pk.config(text=" CONSULTA SQL ", bg="#f1f5f9", fg="#475569")
                    lbl_modo_ficha.config(
                        text="VISTA DE SOLO LECTURA: '{0}' — Los datos vienen calculados desde SQL.".format(nombre),
                        bg="#f1f5f9",
                        fg="#334155",
                    )
                else:
                    lbl_badge_tipo.config(text=" TABLA BASE (EDITABLE) ", bg="#dbeafe", fg="#1e40af")
                    lbl_badge_pk.config(text=" ID / PK INEDITABLE: {0} ".format(", ".join(pks)), bg="#fef3c7", fg="#92400e")
                    lbl_modo_ficha.config(
                        text="TABLA '{0}' — Haz clic en una fila para editar (campo ID bloqueado) o pulsa 'Limpiar Ficha (Nuevo)'.".format(nombre),
                        bg="#fffbeb",
                        fg="#92400e",
                    )

                n = _poblar_treeview_desde_df(tree_expl, self.df_explorador_actual, self.var_filtro_expl.get())
                self.lbl_count_expl.config(text="Filas: {0}".format(n))
            except Exception as exc:
                messagebox.showerror("Error al cargar tabla", str(exc))

        def al_seleccionar_fila_expl(event=None):
            sel = tree_expl.selection()
            if not sel:
                return
            cols = list(tree_expl["columns"])
            vals = list(tree_expl.item(sel[0], "values"))
            pares = []
            for pk_c in self.pk_cols_explorador:
                if pk_c in cols:
                    pares.append((pk_c, vals[cols.index(pk_c)]))
            self.pk_vals_sel_explorador = pares

            if estado_ficha["es_vista"]:
                lbl_modo_ficha.config(
                    text="VISTA SOLO LECTURA '{0}' (fila seleccionada)".format(self.tabla_explorador_actual),
                    bg="#f1f5f9",
                    fg="#334155",
                )
            else:
                lbl_modo_ficha.config(
                    text="EDITANDO REGISTRO (ID INEDITABLE) -> " + ", ".join(["{0}={1}".format(k, v) for k, v in pares]),
                    bg="#eff6ff",
                    fg="#1e3a8a",
                )
            estado_ficha["original_vals"] = {}
            for c_nom, v_val in zip(cols, vals):
                if c_nom in estado_ficha["vars"]:
                    estado_ficha["vars"][c_nom].set(v_val)
                    estado_ficha["original_vals"][c_nom] = v_val
            _ajustar_bloqueo_pk(True, modo_nuevo=False)

        def limpiar_ficha():
            if estado_ficha["es_vista"]:
                messagebox.showwarning("Vista Solo Lectura", "Las vistas SQL no permiten insertar nuevos registros.")
                return
            self.pk_vals_sel_explorador = []
            estado_ficha["original_vals"] = {}
            for col_c, v_var in estado_ficha["vars"].items():
                v_var.set("")
            _ajustar_bloqueo_pk(False, modo_nuevo=True)
            lbl_modo_ficha.config(
                text="NUEVO REGISTRO (INSERT) en '{0}' — Los ID automáticos los asigna MySQL al guardar.".format(self.tabla_explorador_actual),
                bg="#ecfdf5",
                fg="#065f46",
            )

        def guardar_ficha_completa():
            if estado_ficha["es_vista"]:
                messagebox.showwarning("Solo lectura", "Las vistas SQL no permiten edición.")
                return
            if not self.pk_vals_sel_explorador:
                messagebox.showwarning("Sin fila seleccionada", "Haz clic en una fila primero.")
                return
            pks_set = set(self.pk_cols_explorador)
            cambios = {}
            for col, v_var in estado_ficha["vars"].items():
                if col in pks_set:
                    continue
                if v_var.get() != estado_ficha["original_vals"].get(col, ""):
                    cambios[col] = v_var.get()
            if not cambios:
                messagebox.showinfo("Sin cambios", "No modificaste ningún campo editable.")
                return
            try:
                self.gestor.actualizar_fila_completa_por_pk(self.tabla_explorador_actual, self.pk_vals_sel_explorador, cambios)
                sql_usado = self.gestor.ultimo_sql_ejecutado
                recargar_tabla()
                var_sql_live.set(sql_usado)
                messagebox.showinfo("Actualizado", "Registro actualizado (ID conservado sin modificar).")
            except Exception as exc:
                messagebox.showerror("Error al actualizar", str(exc))

        def insertar_desde_ficha():
            if estado_ficha["es_vista"]:
                messagebox.showwarning("Solo lectura", "Las vistas SQL no admiten inserciones.")
                return
            datos = {}
            for col, v_var in estado_ficha["vars"].items():
                val_txt = v_var.get()
                if estado_ficha["auto_pk"].get(col, False) and val_txt == "(Auto SQL)":
                    datos[col] = ""
                else:
                    datos[col] = val_txt
            try:
                self.gestor.insertar_fila_tabla(self.tabla_explorador_actual, datos)
                sql_usado = self.gestor.ultimo_sql_ejecutado
                recargar_tabla()
                var_sql_live.set(sql_usado)
                messagebox.showinfo("Insertado", "Nuevo registro insertado correctamente.")
            except Exception as exc:
                messagebox.showerror("Error al insertar", str(exc))

        def eliminar_fila_explorador():
            if estado_ficha["es_vista"] or not self.pk_vals_sel_explorador:
                return
            resumen_pk = ", ".join(["{0}={1}".format(k, v) for k, v in self.pk_vals_sel_explorador])
            if not messagebox.askyesno("Confirmar eliminación", "¿Eliminar fila ({0})?".format(resumen_pk)):
                return
            try:
                self.gestor.eliminar_fila_por_pk(self.tabla_explorador_actual, self.pk_vals_sel_explorador)
                sql_usado = self.gestor.ultimo_sql_ejecutado
                recargar_tabla()
                var_sql_live.set(sql_usado)
            except Exception as exc:
                messagebox.showerror("No se pudo eliminar (revisa FKs)", str(exc))

        def editar_celda_doble_clic(event):
            if estado_ficha["es_vista"] or tree_expl.identify("region", event.x, event.y) != "cell":
                return
            col_ref = tree_expl.identify_column(event.x)
            row_id = tree_expl.identify_row(event.y)
            if not col_ref or not row_id:
                return
            col_idx = int(col_ref[1:]) - 1
            cols = list(tree_expl["columns"])
            vals = list(tree_expl.item(row_id, "values"))
            if col_idx < 0 or col_idx >= len(cols):
                return
            col_objetivo = cols[col_idx]
            if col_objetivo in set(self.pk_cols_explorador):
                messagebox.showwarning("Identificador Protegido", "La columna identificador '{0}' no se puede modificar.".format(col_objetivo))
                return
            pares_pk = [(pk_c, vals[cols.index(pk_c)]) for pk_c in self.pk_cols_explorador if pk_c in cols]
            dlg = tk.Toplevel(self.root)
            dlg.title("Editar {0}.{1}".format(self.tabla_explorador_actual, col_objetivo))
            dlg.geometry("420x160")
            dlg.transient(self.root)
            f_dlg = ttk.Frame(dlg, padding=14)
            f_dlg.pack(fill="both", expand=True)
            ttk.Label(f_dlg, text="Nuevo valor para '{0}':".format(col_objetivo), font=("Arial", 9, "bold")).pack(anchor="w", pady=(0, 6))
            v_celda = tk.StringVar(value=vals[col_idx])
            tipo_c = str(estado_ficha["info_cols"][col_objetivo]["Type"]) if col_objetivo in estado_ficha["info_cols"] else ""
            ops = _extraer_opciones_columna(col_objetivo, tipo_c)
            w_ed = ttk.Combobox(f_dlg, textvariable=v_celda, values=ops + ["NULL"], width=36) if ops else ttk.Entry(f_dlg, textvariable=v_celda, width=38)
            w_ed.pack(fill="x", pady=(0, 10))
            w_ed.focus_set()

            def confirmar_celda(evt=None):
                try:
                    self.gestor.actualizar_fila_por_pk(self.tabla_explorador_actual, pares_pk, col_objetivo, v_celda.get())
                    sql_usado = self.gestor.ultimo_sql_ejecutado
                    dlg.destroy()
                    recargar_tabla()
                    var_sql_live.set(sql_usado)
                except Exception as exc:
                    messagebox.showerror("Error al actualizar", str(exc))

            w_ed.bind("<Return>", confirmar_celda)
            ttk.Button(f_dlg, text="Guardar Cambio (Enter)", command=confirmar_celda).pack(side="right")

        tree_expl.bind("<<TreeviewSelect>>", al_seleccionar_fila_expl)
        tree_expl.bind("<Double-1>", editar_celda_doble_clic)

        def exportar_archivo(ext):
            if self.df_explorador_actual is None or self.df_explorador_actual.empty:
                return
            ruta = filedialog.asksaveasfilename(
                defaultextension=".{0}".format(ext),
                initialfile="export_{0}.{1}".format(self.tabla_explorador_actual, ext),
                filetypes=[("Archivo " + ext.upper(), "*." + ext)],
            )
            if ruta:
                if ext == "xlsx":
                    self.df_explorador_actual.to_excel(ruta, index=False)
                else:
                    self.df_explorador_actual.to_csv(ruta, index=False, encoding="utf-8-sig")
                messagebox.showinfo("Exportado", "Guardado en:\n{0}".format(ruta))

        ttk.Button(barra_top, text="Recargar", command=recargar_tabla).pack(side="left", padx=(0, 4))
        ttk.Button(barra_top, text="Exportar CSV", command=lambda: exportar_archivo("csv")).pack(side="left", padx=(0, 4))
        ttk.Button(barra_top, text="Exportar Excel", command=lambda: exportar_archivo("xlsx")).pack(side="left", padx=(0, 8))
        self.lbl_count_expl.pack(side="right")

        tk.Button(
            barra_acc_ficha, text="Guardar Cambios (UPDATE)", command=guardar_ficha_completa,
            bg="#1d4ed8", fg="#ffffff", activebackground="#1e40af", activeforeground="#ffffff",
            font=("Arial", 9, "bold"), relief="flat", pady=6, cursor="hand2",
        ).grid(row=0, column=0, sticky="ew", padx=3, pady=3)
        tk.Button(
            barra_acc_ficha, text="Insertar Nuevo (INSERT)", command=insertar_desde_ficha,
            bg="#047857", fg="#ffffff", activebackground="#065f46", activeforeground="#ffffff",
            font=("Arial", 9, "bold"), relief="flat", pady=6, cursor="hand2",
        ).grid(row=0, column=1, sticky="ew", padx=3, pady=3)
        tk.Button(
            barra_acc_ficha, text="Limpiar Ficha (Nuevo)", command=limpiar_ficha,
            bg="#475569", fg="#ffffff", activebackground="#334155", activeforeground="#ffffff",
            font=("Arial", 9, "bold"), relief="flat", pady=6, cursor="hand2",
        ).grid(row=1, column=0, sticky="ew", padx=3, pady=3)
        tk.Button(
            barra_acc_ficha, text="Eliminar Fila (DELETE)", command=eliminar_fila_explorador,
            bg="#b91c1c", fg="#ffffff", activebackground="#991b1b", activeforeground="#ffffff",
            font=("Arial", 9, "bold"), relief="flat", pady=6, cursor="hand2",
        ).grid(row=1, column=1, sticky="ew", padx=3, pady=3)
        barra_acc_ficha.columnconfigure(0, weight=1)
        barra_acc_ficha.columnconfigure(1, weight=1)

        combo_tipo_obj.bind("<<ComboboxSelected>>", _filtrar_lista_objetos)
        combo_tab.bind("<<ComboboxSelected>>", recargar_tabla)
        ent_filtro.bind("<KeyRelease>", lambda e=None: _poblar_treeview_desde_df(tree_expl, self.df_explorador_actual, self.var_filtro_expl.get()))
        _filtrar_lista_objetos()
        if nombres_todos:
            recargar_tabla()

        # --- Subpestaña 2: Consola SQL Libre (MySQL directo, sin NumPy) ---
        panel_sql = ttk.LabelFrame(sub_cons, text=" Consola SQL Libre (Ejecución directa sobre MySQL 8.4) ", padding=8)
        panel_sql.pack(fill="both", expand=True)
        txt_sql = tk.Text(panel_sql, height=5, font=("Consolas", 10), bg="#0f172a", fg="#e2e8f0", insertbackground="#ffffff")
        txt_sql.insert("1.0", "SELECT * FROM v_huecos_sin_cubrir;")
        txt_sql.pack(fill="x", pady=(0, 6))
        barra_sql = ttk.Frame(panel_sql)
        barra_sql.pack(fill="x", pady=(0, 6))
        tree_sql = self._crear_treeview_con_scrolls(panel_sql)

        def ejecutar_sql_gui():
            consulta = txt_sql.get("1.0", "end").strip()
            if not consulta:
                return
            if self.gestor.es_demo:
                messagebox.showinfo("Modo Demo", "La consola SQL libre ejecuta consultas directamente sobre MySQL real.")
                return
            try:
                prefijo = consulta.lstrip().upper()
                if prefijo.startswith(("SELECT", "SHOW", "DESC", "DESCRIBE", "WITH", "EXPLAIN")):
                    _poblar_treeview_desde_df(tree_sql, self.gestor.consultar_df(consulta))
                else:
                    filas = self.gestor.ejecutar_dml(consulta)
                    messagebox.showinfo("SQL Ejecutado", "Filas afectadas: {0}".format(filas))
            except Exception as exc:
                messagebox.showerror("Error SQL", str(exc))

        def insertar_plantilla(t):
            txt_sql.delete("1.0", "end")
            txt_sql.insert("1.0", t)

        tk.Button(
            barra_sql, text="Ejecutar SQL", command=ejecutar_sql_gui,
            bg="#0f766e", fg="#ffffff", activebackground="#115e59", activeforeground="#ffffff",
            font=("Arial", 9, "bold"), relief="flat", padx=12, pady=4, cursor="hand2",
        ).pack(side="left", padx=(0, 6))
        ttk.Button(barra_sql, text="Ver Auditoría 17 Tablas", command=lambda: insertar_plantilla("SELECT * FROM registros_tablas;")).pack(side="left", padx=(0, 6))
        ttk.Button(barra_sql, text="Ver Cuentas Inicio Sesión", command=lambda: insertar_plantilla("SELECT id_empleado, username, rol_app, cuenta_activa, cuenta_bloqueada FROM v_usuario_mi_ficha ORDER BY id_empleado ASC;")).pack(side="left", padx=(0, 6))
        ttk.Button(barra_sql, text="Ver Autorizaciones Salas", command=lambda: insertar_plantilla("SELECT ex.id_excepcion, trab.nombre_completo, jefe.nombre_completo AS autoriza, z.nombre_zona, ex.tipo AS explicacion FROM excepcion_acceso ex INNER JOIN empleado trab ON ex.id_empleado=trab.id_empleado INNER JOIN empleado jefe ON ex.autorizado_por=jefe.id_empleado INNER JOIN zona z ON ex.id_zona=z.id_zona;")).pack(side="left", padx=(0, 6))
        ttk.Button(barra_sql, text="Ver Retención Horarios", command=lambda: insertar_plantilla("SELECT ciclo_retencion, COUNT(*) AS total FROM v_usuario_mi_horario GROUP BY ciclo_retencion;")).pack(side="left", padx=(0, 6))
        ttk.Button(barra_sql, text="Ver Histórico Trabajadores", command=lambda: insertar_plantilla("SELECT * FROM v_historico_trabajadores;")).pack(side="left")


# =============================================================================
# MODO CONSOLA OPCIONAL (--cli / --demo)
# =============================================================================
def ejecutar_simulacion_memoria_consola():
    if not NUMPY_DISPONIBLE or not PANDAS_DISPONIBLE:
        print("[ERROR] Faltan 'numpy' y/o 'pandas'. Instala las dependencias con: pip install -r requirements.txt")
        _pausa_segura()
        return
    demo = GestorDemoMemoria()
    print("\n1) FICHA DE EMPLEADOS (DNI + VIVIENDA):")
    print(demo.obtener_ficha_empleados())
    print("\n2) MATRIZ DE LOS 9 PUESTOS:")
    print(demo.obtener_matriz_puestos_plano())
    print("\n3) HORARIOS (L-V + HISTORIAL >1 AÑO):")
    print(demo.obtener_historial_horarios().head(15))
    print("\n4) SUELDO TOTAL POR HORAS FICHADAS (OCTUBRE 2026):")
    print(demo.resumen_sueldo_por_horas(1, 2026, 10))
    _pausa_segura()


def _limpiar_y_reordenar_archivos():
    """Elimina ficheros redundantes y renumera binarios a su orden definitivo 01-09."""
    base = _directorio_base()
    for nombre in (
        "06_esquema_tablas_ddl.sql",
        "06_actualizar_tablas_access.sql",
        "09_gestor_horarios_pandas_numpy.py",
        "sincronizar_binarios.bat",
    ):
        ruta = os.path.join(base, nombre)
        if os.path.isfile(ruta):
            try:
                os.remove(ruta)
            except Exception:
                pass
    renombres = [
        ("07_diagrama_entidad_relacion.png", "06_diagrama_entidad_relacion.png"),
        ("08_base_datos_access.accdb", "07_base_datos_access.accdb"),
        ("10_plano_fabrica_zonas.jpg", "09_plano_fabrica_zonas.jpg"),
    ]
    for orig, dest in renombres:
        r_orig = os.path.join(base, orig)
        r_dest = os.path.join(base, dest)
        if os.path.isfile(r_orig) and not os.path.exists(r_dest):
            try:
                os.rename(r_orig, r_dest)
            except Exception:
                pass
    ruta_plano_dest = os.path.join(base, "09_plano_fabrica_zonas.jpg")
    ruta_plano_orig = r"C:\Users\theki\.gemini\antigravity\brain\ab06b380-36fe-48c8-a4e0-02e7f658f2f4\.user_uploaded\media_1794839849861_7ab576f4.jpg"
    if not os.path.exists(ruta_plano_dest) and os.path.isfile(ruta_plano_orig):
        try:
            shutil.copyfile(ruta_plano_orig, ruta_plano_dest)
        except Exception:
            pass


def iniciar_aplicacion():
    if sys.version_info[0] < 3:
        print("[ERROR] Este programa requiere Python 3 (cualquier versión de la rama 3.x).")
        _pausa_segura()
        sys.exit(1)

    _limpiar_y_reordenar_archivos()

    if "--demo" in sys.argv or not TK_DISPONIBLE:
        ejecutar_simulacion_memoria_consola()
        return

    ventana = tk.Tk()
    AplicacionGraficaHorarios(ventana)
    ventana.mainloop()


if __name__ == "__main__":
    try:
        iniciar_aplicacion()
    except Exception as error_fatal:
        detalle = traceback.format_exc()
        if TK_DISPONIBLE:
            try:
                tmp_root = tk.Tk()
                tmp_root.withdraw()
                messagebox.showerror(
                    "Error inesperado en sistema_horarios_pro",
                    "Ocurrió un error al iniciar la aplicación:\n\n{0}\n\n{1}".format(error_fatal, detalle),
                )
                tmp_root.destroy()
            except Exception:
                print(detalle)
                _pausa_segura()
        else:
            print(detalle)
            _pausa_segura()
