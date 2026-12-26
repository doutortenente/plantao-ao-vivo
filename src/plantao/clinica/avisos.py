"""Aviso do plantão: o que vai para o Conferir e, quando é de segurança, para os Alertas do chat.

- aviso_do_leito(leito, texto): o "ALERTA: " no começo do texto vira o campo `e_alerta`.
- alertas_primeiro(avisos): na ordem em que saem no relatório.
"""

from collections.abc import Iterable
from dataclasses import dataclass

MARCA_DE_ALERTA = "ALERTA: "


@dataclass(frozen=True)
class Aviso:
    leito: str | None  # None quando é do plantão inteiro
    texto: str  # sem a marca de alerta
    e_alerta: bool = False

    def __str__(self) -> str:
        """ "L04: ALERTA: texto", como sai no relatório."""
        dono = f"L{self.leito}: " if self.leito else ""
        return f"{dono}{MARCA_DE_ALERTA if self.e_alerta else ''}{self.texto}"


def aviso_do_leito(leito: str, texto: str) -> Aviso:
    return Aviso(leito, texto.removeprefix(MARCA_DE_ALERTA), texto.startswith(MARCA_DE_ALERTA))


def alertas_primeiro(avisos: Iterable[Aviso]) -> list[Aviso]:
    return sorted(avisos, key=lambda aviso: not aviso.e_alerta)
