"""Ponto de entrada da aplicação do Festival de Inovação do Inatel."""

import sys

from festival.aplicacao import AplicacaoFestival
from festival.console import Console


def main() -> int:
    return AplicacaoFestival(Console()).executar()


if __name__ == "__main__":
    reconfigurar_saida = getattr(sys.stdout, "reconfigure", None)
    if reconfigurar_saida is not None:
        reconfigurar_saida(errors="backslashreplace")
    raise SystemExit(main())
