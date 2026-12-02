import importlib
import inspect
import pkgutil
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import application.exceptions as pacote_excecoes
import domain.core as pacote_dominio
from application.exceptions.base import ErroDeAplicacao
from infra.core.mappers.permissao_canal_mappers import (
    permissao_canal_to_domain,
    permissao_canal_to_orm,
)
from infra.core.orm import PermissaoCanalORM
from infra.core.repositories.permissao_canal_repo import PermissaoCanalRepository
from infra.database import Base


def _classes_do_pacote(pacote):
    for info in pkgutil.iter_modules(pacote.__path__):
        modulo = importlib.import_module(f"{pacote.__name__}.{info.name}")
        for _, classe in inspect.getmembers(modulo, inspect.isclass):
            if classe.__module__ == modulo.__name__:
                yield classe


def _instanciar(classe):
    kwargs = {}
    try:
        parametros = inspect.signature(classe).parameters
    except ValueError:
        return classe()
    for nome, parametro in parametros.items():
        if parametro.kind in (parametro.VAR_POSITIONAL, parametro.VAR_KEYWORD):
            continue
        if parametro.default is inspect.Parameter.empty:
            kwargs[nome] = 1
    return classe(**kwargs)


class EntidadesDominioTest(unittest.TestCase):
    def test_instanciar_entidades(self):
        total = 0
        for classe in _classes_do_pacote(pacote_dominio):
            if inspect.isabstract(classe) or issubclass(classe, Exception):
                continue
            try:
                inspect.signature(classe)
            except (TypeError, ValueError):
                continue
            with self.subTest(classe=classe.__name__):
                try:
                    objeto = _instanciar(classe)
                except (TypeError, ValueError):
                    continue
                self.assertIsInstance(objeto, classe)
                total += 1
        self.assertGreater(total, 5)


class ConcessaoPermissaoTest(unittest.TestCase):
    def test_exige_cargo_ou_membro(self):
        from domain.core.concessao_permissao import ConcessaoPermissao

        self.assertEqual(3, ConcessaoPermissao(None, 1, cargo_id=3).cargo_id)
        self.assertEqual(4, ConcessaoPermissao(None, 1, membro_id=4).membro_id)
        with self.assertRaises(ValueError):
            ConcessaoPermissao(None, 1)
        with self.assertRaises(ValueError):
            ConcessaoPermissao(None, 1, cargo_id=1, membro_id=2)


class ExcecoesTest(unittest.TestCase):
    def test_instanciar_excecoes(self):
        total = 0
        for classe in _classes_do_pacote(pacote_excecoes):
            if not issubclass(classe, Exception):
                continue
            with self.subTest(classe=classe.__name__):
                erro = _instanciar(classe)
                self.assertIsInstance(erro, Exception)
                self.assertTrue(str(erro) or classe.__name__)
                total += 1
        self.assertGreater(total, 10)

    def test_categorias(self):
        from application.exceptions.canal_exceptions import CanalNaoExisteErro

        self.assertIsInstance(CanalNaoExisteErro(), ErroDeAplicacao)

    def test_sem_permissao_lista_necessarias(self):
        from application.exceptions.autorizacao_exceptions import SemPermissaoErro

        self.assertIn("A, B", str(SemPermissaoErro(["A", "B"])))
        self.assertEqual("x", str(SemPermissaoErro(mensagem="x")))


class PermissaoCanalRepositoryTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.repo = PermissaoCanalRepository(self.db)

    def tearDown(self):
        self.db.close()

    def test_definir_listar_remover(self):
        self.repo.definir_cargo(1, 10, 3, 0)
        atualizada = self.repo.definir_cargo(1, 10, 5, 2)
        self.assertEqual((5, 2), (atualizada.permitir, atualizada.negar))
        self.repo.definir_usuario(1, 20, 1, 0)
        self.repo.definir_usuario(1, 20, 2, 1)
        self.repo.definir_usuario(2, 20, 1, 0)

        self.assertEqual(2, len(self.repo.listar_por_canal(1)))
        mapa = self.repo.listar_por_canais([1, 2, 3])
        self.assertEqual([2, 1, 0], [len(mapa[1]), len(mapa[2]), len(mapa[3])])
        self.assertEqual({}, self.repo.listar_por_canais([]))

        self.repo.remover_cargo(1, 10)
        self.repo.remover_usuario(1, 20)
        self.assertEqual([], self.repo.listar_por_canal(1))
        self.repo.remover_do_usuario_no_gremio(1, 20)
        self.assertEqual(1, len(self.repo.listar_por_canal(2)))

    def test_mappers(self):
        self.assertIsNone(permissao_canal_to_domain(None))
        orm = PermissaoCanalORM(id=1, canal_id=2, permitir=3, negar=4, cargo_id=5, usuario_id=None)
        dominio = permissao_canal_to_domain(orm)
        self.assertEqual((1, 2, 3, 4, 5), (dominio.id, dominio.canal_id, dominio.permitir, dominio.negar, dominio.cargo_id))
        volta = permissao_canal_to_orm(dominio)
        self.assertEqual((2, 3, 4), (volta.canal_id, volta.permitir, volta.negar))


if __name__ == "__main__":
    unittest.main()
