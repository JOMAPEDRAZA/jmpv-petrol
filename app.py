"""
JMPV Petrol - Aplicación web de venta controlada de carburantes.
Flask + SQLite + Jinja2.
"""
from flask import (Flask, render_template, request, redirect,
                   url_for, flash, jsonify)
import db as database

app = Flask(__name__)
app.secret_key = "jmpv-petrol-secret-key"

app.teardown_appcontext(database.close_db)


@app.before_request
def _setup():
    # Inicializa la BD en la primera petición
    if not getattr(app, "_db_ready", False):
        database.init_db()
        app._db_ready = True


# ==================================================================
# DASHBOARD
# ==================================================================
@app.route("/")
def index():
    db = database.get_db()
    tanques = db.execute("SELECT * FROM tanque ORDER BY identificador").fetchall()
    tanques_info = []
    for t in tanques:
        stock = database.stock_actual(t["id"])
        tanques_info.append({
            "t": t,
            "stock": round(stock, 2),
            "pct": round(stock / t["capacidad_maxima"] * 100, 1) if t["capacidad_maxima"] else 0,
            "alerta": stock <= t["stock_minimo"],
        })
    n_clientes = db.execute("SELECT COUNT(*) c FROM cliente").fetchone()["c"]
    n_ventas = db.execute("SELECT COUNT(*) c FROM venta").fetchone()["c"]
    return render_template("index.html", tanques=tanques_info,
                           n_clientes=n_clientes, n_ventas=n_ventas,
                           empresa=database.get_empresa())


# ==================================================================
# EMPRESA
# ==================================================================
@app.route("/empresa", methods=["GET", "POST"])
def empresa():
    db = database.get_db()
    emp = database.get_empresa()
    if request.method == "POST":
        db.execute(
            """UPDATE empresa SET nombre=?, nit=?, direccion=?, ciudad=?,
               contacto=?, factor_holgura=?, dias_evaluacion=?, cupo_base_inicial=?
               WHERE id=?""",
            (request.form["nombre"], request.form["nit"], request.form["direccion"],
             request.form["ciudad"], request.form["contacto"],
             float(request.form["factor_holgura"]) / 100.0,
             int(request.form["dias_evaluacion"]),
             float(request.form["cupo_base_inicial"]), emp["id"]),
        )
        db.commit()
        flash("Configuración actualizada.", "ok")
        return redirect(url_for("empresa"))
    return render_template("empresa.html", emp=emp)


# ==================================================================
# TANQUES
# ==================================================================
@app.route("/tanques", methods=["GET", "POST"])
def tanques():
    db = database.get_db()
    if request.method == "POST":
        db.execute(
            """INSERT INTO tanque (identificador, tipo_carburante,
               capacidad_maxima, stock_minimo, stock_inicial)
               VALUES (?,?,?,?,?)""",
            (request.form["identificador"], request.form["tipo_carburante"],
             float(request.form["capacidad_maxima"]),
             float(request.form["stock_minimo"]),
             float(request.form["stock_inicial"])),
        )
        db.commit()
        flash("Tanque registrado.", "ok")
        return redirect(url_for("tanques"))
    rows = db.execute("SELECT * FROM tanque ORDER BY identificador").fetchall()
    lista = [{"t": t, "stock": round(database.stock_actual(t["id"]), 2)} for t in rows]
    return render_template("tanques.html", tanques=lista)


# ==================================================================
# CLIENTES
# ==================================================================
@app.route("/clientes", methods=["GET", "POST"])
def clientes():
    db = database.get_db()
    if request.method == "POST":
        db.execute(
            """INSERT INTO cliente (ci_nit, nombre, placa, tipo_cliente, estado)
               VALUES (?,?,?,?,?)""",
            (request.form["ci_nit"], request.form["nombre"],
             request.form["placa"].upper(), request.form["tipo_cliente"],
             request.form["estado"]),
        )
        db.commit()
        flash("Cliente registrado.", "ok")
        return redirect(url_for("clientes"))
    rows = db.execute("SELECT * FROM cliente ORDER BY nombre").fetchall()
    return render_template("clientes.html", clientes=rows)


# ==================================================================
# INGRESOS (abastecimiento)
# ==================================================================
@app.route("/ingresos", methods=["GET", "POST"])
def ingresos():
    db = database.get_db()
    if request.method == "POST":
        db.execute(
            """INSERT INTO ingreso (tanque_id, litros, nro_factura)
               VALUES (?,?,?)""",
            (int(request.form["tanque_id"]), float(request.form["litros"]),
             request.form["nro_factura"]),
        )
        db.commit()
        flash("Ingreso registrado, stock actualizado.", "ok")
        return redirect(url_for("ingresos"))
    tanques = db.execute("SELECT * FROM tanque ORDER BY identificador").fetchall()
    rows = db.execute(
        """SELECT i.*, t.identificador FROM ingreso i
           JOIN tanque t ON t.id=i.tanque_id
           ORDER BY i.fecha DESC LIMIT 50""").fetchall()
    return render_template("ingresos.html", tanques=tanques, ingresos=rows)


# ==================================================================
# VENTA CONTROLADA (núcleo del sistema)
# ==================================================================
@app.route("/ventas", methods=["GET"])
def ventas():
    db = database.get_db()
    tanques = db.execute("SELECT * FROM tanque ORDER BY identificador").fetchall()
    rows = db.execute(
        """SELECT v.*, c.nombre, c.placa, t.identificador
           FROM venta v JOIN cliente c ON c.id=v.cliente_id
           JOIN tanque t ON t.id=v.tanque_id
           ORDER BY v.fecha DESC LIMIT 50""").fetchall()
    return render_template("ventas.html", tanques=tanques, ventas=rows)


@app.route("/api/consultar_cliente")
def consultar_cliente():
    """Busca cliente por placa y devuelve su límite de compra."""
    db = database.get_db()
    placa = request.args.get("placa", "").upper().strip()
    cli = db.execute("SELECT * FROM cliente WHERE placa=?", (placa,)).fetchone()
    if cli is None:
        return jsonify({"existe": False})
    if cli["estado"] == "Suspendido":
        return jsonify({"existe": True, "suspendido": True,
                        "nombre": cli["nombre"]})
    info = database.calcular_limite(cli["id"])
    return jsonify({
        "existe": True, "suspendido": False,
        "cliente_id": cli["id"], "nombre": cli["nombre"],
        "tipo": cli["tipo_cliente"],
        "promedio_semanal": info["promedio_semanal"],
        "limite": info["limite"], "es_nuevo": info["es_nuevo"],
    })


@app.route("/ventas/procesar", methods=["POST"])
def procesar_venta():
    db = database.get_db()
    placa = request.form["placa"].upper().strip()
    tanque_id = int(request.form["tanque_id"])
    solicitado = float(request.form["litros"])

    # Cliente: se crea automáticamente si no existe
    cli = db.execute("SELECT * FROM cliente WHERE placa=?", (placa,)).fetchone()
    if cli is None:
        cur = db.execute(
            """INSERT INTO cliente (ci_nit, nombre, placa, tipo_cliente, estado)
               VALUES (?,?,?,?,?)""",
            ("S/N", "Cliente " + placa, placa, "Particular", "Activo"))
        db.commit()
        cli = db.execute("SELECT * FROM cliente WHERE id=?", (cur.lastrowid,)).fetchone()

    if cli["estado"] == "Suspendido":
        flash("Cliente SUSPENDIDO. Venta no autorizada.", "error")
        return redirect(url_for("ventas"))

    # Stock disponible
    stock = database.stock_actual(tanque_id)
    if solicitado > stock:
        flash(f"Stock insuficiente en el tanque (disponible: {round(stock,2)} L).", "error")
        return redirect(url_for("ventas"))

    # Cálculo de cupo
    info = database.calcular_limite(cli["id"])
    limite = info["limite"]

    limitada = 0
    litros_vender = solicitado
    if solicitado > limite:
        litros_vender = limite          # se vende sólo el tope permitido
        limitada = 1

    if litros_vender > stock:
        litros_vender = stock

    db.execute(
        """INSERT INTO venta
           (cliente_id, tanque_id, litros, litros_solicitados, limitada,
            promedio_semanal, limite_permitido)
           VALUES (?,?,?,?,?,?,?)""",
        (cli["id"], tanque_id, litros_vender, solicitado, limitada,
         info["promedio_semanal"], limite))
    db.commit()

    if limitada:
        flash(f"Solicitud ({solicitado} L) excede el límite semanal "
              f"({round(limite,2)} L). Se despacharon {round(litros_vender,2)} L.", "warn")
    else:
        flash(f"Venta procesada: {round(litros_vender,2)} L despachados.", "ok")
    return redirect(url_for("ventas"))


if __name__ == "__main__":
    app.run(debug=True)
