-- ============================================================================
-- UF02 - EJERCICIO 5: EMPRESA DE TRANSPORTE DE MERCANCÍAS
-- ============================================================================
--
-- 1. DISEÑO CONCEPTUAL (MODELO ER EXTENDIDO)
-- ----------------------------------------------------------------------------
-- * Vehículo (superclase): matricula (PK), marca, modelo, anio
--   Especialización total y disjunta:
--     - Camión: tonelaje_maximo
--     - Furgoneta: capacidad_m3
-- * Empleado (superclase): dni (PK), nombre, apellidos, telefono
--   Especialización total y disjunta:
--     - Conductor: num_carnet, categoria
--     - Administrativo: departamento
-- * Viaje (entidad fuerte): num_viaje (PK), fecha_salida, origen, destino
--     - Relación 1:N con Conductor (un conductor realiza varios viajes)
--     - Relación 1:N con Vehículo (un vehículo realiza varios viajes)
-- * Tramo (entidad débil dependiente de Viaje): num_orden (discriminador),
--   distancia_km, fecha_inicio, fecha_fin. ON DELETE CASCADE.
-- * Gestión de Viajes (relación N:M entre Administrativo y Viaje).
--
-- 2. MODELO RELACIONAL (3FN)
-- ----------------------------------------------------------------------------
-- VEHICULO (matricula [PK], marca, modelo, anio)
-- CAMION (matricula [PK, FK -> VEHICULO], tonelaje_maximo)
-- FURGONETA (matricula [PK, FK -> VEHICULO], capacidad_m3)
-- EMPLEADO (dni [PK], nombre, apellidos, telefono)
-- CONDUCTOR (dni [PK, FK -> EMPLEADO], num_carnet, categoria)
-- ADMINISTRATIVO (dni [PK, FK -> EMPLEADO], departamento)
-- VIAJE (num_viaje [PK], fecha_salida, origen, destino,
--        dni_conductor [FK -> CONDUCTOR], matricula_vehiculo [FK -> VEHICULO])
-- TRAMO (num_viaje [PK, FK -> VIAJE], num_orden [PK], distancia_km,
--        fecha_inicio, fecha_fin)
-- GESTION_VIAJE (dni_administrativo [PK, FK -> ADMINISTRATIVO],
--                num_viaje [PK, FK -> VIAJE])
-- ============================================================================

CREATE DATABASE IF NOT EXISTS empresa_transporte;
USE empresa_transporte;

CREATE TABLE vehiculo (
    matricula VARCHAR(15) PRIMARY KEY,
    marca VARCHAR(50) NOT NULL,
    modelo VARCHAR(50) NOT NULL,
    anio YEAR NOT NULL
);

CREATE TABLE camion (
    matricula VARCHAR(15) PRIMARY KEY,
    tonelaje_maximo DECIMAL(6,2) NOT NULL,
    FOREIGN KEY (matricula) REFERENCES vehiculo(matricula) ON DELETE CASCADE
);

CREATE TABLE furgoneta (
    matricula VARCHAR(15) PRIMARY KEY,
    capacidad_m3 DECIMAL(5,2) NOT NULL,
    FOREIGN KEY (matricula) REFERENCES vehiculo(matricula) ON DELETE CASCADE
);

CREATE TABLE empleado (
    dni VARCHAR(15) PRIMARY KEY,
    nombre VARCHAR(50) NOT NULL,
    apellidos VARCHAR(100) NOT NULL,
    telefono VARCHAR(20)
);

CREATE TABLE conductor (
    dni VARCHAR(15) PRIMARY KEY,
    num_carnet VARCHAR(30) NOT NULL UNIQUE,
    categoria VARCHAR(10) NOT NULL,
    FOREIGN KEY (dni) REFERENCES empleado(dni) ON DELETE CASCADE
);

CREATE TABLE administrativo (
    dni VARCHAR(15) PRIMARY KEY,
    departamento VARCHAR(50) NOT NULL,
    FOREIGN KEY (dni) REFERENCES empleado(dni) ON DELETE CASCADE
);

CREATE TABLE viaje (
    num_viaje INT AUTO_INCREMENT PRIMARY KEY,
    fecha_salida DATETIME NOT NULL,
    origen VARCHAR(100) NOT NULL,
    destino VARCHAR(100) NOT NULL,
    dni_conductor VARCHAR(15) NOT NULL,
    matricula_vehiculo VARCHAR(15) NOT NULL,
    FOREIGN KEY (dni_conductor) REFERENCES conductor(dni),
    FOREIGN KEY (matricula_vehiculo) REFERENCES vehiculo(matricula)
);

CREATE TABLE tramo (
    num_viaje INT NOT NULL,
    num_orden INT NOT NULL,
    distancia_km DECIMAL(7,2) NOT NULL,
    fecha_inicio DATETIME NOT NULL,
    fecha_fin DATETIME NOT NULL,
    PRIMARY KEY (num_viaje, num_orden),
    FOREIGN KEY (num_viaje) REFERENCES viaje(num_viaje) ON DELETE CASCADE
);

CREATE TABLE gestion_viaje (
    dni_administrativo VARCHAR(15) NOT NULL,
    num_viaje INT NOT NULL,
    PRIMARY KEY (dni_administrativo, num_viaje),
    FOREIGN KEY (dni_administrativo) REFERENCES administrativo(dni) ON DELETE CASCADE,
    FOREIGN KEY (num_viaje) REFERENCES viaje(num_viaje) ON DELETE CASCADE
);
