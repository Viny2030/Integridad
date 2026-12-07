from indicadores.accesibilidad import estabilidad_observada, ficha_accesibilidad


def _reg(fecha, fuente="decla", firma="aaa", ok=True):
    return {"fecha": fecha, "fuente": fuente, "firma": firma, "ok": ok}


def test_sin_registros_queda_observando():
    r = estabilidad_observada([], "decla")
    assert r["valor"] == "observando (0 de 7 dias)"


def test_siete_dias_con_la_misma_firma_es_estable():
    regs = [_reg(f"2026-12-{d:02d}") for d in range(1, 8)]
    r = estabilidad_observada(regs, "decla")
    assert r["valor"] is True
    assert r["evidencia"]["dias_observados"] == 7


def test_un_cambio_de_firma_prueba_inestabilidad_sin_esperar_el_minimo():
    regs = [_reg("2026-12-01"), _reg("2026-12-02", firma="bbb")]
    r = estabilidad_observada(regs, "decla")
    assert r["valor"] is False
    assert r["evidencia"]["fechas_de_cambio"] == ["2026-12-02"]


def test_ignora_errores_y_otras_fuentes():
    regs = [_reg(f"2026-12-{d:02d}") for d in range(1, 7)]
    regs += [_reg("2026-12-07", firma=None, ok=False), _reg("2026-12-07", fuente="monitor.", firma="zzz")]
    assert estabilidad_observada(regs, "decla")["valor"] == "observando (6 de 7 dias)"


def test_ficha_reemplaza_completar_y_reporta_pendientes():
    regs = [_reg(f"2026-12-{d:02d}", fuente="decla") for d in range(1, 8)]
    ficha = ficha_accesibilidad(registros=regs)
    assert ficha["fichas"]["decla"]["estable_entre_requests"] is True
    assert "decla" not in ficha["fuentes_con_campos_pendientes"]
    assert ficha["fichas"]["monitor."]["estable_entre_requests"].startswith("observando")
    assert "monitor." in ficha["fuentes_con_campos_pendientes"]
    # el campo observado de BORA ya era False y no se recalcula
    assert ficha["fichas"]["BORA (boletinoficial.gob.ar)"]["estable_entre_requests"] is False
