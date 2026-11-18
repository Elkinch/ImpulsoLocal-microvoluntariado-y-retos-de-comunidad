# Diagrama de contenedores (C4 · Nivel 2)

![Contenedores](02-contenedores.png)

```mermaid
C4Container
title Contenedores - ImpulsoLocal
Person(vol, "Voluntario")
Person(org, "Organizador")
System_Ext(notif, "Servicio de notificaciones", "Correo/push")
System_Boundary(b, "ImpulsoLocal") {
  Container(web, "Aplicación web", "HTML/JS", "Interfaz y panel")
  Container(api, "API de aplicación", "Python (http.server)", "Retos, cupos, reglas, cierre")
  ContainerDb(db, "Base de datos", "SQLite (prototipo) / PostgreSQL (objetivo)", "Retos, postulaciones, outbox")
  ContainerDb(files, "Almacén de evidencias", "Sistema de archivos", "Evidencias")
  Container(worker, "Worker de notificaciones", "Python", "Envía y reintenta")
}
Rel(vol, web, "Usa", "HTTPS")
Rel(org, web, "Usa", "HTTPS")
Rel(web, api, "Llama", "JSON/HTTP")
Rel(api, db, "Lee y escribe", "SQL")
Rel(api, files, "Guarda evidencias")
Rel(worker, db, "Lee outbox", "SQL")
Rel(worker, notif, "Envía avisos", "HTTPS")
```

## Correspondencia contenedor C4 → código

| Contenedor C4 | Archivo |
|---|---|
| Aplicación web | `web/index.html` |
| API de aplicación | `src/impulsolocal/api.py` (HTTP) y `services.py` (reglas) |
| Base de datos | `src/impulsolocal/db.py` (esquema, transacciones) |
| Almacén de evidencias | carpeta `evidencias_subidas/` (ver `submit_evidence`) |
| Worker de notificaciones | `src/impulsolocal/worker.py` |
| Servicio de notificaciones (externo) | `src/impulsolocal/notifier.py` (simulado, `FakeNotifier`) |
