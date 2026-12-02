"""Panel en vivo del agente de Bodega El Sol.

Uso:
    python panel.py           # abre http://127.0.0.1:5000
    python demo.py            # (en otra terminal) corre el día y el panel lo muestra en vivo

El panel lee estado.json, que la simulación actualiza cada minuto. También
puede iniciar el día en vivo desde el propio botón del panel.
"""
from __future__ import annotations

import json
import os
import threading

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

ESTADO_PATH = "estado.json"
_hilo = None
_lock = threading.Lock()


def leer_estado() -> dict:
    try:
        with open(ESTADO_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"nombre": "Bodega El Sol", "minuto": 0, "ventas_dia": 0.0,
                "productos": [], "pedidos": [], "ordenes_compra": [],
                "chat": [], "alertas": [], "decisiones": [],
                "decisiones_total": 0, "mensajes_pendientes": 0,
                "usa_gemini": False, "sin_datos": True}


def _correr_dia_en_vivo():
    from agente import Agente
    from simulacion import correr_dia
    from tienda import Tienda
    tienda = Tienda()
    agente = Agente(tienda)
    correr_dia(tienda, agente, delay=1.0)


@app.route("/")
def index():
    return render_template("panel.html")


@app.route("/api/estado")
def api_estado():
    return jsonify(leer_estado())


@app.route("/api/iniciar", methods=["POST"])
def api_iniciar():
    global _hilo
    with _lock:
        if _hilo and _hilo.is_alive():
            return jsonify({"ok": False, "msg": "El día ya está corriendo"})
        _hilo = threading.Thread(target=_correr_dia_en_vivo, daemon=True)
        _hilo.start()
    return jsonify({"ok": True, "msg": "Día iniciado"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
