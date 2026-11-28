"""Sessão do MySQL e navegação principal da aplicação."""

from banco import JOINS, TABELAS, ConexaoMySQL, ErroConexao, ErroOperacao, consultar

from .console import Console
from .menu_tabela import MenuTabela


class AplicacaoFestival:
    """Abre a sessão e encaminha a navegação aos submenus."""

    def __init__(self, console: Console):
        self._console = console

    def executar(self) -> int:
        try:
            while True:
                try:
                    with ConexaoMySQL() as conexao:
                        self._menu_principal(conexao)
                    return 0
                except ErroConexao as erro:
                    self._console.escrever(str(erro))
                    resposta = self._console.ler("Tentar conectar novamente? [s/N] ").strip().casefold()
                    if resposta not in ("s", "sim"):
                        return 1
        except (EOFError, KeyboardInterrupt):
            self._console.escrever("\nSessão encerrada.")
            return 0

    def _menu_principal(self, conexao):
        opcoes = [tabela.titulo for tabela in TABELAS] + ["Consultas com JOIN"]
        while True:
            opcao = self._console.escolher("Festival de Inovação do Inatel", opcoes, "Sair")
            if opcao is None:
                return
            if opcao == len(TABELAS):
                self._menu_joins(conexao)
            else:
                MenuTabela(conexao, TABELAS[opcao], self._console).executar()

    def _menu_joins(self, conexao):
        opcoes = [titulo for titulo, _ in JOINS]
        while True:
            opcao = self._console.escolher("Consultas com JOIN", opcoes)
            if opcao is None:
                return
            titulo, sql = JOINS[opcao]
            self._console.escrever(f"\n{titulo}")
            try:
                self._console.exibir_resultado(*consultar(conexao, sql))
            except ErroConexao as erro:
                self._console.escrever(str(erro))
            except ErroOperacao as erro:
                self._console.escrever(f"Consulta não concluída pelo MySQL. {erro}")
