import pandas as pd
import psycopg2
from pathlib import Path

ARQUIVO_CSV = Path("dados/Tabela_Matricula_2025_V2.csv")
ARQUIVO_CURSOS = Path("dados/Tabela_Curso_Tecnico_2025_v2.csv")

ufs = [21, 22, 23, 24, 25, 26, 27, 28, 29, 31, 32, 33, 35]


def conectar():
    return psycopg2.connect(
        dbname="censoescolar",
        user="postgres",
        password="123456",
        host="localhost",
        port="5435"
    )


def criar_tabelas(conn):

    with conn.cursor() as cursor:

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tb_instituicao_encino (
                id INTEGER PRIMARY KEY,
                co_entidade INTEGER,
                no_entidade TEXT,
                no_uf TEXT,
                sg_uf TEXT,
                co_uf INTEGER,
                no_municipio TEXT,
                co_municipio INTEGER,
                nu_ano_censo INTEGER,
                qt_mat_bas INTEGER,
                qt_mat_inf INTEGER,
                qt_mat_fund INTEGER,
                qt_mat_med INTEGER,
                qt_mat_prof INTEGER,
                qt_mat_eja INTEGER,
                qt_mat_esp INTEGER,
                created TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                deleted TIMESTAMP DEFAULT NULL
            );
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tb_instituicao_curso (
                id INTEGER PRIMARY KEY,
                id_instituicao INTEGER NOT NULL,
                id_area_curso_profissional INTEGER,
                no_area_curso_profissional TEXT,
                co_curso INTEGER,
                no_curso TEXT,
                qt_curso_tec INTEGER,
                qt_mat_curso_tec INTEGER,
                nu_ano_censo INTEGER,
                created TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                deleted TIMESTAMP DEFAULT NULL,

                FOREIGN KEY (id_instituicao)
                    REFERENCES tb_instituicao_encino(id)
            );
        """)

    conn.commit()



def carregar_instituicoes(conn):

    colunas = [
        "NO_ENTIDADE",
        "CO_ENTIDADE",
        "NO_UF",
        "SG_UF",
        "CO_UF",
        "NO_MUNICIPIO",
        "CO_MUNICIPIO",
        "NU_ANO_CENSO",
        "QT_MAT_BAS",
        "QT_MAT_INF",
        "QT_MAT_FUND",
        "QT_MAT_MED",
        "QT_MAT_PROF",
        "QT_MAT_EJA",
        "QT_MAT_ESP"
    ]

    total = 0

    leitor = pd.read_csv(
        ARQUIVO_CSV,
        sep=";",
        encoding="latin1",
        usecols=colunas,
        dtype={"CO_ENTIDADE": "string"},
        chunksize=100_000,
        low_memory=False
    )

    with conn.cursor() as cursor:

        for bloco in leitor:

            # Força a ordem correta das colunas
            bloco = bloco[colunas].copy()

            # Filtra as UFs
            bloco["CO_UF"] = pd.to_numeric(
                bloco["CO_UF"],
                errors="coerce"
            )

            bloco = bloco[
                bloco["CO_UF"].isin(ufs)
            ].copy()

            if bloco.empty:
                continue

            bloco.columns = bloco.columns.str.lower()

            bloco = bloco.dropna(
                subset=["co_entidade"]
            )

            campos_numericos = [
                "co_entidade",
                "co_uf",
                "co_municipio",
                "nu_ano_censo",
                "qt_mat_bas",
                "qt_mat_inf",
                "qt_mat_fund",
                "qt_mat_med",
                "qt_mat_prof",
                "qt_mat_eja",
                "qt_mat_esp"
            ]

            for campo in campos_numericos:
                bloco[campo] = pd.to_numeric(
                    bloco[campo],
                    errors="coerce"
                )

            # Seleciona explicitamente a ordem do INSERT
            ordem_insert = [
                "no_entidade",
                "co_entidade",
                "no_uf",
                "sg_uf",
                "co_uf",
                "no_municipio",
                "co_municipio",
                "nu_ano_censo",
                "qt_mat_bas",
                "qt_mat_inf",
                "qt_mat_fund",
                "qt_mat_med",
                "qt_mat_prof",
                "qt_mat_eja",
                "qt_mat_esp"
            ]

            bloco = bloco[ordem_insert]

            bloco = bloco.astype(object).where(
                pd.notna(bloco), None
            )

            dados = list(
                bloco.itertuples(index=False, name=None)
            )

            cursor.executemany("""
                INSERT INTO tb_instituicao_encino (
                    no_entidade,
                    co_entidade,
                    no_uf,
                    sg_uf,
                    co_uf,
                    no_municipio,
                    co_municipio,
                    nu_ano_censo,
                    qt_mat_bas,
                    qt_mat_inf,
                    qt_mat_fund,
                    qt_mat_med,
                    qt_mat_prof,
                    qt_mat_eja,
                    qt_mat_esp
                )
                VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
            """, dados)

            total += len(dados)

            print(f"Instituições inseridas: {total}")

    conn.commit()


def carregar_cursos(conn):

    colunas = [
        "NU_ANO_CENSO",
        "CO_ENTIDADE",
        "ID_AREA_CURSO_PROFISSIONAL",
        "NO_AREA_CURSO_PROFISSIONAL",
        "CO_CURSO_EDUC_PROFISSIONAL",
        "NO_CURSO_EDUC_PROFISSIONAL",
        "QT_CURSO_TEC",
        "QT_MAT_CURSO_TEC"
    ]

    total = 0

    leitor = pd.read_csv(
        ARQUIVO_CURSOS,
        sep=";",
        encoding="latin1",
        usecols=colunas,
        dtype={"CO_ENTIDADE": "string"},
        chunksize=100_000,
        low_memory=False
    )

    with conn.cursor() as cursor:

        for bloco in leitor:

            bloco = bloco.dropna(
                subset=["CO_ENTIDADE", "CO_CURSO_EDUC_PROFISSIONAL"]
            ).copy()

            if bloco.empty:
                continue

            # Obtém as instituições do bloco
            entidades = (
                pd.to_numeric(
                    bloco["CO_ENTIDADE"],
                    errors="coerce"
                )
                .dropna()
                .astype("int64")
                .unique()
                .tolist()
            )

            cursor.execute("""
                SELECT id, co_entidade
                FROM tb_instituicao_encino
                WHERE co_entidade = ANY(%s)
                AND deleted IS NULL
            """, (entidades,))

            mapa = {
                str(co_entidade): id_instituicao
                for id_instituicao, co_entidade in cursor.fetchall()
            }
            
            bloco["CO_ENTIDADE"] = bloco["CO_ENTIDADE"].astype(str)

            # Relaciona o curso com a instituição
            bloco["id_instituicao"] = (
                bloco["CO_ENTIDADE"].map(mapa)
            )

            bloco = bloco.dropna(
                subset=["id_instituicao"]
            )

            if bloco.empty:
                continue

            # Converte os campos numéricos
            campos = [
                "NU_ANO_CENSO",
                "ID_AREA_CURSO_PROFISSIONAL",
                "CO_CURSO_EDUC_PROFISSIONAL",
                "QT_CURSO_TEC",
                "QT_MAT_CURSO_TEC"
            ]

            for campo in campos:
                bloco[campo] = pd.to_numeric(
                    bloco[campo],
                    errors="coerce"
                )

            dados = []

            for linha in bloco.itertuples(index=False):

                dados.append((
                    int(linha.id_instituicao),
                    int(linha.ID_AREA_CURSO_PROFISSIONAL)
                    if pd.notna(linha.ID_AREA_CURSO_PROFISSIONAL)
                    else None,
                    linha.NO_AREA_CURSO_PROFISSIONAL,
                    int(linha.CO_CURSO_EDUC_PROFISSIONAL),
                    linha.NO_CURSO_EDUC_PROFISSIONAL,
                    int(linha.QT_CURSO_TEC)
                    if pd.notna(linha.QT_CURSO_TEC)
                    else None,
                    int(linha.QT_MAT_CURSO_TEC)
                    if pd.notna(linha.QT_MAT_CURSO_TEC)
                    else None,
                    int(linha.NU_ANO_CENSO)
                    if pd.notna(linha.NU_ANO_CENSO)
                    else None
                ))

            cursor.executemany("""
                INSERT INTO tb_instituicao_curso (
                    id_instituicao,
                    id_area_curso_profissional,
                    no_area_curso_profissional,
                    co_curso,
                    no_curso,
                    qt_curso_tec,
                    qt_mat_curso_tec,
                    nu_ano_censo
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, dados)

            total += len(dados)

            print(f"Cursos inseridos: {total}")

    conn.commit()


def carregar_dados():

    conn = conectar()

    try:

        criar_tabelas(conn)

        carregar_instituicoes(conn)

        carregar_cursos(conn)

        print("\nCarga concluída com sucesso!")

    except Exception as erro:

        conn.rollback()
        print(f"Erro durante a carga: {erro}")
        raise

    finally:

        conn.close()


if __name__ == "__main__":
    carregar_dados()
