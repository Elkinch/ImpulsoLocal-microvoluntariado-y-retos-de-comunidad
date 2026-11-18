"""Datos ficticios (RNF-4: privacidad). No hay datos personales reales."""


def seed(svc):
    marta = svc.create_user("Marta (organizadora)", "organizador")
    luis = svc.create_user("Luis (ficticio)", "voluntario", ["organizacion", "comunicacion"], ["jardineria"])
    ana = svc.create_user("Ana (ficticia)", "voluntario", ["matematicas", "ensenanza"])
    pedro = svc.create_user("Pedro (ficticio)", "voluntario", ["jardineria", "organizacion"])
    r1 = svc.publish_challenge(marta, "Taller de reciclaje", ["organizacion", "comunicacion"],
                               "2026-11-20T09:00", "2026-11-20T12:00", 2)
    r2 = svc.publish_challenge(marta, "Tutoría de matemáticas", ["matematicas", "ensenanza"],
                               "2026-11-20T11:00", "2026-11-20T13:00", 1)
    r3 = svc.publish_challenge(marta, "Huerto comunitario", ["jardineria", "organizacion"],
                               "2026-11-21T08:00", "2026-11-21T11:00", 3)
    return {"organizador": marta, "voluntarios": [luis, ana, pedro], "retos": [r1, r2, r3]}
