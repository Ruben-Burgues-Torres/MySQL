-- =====================================================================================
-- PROYECTO FINAL UNIFICADO Y AUTOEJECUTABLE (VERSIÓN DEFINITIVA MYSQL 8.4 LTS)
-- UNIFICA EN UN ÚNICO SCRIPT SQL: Esquema DDL 3FN (antiguo 06_esquema_tablas_ddl.sql)
--                                + Lógica completa de sistema_horarios_pro
-- BASE DE DATOS: sistema_horarios_pro
-- DISEÑO: 3ª Forma Normal (3FN) | 17 Tablas (14 Entidades + 3 Intermedias N:M)
-- INCLUYE:
--   1. DDL Completo y Unificado de 17 Tablas (incluye usuario_sesion con SHA-256 + salt, dni y vivienda; PK compuesta en horario y fichaje)
--   2. Los 14 Triggers (Asignación id_horario/id_fichaje por Día y Archivado >= 1 Año, Rotación INSERT/UPDATE, Accesos/ENUM con ACCESO_ADMIN universal, Historial Horarios, Fichajes, Excepciones Validación INSERT/UPDATE + Regularización Retroactiva por Urgencia INSERT/UPDATE, Ausencias INSERT/UPDATE y Alta Automática usuario_sesion)
--   3. Las 3 Funciones UDF (Rotación Justa, % Accesos Permitidos, Horas Trabajadas con clave compuesta)
--   4. Los 11 Procedimientos Almacenados con Transacciones ACID y Lógicas en el Servidor SQL
--      (generación L-V con LAST_DAY/WEEKDAY sin repetir puestos ni entre meses, recolocación por matriz, actualización automática de matriz/horario futuro en bajas/traslados, login verificado anti-SQLi y alta/fichaje atómicos)
--   5. Los 2 Eventos Programados Automáticos (Día 1 a las 00:00:00 y Diario para archivado al historial >= 1 año)
--   6. Población de Datos de Prueba: SEPARADA en el archivo independiente '03b_datos_prueba_inserts.sql'
--      (ejecutar '03_sistema_horarios_pro.sql' primero y después '03b_datos_prueba_inserts.sql')
--   7. Las 12 Vistas (Diccionario de Datos + CTE Huecos L-V + Matriz 9 Puestos solo Activos Sucursal 1 + Historial Horarios >= 1 año + Histórico Trabajadores + 4 Vistas Portal Usuario + Resumen Sueldo Mensual)
--   8. Las 14 Consultas Analíticas (SELECT): SEPARADAS en el archivo independiente '03c_consultas_analiticas_select.sql'
--      (10 originales de auditoría + 4 nuevas consultas directivas de Riesgo PRL, Centros de Coste, Estabilidad Operativa y Seguridad Integral)
--   9. Seguridad DCL de mínimo privilegio ('administrador' -> admin_rrhh, 'usuario' -> empleado_terminal sin acceso directo a hashes)
-- =====================================================================================

-- Configuración inicial del servidor MySQL para una carga limpia y reproducible:
SET NAMES utf8mb4;                             -- Soporta tildes, eñes (ñ) y caracteres Unicode completos
SET FOREIGN_KEY_CHECKS = 0;                    -- Desactiva temporalmente la comprobación de claves foráneas al crear tablas
SET SQL_SAFE_UPDATES = 0;                      -- Permite UPDATE/DELETE masivos en procedimientos y scripts de carga
SET GLOBAL log_bin_trust_function_creators = 1;-- Permite crear funciones UDF y triggers aunque el binlog esté activo
SET GLOBAL event_scheduler = ON;               -- Enciende el reloj interno de MySQL para ejecutar los eventos automáticos

-- Reinicio limpio de la base de datos con ordenación española (insensible a mayúsculas/acentos)
DROP DATABASE IF EXISTS sistema_horarios_pro;
CREATE DATABASE sistema_horarios_pro
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_es_0900_ai_ci;

USE sistema_horarios_pro;

-- =====================================================================================
-- 1. LAS 17 TABLAS (DDL COMPLETO UNIFICADO Y NORMALIZADO EN 3ª FORMA NORMAL - 3FN)
-- =====================================================================================

-- -------------------------------------------------------------------------------------
-- BLOQUE A: Estructura de las Empresas, los 9 Sectores de Fábrica y los Turnos
-- -------------------------------------------------------------------------------------

-- 1. Tabla: empresa (Catálogo de sucursales del grupo empresarial)
CREATE TABLE empresa (
    id_empresa INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL,
    cif VARCHAR(20) NOT NULL,
    CONSTRAINT uq_empresa_cif UNIQUE (cif)
) ENGINE=InnoDB;

-- 2. Tabla: departamento (Puestos y sectores de trabajo)
CREATE TABLE departamento (
    id_departamento INT AUTO_INCREMENT PRIMARY KEY,
    id_empresa INT NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    es_rotativo BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT fk_departamento_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa(id_empresa)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_depto_empresa_rotativo (id_empresa, es_rotativo)
) ENGINE=InnoDB;

-- 3. Tabla: zona (Puertas y espacios físicos con lector de tarjeta)
-- Si id_departamento es NULL -> Zona común de libre paso (vestuarios, comedor, pasillos)
CREATE TABLE zona (
    id_zona INT AUTO_INCREMENT PRIMARY KEY,
    id_empresa INT NOT NULL,
    id_departamento INT NULL,
    nombre_zona VARCHAR(120) NOT NULL,
    CONSTRAINT fk_zona_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa(id_empresa)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_zona_departamento
        FOREIGN KEY (id_departamento) REFERENCES departamento(id_departamento)
        ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

-- 4. Tabla: turno (Catálogo horario de 8 horas)
CREATE TABLE turno (
    id_turno INT AUTO_INCREMENT PRIMARY KEY,
    nombre_turno ENUM('MANANA', 'TARDE', 'NOCHE') NOT NULL,
    hora_inicio TIME NOT NULL,
    hora_fin TIME NOT NULL
) ENGINE=InnoDB;

-- 5. Tabla intermedia N:M: necesidad_turno (Dotación requerida por puesto y turno)
CREATE TABLE necesidad_turno (
    id_departamento INT NOT NULL,
    id_turno INT NOT NULL,
    empleados_necesarios INT NOT NULL DEFAULT 2,
    PRIMARY KEY (id_departamento, id_turno),
    CONSTRAINT chk_necesidad_empleados_positivos CHECK (empleados_necesarios > 0),
    CONSTRAINT fk_necesidad_departamento
        FOREIGN KEY (id_departamento) REFERENCES departamento(id_departamento)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_necesidad_turno
        FOREIGN KEY (id_turno) REFERENCES turno(id_turno)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- -------------------------------------------------------------------------------------
-- BLOQUE B: Empleados, Histórico de Sucursales/Despidos y Ausencias
-- -------------------------------------------------------------------------------------

-- 6. Tabla: empleado (Datos maestros personales del trabajador y antigüedad en el grupo)
CREATE TABLE empleado (
    id_empleado INT AUTO_INCREMENT PRIMARY KEY,
    dni VARCHAR(20) NOT NULL,
    nombre_completo VARCHAR(150) NOT NULL,
    vivienda VARCHAR(200) NOT NULL,
    fecha_registro DATE NOT NULL,
    CONSTRAINT uq_empleado_dni UNIQUE (dni)
) ENGINE=InnoDB;

-- 7. Tabla: contrato_empresa (Histórico laboral por sucursal)
CREATE TABLE contrato_empresa (
    id_contrato INT AUTO_INCREMENT PRIMARY KEY,
    id_empleado INT NOT NULL,
    id_empresa INT NOT NULL,
    fecha_alta DATE NOT NULL,
    fecha_baja DATE NULL,
    motivo_baja ENUM('ACTIVO', 'TRASLADO_SUCURSAL', 'DESPIDO', 'BAJA_VOLUNTARIA') NOT NULL DEFAULT 'ACTIVO',
    CONSTRAINT fk_contrato_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_contrato_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa(id_empresa)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_contrato_activo (id_empresa, motivo_baja, fecha_baja)
) ENGINE=InnoDB;

-- 8. Tabla: ausencia (Bajas médicas al 75%, motivos personales al 100% y faltas al 0%)
CREATE TABLE ausencia (
    id_ausencia INT AUTO_INCREMENT PRIMARY KEY,
    id_empleado INT NOT NULL,
    tipo ENUM('JUSTIFICADA', 'MOTIVOS_PERSONALES', 'NO_JUSTIFICADA') NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    fecha_notificacion DATETIME NOT NULL,
    porcentaje_cobro DECIMAL(5,2) NOT NULL,
    CONSTRAINT chk_ausencia_porcentaje_cobro CHECK (porcentaje_cobro IN (0.00, 75.00, 100.00)),
    CONSTRAINT chk_ausencia_rango_fechas CHECK (fecha_fin >= fecha_inicio),
    CONSTRAINT fk_ausencia_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_ausencia_fechas (id_empleado, fecha_inicio, fecha_fin)
) ENGINE=InnoDB;

-- -------------------------------------------------------------------------------------
-- BLOQUE C: Matriz de Formación, Rotación y Cuadrante de Horarios
-- -------------------------------------------------------------------------------------

-- 9. Tabla intermedia N:M: permiso_departamento (Matriz de formación por sector)
CREATE TABLE permiso_departamento (
    id_empleado INT NOT NULL,
    id_departamento INT NOT NULL,
    puede_trabajar BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_empleado, id_departamento),
    CONSTRAINT fk_permiso_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_permiso_departamento
        FOREIGN KEY (id_departamento) REFERENCES departamento(id_departamento)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- 10. Tabla intermedia N:M: contabilizacion_rotacion (Motor de justicia rotativa)
CREATE TABLE contabilizacion_rotacion (
    id_empleado INT NOT NULL,
    id_departamento INT NOT NULL,
    le_corresponde BOOLEAN NOT NULL DEFAULT TRUE,
    veces_realizadas INT NOT NULL DEFAULT 0,
    completado_en_ciclo BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (id_empleado, id_departamento),
    CONSTRAINT chk_rotacion_veces_no_negativo CHECK (veces_realizadas >= 0),
    CONSTRAINT fk_rotacion_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_rotacion_departamento
        FOREIGN KEY (id_departamento) REFERENCES departamento(id_departamento)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- 11. Tabla: horario (Cuadrante laboral L-V; id_horario compartido por día YYYYMMDD y diferenciado por id_empleado en PK compuesta)
CREATE TABLE horario (
    id_horario INT NOT NULL DEFAULT 0,
    id_empleado INT NOT NULL,
    id_departamento INT NOT NULL,
    id_departamento_anterior INT NULL,
    id_turno INT NOT NULL,
    fecha DATE NOT NULL,
    estado ENUM('ASIGNADO', 'AUSENTE', 'RECOLOCADO') NOT NULL DEFAULT 'ASIGNADO',
    en_historial BOOLEAN NOT NULL DEFAULT FALSE,
    fecha_envio_historial DATETIME NULL,
    fecha_asignacion DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ultima_modificacion DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id_horario, id_empleado),
    CONSTRAINT uq_horario_empleado_fecha UNIQUE (id_empleado, fecha),
    CONSTRAINT fk_horario_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_horario_departamento
        FOREIGN KEY (id_departamento) REFERENCES departamento(id_departamento)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_horario_depto_anterior
        FOREIGN KEY (id_departamento_anterior) REFERENCES departamento(id_departamento)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_horario_turno
        FOREIGN KEY (id_turno) REFERENCES turno(id_turno)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_horario_fecha_depto_turno (fecha, id_departamento, id_turno, estado),
    INDEX idx_horario_retencion_anual (en_historial, fecha)
) ENGINE=InnoDB;

-- -------------------------------------------------------------------------------------
-- BLOQUE D: Fichajes, Histórico de Sueldos y Nóminas
-- -------------------------------------------------------------------------------------

-- 12. Tabla: fichaje (Control horario de entrada, salida y exceso de minutos; id_fichaje YYYYMMDD compartido por día y diferenciado por id_empleado en PK compuesta)
CREATE TABLE fichaje (
    id_fichaje INT NOT NULL DEFAULT 0,
    id_empleado INT NOT NULL,
    id_empresa INT NOT NULL,
    id_horario INT NULL,
    hora_entrada DATETIME NOT NULL,
    hora_salida DATETIME NULL,
    minutos_extra INT NOT NULL DEFAULT 0,
    PRIMARY KEY (id_fichaje, id_empleado),
    CONSTRAINT chk_fichaje_minutos_extra CHECK (minutos_extra >= 0),
    CONSTRAINT fk_fichaje_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_fichaje_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa(id_empresa)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_fichaje_horario
        FOREIGN KEY (id_horario, id_empleado) REFERENCES horario(id_horario, id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_fichaje_empresa_entrada (id_empresa, hora_entrada)
) ENGINE=InnoDB;

-- 13. Tabla: salario_historico (Evolución salarial anual)
CREATE TABLE salario_historico (
    id_salario INT AUTO_INCREMENT PRIMARY KEY,
    id_empleado INT NOT NULL,
    precio_hora DECIMAL(10,2) NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NULL,
    CONSTRAINT chk_salario_precio_hora_min CHECK (precio_hora >= 10.00),
    CONSTRAINT fk_salario_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_salario_vigente (id_empleado, fecha_fin)
) ENGINE=InnoDB;

-- 14. Tabla: nomina (Liquidación mensual y contabilidad histórica)
CREATE TABLE nomina (
    id_nomina INT AUTO_INCREMENT PRIMARY KEY,
    id_empleado INT NOT NULL,
    id_empresa INT NOT NULL,
    anio INT NOT NULL,
    mes TINYINT NOT NULL,
    importe_bruto DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    CONSTRAINT chk_nomina_mes_valido CHECK (mes BETWEEN 1 AND 12),
    CONSTRAINT uq_nomina_empleado_empresa_periodo UNIQUE (id_empleado, id_empresa, anio, mes),
    CONSTRAINT fk_nomina_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_nomina_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa(id_empresa)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- -------------------------------------------------------------------------------------
-- BLOQUE E: Excepciones de Jefes y Auditoría de Accesos a Zonas
-- -------------------------------------------------------------------------------------

-- 15. Tabla: excepcion_acceso (Permisos puntuales firmados por un encargado)
-- Nota MySQL 8.4 (Error 3823): InnoDB no permite CHECK sobre columnas con FOREIGN KEY referenciada;
-- la regla id_empleado <> autorizado_por se valida mediante el trigger trg_validar_excepcion_jefe.
CREATE TABLE excepcion_acceso (
    id_excepcion INT AUTO_INCREMENT PRIMARY KEY,
    id_empleado INT NOT NULL,
    id_zona INT NOT NULL,
    tipo VARCHAR(150) NOT NULL,
    autorizado_por INT NOT NULL,
    fecha_validez DATE NOT NULL,
    CONSTRAINT fk_excepcion_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_excepcion_zona
        FOREIGN KEY (id_zona) REFERENCES zona(id_zona)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_excepcion_autorizador
        FOREIGN KEY (autorizado_por) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_excepcion_busqueda (id_empleado, id_zona, fecha_validez)
) ENGINE=InnoDB;

-- 16. Tabla: acceso_zona (Registro y auditoría de paso por puertas con lector)
CREATE TABLE acceso_zona (
    id_acceso INT AUTO_INCREMENT PRIMARY KEY,
    id_empleado INT NOT NULL,
    id_zona INT NOT NULL,
    fecha_hora DATETIME NOT NULL,
    permitido BOOLEAN NOT NULL DEFAULT FALSE,
    validacion_horario ENUM('CORRECTO', 'INCORRECTO') NOT NULL DEFAULT 'INCORRECTO',
    origen ENUM('ZONA_COMUN', 'ACCESO_ADMIN', 'SEGUN_HORARIO', 'EXCEPCION_AUTORIZADA', 'FUERA_DE_HORARIO') NOT NULL DEFAULT 'FUERA_DE_HORARIO',
    id_excepcion INT NULL,
    CONSTRAINT fk_acceso_empleado
        FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_acceso_zona
        FOREIGN KEY (id_zona) REFERENCES zona(id_zona)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_acceso_excepcion
        FOREIGN KEY (id_excepcion) REFERENCES excepcion_acceso(id_excepcion)
        ON UPDATE CASCADE ON DELETE SET NULL,
    INDEX idx_acceso_empleado_permitido (id_empleado, permitido, validacion_horario)
) ENGINE=InnoDB;

-- -------------------------------------------------------------------------------------
-- BLOQUE F: Autenticación de Usuarios y Protección de Acceso (Inicio de Sesión)
-- -------------------------------------------------------------------------------------

-- 17. Tabla: usuario_sesion (Credenciales seguras de inicio de sesión 1:1 con empleado)
CREATE TABLE usuario_sesion (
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
) ENGINE=InnoDB;

SET FOREIGN_KEY_CHECKS = 1;


-- =====================================================================================
-- 2. LOS 14 TRIGGERS (DISPARADORES AUTOMÁTICOS EN TIEMPO REAL)
-- =====================================================================================
-- Los triggers hacen que la base de datos reaccione sola ante cada INSERT o UPDATE,
-- garantizando que ninguna regla de negocio se pueda saltar ni desde Python ni desde SQL.

DELIMITER $$

-- -------------------------------------------------------------------------------------
-- TRIGGER 1: trg_sincronizar_puestos_rotacion (AFTER INSERT ON permiso_departamento)
-- Qué hace: Cuando se habilita a un empleado en un puesto nuevo (puede_trabajar = TRUE),
--           crea automáticamente su contador en 'contabilizacion_rotacion' con 0 veces,
--           para que el algoritmo de rotación justa lo tenga en cuenta desde el primer día.
-- -------------------------------------------------------------------------------------
CREATE TRIGGER trg_sincronizar_puestos_rotacion
AFTER INSERT ON permiso_departamento
FOR EACH ROW
BEGIN
    IF NEW.puede_trabajar = TRUE THEN
        INSERT IGNORE INTO contabilizacion_rotacion (
            id_empleado,
            id_departamento,
            le_corresponde,
            veces_realizadas,
            completado_en_ciclo
        ) VALUES (
            NEW.id_empleado,
            NEW.id_departamento,
            TRUE,
            0,
            FALSE
        );
    END IF;
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 2: trg_sincronizar_puestos_rotacion_upd (AFTER UPDATE ON permiso_departamento)
-- Qué hace: Si un puesto pasa de NO (FALSE) a SI (TRUE) en la matriz de formación,
--           añade automáticamente esa fila al contador de rotación justa.
-- -------------------------------------------------------------------------------------
CREATE TRIGGER trg_sincronizar_puestos_rotacion_upd
AFTER UPDATE ON permiso_departamento
FOR EACH ROW
BEGIN
    IF NEW.puede_trabajar = TRUE AND OLD.puede_trabajar = FALSE THEN
        INSERT IGNORE INTO contabilizacion_rotacion (
            id_empleado,
            id_departamento,
            le_corresponde,
            veces_realizadas,
            completado_en_ciclo
        ) VALUES (
            NEW.id_empleado,
            NEW.id_departamento,
            TRUE,
            0,
            FALSE
        );
    END IF;
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 3: trg_validar_acceso_zona (BEFORE INSERT ON acceso_zona)
-- Qué hace: Actúa como el cerebro de los lectores RFID de las puertas de la fábrica.
--           Cada vez que alguien pasa su tarjeta, decide automáticamente en 5 niveles:
--           1) Zona Común (id_departamento IS NULL)          -> PERMITIDO (ZONA_COMUN)
--           2) Usuario con rol_app = 'ADMIN' activo           -> PERMITIDO (ACCESO_ADMIN)
--           3) Tiene turno asignado en esa sección y hora     -> PERMITIDO (SEGUN_HORARIO)
--           4) Tiene autorización puntual en excepcion_acceso -> PERMITIDO (EXCEPCION_AUTORIZADA)
--           5) Ninguno de los anteriores                      -> DENEGADO  (FUERA_DE_HORARIO)
-- -------------------------------------------------------------------------------------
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

    -- 1. Si es Zona Común (Servicios y vestuarios, Comedor, Entrada principal, Muelles) -> Todo el mundo entra
    IF v_id_depto_zona IS NULL THEN
        SET NEW.permitido          = TRUE;
        SET NEW.validacion_horario = 'CORRECTO';
        SET NEW.origen             = 'ZONA_COMUN';
        SET NEW.id_excepcion       = NULL;
    ELSE
        -- 2. Si es Administrador activo (usuario_sesion.rol_app = 'ADMIN') -> Siempre tiene acceso a cualquier sala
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
            -- 3. Si es una de las 9 Secciones del plano -> Solo entra quien le toque su horario en esa sección y turno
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
                -- 4. Comprobar si tiene una excepción puntual autorizada por RR.HH. o jefe hoy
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
                    -- 5. No le corresponde por horario ni tiene excepción ni es ADMIN -> INCORRECTO
                    SET NEW.permitido          = FALSE;
                    SET NEW.validacion_horario = 'INCORRECTO';
                    SET NEW.origen             = 'FUERA_DE_HORARIO';
                    SET NEW.id_excepcion       = NULL;
                END IF;
            END IF;
        END IF;
    END IF;
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 4: trg_asignar_id_horario_fecha (BEFORE INSERT ON horario)
-- Qué hace: Asigna automáticamente el identificador compartido del día (YYYYMMDD,
--           ej. 20261005) para todos los operarios de esa jornada, diferenciados en la
--           clave primaria compuesta (id_horario, id_empleado). Además, si la fecha ya
--           tiene >= 1 año de antigüedad, lo marca automáticamente para el historial.
-- -------------------------------------------------------------------------------------
CREATE TRIGGER trg_asignar_id_horario_fecha
BEFORE INSERT ON horario
FOR EACH ROW
BEGIN
    SET NEW.id_horario = CAST(DATE_FORMAT(NEW.fecha, '%Y%m%d') AS UNSIGNED);
    IF NEW.fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) THEN
        SET NEW.en_historial = TRUE;
        SET NEW.fecha_envio_historial = COALESCE(NEW.fecha_envio_historial, NOW());
    END IF;
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 5: trg_historial_cambio_horario (BEFORE UPDATE ON horario)
-- Qué hace: Mantiene sincronizado id_horario si cambia la fecha, actualiza el estado
--           de retención anual (>= 1 año -> historial) y guarda automáticamente en
--           'id_departamento_anterior' el puesto previo cuando un operario es recolocado.
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 6: trg_asignar_id_fichaje_fecha (BEFORE INSERT ON fichaje)
-- Qué hace: Genera el id_fichaje compartido por día (YYYYMMDD) en la PK compuesta
--           (id_fichaje, id_empleado), enlaza automáticamente el fichaje con su turno
--           en 'horario', impide que la salida sea anterior a la entrada y calcula
--           automáticamente los minutos extra a partir de las 8 horas (480 minutos).
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 7: trg_salida_fichaje_y_nomina (BEFORE UPDATE ON fichaje)
-- Qué hace: Al registrar o corregir la hora de salida (o cambiar el día de entrada),
--           recalcula id_fichaje, valida que salida > entrada, actualiza los minutos
--           extra por encima de 480 min y enlaza de nuevo con el horario del día.
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 8: trg_validar_excepcion_jefe (BEFORE INSERT ON excepcion_acceso)
-- Qué hace: Impide que un empleado se autoautorice a sí mismo (id_empleado <> autorizado_por)
--           y obliga a escribir un motivo/explicación no vacío (ej. "Urgencia: avería").
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 9: trg_validar_excepcion_jefe_upd (BEFORE UPDATE ON excepcion_acceso)
-- Qué hace: Aplica exactamente las mismas validaciones de seguridad al editar una
--           autorización ya existente (sin autoautorización y con motivo obligatorio).
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 10: trg_excepcion_regularizar_accesos (AFTER INSERT ON excepcion_acceso)
-- Qué hace: REGULARIZACIÓN RETROACTIVA POR URGENCIA.
--           Si un empleado ya entró a una sala sin autorización previa (quedó marcado
--           como permitido = FALSE / INCORRECTO / FUERA_DE_HORARIO) y después explica
--           la urgencia a RR.HH. o a un encargado, al crear aquí su excepción de acceso
--           MySQL actualiza automáticamente esos accesos previos de ese mismo día y sala
--           a permitido = TRUE, validacion_horario = 'CORRECTO',
--           origen = 'EXCEPCION_AUTORIZADA' y enlaza su id_excepcion (con el motivo).
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 11: trg_excepcion_regularizar_accesos_upd (AFTER UPDATE ON excepcion_acceso)
-- Qué hace: Si RR.HH. corrige la fecha, la sala o el empleado de una autorización
--           existente, regulariza automáticamente los accesos denegados que ahora
--           coincidan con (empleado, zona, fecha_validez).
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 12: trg_ausencia_recolocar_horario (AFTER INSERT ON ausencia)
-- Qué hace: Cada vez que se registra una falta o baja, dispara automáticamente el
--           procedimiento sp_recolocar_rango_ausencia para marcar AUSENTE y recolocar
--           a un compañero si la sección se queda con 0 personas activas.
-- -------------------------------------------------------------------------------------
CREATE TRIGGER trg_ausencia_recolocar_horario
AFTER INSERT ON ausencia
FOR EACH ROW
BEGIN
    CALL sp_recolocar_rango_ausencia(NEW.id_empleado, NEW.fecha_inicio, NEW.fecha_fin);
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 13: trg_ausencia_update_recolocar (AFTER UPDATE ON ausencia)
-- Qué hace: Si se amplían o modifican las fechas de una ausencia existente, vuelve a
--           ejecutar la comprobación y recolocación automática sobre el nuevo rango.
-- -------------------------------------------------------------------------------------
CREATE TRIGGER trg_ausencia_update_recolocar
AFTER UPDATE ON ausencia
FOR EACH ROW
BEGIN
    CALL sp_recolocar_rango_ausencia(NEW.id_empleado, NEW.fecha_inicio, NEW.fecha_fin);
END$$

-- -------------------------------------------------------------------------------------
-- TRIGGER 14: trg_crear_usuario_sesion_empleado (AFTER INSERT ON empleado)
-- Qué hace: Al dar de alta un nuevo empleado en la tabla 'empleado', crea de forma
--           automática su cuenta de acceso 1:1 en 'usuario_sesion' con un salt aleatorio
--           de 16 bytes (32 hex) y hash SHA-256 (sin guardar contraseñas en texto plano).
-- -------------------------------------------------------------------------------------
CREATE TRIGGER trg_crear_usuario_sesion_empleado
AFTER INSERT ON empleado
FOR EACH ROW
BEGIN
    DECLARE v_salt CHAR(32);
    DECLARE v_user_base VARCHAR(60);

    SET v_salt = LOWER(HEX(RANDOM_BYTES(16)));
    SET v_user_base = LOWER(CONCAT('emp_', NEW.id_empleado, '_', LEFT(REGEXP_REPLACE(NEW.dni, '[^A-Za-z0-9]', ''), 6)));

    INSERT IGNORE INTO usuario_sesion (
        id_empleado,
        username,
        password_hash,
        salt,
        rol_app,
        activo,
        intentos_fallidos,
        bloqueado
    ) VALUES (
        NEW.id_empleado,
        v_user_base,
        SHA2(CONCAT(v_salt, NEW.dni), 256),
        v_salt,
        'USUARIO',
        TRUE,
        0,
        FALSE
    );
END$$


-- =====================================================================================
-- 3. LAS 3 FUNCIONES UDF (FUNCIONES DEFINIDAS POR EL USUARIO)
-- =====================================================================================
-- Las UDF son funciones reutilizables que devuelven un único valor y pueden usarse
-- directamente dentro de SELECT, vistas, triggers y procedimientos almacenados.

-- -------------------------------------------------------------------------------------
-- UDF 1: fn_obtener_depto_rotacion(p_id_empleado) -> INT (id_departamento)
-- Qué hace: Calcula cuál es la siguiente sección que le toca a un operario según su
--           sucursal activa, su matriz de formación (puede_trabajar = TRUE) y el
--           contador de rotación justa (prioriza secciones no hechas en este ciclo y
--           con menos veces realizadas).
-- -------------------------------------------------------------------------------------
CREATE FUNCTION fn_obtener_depto_rotacion(p_id_empleado INT)
RETURNS INT
READS SQL DATA
DETERMINISTIC
BEGIN
    DECLARE v_id_empresa_activa INT DEFAULT NULL;
    DECLARE v_id_departamento INT DEFAULT NULL;
    DECLARE CONTINUE HANDLER FOR NOT FOUND BEGIN END;

    SELECT id_empresa
      INTO v_id_empresa_activa
      FROM contrato_empresa
     WHERE id_empleado = p_id_empleado
       AND motivo_baja = 'ACTIVO'
       AND fecha_baja IS NULL
     ORDER BY fecha_alta DESC
     LIMIT 1;

    SELECT d.id_departamento
      INTO v_id_departamento
      FROM contabilizacion_rotacion cr
      INNER JOIN departamento d
              ON cr.id_departamento = d.id_departamento
      INNER JOIN permiso_departamento pd
              ON pd.id_empleado = cr.id_empleado
             AND pd.id_departamento = cr.id_departamento
     WHERE cr.id_empleado = p_id_empleado
       AND d.id_empresa = v_id_empresa_activa
       AND d.es_rotativo = TRUE
       AND pd.puede_trabajar = TRUE
       AND cr.le_corresponde = TRUE
       AND cr.completado_en_ciclo = FALSE
     ORDER BY cr.veces_realizadas ASC, d.id_departamento ASC
     LIMIT 1;

    IF v_id_departamento IS NULL THEN
        SELECT d.id_departamento
          INTO v_id_departamento
          FROM contabilizacion_rotacion cr
          INNER JOIN departamento d
                  ON cr.id_departamento = d.id_departamento
          INNER JOIN permiso_departamento pd
                  ON pd.id_empleado = cr.id_empleado
                 AND pd.id_departamento = cr.id_departamento
         WHERE cr.id_empleado = p_id_empleado
           AND d.id_empresa = v_id_empresa_activa
           AND d.es_rotativo = TRUE
           AND pd.puede_trabajar = TRUE
         ORDER BY cr.veces_realizadas ASC, d.id_departamento ASC
         LIMIT 1;
    END IF;

    -- Segundo respaldo estricto dentro de la matriz (permite secciones fijas si el empleado solo tiene puestos fijos)
    IF v_id_departamento IS NULL THEN
        SELECT d.id_departamento
          INTO v_id_departamento
          FROM permiso_departamento pd
          INNER JOIN departamento d
                  ON pd.id_departamento = d.id_departamento
         WHERE pd.id_empleado = p_id_empleado
           AND d.id_empresa = v_id_empresa_activa
           AND pd.puede_trabajar = TRUE
         ORDER BY d.id_departamento ASC
         LIMIT 1;
    END IF;

    RETURN v_id_departamento;
END$$

-- -------------------------------------------------------------------------------------
-- UDF 2: fn_porcentaje_accesos_permitidos(p_id_empleado) -> DECIMAL(5,2)
-- Qué hace: Devuelve el % de pasos por puerta permitidos frente al total de intentos
--           del empleado (si aún no tiene pasos registrados, devuelve 100.00 %).
-- -------------------------------------------------------------------------------------
CREATE FUNCTION fn_porcentaje_accesos_permitidos(p_id_empleado INT)
RETURNS DECIMAL(5,2)
READS SQL DATA
DETERMINISTIC
BEGIN
    DECLARE v_total INT DEFAULT 0;
    DECLARE v_permitidos INT DEFAULT 0;

    SELECT COUNT(*),
           COALESCE(SUM(CASE WHEN permitido = TRUE THEN 1 ELSE 0 END), 0)
      INTO v_total, v_permitidos
      FROM acceso_zona
     WHERE id_empleado = p_id_empleado;

    IF v_total = 0 THEN
        RETURN 100.00;
    END IF;

    RETURN ROUND((v_permitidos * 100.0) / v_total, 2);
END$$

-- -------------------------------------------------------------------------------------
-- UDF 3: fn_horas_trabajadas(p_id_fichaje, p_id_empleado) -> DECIMAL(8,2)
-- Qué hace: Recibe la clave compuesta del fichaje (día YYYYMMDD + empleado) y calcula
--           las horas trabajadas con 2 decimales entre hora_entrada y hora_salida.
--           Se utiliza tanto en la vista v_usuario_mis_fichajes como en el cálculo de nóminas.
-- -------------------------------------------------------------------------------------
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
END$$


-- =====================================================================================
-- 4. LOS 11 PROCEDIMIENTOS ALMACENADOS (LÓGICA INTEGRAL EN SQL CON TRANSACCIONES ACID)
-- =====================================================================================
-- Toda la lógica de negocio (cuadrantes, recolocaciones, nóminas, bajas/traslados,
-- login anti-SQLi, alta de empleados y fichajes) reside aquí en el servidor MySQL.
-- Cada procedimiento usa START TRANSACTION / COMMIT / ROLLBACK para garantizar
-- atomicidad: o se completa todo bien o no se deja ningún dato a medias.

-- -------------------------------------------------------------------------------------
-- SP 1: sp_recolocar_rango_ausencia(p_id_empleado, p_fecha_inicio, p_fecha_fin)
-- Qué hace: Recorre día a día una ausencia, marca el turno del empleado como 'AUSENTE'
--           y comprueba cuántas personas activas quedan en esa sección y turno.
--           Si quedan >= 1, no mueve a nadie; si quedan 0 (faltan las 2), busca en la
--           matriz un compañero habilitado desde otra sección con >= 2 personas, sin
--           repetir puesto del día anterior, y reajusta el día siguiente si coincidiera.
-- -------------------------------------------------------------------------------------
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

            -- Si quedan 0 personas activas en el puesto (faltan las 2 personas),
            -- busca sustituto habilitado en la matriz desde otro puesto con >= 2 activas
            -- sin repetir día laborable previo (incluido viernes->lunes o cambio de mes),
            -- y reajusta el siguiente día laborable si coincidiera.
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
END$$

-- -------------------------------------------------------------------------------------
-- SP 2: sp_generar_horario_mes_completo(p_id_empresa, p_anio, p_mes)
-- Qué hace: Genera automáticamente el cuadrante laboral completo de un mes (detectando
--           si tiene 28, 29, 30 o 31 días con LAST_DAY y saltando fines de semana con
--           WEEKDAY < 5). Respeta estrictamente la matriz SI/NO, ordena por escasez de
--           puestos, impide repetir sección dos días laborables seguidos (incluido el
--           salto viernes->lunes y el cambio de mes) y actualiza la rotación justa.
-- -------------------------------------------------------------------------------------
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

    -- Recorrer todos los días del mes (28, 29, 30 o 31 días) saltando sábados y domingos (L-V).
    -- El día 1 (y cada lunes) comprueba el último día laborable previo (incluido cierre del mes anterior)
    -- para garantizar que nadie repita el mismo trabajo dos días laborables seguidos.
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

                -- Elegir sección y turno respetando estrictamente la matriz (puede_trabajar = TRUE)
                -- y PROHIBIENDO repetir el puesto del último/siguiente día laborable:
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

                -- Respaldo estricto dentro de su matriz y evitando repetir el puesto previo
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
END$$

-- -------------------------------------------------------------------------------------
-- SP 3: sp_notificar_baja_y_recolocar(p_id_empleado_baja, p_tipo, p_fecha, p_aviso)
-- Qué hace: Valida una ausencia antes de insertarla: comprueba que sea día laborable
--           (L-V), que el empleado tenga turno ese día y exige >= 4 horas de antelación
--           para JUSTIFICADA (75% cobro) y MOTIVOS_PERSONALES (100% cobro); NO_JUSTIFICADA
--           (0% cobro) se admite en el acto. Al insertar en 'ausencia', dispara el trigger
--           de recolocación automática.
-- -------------------------------------------------------------------------------------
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
        -- Las faltas no justificadas (0% cobro) pueden registrarse en el momento para no bloquear la cobertura del puesto.
        SET v_porcentaje = 0.00;
    ELSE
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Error: Tipo de ausencia no valido.';
    END IF;

    -- Al insertar la ausencia, el trigger trg_ausencia_recolocar_horario marca 'AUSENTE'
    -- al empleado afectado. Si en ese puesto aún queda >= 1 persona activa, se deja como está;
    -- si faltan las 2 personas del puesto (quedan 0), recoloca automáticamente a un compañero habilitado
    -- desde otro puesto que tenga >= 2 personas activas en ese mismo turno.
    INSERT INTO ausencia (
        id_empleado,
        tipo,
        fecha_inicio,
        fecha_fin,
        fecha_notificacion,
        porcentaje_cobro
    ) VALUES (
        p_id_empleado_baja,
        p_tipo_ausencia,
        p_fecha_baja,
        p_fecha_baja,
        p_fecha_hora_aviso,
        v_porcentaje
    );

    COMMIT;
END$$

-- -------------------------------------------------------------------------------------
-- SP 4: sp_calcular_nomina_mensual(p_id_empresa, p_anio, p_mes)
-- Qué hace: Calcula e inserta/actualiza (ON DUPLICATE KEY UPDATE) la nómina bruta
--           mensual de cada trabajador de una sucursal sumando:
--           a) Horas fichadas * precio_hora vigente + plus del 25% por minutos extra.
--           b) Días de ausencia * 8 h * precio_hora * porcentaje_cobro (100%, 75% o 0%).
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- SP 5: sp_gestionar_baja_o_traslado(p_id_empleado, p_accion, p_id_nueva_sucursal)
-- Qué hace: Gestiona de forma atómica un DESPIDO, BAJA_VOLUNTARIA o TRASLADO_SUCURSAL:
--           1) Cierra el contrato vigente en contrato_empresa (queda en v_historico_trabajadores).
--           2) Deshabilita al trabajador en la matriz (permiso_departamento) de la sucursal origen.
--           3) Si es TRASLADO: abre contrato ACTIVO en destino (conservando antigüedad original)
--              y le habilita 4 puestos iniciales. Si es BAJA/DESPIDO: desactiva su usuario_sesion.
--           4) Limpia sus turnos futuros (>= hoy) en origen y recoloca compañeros si algún puesto
--              se queda con 0 personas activas.
-- -------------------------------------------------------------------------------------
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

    -- 1. Cerrar contrato vigente (queda registrado en el histórico laboral v_historico_trabajadores)
    UPDATE contrato_empresa
       SET fecha_baja = CURDATE(),
           motivo_baja = p_accion
     WHERE id_contrato = v_id_contrato_activo;

    -- 2. Actualizar la matriz (permiso_departamento): deshabilitar en la sucursal que deja
    UPDATE permiso_departamento pd
    INNER JOIN departamento d ON pd.id_departamento = d.id_departamento
       SET pd.puede_trabajar = FALSE
     WHERE pd.id_empleado = p_id_empleado
       AND d.id_empresa = v_id_empresa_anterior;

    IF p_accion = 'TRASLADO_SUCURSAL' THEN
        -- 3A. Abrir nuevo contrato ACTIVO en sucursal destino conservando fecha_registro original
        INSERT INTO contrato_empresa (
            id_empleado, id_empresa, fecha_alta, fecha_baja, motivo_baja
        ) VALUES (
            p_id_empleado, p_id_nueva_sucursal, CURDATE(), NULL, 'ACTIVO'
        );

        -- Habilitar hasta 4 puestos iniciales (y FALSE en el resto) en la sucursal destino si dispone de departamentos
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
        -- 3B. En baja/despido desactivar su inicio de sesión
        UPDATE usuario_sesion
           SET activo = FALSE
         WHERE id_empleado = p_id_empleado;
    END IF;

    -- 4. Liberar/cubrir turnos futuros (>= hoy) en sucursal origen; los pasados quedan hasta pasar a historial (1 año)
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
END$$

-- -------------------------------------------------------------------------------------
-- SP 6: sp_mantenimiento_anual_y_rotacion()
-- Qué hace: Ejecuta el mantenimiento automático diario del sistema:
--           1) Aplica la subida salarial anual del +3% a quien lleve >= 1 año con la misma tarifa.
--           2) Reinicia el ciclo de rotación cuando un trabajador ya pasó por todas sus secciones.
--           3) Envía al historial (en_historial = TRUE) los horarios con >= 1 año de antigüedad.
-- -------------------------------------------------------------------------------------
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

    -- Los horarios se mantienen en activo durante 1 año y luego se envían automáticamente al historial
    UPDATE horario
       SET en_historial = TRUE,
           fecha_envio_historial = NOW()
     WHERE en_historial = FALSE
       AND fecha <= DATE_SUB(CURDATE(), INTERVAL 1 YEAR);

    COMMIT;
END$$

-- -------------------------------------------------------------------------------------
-- SP 7: sp_cambiar_horario_sin_repetir(p_id_empleado, p_id_depto, p_id_turno, p_fecha, p_estado)
-- Qué hace: Permite a RR.HH. cambiar manualmente el puesto/turno de un empleado en un día
--           laborable (L-V), verificando en SQL que esté habilitado en la matriz SI/NO y que
--           no repita el puesto del día laborable anterior. Si el cambio provoca coincidencia
--           con el siguiente día laborable, reajusta automáticamente ese día siguiente.
-- -------------------------------------------------------------------------------------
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

    -- Si en el siguiente día laborable (incluido lunes o inicio del mes siguiente) tenía el mismo puesto,
    -- se reajusta automáticamente para evitar repetir dos días seguidos.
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
END$$

-- -------------------------------------------------------------------------------------
-- SP 8: sp_verificar_login_usuario(p_identificador, p_password) [SQL SECURITY DEFINER]
-- Qué hace: Autentica al empleado por username o DNI sin exponer la tabla usuario_sesion
--           al cliente. Comprueba SHA2(CONCAT(salt, password), 256) dentro de MySQL,
--           protege frente a inyecciones SQL y bloquea la cuenta tras 5 intentos fallidos.
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- SP 9: sp_crear_empleado_completo(...) [SQL SECURITY DEFINER]
-- Qué hace: Da de alta un nuevo trabajador en una sola transacción ACID: inserta en
--           empleado, abre contrato ACTIVO, registra su salario_historico (>= 10 EUR/h),
--           inicializa su matriz de formación (4 puestos SI) y configura su usuario_sesion.
-- -------------------------------------------------------------------------------------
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

    SELECT COUNT(*)
      INTO v_deptos_emp
      FROM departamento
     WHERE id_empresa = p_id_empresa;

    IF v_deptos_emp > 0 THEN
        INSERT IGNORE INTO permiso_departamento (id_empleado, id_departamento, puede_trabajar)
        SELECT v_nuevo_id,
               d_ord.id_departamento,
               IF(d_ord.rn <= 4, TRUE, FALSE)
          FROM (
              SELECT id_departamento,
                     ROW_NUMBER() OVER (ORDER BY id_departamento ASC) AS rn
                FROM departamento
               WHERE id_empresa = p_id_empresa
          ) AS d_ord;
    ELSE
        INSERT IGNORE INTO permiso_departamento (id_empleado, id_departamento, puede_trabajar)
        SELECT v_nuevo_id,
               d_ord.id_departamento,
               IF(d_ord.rn <= 4, TRUE, FALSE)
          FROM (
              SELECT id_departamento,
                     ROW_NUMBER() OVER (ORDER BY id_departamento ASC) AS rn
                FROM departamento
               WHERE id_departamento BETWEEN 1 AND 9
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
END$$

-- -------------------------------------------------------------------------------------
-- SP 10: sp_registrar_o_actualizar_fichaje(...) [SQL SECURITY DEFINER]
-- Qué hace: Registra un fichaje nuevo (generando id_fichaje = YYYYMMDD) o actualiza
--           uno existente, validando que hora_salida > hora_entrada, y al terminar
--           recalcula automáticamente la nómina del mes con sp_calcular_nomina_mensual.
-- -------------------------------------------------------------------------------------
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
END$$

-- -------------------------------------------------------------------------------------
-- SP 11: sp_gestionar_cuenta_usuario(...) [SQL SECURITY DEFINER]
-- Qué hace: Permite a RR.HH. activar/desactivar una cuenta de usuario_sesion,
--           desbloquearla tras 5 intentos fallidos o cambiar su contraseña regenerando
--           un nuevo salt aleatorio y hash SHA-256 en el servidor.
-- -------------------------------------------------------------------------------------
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

    SELECT COUNT(*)
      INTO v_existe
      FROM usuario_sesion
     WHERE id_empleado = p_id_empleado;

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
END$$


-- =====================================================================================
-- 5. LOS 2 EVENTOS PROGRAMADOS (EVENT SCHEDULER EN MYSQL 8.4)
-- =====================================================================================
-- Los eventos funcionan como "tareas cron" internas de MySQL: se ejecutan solos sin
-- que nadie abra Python ni Workbench mientras el servicio MySQL esté encendido.

-- EVENTO 1: El día 1 de cada mes a las 00:00:00 genera automáticamente el cuadrante
--           laboral (L-V) de todas las sucursales con departamentos activos.
CREATE EVENT evt_generar_horario_dia_1
ON SCHEDULE EVERY 1 MONTH
STARTS TIMESTAMP(DATE_FORMAT(DATE_ADD(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01'), '00:00:00')
ON COMPLETION PRESERVE
ENABLE
COMMENT 'Se dispara el dia 1 de cada mes a las 00:00:00 y genera el cuadrante laboral (L-V) sin repetir respecto al cierre del mes anterior'
DO
BEGIN
    DECLARE v_id_empresa INT;
    DECLARE v_fin INT DEFAULT 0;
    DECLARE cur_empresas CURSOR FOR
        SELECT DISTINCT id_empresa FROM departamento ORDER BY id_empresa;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_fin = 1;

    OPEN cur_empresas;
    bucle_sucursales: LOOP
        FETCH cur_empresas INTO v_id_empresa;
        IF v_fin = 1 THEN
            LEAVE bucle_sucursales;
        END IF;
        CALL sp_generar_horario_mes_completo(v_id_empresa, YEAR(CURDATE()), MONTH(CURDATE()));
    END LOOP bucle_sucursales;
    CLOSE cur_empresas;
END$$

-- EVENTO 2: Todos los días a las 01:00:00 aplica las subidas salariales del +3% anual,
--           reinicia ciclos de rotación completados y archiva en historial horarios >= 1 año.
CREATE EVENT evt_mantenimiento_diario_sistema
ON SCHEDULE EVERY 1 DAY
STARTS TIMESTAMP(DATE_ADD(CURDATE(), INTERVAL 1 DAY), '01:00:00')
ON COMPLETION PRESERVE
ENABLE
COMMENT 'Se dispara cada 24 horas para aplicar subidas salariales anuales del 3%, limpiar ciclos de rotacion y archivar horarios >= 1 año en historial'
DO
BEGIN
    CALL sp_mantenimiento_anual_y_rotacion();
END$$

DELIMITER ;


-- =====================================================================================
-- 6. POBLACIÓN DE DATOS DE PRUEBA (SEPARADA EN '03b_datos_prueba_inserts.sql')
-- =====================================================================================
-- Los INSERT y la carga inicial de datos (>= 15 registros por tabla, Octubre 2026,
-- muestra histórica 2025-10-15, fichajes, nóminas y accesos RFID) se han separado en
-- el archivo independiente: 03b_datos_prueba_inserts.sql
--
-- Para cargar los datos tras ejecutar este script principal:
--   SOURCE C:/Users/theki/Desktop/proyecto_sql/03b_datos_prueba_inserts.sql;
-- =====================================================================================

-- =====================================================================================
-- 7. LAS 12 VISTAS (DICCIONARIO DE DATOS + OPERATIVAS + HISTÓRICOS + PORTAL + NÓMINAS)
-- =====================================================================================
-- Las vistas son consultas guardadas en MySQL que actúan como "tablas virtuales":
-- simplifican las lecturas desde Python y ocultan columnas sensibles (como hashes).

-- Vista 1 (Diccionario): Resumen de las 17 tablas base (motor InnoDB, tamaño en KB y colación)
CREATE OR REPLACE VIEW info_tablas AS
SELECT
    TABLE_NAME AS nombre_tabla,
    ENGINE AS motor_almacenamiento,
    TABLE_ROWS AS filas_estimadas_estadistica,
    ROUND((DATA_LENGTH + INDEX_LENGTH) / 1024, 2) AS tamano_kb,
    TABLE_COLLATION AS colacion,
    CREATE_TIME AS fecha_creacion
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'sistema_horarios_pro'
  AND TABLE_TYPE = 'BASE TABLE'
ORDER BY TABLE_NAME;

-- Vista 2 (Auditoría): Cuenta exacta de registros en las 17 tablas (comprueba el mínimo >= 15)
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
SELECT 'usuario_sesion'           AS tabla, COUNT(*) AS total_registros, IF(COUNT(*) >= 15, 'CUMPLE (>=15)', 'NO CUMPLE') AS auditoria FROM usuario_sesion;

-- Vista 3 (Diccionario): Estructura completa de columnas, tipos de dato, PK y FK de toda la BD
CREATE OR REPLACE VIEW estructura_bbdd AS
SELECT
    c.TABLE_NAME AS tabla,
    c.ORDINAL_POSITION AS posicion,
    c.COLUMN_NAME AS columna,
    c.COLUMN_TYPE AS tipo_dato,
    c.IS_NULLABLE AS admite_nulos,
    c.COLUMN_KEY AS tipo_clave,
    c.COLUMN_DEFAULT AS valor_por_defecto,
    c.EXTRA AS extra,
    kcu.REFERENCED_TABLE_NAME AS tabla_referenciada_fk,
    kcu.REFERENCED_COLUMN_NAME AS columna_referenciada_fk
FROM information_schema.COLUMNS c
LEFT JOIN information_schema.KEY_COLUMN_USAGE kcu
       ON c.TABLE_SCHEMA = kcu.TABLE_SCHEMA
      AND c.TABLE_NAME = kcu.TABLE_NAME
      AND c.COLUMN_NAME = kcu.COLUMN_NAME
      AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
WHERE c.TABLE_SCHEMA = 'sistema_horarios_pro'
ORDER BY c.TABLE_NAME, c.ORDINAL_POSITION;

-- Vista 4 (Operativa con CTE Recursiva): Detecta huecos sin cubrir (L-V) frente a necesidad_turno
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
    cal.fecha,
    e.nombre,
    d.id_departamento,
    d.nombre,
    t.id_turno,
    t.nombre_turno,
    nt.empleados_necesarios
HAVING COUNT(h.id_empleado) < nt.empleados_necesarios
ORDER BY cal.fecha ASC, d.id_departamento ASC, t.id_turno ASC;

-- Vista 5: Matriz 2D de los 9 Puestos del Plano de Fábrica por Empleado (solo ACTIVOS en Sucursal 1)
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
ORDER BY e.id_empleado ASC;

-- Vista 6: Historial Archivados Exclusivo (>= 1 Año de antigüedad)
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
ORDER BY h.fecha DESC, t.id_turno ASC, e.id_empleado ASC;

-- Vista 7 (Portal Usuario): Ficha Personal, Contrato, Salario y Cuenta de Sesión (sin hashes)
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
ORDER BY e.id_empleado ASC;

-- Vista 8 (Portal Usuario): Horario Individual L-V y Recolocaciones por Trabajador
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
ORDER BY h.fecha ASC, t.id_turno ASC;

-- Vista 9 (Portal Usuario): Fichajes y Desglose de Sueldo por Horas Trabajadas (UDF fn_horas_trabajadas)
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
ORDER BY f.hora_entrada DESC, f.id_fichaje DESC, f.id_empleado ASC;

-- Vista 10 (Portal Usuario): Accesos a Salas y Autorizaciones por Trabajador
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
ORDER BY az.fecha_hora DESC, az.id_acceso DESC;

-- Vista 11: Resumen Mensual de Sueldo Calculado en SQL (Horas Fichadas + Plus +25% + Nómina)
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
ORDER BY per.anio DESC, per.mes DESC, e.id_empleado ASC;

-- Vista 12: Histórico Laboral de Trabajadores (Altas, Traslados entre Sucursales, Despidos y Bajas)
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
         ce.id_contrato DESC;


-- =====================================================================================
-- 8. LAS 14 CONSULTAS ANALÍTICAS (SEPARADAS EN '03c_consultas_analiticas_select.sql')
-- =====================================================================================
-- Las 14 consultas SELECT analíticas (10 originales + 4 nuevas de Riesgo PRL,
-- Centros de Coste, Estabilidad Operativa y Seguridad Integral) se han separado en
-- el archivo independiente: 03c_consultas_analiticas_select.sql
--
-- Para ejecutarlas tras cargar el esquema y los datos de prueba:
--   SOURCE C:/Users/theki/Desktop/proyecto_sql/03c_consultas_analiticas_select.sql;
-- =====================================================================================

-- =====================================================================================
-- 9. SEGURIDAD POR ROLES (DCL EN MYSQL 8.4)
-- =====================================================================================
-- Separamos completamente los permisos en dos roles de servidor:
--   1) 'administrador' (usuario 'admin_rrhh'): control total sobre sistema_horarios_pro.
--   2) 'usuario' (usuario 'empleado_terminal'): principio de mínimo privilegio.
--      Puede consultar sus vistas, fichar (fichaje) y pasar puerta (acceso_zona), pero
--      NO tiene SELECT sobre 'usuario_sesion' (las contraseñas/hashes nunca salen de MySQL;
--      solo puede llamar a sp_verificar_login_usuario con SQL SECURITY DEFINER).

-- Limpieza previa para que el script sea 100 % re-ejecutable sin errores
DROP USER IF EXISTS 'admin_rrhh'@'localhost';
DROP USER IF EXISTS 'empleado_terminal'@'localhost';
DROP ROLE IF EXISTS 'administrador';
DROP ROLE IF EXISTS 'usuario';

CREATE ROLE 'administrador';
CREATE ROLE 'usuario';

GRANT ALL PRIVILEGES ON sistema_horarios_pro.* TO 'administrador' WITH GRANT OPTION;

-- Principio de mínimo privilegio para 'usuario': lectura en tablas operativas y vistas,
-- EXCLUYENDO acceso directo SELECT a 'usuario_sesion' (hashes/salts protegidos en el servidor).
GRANT SELECT ON sistema_horarios_pro.empresa                  TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.departamento             TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.zona                     TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.turno                    TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.necesidad_turno          TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.empleado                 TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.contrato_empresa         TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.ausencia                 TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.permiso_departamento     TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.contabilizacion_rotacion TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.horario                  TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.fichaje                  TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.salario_historico        TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.nomina                   TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.excepcion_acceso         TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.acceso_zona              TO 'usuario';

GRANT SELECT ON sistema_horarios_pro.info_tablas              TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.registros_tablas         TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.estructura_bbdd          TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.v_huecos_sin_cubrir      TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.v_matriz_puestos_plano   TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.v_historial_horarios     TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.v_usuario_mi_ficha       TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.v_usuario_mi_horario     TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.v_usuario_mis_fichajes   TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.v_usuario_mis_accesos    TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.v_resumen_sueldo_mensual TO 'usuario';
GRANT SELECT ON sistema_horarios_pro.v_historico_trabajadores TO 'usuario';

GRANT INSERT, UPDATE ON sistema_horarios_pro.fichaje          TO 'usuario';
GRANT INSERT ON sistema_horarios_pro.acceso_zona              TO 'usuario';
GRANT EXECUTE ON FUNCTION sistema_horarios_pro.fn_horas_trabajadas            TO 'usuario';
GRANT EXECUTE ON FUNCTION sistema_horarios_pro.fn_porcentaje_accesos_permitidos TO 'usuario';
GRANT EXECUTE ON FUNCTION sistema_horarios_pro.fn_obtener_depto_rotacion      TO 'usuario';
GRANT EXECUTE ON PROCEDURE sistema_horarios_pro.sp_verificar_login_usuario        TO 'usuario';
GRANT EXECUTE ON PROCEDURE sistema_horarios_pro.sp_registrar_o_actualizar_fichaje TO 'usuario';

-- Creación de las 2 cuentas de conexión reales para MySQL Workbench / aplicación Python:
CREATE USER 'admin_rrhh'@'localhost' IDENTIFIED BY 'AdminRRHH_2026!';
CREATE USER 'empleado_terminal'@'localhost' IDENTIFIED BY 'TerminalLector_2026!';

-- Asignación de cada rol a su cuenta y activación por defecto al iniciar sesión:
GRANT 'administrador' TO 'admin_rrhh'@'localhost';
GRANT 'usuario' TO 'empleado_terminal'@'localhost';

SET DEFAULT ROLE 'administrador' TO 'admin_rrhh'@'localhost';
SET DEFAULT ROLE 'usuario' TO 'empleado_terminal'@'localhost';

-- Recarga inmediata de la tabla de privilegios de MySQL
FLUSH PRIVILEGES;
