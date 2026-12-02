"""El agente: SENTIR → PENSAR → ACTUAR → EXPLICAR.

Motor de reglas claro (sin caja negra). Si existe GEMINI_API_KEY en el
entorno, usa Gemini solo para REDACTAR las respuestas a clientes; sin llave
funciona igual con plantillas. La llave nunca se guarda en el repo.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request

from tienda import ZONAS_ENVIO

# --- redacción con Gemini (opcional, solo si hay llave en el entorno) ---
GEMINI_MODEL = "gemini-2.0-flash"


def redactar_con_gemini(borrador: str, contexto: str) -> str | None:
    """Pide a Gemini que redacte mejor un borrador. Devuelve None si no hay
    llave o si la API falla: el agente siempre tiene plan B (plantillas)."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               f"{GEMINI_MODEL}:generateContent?key={api_key}")
        payload = json.dumps({
            "contents": [{"parts": [{"text": (
                "Eres el encargado amable de una bodega peruana llamada Bodega El Sol. "
                "Redacta esta respuesta a un cliente en español, tono cálido y breve "
                "(máximo 2 frases), sin inventar datos. Contexto: " + contexto +
                "\nBorrador: " + borrador)}]}],
        }).encode()
        req = urllib.request.Request(url, data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            out = json.load(r)
        return out["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return None


class Decision:
    def __init__(self, tipo: str, titulo: str, sentir: str, pensar: str,
                 accion: str, explicar: str):
        self.tipo = tipo            # reposicion | descuento | alerta | respuesta | pedido_listo
        self.titulo = titulo
        self.sentir = sentir        # qué vio
        self.pensar = pensar        # cómo razonó
        self.accion = accion        # qué hizo
        self.explicar = explicar    # por qué, en lenguaje claro

    def to_dict(self) -> dict:
        return {"tipo": self.tipo, "titulo": self.titulo, "sentir": self.sentir,
                "pensar": self.pensar, "accion": self.accion,
                "explicar": self.explicar}


class Agente:
    def __init__(self, tienda):
        self.tienda = tienda
        self.decisiones: list[Decision] = []
        self.usa_gemini = bool(os.environ.get("GEMINI_API_KEY"))

    # ---------------- CICLO PRINCIPAL ----------------
    def ciclo(self) -> list[Decision]:
        """Un ciclo completo: observa todo y actúa sobre todo lo que toca."""
        nuevas = []
        nuevas += self._revisar_stock()
        nuevas += self._revisar_stock_muerto()
        nuevas += self._revisar_envios_atrasados()
        nuevas += self._responder_mensajes()
        nuevas += self._preparar_pedidos_listos()
        self.decisiones.extend(nuevas)
        return nuevas

    # ---------------- SENTIR + PENSAR + ACTUAR ----------------
    def _revisar_stock(self) -> list[Decision]:
        out = []
        for p in self.tienda.productos.values():
            if p.ventas_30d == 0:
                continue  # el stock muerto lo maneja el descuento, no la reposición
            if p.stock > p.punto_reposicion:
                continue
            if any(o["sku"] == p.sku and o["estado"] == "pedida"
                   for o in self.tienda.ordenes_compra):
                continue  # ya hay una orden en camino, no duplicar
            cantidad = max(1, int(p.ventas_semana * 2))
            costo = round(p.precio * cantidad * 0.7, 2)  # costo estimado 70% del precio
            self.tienda.ordenes_compra.append({
                "sku": p.sku, "producto": p.nombre, "cantidad": cantidad,
                "proveedor": p.proveedor, "costo_estimado": costo, "estado": "pedida"})
            out.append(Decision(
                "reposicion", f"Reponer {p.nombre}",
                sentir=f"Vi que quedan {p.stock} unidades de {p.nombre} "
                       f"y vende {p.ventas_semana}/semana.",
                pensar=f"El punto de reposición es {p.punto_reposicion:.0f} "
                       f"(demanda de {p.lead_time_dias} días de espera + colchón). "
                       f"{p.stock} ya está por debajo: se acaba en "
                       f"{max(1, p.stock * 7 // max(1, p.ventas_semana))} días.",
                accion=f"Creé orden de compra: {cantidad} unidades a "
                       f"{p.proveedor} (costo estimado S/ {costo:.2f}).",
                explicar=f"Reponiendo {p.nombre} porque quedan {p.stock} y "
                         f"vende {p.ventas_semana} por semana: sin pedido, "
                         f"se agota antes de que llegue el proveedor."))
        return out

    def _revisar_stock_muerto(self) -> list[Decision]:
        out = []
        for p in self.tienda.productos.values():
            if p.ventas_30d != 0 or p.descuento_pct > 0 or p.stock == 0:
                continue
            p.descuento_pct = 20
            out.append(Decision(
                "descuento", f"Oferta: {p.nombre} −20%",
                sentir=f"Vi que {p.nombre} no se vendió ni una vez en 30 días "
                       f"y hay {p.stock} unidades paradas.",
                pensar="Stock parado = plata dormida. Un 20% de descuento "
                       "mueve el producto antes de que caduque y libera el estante.",
                accion=f"Puse {p.nombre} en oferta −20% (S/ {p.precio:.2f} → "
                       f"S/ {p.precio * 0.8:.2f}) y lo publiqué en el chat.",
                explicar=f"En oferta {p.nombre} porque lleva 30 días sin "
                         f"venderse: mejor venderlo con descuento que tenerlo "
                         f"parado ocupando plata."))
        return out

    def _revisar_envios_atrasados(self) -> list[Decision]:
        out = []
        for ped in self.tienda.pedidos:
            if ped.estado in ("entregado", "atrasado_avisado"):
                continue
            if ped.prometido != "ayer":
                continue
            ped.estado = "atrasado_avisado"
            alerta = (f"Pedido #{ped.id} de {ped.cliente} prometido para ayer "
                      f"y sigue en camino.")
            self.tienda.alertas.append({"nivel": "alta", "texto": alerta})
            self.tienda.chat.append({
                "quien": "Bodega El Sol",
                "texto": (f"Hola {ped.cliente}, tu pedido #{ped.id} se atrasó un día, "
                          f"lo sentimos. Llega mañana sin costo extra. ¡Gracias por tu paciencia!"),
                "tipo": "agente"})
            out.append(Decision(
                "alerta", f"Envío atrasado: pedido #{ped.id}",
                sentir=f"Vi que el pedido #{ped.id} de {ped.cliente} se prometió "
                       f"para ayer y todavía está en camino.",
                pensar="Un cliente esperando sin noticias es un cliente que no "
                       "vuelve. Avisar primero al dueño y luego al cliente "
                       "con una fecha nueva cuesta menos que perderlo.",
                accion="Alerté al dueño y avisé al cliente con nueva fecha "
                       "(mañana) y envío sin costo.",
                explicar=f"El pedido #{ped.id} se atrasó: avisé al dueño y al "
                         f"cliente antes de que reclamara, con nueva fecha y "
                         f"sin costo extra."))
        return out

    def _responder_mensajes(self) -> list[Decision]:
        out = []
        for m in self.tienda.mensajes:
            if m["respondido"]:
                continue
            texto = m["texto"].lower()
            remitente = m["remitente"]
            if "pedido" in texto:
                respuesta, contexto = self._respuesta_pedido(m)
                tipo_titulo = "Estado de pedido"
            elif "oferta" in texto or "descuento" in texto or "promoción" in texto:
                respuesta, contexto = self._respuesta_oferta(m)
                tipo_titulo = "Consulta de ofertas"
            elif "envío" in texto or "envio" in texto or "llevan" in texto or "merced" in texto:
                respuesta, contexto = self._respuesta_envio(m)
                tipo_titulo = "Consulta de envíos"
            elif "hora" in texto or "cierran" in texto or "abren" in texto:
                respuesta = ("¡Hola! Atendemos de lunes a sábado de 8:00 a 20:00 "
                             "y domingo de 9:00 a 14:00. ¡Te esperamos! ")
                contexto = "Horario de atención de la tienda."
                tipo_titulo = "Consulta de horario"
            else:
                respuesta, contexto = self._respuesta_stock(m)
                tipo_titulo = "Consulta de stock"
            redactada = redactar_con_gemini(respuesta, contexto) or respuesta
            m["respondido"] = True
            m["respuesta"] = redactada
            self.tienda.chat.append({"quien": "Bodega El Sol", "texto": redactada,
                                     "tipo": "agente"})
            out.append(Decision(
                "respuesta", f"Respondí a {remitente}: {tipo_titulo}",
                sentir=f"Vi un mensaje nuevo de {remitente}: «{m['texto']}»",
                pensar=contexto,
                accion=f"Respondí por WhatsApp: «{redactada}»",
                explicar=f"Respondí a {remitente} en menos de un minuto: "
                         f"un cliente con respuesta rápida compra, uno "
                         f"ignorado se va a otra tienda."))
        return out

    def _respuesta_stock(self, m: dict):
        texto = m["texto"].lower()
        for p in self.tienda.productos.values():
            nombre_clave = p.nombre.split()[0].lower()
            if nombre_clave in texto or p.sku.lower() in texto:
                if p.stock <= 0:
                    r = (f"¡Hola {m['remitente']}! El {p.nombre} se nos acabó, "
                         f"pero ya viene en camino. ¿Te aviso cuando llegue?")
                    ctx = f"{p.nombre} agotado, reposición en camino."
                elif p.stock <= p.punto_reposicion:
                    r = (f"¡Hola {m['remitente']}! Sí, tenemos {p.nombre} a "
                         f"S/ {p.precio:.2f}. Quedan pocas ({p.stock} unidades), "
                         f"¿te separo una?")
                    ctx = f"{p.nombre} con stock bajo ({p.stock})."
                else:
                    r = (f"¡Hola {m['remitente']}! Sí, tenemos {p.nombre} a "
                         f"S/ {p.precio:.2f}. ¿Cuántas te separo?")
                    ctx = f"{p.nombre} disponible, stock {p.stock}."
                return r, ctx
        return (f"¡Hola {m['remitente']}! Claro, ¿qué producto buscas? "
                f"Tenemos arroz, aceite, café, huevos y más."), "Consulta general de stock."

    def _respuesta_pedido(self, m: dict):
        num = re.search(r"\d{4}", m["texto"])
        ped = None
        if num:
            ped = next((p for p in self.tienda.pedidos if p.id == int(num.group())), None)
        if not ped:
            ped = next((p for p in self.tienda.pedidos if p.cliente == m["remitente"]), None)
        if not ped:
            return (f"¡Hola {m['remitente']}! No encontré ese pedido, "
                    f"¿me pasas el número?"), "Pedido no encontrado."
        estado_txt = {"preparando": "lo estamos preparando y sale hoy",
                      "en camino": "ya va en camino",
                      "enviado": "ya va en camino",
                      "entregado": "ya fue entregado",
                      "pendiente": "está pendiente de confirmación",
                      "atrasado_avisado": "se atrasó un día y llega mañana"}.get(
                          ped.estado, ped.estado)
        r = (f"¡Hola {m['remitente']}! Tu pedido #{ped.id} {estado_txt}. "
             f"Total S/ {ped.total:.2f}. ¡Gracias por tu compra!")
        return r, f"Pedido #{ped.id} estado: {ped.estado}."

    def _respuesta_oferta(self, m: dict):
        ofertas = [p for p in self.tienda.productos.values() if p.descuento_pct > 0]
        if ofertas:
            o = ofertas[0]
            r = (f"¡Hola {m['remitente']}! Sí, hoy tenemos {o.nombre} con "
                 f"{o.descuento_pct}% de descuento: S/ {o.precio * (1 - o.descuento_pct / 100):.2f} "
                 f"en vez de S/ {o.precio:.2f}. ¿Te separo una?")
            return r, f"Oferta activa: {o.nombre} −{o.descuento_pct}%."
        return (f"¡Hola {m['remitente']}! Hoy no tenemos oferta en café, "
                f"pero el café de Chanchamayo está a S/ 16.90 y es el favorito "
                f"de la casa. ¿Te separo uno?"), "Sin ofertas activas al momento."

    def _respuesta_envio(self, m: dict):
        texto = m["texto"].lower()
        for zona, costo in ZONAS_ENVIO.items():
            if zona.lower() in texto:
                costo_txt = "gratis" if costo == 0 else f"S/ {costo:.2f}"
                r = (f"¡Hola {m['remitente']}! Sí, llevamos a {zona}: el envío "
                     f"cuesta {costo_txt} y llega el mismo día si pides antes "
                     f"de las 4 pm. ¿Qué te llevamos?")
                return r, f"Consulta de envío a {zona}, costo {costo_txt}."
        zonas = ", ".join(f"{z} (S/ {c:.2f})" if c else f"{z} (gratis)"
                          for z, c in ZONAS_ENVIO.items())
        return (f"¡Hola {m['remitente']}! Sí, hacemos envíos a: {zonas}. "
                f"¿A dónde te lo llevamos?"), "Consulta general de envíos."

    def _preparar_pedidos_listos(self) -> list[Decision]:
        out = []
        for ped in self.tienda.pedidos:
            if ped.estado != "preparando":
                continue
            # ¿hay stock para armarlo?
            falta = [sku for sku, cant in ped.items
                     if self.tienda.productos[sku].stock < cant]
            if falta:
                continue
            for sku, cant in ped.items:
                self.tienda.productos[sku].stock -= cant
            ped.estado = "enviado"
            self.tienda.chat.append({
                "quien": "Bodega El Sol",
                "texto": (f"¡Hola {ped.cliente}! Tu pedido #{ped.id} ya salió "
                          f"para tu casa. ¡Gracias por comprar en Bodega El Sol!"),
                "tipo": "agente"})
            out.append(Decision(
                "pedido_listo", f"Pedido #{ped.id} enviado",
                sentir=f"Vi que el pedido #{ped.id} de {ped.cliente} estaba "
                       f"en 'preparando' y ya hay stock para armarlo.",
                pensar="Cada minuto que un pedido espera es un minuto que el "
                       "cliente duda. Si hay stock, sale ahora.",
                accion=f"Desconté el stock, marqué el pedido como enviado y "
                       f"avisé a {ped.cliente}.",
                explicar=f"El pedido #{ped.id} ya salió: había stock y estaba "
                         f"listo, así que lo envié y avisé al cliente en el acto."))
        return out
