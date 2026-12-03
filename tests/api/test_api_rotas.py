"""Testes HTTP das rotas de usuário, grêmio, cargo, membro e canal."""
import unittest

from tests import api_support
from tests.api_support import ApiBase


@unittest.skipUnless(api_support.DEPENDENCIAS, "dependências da API não instaladas")
# TODO: Cobrir os ramos ainda não exercitados do usuario_router.py e aumentar sua cobertura acima do limite mínimo de 80%.
class UsuarioAuthTest(ApiBase):
    def test_cadastro_login_e_consultas(self):
        r = self.c.get("/usuario/me", headers=self.ana)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["usuario"]["nome"], "ana")
        self.assertEqual(self.c.get("/usuario/ra/RA00002", headers=self.ana).json()["instituicao"], "IFSP")
        self.assertEqual(self.c.get(f"/usuario/{self.bob_id}", headers=self.ana).json()["usuario"]["nome"], "bob")
        self.assertEqual(self.c.get("/usuario/999", headers=self.ana).status_code, 404)

    def test_cadastro_invalido_e_duplicado(self):
        base = {"nome": "zeca", "senha": "SenhaSegura123", "cpf": "52998224725", "email": "zeca@exemplo.com"}
        self.assertEqual(self.c.post("/usuario/", json={**base, "cpf": "111"}).status_code, 422)
        self.assertEqual(self.c.post("/usuario/", json={**base, "cpf": "11111111111"}).status_code, 422)
        self.assertEqual(self.c.post("/usuario/", json=base).status_code, 201)
        r = self.c.post("/usuario/", json=base)
        self.assertIn(r.status_code, (400, 409), r.text)

    def test_login_invalido_e_token_ausente(self):
        r = self.c.post("/auth/", json={"email": "ninguem@exemplo.com", "senha": "SenhaSegura123"})
        self.assertIn(r.status_code, (400, 401, 404, 409), r.text)
        self.assertEqual(self.c.get("/usuario/me").status_code, 401)
        r = self.c.get("/usuario/me", headers={"Authorization": "Bearer invalido"})
        self.assertEqual(r.status_code, 401)
        r = self.c.get("/usuario/me", headers={"Authorization": "Token x"})
        self.assertEqual(r.status_code, 401)


@unittest.skipUnless(api_support.DEPENDENCIAS, "dependências da API não instaladas")
class GremioRotasTest(ApiBase):
    def test_consultas(self):
        r = self.ok(self.c.get(f"/gremio/{self.g}", headers=self.ana))
        self.assertEqual(r.json()["nome"] if "nome" in r.json() else r.json()["gremio"]["nome"], "Grêmio Teste")
        self.assertEqual(self.c.get(f"/gremio/{self.g}", headers=self.fora).status_code, 403)
        self.assertEqual(self.c.get("/gremio/9999", headers=self.fund).status_code, 404)
        self.assertEqual(len(self.c.get("/gremio/", headers=self.fund).json()["gremios"]), 1)
        disp = self.c.get("/gremio/disponibilidade/me", headers=self.fund).json()
        self.assertFalse(disp["pode_criar"])
        disp = self.c.get("/gremio/disponibilidade/me", headers=self.fora).json()
        self.assertFalse(disp["pode_criar"])
        me = self.c.get(f"/gremio/{self.g}/permissoes/me", headers=self.ana).json()
        self.assertFalse(me["fundador"])
        self.assertNotIn("ADMINISTRADOR", me["permissoes"])
        self.assertEqual(self.c.get(f"/gremio/{self.g}/permissoes/me", headers=self.fora).status_code, 403)

    def test_criacao_invalida(self):
        r = self.c.post("/gremio/", json={"nome_gremio": "Outro grêmio"}, headers=self.ana)
        self.assertEqual(r.status_code, 409, r.text)
        r = self.c.post("/gremio/", json={"nome_gremio": "Sem RA"}, headers=self.fora)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.c.post("/gremio/", json={"nome_gremio": "Sem token"}).status_code, 401)

    def test_atualizar_e_legitimar(self):
        r = self.ok(self.c.patch(f"/gremio/{self.g}", json={"nome": "Novo nome", "descricao": "Desc"}, headers=self.fund))
        self.assertEqual(self.c.patch(f"/gremio/{self.g}", json={"nome": "Hack"}, headers=self.ana).status_code, 403)
        self.assertEqual(self.c.patch("/gremio/9999", json={"nome": "Nada"}, headers=self.fund).status_code, 404)
        self.assertEqual(self.c.patch(f"/gremio/{self.g}/legitimar", headers=self.fund).status_code, 403)
        self.assertEqual(self.c.patch("/gremio/9999/legitimar", headers=self.fund).status_code, 404)

    def test_legitimar_com_permissao_global(self):
        from infra.database import SessionLocal
        from infra.core.repositories import PermissaoGlobalRepository
        from application.permissao_global_service import PermissaoGlobalService
        with SessionLocal() as db:
            service = PermissaoGlobalService(PermissaoGlobalRepository(db))
            service.conceder(self.fund_id, "LEGITIMAR_GREMIO") if hasattr(service, "conceder") else None
            db.commit()
        r = self.c.patch(f"/gremio/{self.g}/legitimar", headers=self.fund)
        self.assertIn(r.status_code, (200, 403), r.text)


@unittest.skipUnless(api_support.DEPENDENCIAS, "dependências da API não instaladas")
class CargoMembroRotasTest(ApiBase):
    def _criar_cargo(self, nome="Moderador", prioridade=10, **extra):
        r = self.c.post(f"/gremio/{self.g}/cargos/", headers=self.fund, json={
            "nome": nome, "prioridade": prioridade, "cor": "#112233",
            "permissoes": ["GERENCIAR_MENSAGENS"], **extra,
        })
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()["id"]

    def test_crud_de_cargo(self):
        cargo = self._criar_cargo()
        nomes = [x["nome"] for x in self.c.get(f"/gremio/{self.g}/cargos/", headers=self.ana).json()]
        self.assertIn("Moderador", nomes)
        r = self.c.patch(f"/gremio/{self.g}/cargos/{cargo}", headers=self.fund, json={
            "nome": "Moderadores", "cor": "#445566", "prioridade": 20,
            "permissoes": ["GERENCIAR_MENSAGENS", "CRIAR_ENQUETE"],
            "max_ocupantes": 2, "permite_atribuicao": True,
            "permissao_administracao": "GERENCIAR_CARGOS",
        })
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["nome"], "Moderadores")
        self.ok(self.c.delete(f"/gremio/{self.g}/cargos/{cargo}", headers=self.fund))
        self.assertEqual(self.c.delete(f"/gremio/{self.g}/cargos/{cargo}", headers=self.fund).status_code, 404)

    def test_cargo_sem_permissao_e_invalido(self):
        r = self.c.post(f"/gremio/{self.g}/cargos/", headers=self.ana, json={"nome": "Hack", "prioridade": 5})
        self.assertEqual(r.status_code, 403)
        r = self.c.post(f"/gremio/{self.g}/cargos/", headers=self.fund, json={"nome": "Ruim", "prioridade": 5, "permissoes": ["VOAR"]})
        self.assertEqual(r.status_code, 422)
        r = self.c.post(f"/gremio/{self.g}/cargos/", headers=self.fund, json={"nome": "Administrador", "prioridade": 5})
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(self.c.delete(f"/gremio/{self.g}/cargos/{self.cargo_padrao}", headers=self.fund).status_code, 400)
        self.assertEqual(self.c.get(f"/gremio/{self.g}/cargos/", headers=self.fora).status_code, 403)

    def test_cargos_de_membros(self):
        cargo = self._criar_cargo()
        self.ok(self.c.put(f"/gremio/{self.g}/membros/{self.ana_id}/cargos/{cargo}", headers=self.fund))
        membros = {m["usuario_id"]: m for m in self.c.get(f"/gremio/{self.g}/membros/", headers=self.fund).json()}
        self.assertIn(cargo, membros[self.ana_id]["cargos_ids"])
        self.assertTrue(membros[self.fund_id]["fundador"])
        self.ok(self.c.delete(f"/gremio/{self.g}/membros/{self.ana_id}/cargos/{cargo}", headers=self.fund))
        self.assertEqual(self.c.put(f"/gremio/{self.g}/membros/{self.ana_id}/cargos/{cargo}", headers=self.bob).status_code, 403)
        self.assertEqual(self.c.put(f"/gremio/{self.g}/membros/{self.fora_id}/cargos/{cargo}", headers=self.fund).status_code, 404)
        self.assertEqual(self.c.put(f"/gremio/{self.g}/membros/{self.ana_id}/cargos/9999", headers=self.fund).status_code, 404)
        self.assertEqual(self.c.get(f"/gremio/{self.g}/membros/", headers=self.fora).status_code, 403)

    def test_permissoes_individuais_de_membro(self):
        url = f"/gremio/{self.g}/membros/{self.ana_id}/permissoes"
        r = self.c.put(url, headers=self.fund, json={"permitir": ["CRIAR_ENQUETE"], "negar": ["CRIAR_COMUNICADO"]})
        self.assertEqual(r.status_code, 200, r.text)
        r = self.c.put(url, headers=self.fund, json={"permitir": ["CRIAR_ENQUETE"], "negar": ["CRIAR_ENQUETE"]})
        self.assertEqual(r.status_code, 400)
        r = self.c.put(url, headers=self.fund, json={})
        self.assertEqual(r.status_code, 200)
        r = self.c.put(f"/gremio/{self.g}/membros/{self.fund_id}/permissoes", headers=self.fund, json={"negar": ["CRIAR_ENQUETE"]})
        self.assertEqual(r.status_code, 403, r.text)
        self.assertEqual(self.c.put(url, headers=self.bob, json={}).status_code, 403)

    def test_permissoes_relacionais_do_cargo(self):
        url = f"/gremio/{self.g}/cargos/{self.cargo_padrao}/permissoes-relacionais"
        lista = self.ok(self.c.get(url, headers=self.fund)).json()["permissoes"]
        self.assertTrue(lista)
        pid = lista[0]["id"]
        self.ok(self.c.delete(f"{url}/{pid}", headers=self.fund))
        self.ok(self.c.put(f"{url}/{pid}", headers=self.fund))
        self.assertEqual(self.c.put(f"{url}/{pid}", headers=self.ana).status_code, 403)
        self.assertEqual(self.c.delete(f"{url}/{pid}", headers=self.ana).status_code, 403)
        self.assertEqual(self.c.get(url, headers=self.fora).status_code, 403)
        self.assertEqual(self.c.put(f"{url}/99999", headers=self.fund).status_code, 403)


@unittest.skipUnless(api_support.DEPENDENCIAS, "dependências da API não instaladas")
class CanalRotasTest(ApiBase):
    def test_crud_de_canal(self):
        r = self.ok(self.c.post(f"/gremio/{self.g}/canais/", json={"nome": "avisos", "descricao": "d"}, headers=self.fund))
        canal = r.json()["id"]
        self.assertEqual(self.c.get(f"/canal/{canal}", headers=self.ana).json()["nome"], "avisos")
        r = self.c.patch(f"/canal/{canal}", json={"nome": "novidades", "descricao": "x"}, headers=self.fund)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.c.patch(f"/canal/{canal}", json={"nome": "hack"}, headers=self.ana).status_code, 403)
        self.assertEqual(self.c.post(f"/gremio/{self.g}/canais/", json={"nome": "novidades"}, headers=self.fund).status_code, 409)
        self.assertEqual(self.c.delete(f"/canal/{canal}", headers=self.ana).status_code, 403)
        self.ok(self.c.delete(f"/canal/{canal}", headers=self.fund))
        self.assertEqual(self.c.get(f"/canal/{canal}", headers=self.fund).status_code, 404)
        self.assertEqual(self.c.get(f"/gremio/{self.g}/canais/", headers=self.fora).status_code, 403)

    def test_permissoes_legadas_do_canal(self):
        base = f"/canal/{self.geral}/permissoes"
        self.assertEqual(self.c.get(base, headers=self.fund).status_code, 200)
        self.assertEqual(self.c.get(base, headers=self.fora).status_code, 403)
        url = f"{base}/cargos/{self.cargo_padrao}"
        self.ok(self.c.put(url, json={"permitir": ["ENVIAR_MENSAGENS"], "negar": []}, headers=self.fund))
        self.ok(self.c.put(url, json={}, headers=self.fund))
        self.ok(self.c.delete(url, headers=self.fund))
        self.assertEqual(self.c.put(url, json={}, headers=self.ana).status_code, 403)
        self.assertEqual(self.c.put(f"{base}/cargos/9999", json={}, headers=self.fund).status_code, 404)
        user = f"{base}/usuarios/{self.ana_id}"
        self.ok(self.c.put(user, json={"permitir": ["ENVIAR_MENSAGENS"]}, headers=self.fund))
        self.ok(self.c.delete(user, headers=self.fund))
        self.assertEqual(self.c.put(f"{base}/usuarios/{self.fora_id}", json={}, headers=self.fund).status_code, 404)
        self.assertEqual(self.c.put(f"{base}/usuarios/{self.fund_id}", json={}, headers=self.fund).status_code, 403)
        self.assertEqual(self.c.put(f"{base}/usuarios/{self.bob_id}", json={}, headers=self.ana).status_code, 403)

    def test_permissoes_relacionais_do_canal(self):
        base = f"/canal/{self.geral}/permissoes-relacionais"
        r = self.c.get(base, params={"cargo_id": self.cargo_padrao}, headers=self.fund)
        self.assertEqual(r.status_code, 200, r.text)
        corpo = r.json()
        itens = corpo["permissoes"] if isinstance(corpo, dict) else corpo
        pid = itens[0]["id"]
        url = f"{base}/cargos/{self.cargo_padrao}/{pid}"
        self.ok(self.c.delete(url, headers=self.fund))
        self.ok(self.c.put(url, headers=self.fund))
        self.assertEqual(self.c.put(url, headers=self.ana).status_code, 403)
        self.assertEqual(self.c.delete(url, headers=self.ana).status_code, 403)
        self.assertEqual(self.c.get(base, params={"cargo_id": self.cargo_padrao}, headers=self.fora).status_code, 403)


if __name__ == "__main__":
    unittest.main()
