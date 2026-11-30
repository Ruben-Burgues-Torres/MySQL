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
--   6. Población de Datos de Prueba (23 operarios de fábrica activos + 1 Admin RR.HH. ID 24 con acceso universal ACCESO_ADMIN, cuadrante rotativo completo de Octubre 2026, muestra histórica 2025-10-15 de los 23 operarios, fichajes, nóminas Ago/Sep/Oct y >= 15 registros en las 17 tablas)
--   7. Las 12 Vistas (Diccionario de Datos + CTE Huecos L-V + Matriz 9 Puestos solo Activos Sucursal 1 + Historial Horarios >= 1 año + Histórico Trabajadores + 4 Vistas Portal Usuario + Resumen Sueldo Mensual)
--   8. Las 10 Consultas Analíticas (JOINs, Subconsultas, CTEs y Window Functions)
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
-- 8. LAS 10 CONSULTAS ANALÍTICAS (SELECT DE AUDITORÍA PARA EXPOSICIÓN)
-- =====================================================================================
-- Estas 10 consultas demuestran técnicas avanzadas de SQL (JOINs, CTEs, subconsultas,
-- funciones ventana DENSE_RANK/LAG/SUM OVER y llamadas a nuestras UDFs).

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
