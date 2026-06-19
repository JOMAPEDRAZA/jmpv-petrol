-- ============================================================
--  JMPV Petrol - Esquema de Base de Datos (SQLite)
--  Tablas: empresa, tanque, cliente, ingreso, venta
-- ============================================================

PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------
-- Tabla EMPRESA (configuración global del sistema)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS empresa (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre              TEXT    NOT NULL,
    nit                 TEXT    NOT NULL,
    direccion           TEXT,
    ciudad              TEXT,
    contacto            TEXT,
    -- Parámetros de control
    factor_holgura      REAL    NOT NULL DEFAULT 0.10,   -- 10% sobre el promedio
    dias_evaluacion     INTEGER NOT NULL DEFAULT 28,     -- 4 semanas
    cupo_base_inicial   REAL    NOT NULL DEFAULT 50.0    -- litros para cliente nuevo
);

-- ------------------------------------------------------------
-- Tabla TANQUE
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tanque (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    identificador       TEXT    NOT NULL UNIQUE,         -- Ej. T-01
    tipo_carburante     TEXT    NOT NULL CHECK (tipo_carburante IN ('Gasolina','Diesel')),
    capacidad_maxima    REAL    NOT NULL,
    stock_minimo        REAL    NOT NULL DEFAULT 0,
    stock_inicial       REAL    NOT NULL DEFAULT 0       -- carga inicial al crear el tanque
);

-- ------------------------------------------------------------
-- Tabla CLIENTE
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cliente (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ci_nit              TEXT    NOT NULL,
    nombre              TEXT    NOT NULL,
    placa               TEXT    NOT NULL UNIQUE,
    tipo_cliente        TEXT    NOT NULL CHECK (tipo_cliente IN ('Particular','Transporte Publico','Empresa')),
    estado              TEXT    NOT NULL DEFAULT 'Activo' CHECK (estado IN ('Activo','Suspendido')),
    fecha_registro      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ------------------------------------------------------------
-- Tabla INGRESO (abastecimiento de tanques)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ingreso (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    tanque_id           INTEGER NOT NULL,
    litros              REAL    NOT NULL CHECK (litros > 0),
    nro_factura         TEXT,
    fecha               TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (tanque_id) REFERENCES tanque(id) ON DELETE CASCADE
);

-- ------------------------------------------------------------
-- Tabla VENTA (salida / venta controlada)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS venta (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id          INTEGER NOT NULL,
    tanque_id           INTEGER NOT NULL,
    litros              REAL    NOT NULL CHECK (litros > 0),
    litros_solicitados  REAL    NOT NULL,                -- lo que pidió el cliente
    limitada            INTEGER NOT NULL DEFAULT 0,      -- 1 si se aplicó el tope
    promedio_semanal    REAL    NOT NULL DEFAULT 0,
    limite_permitido    REAL    NOT NULL DEFAULT 0,
    fecha               TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (cliente_id) REFERENCES cliente(id) ON DELETE CASCADE,
    FOREIGN KEY (tanque_id)  REFERENCES tanque(id)  ON DELETE CASCADE
);
