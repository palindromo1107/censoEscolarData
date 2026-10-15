
import sqlite3
import pandas as pd
from pathlib import Path

ARQUIVO_CSV = Path("dados/Tabela_Matricula_2025_V2.csv")
ARQUIVO_BANCO = Path("../censoApi/censoescolar.db")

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

ufs = [
    21, 22, 23, 24, 25, 26, 27, 28, 29,
    31, 32, 33, 35
]

def carregar_dados():
    ARQUIVO_BANCO.parent.mkdir(parents=True, exist_ok=True)

    conexao = sqlite3.connect(ARQUIVO_BANCO)

    try:
        cursor = conexao.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tb_instituicao_encino (
                id INTEGER PRIMARY KEY,
                co_entidade INTEGER NOT NULL,
                no_entidade TEXT NOT NULL,
                no_uf TEXT NOT NULL,
                sg_uf TEXT NOT NULL,
                co_uf INTEGER NOT NULL,
                no_municipio INTEGER NOT NULL,
                co_municipio INTEGER NOT NULL,
                nu_ano_censo INTEGER NOT NULL,
                qt_mat_bas INTEGER NOT NULL,
                qt_mat_inf INTEGER NOT NULL,
                qt_mat_fund INTEGER NOT NULL,
                qt_mat_med INTEGER NOT NULL,
                qt_mat_prof INTEGER NOT NULL,
                qt_mat_eja INTEGER NOT NULL,
                qt_mat_esp INTEGER NOT NULL,
                created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)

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

        for bloco in leitor:
            bloco["CO_UF"] = pd.to_numeric(
                bloco["CO_UF"],
                errors="coerce"
            )

            filtrado = bloco[
                bloco["CO_UF"].isin(ufs)
            ].copy()

            if filtrado.empty:
                continue

            filtrado.columns = [
                coluna.lower()
                for coluna in filtrado.columns
            ]

            filtrado = filtrado.dropna(
                subset=["co_entidade"]
            )

            filtrado.to_sql(
                "tb_instituicao_encino",
                conexao,
                if_exists="append",
                index=False,
                chunksize=5_000
            )

            total += len(filtrado)

            print(
                f"Registros processados e inseridos: {total}"
            )
            
            print(bloco)
            print(filtrado)

        conexao.commit()

        print(f"\nCarga concluída: {total} registros.")

        quantidade = cursor.execute(
            "SELECT COUNT(*) FROM tb_instituicao_encino"
        ).fetchone()[0]

        print(f"Total confirmado no SQLite: {quantidade}")

    except Exception:
        conexao.rollback()
        raise

    finally:
        conexao.close()

if __name__ == "__main__":
    carregar_dados()
