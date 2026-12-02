# 🤖 Agente autónomo que atiende una tienda solo

**No es un auditor que solo detecta problemas. Es un empleado digital que VE, PIENSA, ACTÚA y EXPLICA cada decisión — y atiende la tienda mientras el dueño duerme.**

![Panel del agente](captura-panel.png)

## ¿Qué hace?

Bodega El Sol es una tienda peruana simulada (Pichanaki). El agente la vigila en ciclos continuos y actúa solo:

| Lo que ve (SENTIR) | Lo que decide (PENSAR) | Lo que hace (ACTUAR) |
|---|---|---|
| Quedan 3 cafés y vende 8/semana | Se agota antes de que llegue el proveedor | Crea orden de compra al proveedor |
| Mermelada sin ventas en 30 días | Stock parado = plata dormida | La pone en oferta −20% |
| Pedido prometido para ayer, sin entregar | Un cliente esperando sin noticias no vuelve | Alerta al dueño y avisa al cliente |
| "¿Cuándo llega mi pedido 1042?" | El cliente quiere su estado, no excusas | Responde por WhatsApp con el estado real |
| Pedido en "preparando" y hay stock | Cada minuto de espera es un cliente que duda | Lo envía y avisa al cliente |

**Y cada acción queda explicada en lenguaje claro.** Nada de caja negra: el panel muestra el razonamiento completo de cada decisión.

## Demo en 3 comandos

```bash
pip install -r requirements.txt
python demo.py     # un día completo de tienda en ~2 minutos
python panel.py    # panel en vivo en http://127.0.0.1:5000
```

## Una decisión completa, de principio a fin

> **08:00 — Reponer Café 200 g**
> - **SENTIR:** Vi que quedan 3 unidades de Café 200 g y vende 8/semana.
> - **PENSAR:** El punto de reposición es 9 (demanda de 4 días de espera + colchón). 3 ya está por debajo: se acaba en 2 días.
> - **ACTUAR:** Creé orden de compra: 16 unidades a Café Chanchamayo (costo estimado S/ 189.28).
> - **EXPLICAR:** Reponiendo Café 200 g porque quedan 3 y vende 8 por semana: sin pedido, se agota antes de que llegue el proveedor.

En el día de demostración el agente toma **13 decisiones**: 4 reposiciones, 1 descuento, 1 alerta, 1 pedido enviado y 6 respuestas a clientes. Ventas del día: **S/ 239.20**.

## ¿Cómo funciona?

```
tienda.py      → la tienda simulada: 13 productos, 5 pedidos, clientes y chat
agente.py      → el cerebro: ciclo SENTIR → PENSAR → ACTUAR → EXPLICAR
simulacion.py  → un día entero comprimido en ~2 minutos (ventas y mensajes que llegan solos)
demo.py        → corre el día por terminal e imprime cada decisión
panel.py       → panel web en vivo (Flask): stock, decisiones, chat y alertas
datos/tienda.json → los datos iniciales de la tienda, en abierto
```

### Redacción con IA (opcional)

Si existe `GEMINI_API_KEY` en el entorno, el agente usa Gemini para redactar las respuestas a clientes. **Sin llave funciona igual con plantillas** — nunca se guarda ni se pide ninguna llave en el repo.

```bash
GEMINI_API_KEY=tu_llave python demo.py
```

## Por qué impresiona

1. **No es un CRUD ni un dashboard:** es un agente que toma decisiones y actúa.
2. **Explica su razonamiento:** cada decisión muestra qué vio, cómo pensó y por qué actuó.
3. **Cero dependencias de pago:** Python 3 + Flask. Corre hasta en un celular con Termux.
4. **Datos reales de tienda:** precios en soles, proveedores de la selva central, envíos a La Merced y Satipo.
5. **Listo para crecer:** el motor de reglas está separado de la tienda — cambiar una regla es cambiar una función.

## Autor

Ronny Antonio Buendía Machuca — Mecatrónica Automotriz, IESTP Pichanaki. Automatización con Python, agentes de IA y ciberseguridad con permiso (HackerOne / Intigriti).
