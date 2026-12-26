"""O plantão de um turno real, lido do plantao.json da pasta dele."""

import json
from pathlib import Path

from plantao.contrato_do_plantao import Plantao


def plantao_do_turno(turno: Path) -> Plantao:
    return Plantao.model_validate(json.loads((turno / "plantao.json").read_text(encoding="utf-8")))
