# Diagrama de contexto (C4 · Nivel 1)

![Contexto](01-contexto.png)

```mermaid
C4Context
title Contexto - ImpulsoLocal
Person(vol, "Voluntario", "Estudiante que busca y se postula a retos")
Person(org, "Organizador", "Publica retos, confirma y valida cierres")
System(sys, "ImpulsoLocal", "Conecta voluntarios con retos de apoyo comunitario")
System_Ext(notif, "Servicio de notificaciones", "Envía correos o push")
System_Ext(idp, "Identidad institucional (futuro)", "SSO, fuera del MVP")
Rel(vol, sys, "Consulta retos, se postula, entrega evidencias")
Rel(org, sys, "Publica retos, confirma, valida cierre")
Rel(sys, notif, "Solicita envío de avisos")
Rel(sys, idp, "Autenticación (futuro)")
```
