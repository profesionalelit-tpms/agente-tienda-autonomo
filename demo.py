"""Demo: un día completo de Bodega El Sol en ~2 minutos.

Uso:
    python demo.py            # corre el día, imprime cada decisión
    python demo.py --rapido   # sin pausas (para pruebas)
"""
from __future__ import annotations

import argparse
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from agente import Agente
from simulacion import correr_dia, hora_simulada
from tienda import Tienda

EMOJI = {"reposicion": "📦", "descuento": "🏷️", "alerta": "🚨",
         "respuesta": "💬", "pedido_listo": "🚚"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapido", action="store_true")
    args = ap.parse_args()

    tienda = Tienda()
    agente = Agente(tienda)
    print("🤖 Agente de Bodega El Sol — día simulado (8:00 → 18:00)")
    print(f"   Gemini para redactar: {'SÍ' if agente.usa_gemini else 'no (plantillas)'}")
    print("   " + "-" * 60)

    def on_tick(minuto, tienda, nuevas):
        for d in nuevas:
            print(f"[{hora_simulada(minuto)}] {EMOJI.get(d.tipo, '•')} {d.titulo}")
            print(f"           👉 {d.explicar}")

    resumen = correr_dia(tienda, agente, delay=0 if args.rapido else 1.0,
                         on_tick=on_tick)

    print("   " + "-" * 60)
    print("📊 RESUMEN DEL DÍA")
    print(f"   Ventas del día: S/ {resumen['ventas_dia']}")
    print(f"   Decisiones del agente: {resumen['decisiones_total']}")
    for tipo, n in sorted(resumen["decisiones_por_tipo"].items()):
        print(f"     - {tipo}: {n}")
    print(f"   Mensajes respondidos: {resumen['mensajes_respondidos']}")
    print(f"   Órdenes de compra creadas: {resumen['ordenes_compra']}")
    print(f"   Alertas al dueño: {resumen['alertas']}")
    print("   Estado final en estado.json · decisiones en decisiones.json")


if __name__ == "__main__":
    main()
