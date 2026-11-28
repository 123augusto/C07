"""Entrada, validação e exibição de dados no terminal."""

from datetime import datetime
import re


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


class EntradaCancelada(Exception):
    """O usuário cancelou o preenchimento."""


class Console:
    """Lê os dados digitados e formata os resultados do menu."""

    def __init__(self, *, ler=None, escrever=None):
        self.ler = input if ler is None else ler
        self.escrever = print if escrever is None else escrever

    def escolher(self, titulo, opcoes, sair="Voltar"):
        numeros_validos = {str(numero) for numero in range(1, len(opcoes) + 1)}
        self.escrever(f"\n{titulo}")
        for numero, opcao in enumerate(opcoes, 1):
            self.escrever(f"{numero}. {opcao}")
        self.escrever(f"0. {sair}")
        while True:
            entrada = self.ler("Opção: ").strip()
            if entrada == "0":
                return None
            if entrada in numeros_validos:
                return int(entrada) - 1
            self.escrever("Escolha um número do menu.")

    def ler_valor(self, campo, cadastro=False, *, edicao=False, cancelavel=False):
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
            entrada = self.ler(f"{campo.nome} ({', '.join(detalhes)}): ").strip()
            if cancelavel and entrada.casefold() == ":cancelar":
                raise EntradaCancelada
            if campo.opcional and entrada.casefold() == ":nulo":
                return None
            if not entrada:
                if cadastro and campo.opcional:
                    return campo.padrao
                self.escrever("Informe um valor.")
                continue
            if validar_telefone:
                formato = FORMATO_TELEFONE.fullmatch(entrada)
                if formato is None:
                    self.escrever("Telefone inválido. Use (35) 3234-5678 ou (35) 91234-5678.")
                    continue
                telefone = formato["nacional"]
                if telefone.lstrip("(")[:2] not in DDDS_BRASIL:
                    self.escrever("DDD inválido. Informe um DDD brasileiro em uso.")
                    continue
                return telefone
            try:
                if campo.tipo == "inteiro":
                    numero = int(entrada)
                    if -(2**31) <= numero < 2**31:
                        if validar_escrita and campo.minimo is not None and numero < campo.minimo:
                            self.escrever(f"Informe um valor maior ou igual a {campo.minimo}.")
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
                        self.escrever("Informe um e-mail no formato nome@dominio.com.")
                        continue
                    return entrada
            except ValueError:
                pass
            self.escrever(f"Valor inválido. Use {instrucao}.")

    def escolher_campo(self, titulo, campos, sair="Voltar"):
        opcao = self.escolher(titulo, [campo.nome for campo in campos], sair)
        return None if opcao is None else campos[opcao]

    def exibir_resultado(self, colunas, registros, mensagem_vazia=SEM_RESULTADOS):
        if not registros:
            self.escrever(mensagem_vazia)
            return
        linhas = [colunas] + [["NULL" if valor is None else str(valor) for valor in linha] for linha in registros]
        larguras = [max(len(valor) for valor in coluna) for coluna in zip(*linhas)]
        for numero, linha in enumerate(linhas):
            self.escrever(" | ".join(valor.ljust(largura) for valor, largura in zip(linha, larguras)))
            if numero == 0:
                self.escrever("-+-".join("-" * largura for largura in larguras))
        self.escrever(f"{len(registros)} registro(s).")

    def ler_dados(self, campos):
        return {campo.nome: self.ler_valor(campo, cadastro=True) for campo in campos}
