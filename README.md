# ⛽ JMPV Petrol — Sistema de Venta Controlada de Carburantes

Plataforma web para la gestión de inventario y **venta controlada** de carburantes
(Gasolina y Diésel) en una estación de servicio. Aplica un algoritmo de **cupos
dinámicos** basado en el historial de compra de cada cliente para mitigar la
especulación y el sobreabastecimiento.

> Estación: **JMPV Petrol** (iniciales de Jose Maria Pedraza Valverde).

## Stack

- **Backend:** Python + Flask
- **Base de datos:** SQLite
- **Frontend:** Jinja2 (server-side) + JavaScript (consulta de cupo por AJAX)
- **Servidor de producción:** Gunicorn (Render.com)

## Arquitectura

```
Navegador (tablet/terminal)
        │  HTTP
        ▼
   Flask (app.py)  ──────────────┐
        │                        │
   db.py (lógica + reglas)       │  Jinja2 → HTML
        │                        │
   SQLite (jmpv_petrol.db)  ◀────┘
```

La aplicación es monolítica de una sola capa de despliegue: Flask sirve tanto la
API interna (`/api/consultar_cliente`) como las vistas renderizadas. SQLite se
crea automáticamente en el primer arranque a partir de `schema.sql`.

## Modelo de Datos

```
empresa
 └─ parámetros globales (holgura, días de evaluación, cupo base)

tanque ─────────────┐
 ├─ ingreso (FK tanque_id)   → suma al stock
 └─ venta  (FK tanque_id)    → resta del stock
                     │
cliente ─────────────┘
 └─ venta (FK cliente_id)    → historial para el cupo
```

| Tabla    | Claves foráneas                        |
|----------|----------------------------------------|
| empresa  | —                                      |
| tanque   | —                                      |
| cliente  | —                                      |
| ingreso  | `tanque_id → tanque.id`                |
| venta    | `cliente_id → cliente.id`, `tanque_id → tanque.id` |

**Stock actual** de un tanque = `stock_inicial + Σ ingresos − Σ ventas`.

## Regla de negocio (cupo semanal)

```
Pₛ = total de litros comprados en los últimos X días / nº de semanas evaluadas
límite = Pₛ × (1 + factor_holgura)
```

- Periodo por defecto: 28 días (4 semanas).
- Si la solicitud ≤ límite → venta autorizada.
- Si la solicitud > límite → se despacha **solo el tope permitido** y se marca la venta como `limitada`.
- Cliente nuevo / sin historial → se aplica el **cupo base inicial** configurado en el módulo de empresa.

## Ejecutar localmente

```bash
pip install -r requirements.txt
python app.py
# http://127.0.0.1:5000
```

## Desplegar en Render

1. Subir el repositorio a GitHub (público).
2. En Render: **New → Web Service**, conectar el repo.
3. Configuración:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
4. Deploy. La BD SQLite se crea sola en el primer arranque.

## Módulos

- **Configuración de empresa** — datos institucionales y parámetros de control.
- **Tanques** — infraestructura física, stock en tiempo real, alerta de mínimo.
- **Clientes** — padrón con placa, tipo y estado; registro automático en venta.
- **Ingresos** — abastecimiento de tanques desde cisternas.
- **Venta controlada** — núcleo: identifica al cliente, calcula el cupo y despacha.
