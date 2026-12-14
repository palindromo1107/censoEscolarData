from pathlib import Path

import pandas as pd
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    create_engine,
    func,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import declarative_base


ARQUIVO_CSV = Path("dados/Tabela_Matricula_2025_V2.csv")
ARQUIVO_CURSOS = Path("dados/Tabela_Curso_Tecnico_2025_v2.csv")

UFS = [21, 22, 23, 24, 25, 26, 27, 28, 29, 31, 32, 33, 35]

COLUNAS_INSTITUICAO = [
    "NO_ENTIDADE", "CO_ENTIDADE", "NO_UF", "SG_UF", "CO_UF",
    "NO_MUNICIPIO", "CO_MUNICIPIO", "NU_ANO_CENSO",
    "QT_MAT_BAS", "QT_MAT_INF", "QT_MAT_FUND", "QT_MAT_MED",
    "QT_MAT_PROF", "QT_MAT_EJA", "QT_MAT_ESP",
    "IN_INTERNET", "IN_BIBLIOTECA", "IN_LABORATORIO_INFORMATICA",
    "IN_QUADRA_ESPORTES", "IN_ESGOTO_INEXISTENTE",
    "IN_ESGOTO_REDE_PUBLICA",
]

COLUNAS_CURSOS = [
    "NU_ANO_CENSO", "CO_ENTIDADE", "ID_AREA_CURSO_PROFISSIONAL",
    "NO_AREA_CURSO_PROFISSIONAL", "CO_CURSO_EDUC_PROFISSIONAL",
    "NO_CURSO_EDUC_PROFISSIONAL", "QT_CURSO_TEC", "QT_MAT_CURSO_TEC",
]

COLUNAS_MATRICULAS = [
    "QT_MAT_BAS", "QT_MAT_INF", "QT_MAT_FUND", "QT_MAT_MED",
    "QT_MAT_PROF", "QT_MAT_EJA", "QT_MAT_ESP",
]

COLUNAS_INFRAESTRUTURA = [
    "IN_INTERNET", "IN_BIBLIOTECA", "IN_LABORATORIO_INFORMATICA",
    "IN_QUADRA_ESPORTES", "IN_ESGOTO_INEXISTENTE",
    "IN_ESGOTO_REDE_PUBLICA",
]

Base = declarative_base()


class TbUf(Base):
    __tablename__ = "tb_uf"

    id = Column(Integer, Identity(), primary_key=True)
    co_uf = Column(Integer, nullable=False, unique=True)
    no_uf = Column(Text, nullable=False)
    sg_uf = Column(Text)


class TbMunicipio(Base):
    __tablename__ = "tb_municipio"

    id = Column(BigInteger, Identity(), primary_key=True)
    co_municipio = Column(BigInteger, nullable=False, unique=True)
    no_municipio = Column(Text, nullable=False)
    id_uf = Column(Integer, ForeignKey("tb_uf.id"), nullable=False)

    __table_args__ = (
        Index("idx_municipio_uf", "id_uf"),
    )


class TbInstituicaoEncino(Base):
    __tablename__ = "tb_instituicao_encino"

    id = Column(BigInteger, Identity(), primary_key=True)
    co_entidade = Column(BigInteger, nullable=False, unique=True)
    no_entidade = Column(Text, nullable=False)
    id_municipio = Column(BigInteger, ForeignKey("tb_municipio.id"))
    nu_ano_censo = Column(Integer)

    qt_mat_bas = Column(Integer)
    qt_mat_inf = Column(Integer)
    qt_mat_fund = Column(Integer)
    qt_mat_med = Column(Integer)
    qt_mat_prof = Column(Integer)
    qt_mat_eja = Column(Integer)
    qt_mat_esp = Column(Integer)

    in_internet = Column(Boolean)
    in_biblioteca = Column(Boolean)
    in_laboratorio_informatica = Column(Boolean)
    in_quadra_esportes = Column(Boolean)
    in_esgoto_inexistente = Column(Boolean)
    in_esgoto_rede_publica = Column(Boolean)

    created = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    deleted = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("idx_instituicao_municipio", "id_municipio"),
    )


class TbInstituicaoCurso(Base):
    __tablename__ = "tb_instituicao_curso"

    id = Column(BigInteger, Identity(), primary_key=True)
    id_instituicao = Column(
        BigInteger,
        ForeignKey("tb_instituicao_encino.id", ondelete="CASCADE"),
        nullable=False,
    )
    id_area_curso_profissional = Column(Integer)
    no_area_curso_profissional = Column(Text)
    co_curso = Column(BigInteger)
    no_curso = Column(Text)
    qt_curso_tec = Column(Integer)
    qt_mat_curso_tec = Column(Integer)
    nu_ano_censo = Column(Integer, nullable=False)
    created = Column(DateTime, nullable=False, server_default=func.current_timestamp())

    __table_args__ = (
        UniqueConstraint(
            "id_instituicao", "co_curso", "nu_ano_censo",
            name="uq_instituicao_curso_ano",
        ),
        Index("idx_curso_instituicao", "id_instituicao"),
    )


def conectar():
    url = "postgresql+psycopg2://postgres:123456@localhost:5435/censoescolar"
    return create_engine(url, future=True)


def criar_tabelas(engine):
    """Cria somente as quatro tabelas do projeto."""
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS tb_instituicao_curso CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS tb_instituicao_encino CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS tb_municipio CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS tb_uf CASCADE;"))
        Base.metadata.create_all(conn)


def _validar_colunas(caminho, colunas, opcionais=None):
    """Valida as colunas obrigatórias e permite ausências explicitamente opcionais."""
    opcionais = set(opcionais or [])
    cabecalho = pd.read_csv(
        caminho, sep=";", encoding="latin1", nrows=0
    ).columns

    obrigatorias = set(colunas) - opcionais
    ausentes = sorted(obrigatorias - set(cabecalho))
    if ausentes:
        raise ValueError(
            f"Colunas obrigatórias ausentes em {caminho}: {', '.join(ausentes)}"
        )


def _ler_blocos(caminho, colunas):
    # Os indicadores de infraestrutura podem não existir no CSV de matrículas.
    # Quando ausentes, serão preenchidos com None (NULL no PostgreSQL).
    opcionais = set(colunas) & set(COLUNAS_INFRAESTRUTURA)
    _validar_colunas(caminho, colunas, opcionais)

    leitor = pd.read_csv(
        caminho,
        sep=";",
        encoding="latin1",
        usecols=lambda coluna: coluna in colunas,
        dtype={"CO_ENTIDADE": "string"},
        chunksize=100_000,
        low_memory=False,
    )

    for bloco in leitor:
        for coluna in opcionais:
            if coluna not in bloco.columns:
                bloco[coluna] = pd.NA
        yield bloco[colunas]


def _numero(serie):
    return pd.to_numeric(serie, errors="coerce")


def _inteiro(valor):
    return int(valor) if pd.notna(valor) else None


def _texto(valor):
    return None if pd.isna(valor) else str(valor).strip()


def _booleano(valor):
    """Converte os códigos usuais do Censo (1/0) em boolean."""
    if pd.isna(valor):
        return None

    valor = str(valor).strip().upper()
    if valor in ("1", "1.0", "S", "SIM", "TRUE"):
        return True
    if valor in ("0", "0.0", "N", "NAO", "NÃO", "FALSE"):
        return False
    return None


def _mapa_instituicoes(conn, codigos):
    codigos = [int(c) for c in codigos if pd.notna(c)]
    if not codigos:
        return {}

    stmt = select(
        TbInstituicaoEncino.id,
        TbInstituicaoEncino.co_entidade,
    ).where(
        TbInstituicaoEncino.co_entidade.in_(codigos),
        TbInstituicaoEncino.deleted.is_(None),
    )
    resultado = conn.execute(stmt).fetchall()
    return {int(codigo): int(id_) for id_, codigo in resultado}


def carregar_instituicoes(engine):
    total = 0

    for bloco in _ler_blocos(ARQUIVO_CSV, COLUNAS_INSTITUICAO):
        bloco = bloco.copy()
        bloco["CO_UF"] = _numero(bloco["CO_UF"])
        bloco = bloco[bloco["CO_UF"].isin(UFS)].copy()
        if bloco.empty:
            continue

        for coluna in ("CO_ENTIDADE", "CO_MUNICIPIO", "NU_ANO_CENSO"):
            bloco[coluna] = _numero(bloco[coluna])

        bloco = bloco.dropna(
            subset=["CO_ENTIDADE", "CO_UF", "CO_MUNICIPIO", "NU_ANO_CENSO"]
        )
        if bloco.empty:
            continue

        with engine.begin() as conn:
            # 1. UFs
            ufs = bloco[["CO_UF", "NO_UF", "SG_UF"]].drop_duplicates(subset=["CO_UF"])
            dados_uf = [
                {
                    "co_uf": int(r.CO_UF),
                    "no_uf": str(r.NO_UF),
                    "sg_uf": str(r.SG_UF),
                }
                for r in ufs.itertuples(index=False)
            ]
            stmt_uf = pg_insert(TbUf).values(dados_uf)
            stmt_uf = stmt_uf.on_conflict_do_update(
                index_elements=["co_uf"],
                set_={
                    "no_uf": stmt_uf.excluded.no_uf,
                    "sg_uf": stmt_uf.excluded.sg_uf,
                },
            )
            conn.execute(stmt_uf)

            res_uf = conn.execute(select(TbUf.id, TbUf.co_uf)).fetchall()
            mapa_uf = {int(co): int(id_) for id_, co in res_uf}

            # 2. Municípios vinculados às UFs
            municipios = bloco[
                ["CO_MUNICIPIO", "NO_MUNICIPIO", "CO_UF"]
            ].drop_duplicates(subset=["CO_MUNICIPIO"])
            dados_mun = [
                {
                    "co_municipio": int(r.CO_MUNICIPIO),
                    "no_municipio": str(r.NO_MUNICIPIO),
                    "id_uf": mapa_uf[int(r.CO_UF)],
                }
                for r in municipios.itertuples(index=False)
            ]
            stmt_mun = pg_insert(TbMunicipio).values(dados_mun)
            stmt_mun = stmt_mun.on_conflict_do_update(
                index_elements=["co_municipio"],
                set_={
                    "no_municipio": stmt_mun.excluded.no_municipio,
                    "id_uf": stmt_mun.excluded.id_uf,
                },
            )
            conn.execute(stmt_mun)

            res_mun = conn.execute(
                select(TbMunicipio.id, TbMunicipio.co_municipio)
            ).fetchall()
            mapa_municipio = {int(co): int(id_) for id_, co in res_mun}

            # 3. Instituições: matrículas e infraestrutura ficam aqui.
            instituicoes = bloco.drop_duplicates(
                subset=["CO_ENTIDADE"], keep="last"
            )
            dados = []

            for r in instituicoes.itertuples(index=False):
                registro = {
                    "co_entidade": int(r.CO_ENTIDADE),
                    "no_entidade": str(r.NO_ENTIDADE),
                    "id_municipio": mapa_municipio[int(r.CO_MUNICIPIO)],
                    "nu_ano_censo": int(r.NU_ANO_CENSO),
                }
                for coluna in COLUNAS_MATRICULAS:
                    registro[coluna.lower()] = _inteiro(getattr(r, coluna))
                for coluna in COLUNAS_INFRAESTRUTURA:
                    registro[coluna.lower()] = _booleano(getattr(r, coluna))

                dados.append(registro)

            stmt_inst = pg_insert(TbInstituicaoEncino).values(dados)
            colunas_atualizar = {
                "no_entidade": stmt_inst.excluded.no_entidade,
                "id_municipio": stmt_inst.excluded.id_municipio,
                "nu_ano_censo": stmt_inst.excluded.nu_ano_censo,
                **{
                    col.lower(): getattr(stmt_inst.excluded, col.lower())
                    for col in COLUNAS_MATRICULAS + COLUNAS_INFRAESTRUTURA
                },
            }
            stmt_inst = stmt_inst.on_conflict_do_update(
                index_elements=["co_entidade"],
                set_=colunas_atualizar,
            )
            conn.execute(stmt_inst)

        total += len(bloco)
        print(f"Instituições processadas: {total}")


def carregar_cursos(engine):
    total = 0

    for bloco in _ler_blocos(ARQUIVO_CURSOS, COLUNAS_CURSOS):
        bloco = bloco.copy()
        bloco["CO_ENTIDADE_NUM"] = _numero(bloco["CO_ENTIDADE"])

        for coluna in (
            "NU_ANO_CENSO", "ID_AREA_CURSO_PROFISSIONAL",
            "CO_CURSO_EDUC_PROFISSIONAL", "QT_CURSO_TEC",
            "QT_MAT_CURSO_TEC",
        ):
            bloco[coluna] = _numero(bloco[coluna])

        bloco = bloco.dropna(
            subset=[
                "CO_ENTIDADE_NUM",
                "CO_CURSO_EDUC_PROFISSIONAL",
                "NU_ANO_CENSO",
            ]
        )
        if bloco.empty:
            continue

        with engine.begin() as conn:
            mapa = _mapa_instituicoes(
                conn, bloco["CO_ENTIDADE_NUM"].unique()
            )
            bloco["id_instituicao"] = (
                bloco["CO_ENTIDADE_NUM"].map(mapa)
            )
            bloco = bloco.dropna(subset=["id_instituicao"])
            if bloco.empty:
                continue

            bloco = bloco.drop_duplicates(
                subset=["id_instituicao", "CO_CURSO_EDUC_PROFISSIONAL", "NU_ANO_CENSO"],
                keep="last",
            )

            dados = []
            for r in bloco.itertuples(index=False):
                dados.append({
                    "id_instituicao": int(r.id_instituicao),
                    "id_area_curso_profissional": _inteiro(r.ID_AREA_CURSO_PROFISSIONAL),
                    "no_area_curso_profissional": _texto(r.NO_AREA_CURSO_PROFISSIONAL),
                    "co_curso": _inteiro(r.CO_CURSO_EDUC_PROFISSIONAL),
                    "no_curso": _texto(r.NO_CURSO_EDUC_PROFISSIONAL),
                    "qt_curso_tec": _inteiro(r.QT_CURSO_TEC),
                    "qt_mat_curso_tec": _inteiro(r.QT_MAT_CURSO_TEC),
                    "nu_ano_censo": int(r.NU_ANO_CENSO),
                })

            stmt_curso = pg_insert(TbInstituicaoCurso).values(dados)
            stmt_curso = stmt_curso.on_conflict_do_update(
                index_elements=["id_instituicao", "co_curso", "nu_ano_censo"],
                set_={
                    "id_area_curso_profissional": stmt_curso.excluded.id_area_curso_profissional,
                    "no_area_curso_profissional": stmt_curso.excluded.no_area_curso_profissional,
                    "no_curso": stmt_curso.excluded.no_curso,
                    "qt_curso_tec": stmt_curso.excluded.qt_curso_tec,
                    "qt_mat_curso_tec": stmt_curso.excluded.qt_mat_curso_tec,
                },
            )
            conn.execute(stmt_curso)

        total += len(dados)
        print(f"Cursos processados: {total}")


def carregar_dados():
    engine = conectar()
    try:
        criar_tabelas(engine)
        carregar_instituicoes(engine)
        carregar_cursos(engine)
        print("\nCarga concluída com sucesso!")
    except Exception as erro:
        print(f"Erro durante a carga: {erro}")
        raise
    finally:
        engine.dispose()


if __name__ == "__main__":
    carregar_dados()
