# ADR-001 · Notificaciones asíncronas mediante patrón outbox

- **Estado:** aceptada
- **Requisito vinculado:** RNF-2 (resiliencia ante servicio externo caído); protege también RNF-1 (integridad de cupos)

## Contexto
Al confirmar una postulación o cancelar un reto hay que avisar al voluntario. El servicio de notificaciones es externo y puede caer o demorar.

## Decisión
La API guarda la postulación y el mensaje pendiente en **la misma transacción** de base de datos (tabla `outbox`). El worker lee los mensajes pendientes, llama al servicio externo y reintenta con espera creciente (30 s, 60 s, 120 s, ...). Tras 5 intentos fallidos el mensaje pasa a `fallido` y se ve en el panel del organizador.

## Alternativas descartadas
1. **Llamada síncrona desde la API:** si el servicio cae, falla la confirmación o se confirma sin aviso ni registro.
2. **Ignorar el fallo:** se pierden avisos sin trazabilidad.

## Consecuencias
- (+) La confirmación nunca depende del servicio externo; hay trazabilidad de cada aviso.
- (-) Un contenedor más (worker); el aviso puede llegar tarde, y la interfaz debe decir «confirmada, aviso pendiente».
- (-) Entrega «al menos una vez»: con varios workers simultáneos un aviso podría duplicarse. El prototipo usa un solo worker.

## Verificación en el código
`tests/test_outbox_resiliencia.py` (ciclo pendiente → reintento → enviado/fallido) y `tests/test_api.py` (flujo HTTP con el notificador apagado).

## Nota sobre la base de datos del prototipo
El prototipo usa SQLite para ejecutarse sin instalar nada. La atomicidad se logra con `BEGIN IMMEDIATE`; en PostgreSQL equivale a `SELECT ... FOR UPDATE` sobre el reto. El esquema (`db.py`) es portable.
