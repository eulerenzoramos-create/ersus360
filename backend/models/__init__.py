# Importar na ordem correta para evitar dependências circulares
from models.municipio import Municipio, ContaBancaria, SituacaoMunicipio
from models.convenio import Convenio, BlocoPacto, SituacaoConvenio
from models.repasse import Repasse, TipoRepasse
from models.cronograma import Cronograma, SituacaoCronograma
from models.indicador import Indicador, SituacaoIndicador
from models.alerta import Alerta, SeveridadeAlerta
from models.portaria import Portaria, PortariaMunicipio
from models.execucao import (
    Empenho, Liquidacao, Pagamento, RestoPagar, AplicacaoFinanceira,
    SituacaoEmpenho, SituacaoResto,
)
from models.obra import Obra, ObraFoto, ObraCronograma, TipoEstabelecimento, TipoObra, StatusObra
from models.usuario import Usuario, UsuarioMunicipio, AuditLog, Perfil, PERMISSOES
from models.documento import Documento
from models.emenda import Emenda, TipoEmenda, FaseEmenda, QuadrimestreEmenda
from models.pec_cadastro import (
    OrigemDado, EquipeSaude, ProfissionalSaude, Microarea, Domicilio, Cidadao,
)
from models.visita_domiciliar import (
    StatusFilaVisita, StatusLocalizacao, VisitaDomiciliar, VisitaTransmissao,
)
from models.extracao import (
    ExtracaoRegistro, DataRecord, SituacaoDado, MetodoExtracao, FonteSistema,
)
from models.inconsistencia import (
    Inconsistencia, GravidadeInconsistencia, SituacaoInconsistencia,
)
from models.credencial_municipio import CredencialMunicipio
from models.email_diario import EmailDiarioLog, StatusEnvio
from models.pec_agente import PecAgenteExecucao, PecAcsLote, PecEsquemaRelatorio, PecInconsistenciaLote, PecProducaoLote
from models.licenca import MunicipioModulo  # ERSUS360 2.0 — licenciamento por módulo
from models.radar_aps import RadarApsMunicipio, RadarApsResultado, RadarApsMalha, RadarApsColeta  # noqa: F401
from models.radar_aps_plano import RadarApsAcao, RadarApsAcompanhamento  # noqa: F401
from models.projeto_esfr import ProjetoEsfr, ProjetoEsfrFoto  # noqa: F401

__all__ = [
    # Municipio
    "Municipio", "ContaBancaria",
    # Convênios
    "Convenio", "BlocoPacto", "SituacaoConvenio",
    # Repasses
    "Repasse", "TipoRepasse",
    # Cronograma
    "Cronograma", "SituacaoCronograma",
    # Indicadores
    "Indicador", "SituacaoIndicador",
    # Alertas
    "Alerta", "SeveridadeAlerta",
    # Portarias
    "Portaria", "PortariaMunicipio",
    # Execução
    "Empenho", "Liquidacao", "Pagamento", "RestoPagar", "AplicacaoFinanceira",
    "SituacaoEmpenho", "SituacaoResto",
    # Obras
    "Obra", "ObraFoto", "ObraCronograma", "TipoEstabelecimento", "TipoObra", "StatusObra",
    # Usuários
    "Usuario", "UsuarioMunicipio", "AuditLog", "Perfil", "PERMISSOES",
    # Documentos
    "Documento",
    # Emendas
    "Emenda", "TipoEmenda", "FaseEmenda", "QuadrimestreEmenda",
    # Cadastros PEC (cache local — ver docs/DOC-PEC-INTEGRACAO.md)
    "OrigemDado", "EquipeSaude", "ProfissionalSaude", "Microarea", "Domicilio", "Cidadao",
    # Visitas domiciliares / fila LEDI
    "StatusFilaVisita", "StatusLocalizacao", "VisitaDomiciliar", "VisitaTransmissao",
    # Proveniência e rastreabilidade (missão ERSUS 360)
    "ExtracaoRegistro", "DataRecord", "SituacaoDado", "MetodoExtracao", "FonteSistema",
    # Inconsistências
    "Inconsistencia", "GravidadeInconsistencia", "SituacaoInconsistencia",
    # Credenciais por município
    "CredencialMunicipio",
]

from models.transferencia_fns import TransferenciaFns, ColetaFns
from models.investsus import (
    Parlamentar, ProgramaInvestSUS, PropostaInvestSUS, HistoricoSituacao,
    UnidadeBeneficiada, PlanoTrabalho, AcaoServico, NaturezaDespesa,
    Parecer, PagamentoInvestSUS, AlertaInvestSUS, DocumentoInvestSUS,
    AtualizacaoManual, SnapshotInvestSUS,
)
from models.backup import BackupExecucao  # noqa: E402
from models.diagnostico_situacional import (  # noqa: E402
    DiagDiagnostico, DiagItem, DiagHistorico, DiagAnexo, DiagAcao,
)
from models.pms_vivo import (  # noqa: E402
    PmsPlano, PmsDiretriz, PmsObjetivo, PmsMeta, PmsMetaAnual, PmsPas, PmsAcao, PmsAcaoMeta,
    PmsAtualizacao, PmsAnexo, PmsHistorico, PmsFca, PmsReprogramacao, PmsReuniao, PmsDecisao,
    PmsDiagVinculo,
)
from models.investsus_execucao import (  # noqa: E402
    FichaExecucao, AcaoExecucao, LancamentoExecucao, MovimentoFinanceiro, DocumentoExecucao, AuditoriaExecucao,
)
from models.vigilancia_alerta import VigAlertaAcompanhamento  # noqa: E402,F401
from models.fns_portaria_analise import FnsPortariaAnalise, FnsNormaVerificacao, FnsPortariaAnaliseVersao  # noqa: E402,F401
from models.proposta_ia import PropostaIA, PropostaIAVersao  # noqa: E402,F401
from models.seguranca import SessaoRevogada, SessaoCorte  # noqa: E402,F401
