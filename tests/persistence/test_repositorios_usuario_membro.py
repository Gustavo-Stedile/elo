import unittest

# TODO: Ampliar testes de GremioRepository (87,27%) e UnitOfWork (88,89%), cobrindo também caminhos de falha e transações.
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from application.exceptions.membro_gremio_exceptions import (
    MembroJaExisteErro,
    UsuarioOuGremioNaoEncontradoErro,
)
from application.exceptions.usuario_exceptions import (
    CPFJaCadastradoErro,
    EmailJaCadastradoErro,
    RAJaCadastradoErro,
    UsuarioNaoExisteErro,
)
from domain.core import MembroGremio, Usuario
from infra.core.orm import GremioORM
from infra.core.repositories.membro_gremio_repo import MembroGremioRepository
from infra.core.repositories.usuario_repo import UsuarioRepository
from infra.database import Base


def _sessao():
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _fk(conexao, _):
        conexao.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    return Session(engine)


def _usuario(n, **extra):
    dados = dict(
        id=None, nome=f"Usuario {n}", cpf=f"000.000.000-0{n}",
        email=f"u{n}@exemplo.com", ra=f"RA0000{n}", senha="hash",
    )
    dados.update(extra)
    return Usuario(**dados)


class UsuarioRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.db = _sessao()
        self.repo = UsuarioRepository(self.db)

    def tearDown(self):
        self.db.close()

    def test_consultas(self):
        u = self.repo.create(_usuario(1))
        self.repo.create(_usuario(2, ra=None))
        self.assertEqual(u.id, self.repo.get_by_id(u.id).id)
        self.assertEqual(u.id, self.repo.get_by_cpf("000.000.000-01").id)
        self.assertEqual(u.id, self.repo.get_by_email("u1@exemplo.com").id)
        self.assertEqual(u.id, self.repo.get_by_ra("RA00001").id)
        self.assertIsNone(self.repo.get_by_ra("nada"))
        self.assertEqual([u.id], [x.id for x in self.repo.listar_com_ra()])
        self.assertEqual({u.id}, set(self.repo.get_many([u.id, 999])))

    def test_update(self):
        u = self.repo.create(_usuario(1))
        u.nome = "Novo Nome"
        self.assertEqual("Novo Nome", self.repo.update(u).nome)
        with self.assertRaises(UsuarioNaoExisteErro):
            self.repo.update(_usuario(2, id=999))

    def test_duplicidades_no_create(self):
        self.repo.create(_usuario(1))
        with self.assertRaises(EmailJaCadastradoErro):
            self.repo.create(_usuario(2, email="u1@exemplo.com"))

    def test_duplicidade_no_update(self):
        self.repo.create(_usuario(1))
        outro = self.repo.create(_usuario(2))
        outro.email = "u1@exemplo.com"
        with self.assertRaises(EmailJaCadastradoErro):
            self.repo.update(outro)

    def test_erro_de_integridade_desconhecido_propaga(self):
        erro = IntegrityError("x", {}, Exception("not null constraint"))
        with self.assertRaises(IntegrityError):
            self.repo._tratar_erro_integridade(erro)


class MembroGremioRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.db = _sessao()
        usuarios = UsuarioRepository(self.db)
        self.u1 = usuarios.create(_usuario(1))
        self.u2 = usuarios.create(_usuario(2))
        gremio = GremioORM(nome="G", instituicao="IFSP", etapa_ensino=3,
                           legitimado=False, fundador_id=self.u1.id)
        self.db.add(gremio)
        self.db.flush()
        self.g = gremio.id
        self.repo = MembroGremioRepository(self.db)

    def tearDown(self):
        self.db.close()

    def test_crud(self):
        m = self.repo.create(MembroGremio(None, self.u1.id, self.g))
        self.repo.create(MembroGremio(None, self.u2.id, self.g))
        self.assertEqual(m.id, self.repo.get(self.g, self.u1.id).id)
        self.assertIsNone(self.repo.get(self.g, 999))
        self.assertEqual(2, len(self.repo.listar_por_gremio(self.g)))
        m.permissoes_permitidas = 4
        self.assertEqual(4, self.repo.atualizar_permissoes(m).permissoes_permitidas)
        self.repo.remover(m.id)
        self.repo.remover(m.id)
        self.assertIsNone(self.repo.get(self.g, self.u1.id))

    def test_membro_duplicado(self):
        self.repo.create(MembroGremio(None, self.u1.id, self.g))
        with self.assertRaises(MembroJaExisteErro):
            self.repo.create(MembroGremio(None, self.u1.id, self.g))

    def test_chave_estrangeira_invalida(self):
        with self.assertRaises(UsuarioOuGremioNaoEncontradoErro):
            self.repo.create(MembroGremio(None, 9999, self.g))


class PermissaoCanalSchemaTest(unittest.TestCase):
    def test_de_dominio(self):
        from domain.core import PermissaoCanal
        from presentation.schemas.canal_schemas import PermissaoCanalResposta

        resposta = PermissaoCanalResposta.de_dominio(PermissaoCanal(1, 2, 1, 0, cargo_id=3))
        self.assertEqual((2, 3, None), (resposta.canal_id, resposta.cargo_id, resposta.usuario_id))
        self.assertIn("VER_CANAL", resposta.permitir)
        self.assertEqual([], resposta.negar)


if __name__ == "__main__":
    unittest.main()
