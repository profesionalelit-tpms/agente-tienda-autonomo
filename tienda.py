"""Tienda simulada: Bodega El Sol (Pichanaki, Perú — ficticia).

Datos realistas en soles. La tienda vive en memoria: el agente la observa
(SENTIR), decide (PENSAR), actúa (ACTUAR) y explica (EXPLICAR).
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field


PRODUCTOS_INICIALES = [
    # sku, nombre, precio S/, stock, ventas/semana, ventas últimos 30 días, proveedor, lead time (días)
    ("ARZ-5K", "Arroz 5 kg", 28.50, 40, 25, 102, "Molino Andino", 3),
    ("AZU-1K", "Azúcar 1 kg", 4.20, 60, 30, 118, "AgroLima", 2),
    ("ACE-1L", "Aceite 1 L", 9.80, 8, 12, 48, "PalmaSelva", 3),
    ("LEC-1L", "Leche 1 L", 4.50, 25, 20, 81, "Lácteos Junín", 2),
    ("HUE-12", "Huevos x12", 7.00, 15, 18, 72, "Granja El Sol", 2),
    ("FID-500", "Fideos 500 g", 3.20, 50, 22, 90, "Molino Andino", 3),
    ("ATU-170", "Atún 170 g", 5.50, 6, 10, 41, "PescaPerú", 4),
    ("CAF-200", "Café 200 g", 16.90, 3, 8, 33, "Café Chanchamayo", 4),
    ("GAL-150", "Galletas 150 g", 2.50, 45, 15, 60, "DulcesPerú", 3),
    ("DET-1K", "Detergente 1 kg", 12.00, 20, 9, 36, "LimpiaHogar", 5),
    ("JAB-90", "Jabón 90 g", 2.00, 70, 12, 49, "LimpiaHogar", 5),
    ("PH-4R", "Papel higiénico x4", 6.50, 30, 14, 55, "PapelAndino", 3),
    ("MER-SAU", "Mermelada de saúco", 8.00, 18, 0, 0, "FrutasSelva", 7),
]

PEDIDOS_INICIALES = [
    # id, cliente, items [(sku, cant)], total, estado, prometido, canal
    (1041, "Lucía", [("CAF-200", 2), ("ARZ-5K", 1)], 62.30, "en camino", "ayer", "WhatsApp"),
    (1042, "Juan", [("ACE-1L", 3)], 29.40, "preparando", "hoy", "Web"),
    (1043, "María", [("DET-1K", 1)], 12.00, "entregado", "ayer", "Tienda"),
    (1044, "Carlos", [("ARZ-5K", 2)], 57.00, "pendiente", "hoy", "WhatsApp"),
    (1045, "Ana", [("ATU-170", 2)], 11.00, "enviado", "hoy", "Web"),
]

MENSAJES_INICIALES = [
    # (minuto simulado, remitente, texto)
    (8, "María", "Hola, ¿tienen arroz de 5 kilos?"),
    (22, "Juan", "¿Cuándo llega mi pedido 1042?"),
    (35, "Lucía", "¿El café tiene alguna oferta?"),
    (48, "Carlos", "¿Hacen envíos a La Merced? ¿Cuánto cuesta?"),
    (62, "Ana", "Quiero 2 aceites, ¿tienen stock?"),
    (75, "Pedro", "¿A qué hora cierran hoy?"),
]

VENTAS_DEL_DIA = [
    # (minuto simulado, sku, cantidad, canal) — ventas que llegan solas
    (12, "ACE-1L", 2, "Tienda"),
    (18, "LEC-1L", 4, "WhatsApp"),
    (28, "HUE-12", 5, "Tienda"),
    (41, "ARZ-5K", 3, "Web"),
    (55, "CAF-200", 1, "Tienda"),
    (68, "AZU-1K", 6, "Tienda"),
    (82, "HUE-12", 4, "WhatsApp"),
    (90, "ATU-170", 2, "Web"),
]

ZONAS_ENVIO = {"Pichanaki": 0.0, "La Merced": 5.0, "Satipo": 8.0, "Sangani": 6.0}


@dataclass
class Producto:
    sku: str
    nombre: str
    precio: float
    stock: int
    ventas_semana: int
    ventas_30d: int
    proveedor: str
    lead_time_dias: int
    descuento_pct: int = 0

    @property
    def punto_reposicion(self) -> float:
        """Stock mínimo antes de pedir: demanda durante el lead time + medio semana de colchón."""
        return self.ventas_semana * (self.lead_time_dias / 7.0) + self.ventas_semana * 0.5

    @property
    def estado(self) -> str:
        if self.ventas_30d == 0:
            return "muerto"
        if self.stock <= 0:
            return "agotado"
        if self.stock <= self.punto_reposicion * 0.6:
            return "critico"
        if self.stock <= self.punto_reposicion:
            return "bajo"
        return "ok"

    def to_dict(self) -> dict:
        return {
            "sku": self.sku, "nombre": self.nombre, "precio": self.precio,
            "stock": self.stock, "ventas_semana": self.ventas_semana,
            "ventas_30d": self.ventas_30d, "proveedor": self.proveedor,
            "descuento_pct": self.descuento_pct, "estado": self.estado,
            "punto_reposicion": round(self.punto_reposicion, 1),
        }


@dataclass
class Pedido:
    id: int
    cliente: str
    items: list
    total: float
    estado: str
    prometido: str
    canal: str

    def to_dict(self) -> dict:
        return {"id": self.id, "cliente": self.cliente, "items": self.items,
                "total": self.total, "estado": self.estado,
                "prometido": self.prometido, "canal": self.canal}


class Tienda:
    """Estado vivo de la tienda. Todo lo que el agente puede ver y tocar."""

    def __init__(self):
        self.nombre = "Bodega El Sol"
        self.productos = {p[0]: Producto(*p) for p in PRODUCTOS_INICIALES}
        self.pedidos = [Pedido(*p) for p in PEDIDOS_INICIALES]
        self.ordenes_compra = []   # órdenes que el agente crea al reponer
        self.mensajes = []         # chat entrante: {id, minuto, remitente, texto, respondido, respuesta}
        self.chat = []             # historial visible del chat
        self.alertas = []          # alertas para el dueño
        self.ventas_dia = 0.0
        self.minuto = 0
        self._msg_id = 0

    # ---- acciones que el mundo hace (ventas, mensajes que llegan) ----
    def registrar_venta(self, sku: str, cantidad: int, canal: str) -> dict:
        p = self.productos[sku]
        p.stock = max(0, p.stock - cantidad)
        p.ventas_30d += cantidad
        monto = round(p.precio * cantidad, 2)
        self.ventas_dia = round(self.ventas_dia + monto, 2)
        return {"sku": sku, "producto": p.nombre, "cantidad": cantidad,
                "monto": monto, "canal": canal, "stock_restante": p.stock}

    def recibir_mensaje(self, remitente: str, texto: str) -> dict:
        self._msg_id += 1
        m = {"id": self._msg_id, "minuto": self.minuto, "remitente": remitente,
             "texto": texto, "respondido": False, "respuesta": None}
        self.mensajes.append(m)
        self.chat.append({"quien": remitente, "texto": texto, "tipo": "cliente"})
        return m

    def to_dict(self) -> dict:
        return {
            "nombre": self.nombre,
            "minuto": self.minuto,
            "ventas_dia": self.ventas_dia,
            "productos": [p.to_dict() for p in self.productos.values()],
            "pedidos": [p.to_dict() for p in self.pedidos],
            "ordenes_compra": self.ordenes_compra,
            "chat": self.chat[-30:],
            "alertas": self.alertas[-10:],
            "mensajes_pendientes": sum(1 for m in self.mensajes if not m["respondido"]),
        }


def cargar_tienda_desde_json(ruta: str) -> Tienda:
    """Permite arrancar la tienda desde un JSON (datos/tienda.json)."""
    t = Tienda()
    with open(ruta, encoding="utf-8") as f:
        data = json.load(f)
    t.productos = {p["sku"]: Producto(**{k: p[k] for k in
                    ("sku", "nombre", "precio", "stock", "ventas_semana",
                     "ventas_30d", "proveedor", "lead_time_dias")})
                   for p in data["productos"]}
    t.pedidos = [Pedido(**p) for p in data["pedidos"]]
    return t
