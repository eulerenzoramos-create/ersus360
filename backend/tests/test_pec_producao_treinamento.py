"""Produção e qualidade do cadastro do PEC de TREINAMENTO: só contagens, só o município de
treinamento recebe, idempotente, e o agente só envia em modo treinamento."""
import importlib.util
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from models.municipio import Municipio
from routers.pec_agente import LoteProducaoIn, painel_producao, receber_producao
from tests.test_isolamento_tenant import ambiente  # noqa: F401 (fixture)
from tests.test_pec_agente import CHAVE, _req, _sessao, apui  # noqa: F401 (fixture)

AGENTE = Path(__file__).resolve().parents[2] / "pec_sync_agent" / "pec_sync.py"
CHAVE_TREINO = "chave-teste-treinamento"  # dado-ficticio


def _lote(**extra):
    base = {
        "ibge": "5399999", "competencia": "2026-12", "gerado_em": "2026-12-21T12:00:00Z",
        "agente_versao": "1.5.0", "treinamento": True,
        "producao": [
            {"tipo": "atendimento_individual", "ine": "0000007064", "equipe": "ACARI", "cbo": "223565",
             "ocupacao": "ENFERMEIRO DA ESTRATEGIA DE SAUDE DA FAMILIA", "quantidade": 3},
            {"tipo": "atendimento_individual", "ine": "0000007064", "equipe": "ACARI", "cbo": "225142",
             "ocupacao": "MEDICO DA ESTRATEGIA DE SAUDE DA FAMILIA", "quantidade": 2},
            {"tipo": "visita_domiciliar", "ine": "0000007064", "equipe": "ACARI", "cbo": "515105",
             "ocupacao": "AGENTE COMUNITARIO DE SAUDE", "quantidade": 4},
        ],
        "cadastro": {
            "individual": [{"ine": "0000007064", "equipe": "ACARI", "total": 10, "sem_cns": 2,
                            "sem_cns_e_sem_cpf": 1, "sem_microarea": 3, "sem_data_nascimento": 0,
                            "sem_equipe": 0, "desatualizado_24m": 0}],
            "domiciliar": [{"ine": "0000007064", "equipe": "ACARI", "total": 4, "sem_microarea": 1,
                            "sem_equipe": 0, "desatualizado_24m": 0}],
            "recusas": {"individual": 1, "domiciliar": 0},
            "cidadaos_pec": {"total": 8, "sem_cns": 1, "sem_equipe_vinculada": 2},
        },
        "avisos": [],
    }
    base.update(extra)
    return LoteProducaoIn(**base)


@pytest.fixture
async def treino(db_session, monkeypatch):
    m = Municipio(nome="MUNICÍPIO TREINAMENTO (PEC MS)", uf="DF", codigo_ibge="5399999", situacao="ativo")
    db_session.add(m)
    await db_session.flush()
    monkeypatch.setenv("ERSUS_SYNC_KEY_5399999", CHAVE_TREINO)
    return m


def _sessao_treino(m):
    return SimpleNamespace(municipio_id=m.id, municipio=m.nome, municipio_ibge=m.codigo_ibge,
                           administrador_geral=True, role="admin")


def test_contrato_recusa_dado_de_cidadao():
    with pytest.raises(ValidationError):
        _lote(producao=[{"tipo": "atendimento_individual", "quantidade": 1, "nu_cns": "898001160648512"}])
    with pytest.raises(ValidationError):
        _lote(cadastro={"individual": [{"total": 1, "nome": "Fulano"}]})
    with pytest.raises(ValidationError):
        _lote(producao=[{"tipo": "inventado", "quantidade": 1}])


def test_aviso_chega_mascarado():
    assert "###" in _lote(avisos=["falha no CNS 898001160648512"]).avisos[0]


async def test_recebe_idempotente_e_painel_soma(db_session, treino):
    r1 = await receber_producao(_lote(), _req(), db_session, x_sync_key=CHAVE_TREINO)
    r2 = await receber_producao(_lote(gerado_em="2026-12-21T16:00:00Z"), _req(), db_session, x_sync_key=CHAVE_TREINO)
    assert r1["status"] == "aceito" and r2["status"] == "sem_alteracao"
    p = await painel_producao(_sessao_treino(treino), db_session, competencia="")
    assert p["status"] == "ok" and p["treinamento"] is True
    assert p["lote"]["total"] == 9
    assert p["lote"]["por_tipo"]["atendimento_individual"] == 5
    assert p["lote"]["por_equipe"][0]["quantidade"] == 9
    assert {c["cbo"] for c in p["lote"]["por_cbo"]} == {"223565", "225142", "515105"}
    assert p["lote"]["cadastro"]["individual"][0]["sem_microarea"] == 3


async def test_competencia_antiga_sem_cadastro_mantem_foto(db_session, treino):
    await receber_producao(_lote(competencia="2026-11"), _req(), db_session, x_sync_key=CHAVE_TREINO)
    await receber_producao(_lote(competencia="2026-11", cadastro=None, producao=[]), _req(), db_session,
                           x_sync_key=CHAVE_TREINO)
    p = await painel_producao(_sessao_treino(treino), db_session, competencia="2026-11")
    assert p["lote"]["cadastro"]["recusas"]["individual"] == 1 and p["lote"]["total"] == 0


async def test_municipio_real_nao_recebe_producao(db_session, apui):
    with pytest.raises(HTTPException) as e:
        await receber_producao(_lote(ibge="1300144"), _req(), db_session, x_sync_key=CHAVE)
    assert e.value.status_code == 403


async def test_treinamento_exige_marca_de_treinamento(db_session, treino):
    with pytest.raises(HTTPException) as e:
        await receber_producao(_lote(treinamento=False), _req(), db_session, x_sync_key=CHAVE_TREINO)
    assert e.value.status_code == 403


async def test_outro_municipio_nao_ve(db_session, treino, apui):
    await receber_producao(_lote(), _req(), db_session, x_sync_key=CHAVE_TREINO)
    p = await painel_producao(_sessao(apui), db_session, competencia="")
    assert p["status"] == "aguardando_agente" and p["lote"] is None


# ── Agente ────────────────────────────────────────────────────────────────────

def _carregar(tmp_path, monkeypatch, treinamento: bool):
    monkeypatch.setenv("ERSUS_SYNC_KEY", "chave-teste")
    if treinamento:
        monkeypatch.setenv("PEC_TREINAMENTO", "1")
        monkeypatch.setenv("ERSUS_IBGE", "5399999")
    else:
        monkeypatch.delenv("PEC_TREINAMENTO", raising=False)
        monkeypatch.delenv("ERSUS_IBGE", raising=False)
    copia = tmp_path / f"pec_sync_{int(treinamento)}.py"
    shutil.copy(AGENTE, copia)
    spec = importlib.util.spec_from_file_location(copia.stem, copia)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Cur:
    def __init__(self):
        self.sqls = []
        self._ultimo = ""

    def execute(self, sql, params=None):
        self.sqls.append(sql)
        self._ultimo = sql

    def fetchall(self):
        if "tb_fat_atendimento_individual" in self._ultimo:
            return [("0000007064", "ACARI", "223565", "ENFERMEIRO", 3)]
        if "FROM tb_fat_cad_individual f" in self._ultimo:
            return [("0000007064", "ACARI", 10, 2, 1, 3, 0, 0, 0)]
        if "UNION ALL" in self._ultimo:
            return [("individual", 1), ("domiciliar", 0)]
        return []

    def fetchone(self):
        return (8, 1, 2)

    def close(self):
        pass


class _Conn:
    def __init__(self):
        self.cur = _Cur()

    def cursor(self):
        return self.cur

    def rollback(self):
        pass


def test_agente_coleta_so_contagens(tmp_path, monkeypatch):
    mod = _carregar(tmp_path, monkeypatch, treinamento=True)
    conn = _Conn()
    r = mod.coletar_producao(conn, "2026-12")
    assert r["treinamento"] is True and r["ibge"] == "5399999"
    assert r["producao"] == [{"tipo": "atendimento_individual", "ine": "0000007064", "equipe": "ACARI",
                              "cbo": "223565", "ocupacao": "ENFERMEIRO", "quantidade": 3}]
    assert r["cadastro"]["individual"][0]["sem_microarea"] == 3
    assert r["cadastro"]["cidadaos_pec"] == {"total": 8, "sem_cns": 1, "sem_equipe_vinculada": 2}
    LoteProducaoIn(**r)  # o que o agente monta cabe no contrato do servidor
    sql = " ".join(conn.cur.sqls).lower()
    for proibido in ("no_nome", "no_cidadao", "nu_cpf", "no_logradouro", "nu_telefone"):
        assert proibido not in sql


def test_agente_fora_do_treinamento_nao_envia(tmp_path, monkeypatch):
    mod = _carregar(tmp_path, monkeypatch, treinamento=False)
    chamado = []
    monkeypatch.setattr(mod.requests, "post", lambda *a, **k: chamado.append(a))
    assert mod.enviar_producao(_Conn(), "2026-12") is False and chamado == []
