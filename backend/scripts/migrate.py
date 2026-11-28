"""Migrações no início do container, tolerante a "banco mais novo que o código".

Se o banco já está numa revisão que este código não conhece (ex.: o Render voltou para a
imagem anterior depois de um deploy que já tinha migrado, ou uma prévia de PR migrou o mesmo
banco), `alembic upgrade head` falha com "Can't locate revision" e o serviço não sobe.
Nesse caso o esquema já é igual ou mais novo e compatível para trás (só criamos tabelas e
colunas), então registramos o aviso e seguimos. Qualquer outro erro continua derrubando o deploy.
"""

import sys

from alembic import command
from alembic.config import Config
from alembic.util import CommandError


def main() -> int:
    try:
        command.upgrade(Config("alembic.ini"), "head")
    except CommandError as exc:
        if "Can't locate revision" in str(exc):
            print(
                f"AVISO: o banco está numa migração mais nova que este código ({exc}). "
                "Subindo mesmo assim; faça o deploy do commit mais recente para alinhar.",
                file=sys.stderr,
            )
            return 0
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
