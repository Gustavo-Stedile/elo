import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from tests import api_support
from tests.api_support import ApiBase


@unittest.skipUnless(api_support.DEPENDENCIAS, "dependências da API não instaladas")
class MainInicializacaoTest(ApiBase):
    def test_prepara_modelo_ao_iniciar(self):
        import main
        from presentation.deps import canal_deps

        with patch.object(canal_deps, "_moderador_mensagem") as moderador:
            callback = next(
                callback
                for callback in main.app.router.on_startup
                if callback.__name__ == "preparar_modelo_moderacao"
            )
            callback()

        moderador.preparar.assert_called_once()

    def _popular(self):
        import main
        from domain.core.permissoes import Permissao
        from infra.core.repositories.permissao_canal_repo import PermissaoCanalRepository
        from infra.database import SessionLocal

        g = f"/gremio/{self.g}"
        permissoes = [
            "GERENCIAR_CARGOS", "GERENCIAR_CANAIS", "CRIAR_ENQUETE", "CRIAR_COMUNICADO",
            "GERENCIAR_GREMIO", "VER_CANAL", "ENVIAR_MENSAGENS",
        ]
        r = self.c.post(f"{g}/cargos/", headers=self.fund, json={
            "nome": "Legado", "prioridade": 10, "cor": "#112233", "permissoes": permissoes,
        })
        self.assertEqual(r.status_code, 201, r.text)
        cargo = r.json()["id"]
        self.ok(self.c.put(f"{g}/membros/{self.bob_id}/cargos/{cargo}", headers=self.fund), 200, 204)
        self.ok(self.c.put(
            f"{g}/membros/{self.ana_id}/permissoes", headers=self.fund,
            json={"permitir": ["CRIAR_ENQUETE", "GERENCIAR_CANAIS", "VER_CANAL"], "negar": []},
        ))
        validade = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        self.ok(self.c.post(f"{g}/enquetes", headers=self.fund,
                            json={"pergunta": "Pergunta?", "opcoes": ["a", "b"]}))
        self.ok(self.c.post(f"{g}/comunicados", headers=self.fund,
                            json={"titulo": "Aviso", "texto": "Texto do aviso", "valido_ate": validade}))
        with SessionLocal() as db:
            repo = PermissaoCanalRepository(db)
            repo.definir_cargo(self.geral, cargo, int(Permissao.GERENCIAR_MENSAGENS), int(Permissao.ENVIAR_MENSAGENS))
            repo.definir_usuario(self.geral, self.ana_id, int(Permissao.LER_HISTORICO), 0)
            repo.definir_usuario(self.geral, self.fora_id, int(Permissao.LER_HISTORICO), 0)
            db.commit()
        return main

    def test_reaplicar_permissoes_existentes_e_idempotente(self):
        main = self._popular()
        main.init_permissoes_objeto_existentes()
        main.init_permissoes_objeto_existentes()
        main.init_permissoes_globais()
        r = self.c.get(f"/gremio/{self.g}/membros", headers=self.fund)
        self.assertEqual(200, r.status_code, r.text)

    def test_migracao_de_colunas_legadas(self):
        import main
        from sqlalchemy import inspect, text

        main.init_db()
        removidas = {
            "cargos": ["max_ocupantes", "permite_atribuicao", "permissao_administracao"],
            "canais": ["permissao_ver", "permissao_ler", "permissao_escrever", "permissao_gerenciar_mensagens"],
            "gremios": ["descricao"],
            "mensagens": ["marcada_inapropriada_ia", "avaliacao_admin"],
        }
        with main.engine.begin() as conexao:
            for tabela, colunas in removidas.items():
                for coluna in colunas:
                    conexao.execute(text(f"ALTER TABLE {tabela} DROP COLUMN {coluna}"))
        main.init_db()
        with main.engine.connect() as conexao:
            for tabela, colunas in removidas.items():
                existentes = {c["name"] for c in inspect(conexao).get_columns(tabela)}
                self.assertTrue(set(colunas) <= existentes, tabela)

    def test_health_check(self):
        import main

        self.assertEqual("ok", main.health_check()["status"])


if __name__ == "__main__":
    unittest.main()
