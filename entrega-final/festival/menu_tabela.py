"""Operações do menu de uma tabela do festival."""

from banco import (
    PESSOA,
    ConexaoMySQL,
    ErroConexao,
    ErroOperacao,
    PreviaDesatualizada,
    Tabela,
    atualizar,
    buscar,
    buscar_id_pessoa_por_email,
    buscar_por_chave,
    excluir,
    inserir,
    inserir_pessoa_com_papel,
)

from .console import SEM_RESULTADOS, Console, EntradaCancelada


class MenuTabela:
    """Executa as operações de cadastro, consulta, atualização e exclusão."""

    def __init__(self, conexao: ConexaoMySQL, tabela: Tabela, console: Console):
        self._conexao = conexao
        self._tabela = tabela
        self._console = console

    def executar(self) -> None:
        acoes = (
            ("Cadastrar", self._cadastrar),
            ("Listar todos", self._listar),
            ("Ver tabela com filtro", self._buscar_com_filtro),
            ("Atualizar", self._editar),
            ("Excluir pela chave primária", self._remover),
        )
        opcoes = [titulo for titulo, _ in acoes]
        while True:
            opcao = self._console.escolher(self._tabela.titulo, opcoes)
            if opcao is None:
                return
            _, executar_acao = acoes[opcao]
            try:
                executar_acao()
            except EntradaCancelada:
                self._console.escrever("Atualização cancelada.")
            except (ErroConexao, PreviaDesatualizada) as erro:
                self._console.escrever(str(erro))
            except ErroOperacao as erro:
                self._console.escrever(f"Operação não concluída pelo MySQL. {erro}")

    def _listar(self):
        mensagem = "Ainda não há ninguém cadastrado." if self._tabela.nome == "pessoa" else SEM_RESULTADOS
        self._console.exibir_resultado(*buscar(self._conexao, self._tabela), mensagem_vazia=mensagem)

    def _ler_filtro(self, *, cancelavel=False):
        sair = "Cancelar atualização" if cancelavel else "Voltar"
        campo = self._console.escolher_campo("Filtrar por igualdade", self._tabela.campos, sair)
        if campo is not None:
            return campo, self._console.ler_valor(campo, cancelavel=cancelavel)
        if cancelavel:
            raise EntradaCancelada
        return None

    def _buscar_com_filtro(self):
        filtro = self._ler_filtro()
        if filtro is not None:
            self._console.exibir_resultado(*buscar(self._conexao, self._tabela, filtro))

    def _exibir_cadastro(self, chave):
        self._console.escrever(f"\nRegistro cadastrado em {self._tabela.titulo}")
        self._console.exibir_resultado(*buscar_por_chave(self._conexao, self._tabela, chave))

    def _cadastrar(self):
        tabela = self._tabela
        console = self._console
        if tabela.nome in {"palestrante", "participante"}:
            self._cadastrar_papel()
            return
        campos = (campo for campo in tabela.campos if not tabela.id_automatico or campo.nome not in tabela.chave)
        valores = console.ler_dados(campos)
        novo_id = inserir(self._conexao, tabela, valores)
        if novo_id is None:
            console.escrever("Cadastro realizado.")
            chave = tuple(valores[nome] for nome in tabela.chave)
        else:
            console.escrever(f"Cadastro realizado. ID: {novo_id}.")
            chave = (novo_id,)
        self._exibir_cadastro(chave)

    def _cadastrar_papel(self):
        conexao = self._conexao
        tabela = self._tabela
        console = self._console
        modo = console.escolher(tabela.titulo, ["Cadastrar nova pessoa", "Vincular pessoa pelo e-mail"])
        if modo is None:
            return
        campo_id, *campos_papel = tabela.campos
        if modo == 0:
            dados_pessoa = console.ler_dados(campo for campo in PESSOA.campos if campo.nome not in PESSOA.chave)
            id_pessoa = inserir_pessoa_com_papel(conexao, tabela, dados_pessoa, console.ler_dados(campos_papel))
        else:
            campo_email = next(campo for campo in PESSOA.campos if campo.nome == "email")
            id_pessoa = buscar_id_pessoa_por_email(conexao, console.ler_valor(campo_email, cadastro=True))
            if id_pessoa is None:
                console.escrever("Nenhuma pessoa encontrada com esse e-mail. Use a opção Cadastrar nova pessoa se precisar.")
                return
            _, registros = buscar(conexao, tabela, (campo_id, id_pessoa))
            if registros:
                console.escrever(f"Esta pessoa já está cadastrada em {tabela.titulo}.")
                return
            inserir(conexao, tabela, {campo_id.nome: id_pessoa, **console.ler_dados(campos_papel)})
        console.escrever(f"Cadastro realizado. ID: {id_pessoa}.")
        self._exibir_cadastro((id_pessoa,))

    def _editar(self):
        tabela = self._tabela
        console = self._console
        editaveis = [campo for campo in tabela.campos if campo.nome not in tabela.chave]
        campo = console.escolher_campo("Qual atributo deseja atualizar?", editaveis, sair="Cancelar atualização")
        if campo is None:
            raise EntradaCancelada
        valor = console.ler_valor(campo, edicao=True, cancelavel=True)
        modo = console.escolher(
            "Quais registros deseja atualizar?",
            ["Aplicar filtro", "Todos os registros"],
            sair="Cancelar atualização",
        )
        if modo is None:
            raise EntradaCancelada

        filtro = self._ler_filtro(cancelavel=True) if modo == 0 else None
        colunas, registros = buscar(self._conexao, tabela, filtro)
        console.escrever(f"\nRegistros selecionados em {tabela.titulo}")
        console.exibir_resultado(colunas, registros, mensagem_vazia="Nenhum registro corresponde à seleção.")
        if not registros:
            return

        console.escrever(f"Novo valor para {campo.nome} = {'NULL' if valor is None else valor}")
        confirmacao = "SIM" if filtro is not None else "TODOS"
        prompt = f"Digite {confirmacao} para confirmar a atualização ou 0 para cancelar: "
        if console.ler(prompt).strip() != confirmacao:
            raise EntradaCancelada

        quantidade = atualizar(self._conexao, tabela, campo, valor, filtro, previa=registros)
        console.escrever(f"{quantidade} registro(s) alterado(s).")

    def _remover(self):
        tabela = self._tabela
        console = self._console
        console.escrever("Informe a chave primária do registro.")
        campos_chave = [campo for campo in tabela.campos if campo.nome in tabela.chave]
        chave = tuple(console.ler_valor(campo) for campo in campos_chave)
        identificacao = ", ".join(f"{campo.nome}={valor}" for campo, valor in zip(campos_chave, chave))
        colunas, registros = buscar_por_chave(self._conexao, tabela, chave)
        console.escrever(f"\nRegistro selecionado em {tabela.titulo}")
        console.exibir_resultado(colunas, registros, mensagem_vazia="Registro não encontrado.")
        if not registros:
            return

        if tabela.nome in {"pessoa", "participante", "palestrante", "atividade", "espaco"}:
            console.escrever("As regras do banco podem excluir ou desvincular registros relacionados.")
        if console.ler(f"Excluir de {tabela.nome} ({identificacao})? Digite SIM para confirmar: ").strip() != "SIM":
            console.escrever("Exclusão cancelada.")
            return
        if excluir(self._conexao, tabela, chave, previa=registros):
            console.escrever("Registro excluído.")
        else:
            console.escrever("Registro não encontrado.")
