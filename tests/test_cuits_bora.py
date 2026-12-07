import pandas as pd

from fuentes.cuits_bora import cuit_valido, extraer_cuit_de_aviso, agregar_cuits_recuperados

CUIT_A = "30-71443898-7"   # valido (caso real verificado en BORA)
CUIT_B = "30-71215475-2"   # valido (de contratos.csv)


def test_cuit_valido_controla_digito_verificador():
    assert cuit_valido(CUIT_A)
    assert cuit_valido("30714438987")
    assert not cuit_valido("30-71443898-6")    # digito verificador incorrecto
    assert not cuit_valido("30-71443899-7")    # un digito del medio cambiado
    assert not cuit_valido("307144389870")     # 12 digitos


def test_aviso_sin_cuit():
    assert extraer_cuit_de_aviso("Adjudicase a la firma X por $100")[0] == "ninguno"


def test_aviso_con_un_unico_cuit_valido():
    estado, cuit, _ = extraer_cuit_de_aviso(f"a favor de la firma COMPANIA SA (CUIT N° {CUIT_A}) por $1")
    assert (estado, cuit) == ("unico", "30714438987")


def test_cuit_invalido_no_cuenta():
    estado, _, validos = extraer_cuit_de_aviso("firma X (CUIT 30-71443898-6)")
    assert estado == "ninguno" and validos == []


def test_varios_cuits_se_desambiguan_por_nombre():
    texto = (f"Renglon 1 a ACME SRL (CUIT {CUIT_B}) por $10. "
             f"Renglon 2 a COMPAÑÍA PROVEEDORA S.A. (CUIT {CUIT_A}) por $20.")
    estado, cuit, validos = extraer_cuit_de_aviso(texto, "Compañia Proveedora S.A.")
    assert (estado, cuit) == ("por_nombre", "30714438987")
    assert len(validos) == 2


def test_varios_cuits_sin_nombre_es_ambiguo():
    texto = f"Renglon 1 (CUIT {CUIT_B}). Renglon 2 (CUIT {CUIT_A})."
    assert extraer_cuit_de_aviso(texto, None)[:2] == ("ambiguo", None)


def test_agregar_usa_solo_estados_usables_y_no_pisa_cuit_existente():
    cache = pd.DataFrame([
        {"link_bora": "L1", "estado": "unico", "cuit": "30714438987"},
        {"link_bora": "L2", "estado": "ambiguo", "cuit": ""},
        {"link_bora": "L3", "estado": "unico", "cuit": "30712154752"},
    ])
    df = pd.DataFrame([
        {"link_bora": "L1", "cuit_proveedor": None},
        {"link_bora": "L2", "cuit_proveedor": None},
        {"link_bora": "L3", "cuit_proveedor": "20-11111111-2"},  # ya tiene: no se toca
    ])
    r = agregar_cuits_recuperados(df, cache)
    assert r["cuit_recuperado_bora"].tolist() == ["30714438987", None, None]
    assert r["cuit_proveedor"].isna().tolist() == [True, True, False]
    assert r.loc[2, "cuit_proveedor"] == "20-11111111-2"
