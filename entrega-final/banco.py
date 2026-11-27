"""Conexão, tabelas e comandos SQL usados pelo menu do festival."""

from contextlib import contextmanager
from dataclasses import dataclass
from getpass import getpass
from os import getenv
import sys


class ErroConexao(Exception):
    """O acesso ao MySQL não pôde ser iniciado."""


class ErroOperacao(Exception):
    """O MySQL não conseguiu concluir a operação."""


class PreviaDesatualizada(Exception):
    """Os registros mudaram antes da confirmação da operação."""


class ConexaoMySQL:
    """Autentica antes de abrir o menu e reutiliza a conexão durante a sessão."""

    def __init__(self):
        self._conexao = None

    def __enter__(self):
        self._abrir()
        return self

    def __exit__(self, *_):
        if self._conexao is not None and self._conexao.open:
            self._conexao.close()

    @contextmanager
    def cursor(self, *, transacao=False):
        self._abrir()
        try:
            with self._conexao.cursor() as cursor:
                if transacao:
                    self._conexao.begin()
                try:
                    yield cursor
                    if transacao:
                        self._conexao.commit()
                except BaseException:
                    if transacao and self._conexao.open:
                        self._conexao.rollback()
                    raise
        except self._conexao.Error as erro:
            raise ErroOperacao(str(erro)) from erro

    def _abrir(self):
        if self._conexao is not None and self._conexao.open:
            return

        try:
            import pymysql
        except ModuleNotFoundError as erro:
            raise ErroConexao(
                "PyMySQL indisponível. Na pasta do projeto, execute "
                "python -m pip install -r requirements.txt com o mesmo Python usado no menu."
            ) from erro

        try:
            porta = int(getenv("C07_DB_PORT", "3306"))
            if not 1 <= porta <= 65535:
                raise ValueError
        except ValueError as erro:
            raise ErroConexao("C07_DB_PORT deve ser um inteiro entre 1 e 65535.") from erro

        usuario = getenv("C07_DB_USER", "festival_app")
        host = getenv("C07_DB_HOST", "127.0.0.1")
        banco = getenv("C07_DB_NAME", "festival_inovacao_final")
        senha = getenv("C07_DB_PASSWORD")
        if senha is None:
            prompt = f"Senha MySQL de {usuario}: "
            if sys.stdin.isatty() and sys.stdout.isatty():
                senha = getpass(prompt)
            else:
                print("A senha pode ficar visível neste console. "
                      "Para omitir a digitação, configure C07_DB_PASSWORD.")
                senha = input(prompt)

        try:
            self._conexao = pymysql.connect(
                host=host,
                port=porta,
                user=usuario,
                password=senha,
                database=banco,
                charset="utf8mb4",
                autocommit=True,
                connect_timeout=5,
            )
        except (pymysql.MySQLError, RuntimeError) as erro:
            raise ErroConexao(f"Falha na conexão com o MySQL em {host}:{porta}. {erro}") from erro


@dataclass(frozen=True)
class Campo:
    nome: str
    tipo: str = "texto"
    opcional: bool = False
    limite: int = 0
    referencia: str = ""
    padrao: int | None = None
    minimo: int | None = None


@dataclass(frozen=True)
class Tabela:
    nome: str
    titulo: str
    chave: tuple[str, ...]
    campos: tuple[Campo, ...]
    id_automatico: bool = False


PESSOA = Tabela("pessoa", "Pessoas", ("id_pessoa",), (
    Campo("id_pessoa", "inteiro"),
    Campo("nome", limite=100),
    Campo("email", limite=100),
    Campo("telefone", opcional=True, limite=15),
), id_automatico=True)


TABELAS = (
    PESSOA,
    Tabela("palestrante", "Palestrantes", ("id_pessoa",), (
        Campo("id_pessoa", "inteiro", referencia="pessoa"),
        Campo("minicurriculo", opcional=True, limite=255),
        Campo("area_especialidade", opcional=True, limite=50),
    )),
    Tabela("participante", "Participantes", ("id_pessoa",), (
        Campo("id_pessoa", "inteiro", referencia="pessoa"),
        Campo("tipo_ingresso", limite=20),
    )),
    Tabela("espaco", "Espaços", ("id_espaco",), (
        Campo("id_espaco", "inteiro"),
        Campo("nome_local", limite=50),
        Campo("capacidade_maxima", "inteiro", minimo=0),
    ), id_automatico=True),
    Tabela("atividade", "Atividades", ("id_atividade",), (
        Campo("id_atividade", "inteiro"),
        Campo("titulo", limite=150),
        Campo("descricao", opcional=True, limite=255),
        Campo("duracao_minutos", "inteiro", opcional=True, minimo=0),
        Campo("data_hora_inicio", "data e hora"),
        Campo("id_espaco", "inteiro", opcional=True, referencia="espaco"),
        Campo("id_palestrante", "inteiro", opcional=True, referencia="palestrante"),
        Campo("id_atividade_prerequisito", "inteiro", opcional=True, referencia="atividade"),
    ), id_automatico=True),
    Tabela("inscricoes_atividade", "Inscrições", ("id_participante", "id_atividade"), (
        Campo("id_participante", "inteiro", referencia="participante"),
        Campo("id_atividade", "inteiro", referencia="atividade"),
        Campo("data_inscricao", "data e hora", opcional=True),
        Campo("status_checkin", "sim ou não", opcional=True, padrao=0),
    )),
    Tabela("credencial", "Credenciais", ("id_credencial",), (
        Campo("id_credencial", "inteiro"),
        Campo("codigo", limite=30),
        Campo("id_participante", "inteiro", referencia="participante"),
    ), id_automatico=True),
)


JOINS = (
    ("1:1 | Participantes e credenciais", """
        SELECT pessoa.id_pessoa, pessoa.nome, participante.tipo_ingresso,
               credencial.codigo AS credencial
        FROM participante
        JOIN pessoa ON pessoa.id_pessoa = participante.id_pessoa
        LEFT JOIN credencial ON credencial.id_participante = participante.id_pessoa
        ORDER BY pessoa.nome, pessoa.id_pessoa
    """),
    ("1:N | Atividades por espaço", """
        SELECT espaco.id_espaco, espaco.nome_local, espaco.capacidade_maxima,
               COUNT(atividade.id_atividade) AS total_atividades
        FROM espaco
        LEFT JOIN atividade ON atividade.id_espaco = espaco.id_espaco
        GROUP BY espaco.id_espaco, espaco.nome_local, espaco.capacidade_maxima
        ORDER BY total_atividades DESC, espaco.nome_local, espaco.id_espaco
    """),
    ("N:M | Inscrições de participantes em atividades", """
        SELECT inscricao.id_participante, pessoa.nome AS participante,
               inscricao.id_atividade, atividade.titulo AS atividade,
               inscricao.data_inscricao, inscricao.status_checkin
        FROM inscricoes_atividade AS inscricao
        JOIN participante ON participante.id_pessoa = inscricao.id_participante
        JOIN pessoa ON pessoa.id_pessoa = participante.id_pessoa
        JOIN atividade ON atividade.id_atividade = inscricao.id_atividade
        ORDER BY pessoa.nome, inscricao.id_participante, inscricao.id_atividade
    """),
)


def condicao(filtro):
    if filtro is None:
        return "", ()
    campo, valor = filtro
    if valor is None:
        return f" WHERE {campo.nome} IS NULL", ()
    where = f" WHERE {campo.nome} = %s"
    if campo.tipo == "texto":
        # Mantém o filtro que pode usar índice e exige o mesmo texto na comparação binária.
        return f"{where} AND CAST({campo.nome} AS BINARY) = CAST(%s AS BINARY)", (valor, valor)
    return where, (valor,)


def _consultar(cursor, sql, parametros):
    cursor.execute(sql, parametros)
    colunas = [coluna[0] for coluna in cursor.description]
    return colunas, cursor.fetchall()


def consultar(conexao, sql, parametros=()):
    with conexao.cursor() as cursor:
        return _consultar(cursor, sql, parametros)


def _consulta_tabela(tabela, where):
    # Nomes de tabelas e colunas vêm das opções definidas em TABELAS.
    colunas = ", ".join(campo.nome for campo in tabela.campos)
    ordem = ", ".join(tabela.chave)
    return f"SELECT {colunas} FROM {tabela.nome}{where} ORDER BY {ordem}"


def _where_chave(tabela, chave):
    if not chave or len(chave) != len(tabela.chave) or None in chave:
        raise ValueError("Informe todos os valores da chave primária.")
    return " WHERE " + " AND ".join(f"{coluna} = %s" for coluna in tabela.chave)


def buscar(conexao, tabela, filtro=None):
    where, parametros = condicao(filtro)
    return consultar(conexao, _consulta_tabela(tabela, where), parametros)


def buscar_por_chave(conexao, tabela, chave):
    return consultar(conexao, _consulta_tabela(tabela, _where_chave(tabela, chave)), chave)


def buscar_id_pessoa_por_email(conexao, email):
    _, registros = consultar(conexao, "SELECT id_pessoa FROM pessoa WHERE email = %s", (email,))
    return registros[0][0] if registros else None


def _inserir(cursor, tabela, valores):
    colunas = ", ".join(valores)
    marcadores = ", ".join("%s" for _ in valores)
    sql = f"INSERT INTO {tabela.nome} ({colunas}) VALUES ({marcadores})"
    cursor.execute(sql, tuple(valores.values()))
    return cursor.lastrowid if tabela.id_automatico else None


def inserir(conexao, tabela, valores):
    if tabela.nome == PESSOA.nome and "id_pessoa" not in valores:
        return _inserir_pessoa(conexao, valores)
    with conexao.cursor() as cursor:
        return _inserir(cursor, tabela, valores)


def _primeiro_id_pessoa_livre(cursor):
    cursor.execute("SELECT id_pessoa FROM pessoa WHERE id_pessoa > 0 ORDER BY id_pessoa FOR UPDATE")
    id_livre = 1
    for (id_existente,) in cursor.fetchall():
        if id_existente > id_livre:
            break
        id_livre += 1
    return id_livre


def _inserir_pessoa(conexao, dados_pessoa, tabela_papel=None, dados_papel=None):
    for tentativa in range(3):
        try:
            with conexao.cursor(transacao=True) as cursor:
                id_pessoa = _primeiro_id_pessoa_livre(cursor)
                _inserir(cursor, PESSOA, {**dados_pessoa, "id_pessoa": id_pessoa})
                if tabela_papel is not None:
                    _inserir(cursor, tabela_papel, {**dados_papel, "id_pessoa": id_pessoa})
            return id_pessoa
        except ErroOperacao as erro:
            from pymysql.constants.ER import DUP_ENTRY, LOCK_DEADLOCK

            codigo = erro.__cause__.args[0]
            if tentativa == 2:
                raise
            if codigo == LOCK_DEADLOCK:
                continue
            if codigo != DUP_ENTRY or buscar_id_pessoa_por_email(conexao, dados_pessoa["email"]) is not None:
                raise


def inserir_pessoa_com_papel(conexao, tabela, dados_pessoa, dados_papel):
    return _inserir_pessoa(conexao, dados_pessoa, tabela, dados_papel)


def _conferir_previa(cursor, tabela, where, parametros, previa):
    # Confere e bloqueia os resultados na mesma transação que fará a alteração.
    sql = _consulta_tabela(tabela, where) + " FOR UPDATE"
    _, registros = _consultar(cursor, sql, parametros)
    if registros != previa:
        raise PreviaDesatualizada("Os registros mudaram desde a prévia. Abra a operação novamente para revisar os dados.")


def atualizar(conexao, tabela, campo, valor, filtro, *, previa=None):
    where, parametros = condicao(filtro)
    sql = f"UPDATE {tabela.nome} SET {campo.nome} = %s{where}"
    with conexao.cursor(transacao=previa is not None) as cursor:
        if previa is not None:
            _conferir_previa(cursor, tabela, where, parametros, previa)
        cursor.execute(sql, (valor, *parametros))
        return cursor.rowcount


def excluir(conexao, tabela, chave, *, previa=None):
    where = _where_chave(tabela, chave)
    with conexao.cursor(transacao=previa is not None) as cursor:
        if previa is not None:
            _conferir_previa(cursor, tabela, where, chave, previa)
        cursor.execute(f"DELETE FROM {tabela.nome}{where}", chave)
        return cursor.rowcount
