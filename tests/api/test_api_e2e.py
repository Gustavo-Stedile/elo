"""Teste ponta a ponta via HTTP (FastAPI + SQLAlchemy + SQLite temporário).

Rodar na raiz do projeto:  python -m unittest tests.api.test_api_e2e -v
É ignorado automaticamente se fastapi/httpx não estiverem instalados.
"""
import unittest

from tests import api_support


@unittest.skipUnless(api_support.DEPENDENCIAS, "fastapi/httpx/sqlalchemy/bcrypt não instalados")
class FluxoCompletoTest(unittest.TestCase):
    def setUp(self):
        api_support.resetar_banco()
        self.client = api_support.client

    def test_fluxo(self):
        c = self.client
        fund_id, fund = api_support.cadastrar("fundador", "RA00001")
        ana_id, ana = api_support.cadastrar("ana", "RA00002")
        _, fora = api_support.cadastrar("forasteiro")

        # grêmio + estrutura inicial
        r = c.post("/gremio/", json={"nome_gremio": "Grêmio Teste"}, headers=fund)
        self.assertEqual(r.status_code, 201, r.text)
        g = r.json()["gremio"]["id"]

        canais = c.get(f"/gremio/{g}/canais/", headers=fund).json()
        self.assertEqual([x["nome"] for x in canais], ["geral"])
        geral = canais[0]["id"]

        # forasteiro (sem RA) não vê nada; ana entrou pelo RA
        self.assertEqual(c.get(f"/canal/{geral}/mensagens/", headers=fora).status_code, 404)
        self.assertEqual(c.get(f"/gremio/{g}/canais/", headers=fora).status_code, 403)

        # adicionar/remover membros manualmente não é permitido
        self.assertIn(c.post(f"/gremio/{g}/membros/", json={"usuario_id": 3}, headers=fund).status_code, (404, 405))
        self.assertIn(c.delete(f"/gremio/{g}/membros/{ana_id}", headers=fund).status_code, (404, 405))

        r = c.post(f"/canal/{geral}/mensagens/", json={"conteudo": "olá!"}, headers=ana)
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["autor_nome"], "ana")
        msgs = c.get(f"/canal/{geral}/mensagens/", headers=fund).json()
        self.assertEqual([m["conteudo"] for m in msgs], ["olá!"])

        # ana não administra nada
        r = c.post(f"/gremio/{g}/canais/", json={"nome": "x"}, headers=ana)
        self.assertEqual(r.status_code, 403)

        # retirar do cargo padrão a permissão de enviar no canal; depois devolvê-la
        cargos = c.get(f"/gremio/{g}/cargos/", headers=fund).json()
        padrao = next(x["id"] for x in cargos if x["padrao"])
        url = f"/canal/{geral}/permissoes/cargos/{padrao}"
        r = c.put(url, json={"negar": ["ENVIAR_MENSAGENS"]}, headers=fund)
        self.assertIn(r.status_code, (200, 204), r.text)
        r = c.post(f"/canal/{geral}/mensagens/", json={"conteudo": "..."}, headers=ana)
        self.assertEqual(r.status_code, 403)
        r = c.put(url, json={"permitir": ["ENVIAR_MENSAGENS"]}, headers=fund)
        self.assertIn(r.status_code, (200, 204), r.text)
        r = c.post(f"/canal/{geral}/mensagens/", json={"conteudo": "voltei"}, headers=ana)
        self.assertEqual(r.status_code, 201, r.text)

        # canal privado: some da listagem de quem não tem acesso
        r = c.post(f"/gremio/{g}/canais/", json={"nome": "diretoria"}, headers=fund)
        privado = r.json()["id"]
        r = c.put(f"/canal/{privado}/permissoes/cargos/{padrao}", json={"negar": ["VER_CANAL"]}, headers=fund)
        self.assertIn(r.status_code, (200, 204), r.text)
        nomes = [x["nome"] for x in c.get(f"/gremio/{g}/canais/", headers=ana).json()]
        self.assertEqual(nomes, ["geral"])
        self.assertEqual(c.get(f"/canal/{privado}", headers=ana).status_code, 404)

        # liberar só a ana (permissão por usuário no canal)
        r = c.put(f"/canal/{privado}/permissoes/usuarios/{ana_id}",
                  json={"permitir": ["VER_CANAL", "LER_HISTORICO", "ENVIAR_MENSAGENS"]}, headers=fund)
        self.assertIn(r.status_code, (200, 204), r.text)
        self.assertEqual(c.post(f"/canal/{privado}/mensagens/", json={"conteudo": "psiu"}, headers=ana).status_code, 201)

        # permissão individual no grêmio e cargo de administrador
        r = c.put(f"/gremio/{g}/membros/{ana_id}/permissoes",
                  json={"permitir": ["GERENCIAR_CANAIS"]}, headers=fund)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(c.post(f"/gremio/{g}/canais/", json={"nome": "da-ana"}, headers=ana).status_code, 403)
        admin = next(x["id"] for x in cargos if x["nome"] == "Administrador")
        r = c.put(f"/gremio/{g}/membros/{ana_id}/cargos/{admin}", headers=fund)
        self.assertEqual(r.status_code, 204, r.text)
        self.assertEqual(c.post(f"/gremio/{g}/canais/", json={"nome": "da-ana"}, headers=ana).status_code, 201)

        # validação
        r = c.put(f"/canal/{geral}/permissoes/usuarios/{ana_id}", json={"negar": ["VOAR"]}, headers=fund)
        self.assertEqual(r.status_code, 422)
        r = c.put(f"/canal/{geral}/permissoes/usuarios/{ana_id}", json={"negar": ["GERENCIAR_CARGOS"]}, headers=fund)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(c.get(f"/gremio/{g}/canais/").status_code, 401)  # sem token


if __name__ == "__main__":
    unittest.main()
