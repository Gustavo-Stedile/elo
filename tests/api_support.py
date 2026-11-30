"""Infraestrutura compartilhada dos testes HTTP (FastAPI + SQLite temporário).

O módulo `main` cria o banco no import, então o banco temporário é definido
uma única vez por processo. Cada teste chama `resetar_banco()` para começar
limpo (o RA é resolvido para a mesma instituição, logo só existe um grêmio por vez).
"""
import atexit
import importlib.util
import os
import tempfile
import threading
from unittest.mock import Mock

DEPENDENCIAS = all(
    importlib.util.find_spec(m) for m in ("fastapi", "httpx", "sqlalchemy", "bcrypt")
)

_tmp = None
if DEPENDENCIAS:
    if "ELO_DATABASE_URL" not in os.environ:
        _tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        os.environ["ELO_DATABASE_URL"] = f"sqlite:///{_tmp.name}/teste.db"
    os.environ["ELO_RESET_DB"] = "1"

    from fastapi.testclient import TestClient

    import main
    import infra.database
    from presentation.deps import canal_deps

    client = TestClient(main.app)

    import bcrypt

    _gensalt_original = bcrypt.gensalt
    # Custo mínimo do bcrypt para os testes não demorarem.
    bcrypt.gensalt = lambda rounds=4, prefix=b"2b": _gensalt_original(rounds, prefix)
    @atexit.register
    def _limpar():
        client.close()
        infra.database.engine.dispose()
        if _tmp:
            _tmp.cleanup()


def moderador_falso():
    """Moderador sem modelo: marca como inadequada qualquer mensagem com 'idiota'."""
    moderador = Mock()
    moderador.avaliar.side_effect = (
        lambda texto: {"insulto": 0.9} if "idiota" in texto.lower() else {}
    )
    return moderador


def resetar_banco():
    main.init_db()
    main.init_permissoes_globais()
    canal_deps._moderador_mensagem = moderador_falso()


_contador = 0
_lock = threading.Lock()


def _proximo():
    global _contador
    with _lock:
        _contador += 1
        return _contador


def _cpf_valido(base: int) -> str:
    digitos = [int(d) for d in f"{base:09d}"]
    for tamanho in (9, 10):
        soma = sum(d * (tamanho + 1 - i) for i, d in enumerate(digitos))
        digitos.append((soma * 10 % 11) % 10)
    return "".join(map(str, digitos))


def cadastrar(nome, ra=None):
    """Cadastra e autentica um usuário. Retorna (id, cabeçalhos)."""
    n = _proximo()
    r = client.post("/usuario/", json={
        "nome": nome, "senha": "SenhaSegura123",
        "cpf": _cpf_valido(100000 + n), "email": f"{nome}{n}@exemplo.com",
        "ra": ra,
    })
    assert r.status_code == 201, r.text
    uid = r.json()["usuario"]["id"]
    r = client.post("/auth/", json={"email": f"{nome}{n}@exemplo.com", "senha": "SenhaSegura123"})
    assert r.status_code == 200, r.text
    return uid, {"Authorization": "Bearer " + r.json()["access_token"]}


import unittest  # noqa: E402


class ApiBase(unittest.TestCase):
    """Cria um grêmio com fundador, dois membros (ana, bob) e um forasteiro."""

    def setUp(self):
        resetar_banco()
        self.c = client
        self.fund_id, self.fund = cadastrar("fundador", "RA00001")
        self.ana_id, self.ana = cadastrar("ana", "RA00002")
        self.bob_id, self.bob = cadastrar("bob", "RA00003")
        self.fora_id, self.fora = cadastrar("fora")
        r = self.c.post("/gremio/", json={"nome_gremio": "Grêmio Teste"}, headers=self.fund)
        assert r.status_code == 201, r.text
        self.g = r.json()["gremio"]["id"]
        self.geral = self.c.get(f"/gremio/{self.g}/canais/", headers=self.fund).json()[0]["id"]
        cargos = self.c.get(f"/gremio/{self.g}/cargos/", headers=self.fund).json()
        self.cargo_padrao = next(x["id"] for x in cargos if x["padrao"])
        self.cargo_admin = next(x["id"] for x in cargos if x["nome"] == "Administrador")

    def ok(self, resposta, *codigos):
        self.assertIn(resposta.status_code, codigos or (200, 201, 204), resposta.text)
        return resposta
