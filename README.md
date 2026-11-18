# ImpulsoLocal · Proyecto 6 (Tema 9: arquitectura con C4)

Prototipo de microvoluntariado: publica retos con cupos y horarios, recomienda con reglas transparentes, exige **confirmación humana** y avisa por un servicio de notificaciones que **puede estar caído** sin que el sistema pierda confirmaciones.

Solo usa la biblioteca estándar de Python 3.10+ (sin instalar paquetes). Todos los datos son ficticios.

## Cómo ejecutarlo

```bash
make test      # 23 pruebas automáticas
make demo      # escenario con el notificador apagado, por consola
make run       # panel web en http://127.0.0.1:8000  (datos ficticios incluidos)
```

Sin `make`: `PYTHONPATH=src python3 -m unittest discover -s tests -t . -v`, `python3 demo.py`, `PYTHONPATH=src python3 -m impulsolocal`.

Demostración en el panel: apaga el notificador, postula con un voluntario, confirma como organizador, pulsa «Ejecutar worker» (el aviso queda pendiente con 1 intento), enciende el notificador y vuelve a ejecutar el worker pasados 30 s (o arranca con `--worker-interval 5`).

## Arquitectura (C4)

- Contexto: [`docs/diagrams/01-contexto.md`](docs/diagrams/01-contexto.md)
- Contenedores y correspondencia con el código: [`docs/diagrams/02-contenedores.md`](docs/diagrams/02-contenedores.md)
- Decisión: [`docs/adr/ADR-001-outbox.md`](docs/adr/ADR-001-outbox.md)
- Requisitos no funcionales ↔ pruebas: [`docs/rnf.md`](docs/rnf.md)
- Índice de evidencias: [`docs/EVIDENCIAS.md`](docs/EVIDENCIAS.md)

Contenedor C4 ≠ contenedor Docker: con `--worker-interval` la API y el worker comparten proceso, y el diagrama C4 no cambia.

## API (JSON, identidad ficticia en la cabecera `X-User-Id`)

| Método y ruta | Quién | Qué hace |
|---|---|---|
| `POST /api/challenges` | organizador | publica un reto (cupo, horario, habilidades) |
| `GET /api/recommendations` | voluntario | sugiere retos con las reglas que los produjeron; no inscribe |
| `POST /api/challenges/{id}/apply` | voluntario | postula (advierte choques de horario) |
| `POST /api/applications/{id}/confirm` | organizador del reto | confirma validando cupo y horario, y encola el aviso |
| `POST /api/challenges/{id}/cancel` | organizador del reto | cancela y encola avisos con alternativas |
| `POST /api/applications/{id}/evidence` | voluntario | entrega evidencia (solo si está confirmado) |
| `POST /api/challenges/{id}/close` | organizador del reto | valida el cierre si todos entregaron evidencia |
| `GET /api/challenges/{id}/dashboard` | cualquiera | panel de participación y avisos |
| `GET /api/outbox` | cualquiera | avisos pendientes, enviados y fallidos |
| `POST /api/worker/run`, `POST /api/demo/notifier` | solo demo | ejecuta el worker; enciende o apaga el notificador simulado |

## Límites

- SQLite en lugar de PostgreSQL (ver nota en el ADR); un solo worker (entrega «al menos una vez»).
- Sin autenticación real (SSO fuera del MVP); `X-User-Id` solo identifica usuarios ficticios.
- El motor de recomendación es una suma de reglas simples; no usa IA.
- El panel web es mínimo y sirve para la demostración, no es un producto final.
