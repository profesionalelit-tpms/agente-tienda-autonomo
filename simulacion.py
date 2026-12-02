"""Simulación de un día completo de tienda, comprimido en ~2 minutos.

Un "minuto simulado" = 1 segundo real. En cada minuto: llegan ventas y
mensajes según la línea de tiempo, y el agente hace su ciclo
SENTIR → PENSAR → ACTUAR → EXPLICAR. El estado vivo se escribe a
estado.json para que el panel lo muestre en tiempo real.
"""
from __future__ import annotations

import json
import time

from agente import Agente
from tienda import MENSAJES_INICIALES, VENTAS_DEL_DIA, Tienda

FIN_DIA = 100  # minutos simulados (8:00 → ~18:00)


def correr_dia(tienda: Tienda, agente: Agente, delay: float = 1.0,
               on_tick=None, estado_path: str = "estado.json"):
    """Corre el día entero. on_tick(minuto, tienda, decisiones_nuevas) se
    llama tras cada minuto. Devuelve el resumen del día."""
    eventos_ventas = sorted(VENTAS_DEL_DIA)
    eventos_msg = sorted(MENSAJES_INICIALES)
    iv = im = 0
    log_eventos = []

    for minuto in range(0, FIN_DIA + 1):
        tienda.minuto = minuto
        while iv < len(eventos_ventas) and eventos_ventas[iv][0] == minuto:
            _, sku, cant, canal = eventos_ventas[iv]
            v = tienda.registrar_venta(sku, cant, canal)
            log_eventos.append({"minuto": minuto, "tipo": "venta", **v})
            iv += 1
        while im < len(eventos_msg) and eventos_msg[im][0] == minuto:
            _, remitente, texto = eventos_msg[im]
            tienda.recibir_mensaje(remitente, texto)
            log_eventos.append({"minuto": minuto, "tipo": "mensaje",
                                "remitente": remitente, "texto": texto})
            im += 1
        nuevas = agente.ciclo()
        _guardar_estado(tienda, agente, estado_path)
        if on_tick:
            on_tick(minuto, tienda, nuevas)
        if delay:
            time.sleep(delay)

    por_tipo: dict[str, int] = {}
    for d in agente.decisiones:
        por_tipo[d.tipo] = por_tipo.get(d.tipo, 0) + 1
    resumen = {
        "ventas_dia": tienda.ventas_dia,
        "decisiones_total": len(agente.decisiones),
        "decisiones_por_tipo": por_tipo,
        "mensajes_respondidos": sum(1 for m in tienda.mensajes if m["respondido"]),
        "ordenes_compra": len(tienda.ordenes_compra),
        "alertas": len(tienda.alertas),
        "decisiones": [d.to_dict() for d in agente.decisiones],
        "eventos": log_eventos,
    }
    with open("decisiones.json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)
    return resumen


def _guardar_estado(tienda: Tienda, agente: Agente, ruta: str):
    estado = tienda.to_dict()
    estado["decisiones"] = [d.to_dict() for d in agente.decisiones]
    estado["decisiones_total"] = len(agente.decisiones)
    estado["usa_gemini"] = agente.usa_gemini
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False)


def hora_simulada(minuto: int) -> str:
    h = 8 + minuto // 60
    m = minuto % 60
    return f"{h:02d}:{m:02d}"
