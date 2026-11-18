# Requisitos no funcionales y su verificación

| ID | Requisito | Dónde se implementa | Prueba |
|---|---|---|---|
| RNF-1 | Integridad de cupos, incluso con solicitudes simultáneas | `services.confirm` + `db.transaction` | `tests/test_cupos.py` (incluye 10 hilos sobre 3 cupos) |
| RNF-2 | Resiliencia ante servicio de notificaciones caído | tabla `outbox`, `worker.process_outbox` | `tests/test_outbox_resiliencia.py`, `tests/test_api.py` |
| RNF-3 | Explicabilidad de recomendaciones | `services.recommend` (campo `reasons`) | `tests/test_recomendaciones.py` |
| RNF-4 | Privacidad: datos ficticios y mínimos | `seed.py`, perfil con solo habilidades e intereses | revisión de `seed.py` |
