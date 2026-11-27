"""Menu de terminal do Festival de Inovação do Inatel."""

from datetime import datetime
import re
import sys

from banco import (
    JOINS,
    PESSOA,
    TABELAS,
    ConexaoMySQL,
    ErroConexao,
    ErroOperacao,
    PreviaDesatualizada,
    atualizar,
    buscar,
    buscar_id_pessoa_por_email,
    buscar_por_chave,
    consultar,
    excluir,
    inserir,
    inserir_pessoa_com_papel,
)


FORMATOS = {
    "inteiro": "número inteiro",
    "data e hora": "AAAA-MM-DD HH:MM[:SS]",
    "sim ou não": "1 para sim, 0 para não",
}
FORMATO_EMAIL = re.compile(r"[^@\s.]+(?:\.[^@\s.]+)*@[^@\s.]+(?:\.[^@\s.]+)+")
DDDS_BRASIL = frozenset({
    "11", "12", "13", "14", "15", "16", "17", "18", "19",
    "21", "22", "24", "27", "28",
    "31", "32", "33", "34", "35", "37", "38",
    "41", "42", "43", "44", "45", "46", "47", "48", "49",
    "51", "53", "54", "55",
    "61", "62", "63", "64", "65", "66", "67", "68", "69",
    "71", "73", "74", "75", "77", "79",
    "81", "82", "83", "84", "85", "86", "87", "88", "89",
    "91", "92", "93", "94", "95", "96", "97", "98", "99",
})
FORMATO_TELEFONE = re.compile(
    r"(?:\+55[ -]?)?(?P<nacional>(?:\([0-9]{2}\)|[0-9]{2})[ -]?"
    r"(?:[2-6][0-9]{3}|9[0-9]{4})[ -]?[0-9]{4})"
)
SEM_RESULTADOS = "Nenhum registro encontrado."


class AtualizacaoCancelada(Exception):
    """A pessoa cancelou a atualização antes de confirmar."""


def escolher(titulo, opcoes, sair="Voltar"):
    numeros_validos = {str(numero) for numero in range(1, len(opcoes) + 1)}
    print(f"\n{titulo}")
    for numero, opcao in enumerate(opcoes, 1):
        print(f"{numero}. {opcao}")
    print(f"0. {sair}")
    while True:
        entrada = input("Opção: ").strip()
        if entrada == "0":
            return None
        if entrada in numeros_validos:
            return int(entrada) - 1
        print("Escolha um número do menu.")


def ler_valor(campo, cadastro=False, *, edicao=False, cancelavel=False):
    validar_escrita = cadastro or edicao
    validar_telefone = validar_escrita and campo.nome == "telefone"
    if validar_telefone:
        instrucao = "DDD + 8 dígitos para fixo ou 9 para celular"
    elif campo.tipo == "texto":
        instrucao = f"texto, até {campo.limite} caracteres"
    else:
        instrucao = FORMATOS[campo.tipo]
    detalhes = [instrucao]
    if campo.referencia:
        detalhes.append(f"ID em {campo.referencia}")
    if campo.opcional:
        detalhes.append(":nulo para NULL")
        if cadastro:
            detalhes.append(f"Enter para {campo.padrao if campo.padrao is not None else 'NULL'}")
    if cancelavel:
        detalhes.append(":cancelar para voltar")

    while True:
        entrada = input(f"{campo.nome} ({', '.join(detalhes)}): ").strip()
        if cancelavel and entrada.casefold() == ":cancelar":
            raise AtualizacaoCancelada
        if campo.opcional and entrada.casefold() == ":nulo":
            return None
        if not entrada:
            if cadastro and campo.opcional:
                return campo.padrao
            print("Informe um valor.")
            continue
        if validar_telefone:
            formato = FORMATO_TELEFONE.fullmatch(entrada)
            if formato is None:
                print("Telefone inválido. Use (35) 3234-5678 ou (35) 91234-5678.")
                continue
            telefone = formato["nacional"]
            if telefone.lstrip("(")[:2] not in DDDS_BRASIL:
                print("DDD inválido. Informe um DDD brasileiro em uso.")
                continue
            return telefone
        try:
            if campo.tipo == "inteiro":
                numero = int(entrada)
                if -(2**31) <= numero < 2**31:
                    if validar_escrita and campo.minimo is not None and numero < campo.minimo:
                        print(f"Informe um valor maior ou igual a {campo.minimo}.")
                        continue
                    return numero
            elif campo.tipo == "data e hora":
                formato = "%Y-%m-%d %H:%M:%S" if entrada.count(":") == 2 else "%Y-%m-%d %H:%M"
                data = datetime.strptime(entrada, formato)
                if data.year >= 1000:
                    return data
            elif campo.tipo == "sim ou não":
                if entrada in ("0", "1"):
                    return int(entrada)
            elif len(entrada) <= campo.limite:
                if validar_escrita and campo.nome == "email" and not FORMATO_EMAIL.fullmatch(entrada):
                    print("Informe um e-mail no formato nome@dominio.com.")
                    continue
                return entrada
        except ValueError:
            pass
        print(f"Valor inválido. Use {instrucao}.")


def escolher_campo(titulo, campos, sair="Voltar"):
    opcao = escolher(titulo, [campo.nome for campo in campos], sair)
    return None if opcao is None else campos[opcao]


def ler_filtro(tabela, *, cancelavel=False):
    sair = "Cancelar atualização" if cancelavel else "Voltar"
    campo = escolher_campo("Filtrar por igualdade", tabela.campos, sair)
    if campo is not None:
        return campo, ler_valor(campo, cancelavel=cancelavel)
    if cancelavel:
        raise AtualizacaoCancelada
    return None


def exibir_resultado(colunas, registros, mensagem_vazia=SEM_RESULTADOS):
    if not registros:
        print(mensagem_vazia)
        return
    linhas = [colunas] + [["NULL" if valor is None else str(valor) for valor in linha] for linha in registros]
    larguras = [max(len(valor) for valor in coluna) for coluna in zip(*linhas)]
    for numero, linha in enumerate(linhas):
        print(" | ".join(valor.ljust(largura) for valor, largura in zip(linha, larguras)))
        if numero == 0:
            print("-+-".join("-" * largura for largura in larguras))
    print(f"{len(registros)} registro(s).")


def ler_dados(campos):
    return {campo.nome: ler_valor(campo, cadastro=True) for campo in campos}


def exibir_cadastro(conexao, tabela, chave):
    print(f"\nRegistro cadastrado em {tabela.titulo}")
    exibir_resultado(*buscar_por_chave(conexao, tabela, chave))


def cadastrar_papel(conexao, tabela):
    modo = escolher(tabela.titulo, ["Cadastrar nova pessoa", "Vincular pessoa pelo e-mail"])
    if modo is None:
        return
    campo_id, *campos_papel = tabela.campos
    if modo == 0:
        dados_pessoa = ler_dados(campo for campo in PESSOA.campos if campo.nome not in PESSOA.chave)
        id_pessoa = inserir_pessoa_com_papel(conexao, tabela, dados_pessoa, ler_dados(campos_papel))
    else:
        campo_email = next(campo for campo in PESSOA.campos if campo.nome == "email")
        id_pessoa = buscar_id_pessoa_por_email(conexao, ler_valor(campo_email, cadastro=True))
        if id_pessoa is None:
            print("Nenhuma pessoa encontrada com esse e-mail. Use a opção Cadastrar nova pessoa se precisar.")
            return
        _, registros = buscar(conexao, tabela, (campo_id, id_pessoa))
        if registros:
            print(f"Esta pessoa já está cadastrada em {tabela.titulo}.")
            return
        inserir(conexao, tabela, {campo_id.nome: id_pessoa, **ler_dados(campos_papel)})
    print(f"Cadastro realizado. ID: {id_pessoa}.")
    exibir_cadastro(conexao, tabela, (id_pessoa,))


def cadastrar(conexao, tabela):
    if tabela.nome in {"palestrante", "participante"}:
        cadastrar_papel(conexao, tabela)
        return
    campos = (campo for campo in tabela.campos if not tabela.id_automatico or campo.nome not in tabela.chave)
    valores = ler_dados(campos)
    novo_id = inserir(conexao, tabela, valores)
    if novo_id is None:
        print("Cadastro realizado.")
        chave = tuple(valores[nome] for nome in tabela.chave)
    else:
        print(f"Cadastro realizado. ID: {novo_id}.")
        chave = (novo_id,)
    exibir_cadastro(conexao, tabela, chave)


def editar(conexao, tabela):
    editaveis = [campo for campo in tabela.campos if campo.nome not in tabela.chave]
    campo = escolher_campo("Qual atributo deseja atualizar?", editaveis, sair="Cancelar atualização")
    if campo is None:
        raise AtualizacaoCancelada
    valor = ler_valor(campo, edicao=True, cancelavel=True)
    modo = escolher(
        "Quais registros deseja atualizar?",
        ["Aplicar filtro", "Todos os registros"],
        sair="Cancelar atualização",
    )
    if modo is None:
        raise AtualizacaoCancelada

    filtro = ler_filtro(tabela, cancelavel=True) if modo == 0 else None

    colunas, registros = buscar(conexao, tabela, filtro)
    print(f"\nRegistros selecionados em {tabela.titulo}")
    exibir_resultado(colunas, registros, mensagem_vazia="Nenhum registro corresponde à seleção.")
    if not registros:
        return

    print(f"Novo valor para {campo.nome} = {'NULL' if valor is None else valor}")
    confirmacao = "SIM" if filtro is not None else "TODOS"
    if input(f"Digite {confirmacao} para confirmar a atualização ou 0 para cancelar: ").strip() != confirmacao:
        raise AtualizacaoCancelada

    quantidade = atualizar(conexao, tabela, campo, valor, filtro, previa=registros)
    print(f"{quantidade} registro(s) alterado(s).")


def remover(conexao, tabela):
    print("Informe a chave primária do registro.")
    campos_chave = [campo for campo in tabela.campos if campo.nome in tabela.chave]
    chave = tuple(ler_valor(campo) for campo in campos_chave)
    identificacao = ", ".join(f"{campo.nome}={valor}" for campo, valor in zip(campos_chave, chave))
    colunas, registros = buscar_por_chave(conexao, tabela, chave)
    print(f"\nRegistro selecionado em {tabela.titulo}")
    exibir_resultado(colunas, registros, mensagem_vazia="Registro não encontrado.")
    if not registros:
        return

    if tabela.nome in {"pessoa", "participante", "palestrante", "atividade", "espaco"}:
        print("As regras do banco podem excluir ou desvincular registros relacionados.")
    if input(f"Excluir de {tabela.nome} ({identificacao})? Digite SIM para confirmar: ").strip() != "SIM":
        print("Exclusão cancelada.")
        return
    if excluir(conexao, tabela, chave, previa=registros):
        print("Registro excluído.")
    else:
        print("Registro não encontrado.")


def menu_tabela(conexao, tabela, erro_mysql):
    opcoes = ["Cadastrar", "Listar todos", "Ver tabela com filtro", "Atualizar", "Excluir pela chave primária"]
    while True:
        opcao = escolher(tabela.titulo, opcoes)
        if opcao is None:
            return
        try:
            if opcao == 0:
                cadastrar(conexao, tabela)
            elif opcao == 1:
                mensagem = "Ainda não há ninguém cadastrado." if tabela.nome == "pessoa" else SEM_RESULTADOS
                exibir_resultado(*buscar(conexao, tabela), mensagem_vazia=mensagem)
            elif opcao == 2:
                filtro = ler_filtro(tabela)
                if filtro is not None:
                    exibir_resultado(*buscar(conexao, tabela, filtro))
            elif opcao == 3:
                editar(conexao, tabela)
            elif opcao == 4:
                remover(conexao, tabela)
        except AtualizacaoCancelada:
            print("Atualização cancelada.")
        except (ErroConexao, PreviaDesatualizada) as erro:
            print(erro)
        except erro_mysql as erro:
            print(f"Operação não concluída pelo MySQL. {erro}")


def menu_joins(conexao, erro_mysql):
    while True:
        opcao = escolher("Consultas com JOIN", [titulo for titulo, _ in JOINS])
        if opcao is None:
            return
        titulo, sql = JOINS[opcao]
        print(f"\n{titulo}")
        try:
            exibir_resultado(*consultar(conexao, sql))
        except ErroConexao as erro:
            print(erro)
        except erro_mysql as erro:
            print(f"Consulta não concluída pelo MySQL. {erro}")


def menu_principal(conexao, erro_mysql):
    opcoes = [tabela.titulo for tabela in TABELAS] + ["Consultas com JOIN"]
    while True:
        opcao = escolher("Festival de Inovação do Inatel", opcoes, "Sair")
        if opcao is None:
            return
        if opcao == len(TABELAS):
            menu_joins(conexao, erro_mysql)
        else:
            menu_tabela(conexao, TABELAS[opcao], erro_mysql)


def main():
    try:
        while True:
            try:
                with ConexaoMySQL() as conexao:
                    menu_principal(conexao, ErroOperacao)
                break
            except ErroConexao as erro:
                print(erro)
                if input("Tentar conectar novamente? [s/N] ").strip().casefold() not in ("s", "sim"):
                    return 1
    except (EOFError, KeyboardInterrupt):
        print("\nSessão encerrada.")
    return 0


if __name__ == "__main__":
    reconfigurar_saida = getattr(sys.stdout, "reconfigure", None)
    if reconfigurar_saida is not None:
        reconfigurar_saida(errors="backslashreplace")
    raise SystemExit(main())
