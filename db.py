"""
JMPV Petrol - Lógica de base de datos y reglas de negocio.
"""
import sqlite3
from datetime import datetime, timedelta
from flask import g

DATABASE = "jmpv_petrol.db"


# ------------------------------------------------------------------
# Conexión
# ------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Crea las tablas y una empresa por defecto si no existe."""
    db = get_db()
    with open("schema.sql", "r", encoding="utf-8") as f:
        db.executescript(f.read())
    # Empresa por defecto
    row = db.execute("SELECT COUNT(*) c FROM empresa").fetchone()
    if row["c"] == 0:
        db.execute(
            """INSERT INTO empresa
               (nombre, nit, direccion, ciudad, contacto,
                factor_holgura, dias_evaluacion, cupo_base_inicial)
               VALUES (?,?,?,?,?,?,?,?)""",
            ("JMPV Petrol", "0000000000", "Av. Principal #100", "Sucre",
             "70000000", 0.10, 28, 50.0),
        )
        db.commit()


# ------------------------------------------------------------------
# Helpers de empresa
# ------------------------------------------------------------------
def get_empresa():
    return get_db().execute("SELECT * FROM empresa LIMIT 1").fetchone()


# ------------------------------------------------------------------
# Stock de un tanque (ingresos - ventas + stock_inicial)
# ------------------------------------------------------------------
def stock_actual(tanque_id):
    db = get_db()
    t = db.execute("SELECT stock_inicial FROM tanque WHERE id=?", (tanque_id,)).fetchone()
    if t is None:
        return 0.0
    ing = db.execute("SELECT COALESCE(SUM(litros),0) s FROM ingreso WHERE tanque_id=?",
                     (tanque_id,)).fetchone()["s"]
    ven = db.execute("SELECT COALESCE(SUM(litros),0) s FROM venta WHERE tanque_id=?",
                     (tanque_id,)).fetchone()["s"]
    return t["stock_inicial"] + ing - ven


# ------------------------------------------------------------------
# REGLA DE NEGOCIO: cálculo del cupo semanal permitido
# ------------------------------------------------------------------
def calcular_limite(cliente_id):
    """
    Devuelve un dict con:
      - promedio_semanal
      - limite (promedio + holgura)
      - es_nuevo (bool)
    """
    db = get_db()
    emp = get_empresa()
    dias = emp["dias_evaluacion"]
    holgura = emp["factor_holgura"]
    cupo_base = emp["cupo_base_inicial"]

    desde = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d %H:%M:%S")
    fila = db.execute(
        "SELECT COALESCE(SUM(litros),0) total, COUNT(*) n "
        "FROM venta WHERE cliente_id=? AND fecha >= ?",
        (cliente_id, desde),
    ).fetchone()

    total = fila["total"]
    if fila["n"] == 0 or total == 0:
        # Cliente nuevo / sin historial en el periodo
        return {"promedio_semanal": 0.0, "limite": cupo_base, "es_nuevo": True}

    semanas = max(dias / 7.0, 1)
    promedio = total / semanas
    limite = promedio * (1 + holgura)
    return {"promedio_semanal": round(promedio, 2),
            "limite": round(limite, 2),
            "es_nuevo": False}
