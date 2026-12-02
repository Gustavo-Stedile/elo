"""Testes HTTP de mensagens, enquetes e comunicados."""
import unittest
from datetime import datetime, timedelta, timezone

from tests import api_support
from tests.api_support import ApiBase


@unittest.skipUnless(api_support.DEPENDENCIAS, "dependências da API não instaladas")
class MensagemRotasTest(ApiBase):
    def _url(self, canal=None):
        return f"/canal/{canal or self.geral}/mensagens/"

    def _enviar(self, headers, texto, canal=None):
        r = self.c.post(self._url(canal), json={"conteudo": texto}, headers=headers)
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def test_enviar_listar_paginar(self):
        ids = [self._enviar(self.ana, f"msg {i}")["id"] for i in range(4)]
        todas = self.c.get(self._url(), headers=self.bob).json()
        self.assertEqual([m["id"] for m in todas], ids)
        r = self.c.get(self._url(), params={"limite": 2}, headers=self.bob).json()
        self.assertEqual([m["id"] for m in r], ids[-2:])
        r = self.c.get(self._url(), params={"antes_de": ids[2]}, headers=self.bob).json()
        self.assertEqual([m["id"] for m in r], ids[:2])
        r = self.c.get(self._url(), params={"depois_de": ids[1]}, headers=self.bob).json()
        self.assertEqual([m["id"] for m in r], ids[2:])
        self.assertEqual(self.c.get(self._url(), params={"limite": 0}, headers=self.bob).status_code, 422)

    def test_envio_invalido(self):
        self.assertEqual(self.c.post(self._url(), json={"conteudo": "   "}, headers=self.ana).status_code, 400)
        self.assertEqual(self.c.post(self._url(), json={"conteudo": "x"}, headers=self.fora).status_code, 404)
        self.assertEqual(self.c.post(self._url(9999), json={"conteudo": "x"}, headers=self.ana).status_code, 404)
        self.assertEqual(self.c.post(self._url(), json={"conteudo": "x"}).status_code, 401)

    def test_editar_e_apagar(self):
        m = self._enviar(self.ana, "original")
        url = f"{self._url()}{m['id']}"
        r = self.c.patch(url, json={"conteudo": "editada"}, headers=self.ana)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["conteudo"], "editada")
        self.assertEqual(self.c.patch(url, json={"conteudo": "hack"}, headers=self.bob).status_code, 403)
        self.assertEqual(self.c.patch(f"{self._url()}9999", json={"conteudo": "x"}, headers=self.ana).status_code, 404)
        self.assertEqual(self.c.delete(url, headers=self.bob).status_code, 403)
        self.assertEqual(self.c.delete(url, headers=self.ana).status_code, 204)
        self.assertEqual(self.c.delete(url, headers=self.ana).status_code, 404)
        outra = self._enviar(self.bob, "de bob")
        self.assertEqual(self.c.delete(f"{self._url()}{outra['id']}", headers=self.fund).status_code, 204)

    def test_mensagem_inadequada_oculta_ate_avaliacao(self):
        m = self._enviar(self.ana, "seu idiota")
        self.assertTrue(m["marcada_inapropriada_ia"])
        visivel_bob = self.c.get(self._url(), headers=self.bob).json()[0]
        self.assertNotIn("idiota", visivel_bob["conteudo"])
        self.assertIn("idiota", self.c.get(self._url(), headers=self.fund).json()[0]["conteudo"])

        url = f"{self._url()}{m['id']}/avaliacao"
        self.assertEqual(self.c.patch(url, json={"apropriada": True}, headers=self.bob).status_code, 403)
        r = self.c.patch(url, json={"apropriada": True}, headers=self.fund)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["avaliacao_admin"])
        self.assertIn("idiota", self.c.get(self._url(), headers=self.bob).json()[0]["conteudo"])

        r = self.c.patch(url, json={"apropriada": False}, headers=self.fund)
        self.assertFalse(r.json()["avaliacao_admin"])
        self.assertNotIn("idiota", self.c.get(self._url(), headers=self.bob).json()[0]["conteudo"])
        self.assertEqual(self.c.patch(f"{self._url()}9999/avaliacao", json={"apropriada": True}, headers=self.fund).status_code, 404)

    def test_edicao_reavalia_com_ia(self):
        m = self._enviar(self.ana, "tudo bem")
        self.assertFalse(m["marcada_inapropriada_ia"])
        r = self.c.patch(f"{self._url()}{m['id']}", json={"conteudo": "idiota"}, headers=self.ana)
        self.assertTrue(r.json()["marcada_inapropriada_ia"])


@unittest.skipUnless(api_support.DEPENDENCIAS, "dependências da API não instaladas")
class EnqueteRotasTest(ApiBase):
    def _criar(self, base, headers=None, **extra):
        corpo = {"pergunta": "Qual a melhor cor?", "opcoes": ["Azul", "Verde"], **extra}
        return self.c.post(f"{base}/enquetes", json=corpo, headers=headers or self.fund)

    def test_enquete_do_gremio_votacao_unica(self):
        base = f"/gremio/{self.g}"
        r = self._criar(base)
        self.assertEqual(r.status_code, 200, r.text)
        enquete = r.json()
        opcoes = [o["id"] for o in enquete["opcoes"]]
        r = self.c.post(f"{base}/enquetes/{enquete['id']}/votos", json={"opcao_ids": [opcoes[0]]}, headers=self.ana)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["opcoes"][0]["votos"], 1)
        r = self.c.post(f"{base}/enquetes/{enquete['id']}/votos", json={"opcao_ids": opcoes}, headers=self.bob)
        self.assertEqual(r.status_code, 400, r.text)
        r = self.c.post(f"{base}/enquetes/{enquete['id']}/votos", json={"opcao_ids": [9999]}, headers=self.bob)
        self.assertIn(r.status_code, (400, 404), r.text)
        r = self.c.post(f"{base}/enquetes/9999/votos", json={"opcao_ids": opcoes[:1]}, headers=self.bob)
        self.assertEqual(r.status_code, 404, r.text)
        self.assertEqual(len(self.c.get(f"{base}/enquetes", headers=self.ana).json()), 1)
        self.assertEqual(self.c.get(f"{base}/enquetes", headers=self.fora).status_code, 403)

    def test_enquete_multipla_e_votos_ocultos(self):
        base = f"/gremio/{self.g}"
        enquete = self._criar(base, tipo_votacao="MULTIPLA", votos_visiveis=False).json()
        opcoes = [o["id"] for o in enquete["opcoes"]]
        r = self.c.post(f"{base}/enquetes/{enquete['id']}/votos", json={"opcao_ids": opcoes}, headers=self.ana)
        self.assertEqual(r.status_code, 200, r.text)
        lista = self.c.get(f"{base}/enquetes", headers=self.bob).json()
        self.assertEqual(len(lista), 1)
        r = self.c.post(f"{base}/enquetes/{enquete['id']}/votos", json={"opcao_ids": opcoes[:1]}, headers=self.ana)
        self.assertEqual(r.status_code, 200, r.text)

    def test_enquete_de_canal_e_permissoes(self):
        base = f"/canal/{self.geral}"
        self.assertEqual(self._criar(base, headers=self.ana).status_code, 403)
        r = self._criar(base)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["canal_id"], self.geral)
        self.assertEqual(len(self.c.get(f"{base}/enquetes", headers=self.ana).json()), 1)
        self.assertEqual(self.c.get(f"{base}/enquetes", headers=self.fora).status_code, 404)
        self.assertEqual(self._criar(base, opcoes=["so uma"]).status_code, 422)
        self.assertEqual(self._criar(f"/gremio/{self.g}", headers=self.ana).status_code, 403)
        self.assertEqual(self._criar(f"/gremio/{self.g}", headers=self.fora).status_code, 403)


@unittest.skipUnless(api_support.DEPENDENCIAS, "dependências da API não instaladas")
class ComunicadoRotasTest(ApiBase):
    def _corpo(self, dias=1, titulo="Aviso"):
        validade = datetime.now(timezone.utc) + timedelta(days=dias)
        return {"titulo": titulo, "texto": "Texto do aviso", "valido_ate": validade.isoformat()}

    def test_comunicado_do_gremio(self):
        base = f"/gremio/{self.g}/comunicados"
        r = self.c.post(base, json=self._corpo(), headers=self.fund)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["autor_nome"], "fundador")
        self.assertEqual(self.c.post(base, json=self._corpo(), headers=self.ana).status_code, 403)
        self.assertEqual(self.c.post(base, json=self._corpo(-1), headers=self.fund).status_code, 400)
        self.assertEqual(len(self.c.get(base, headers=self.ana).json()), 1)
        self.assertEqual(self.c.get(base, headers=self.fora).status_code, 403)

    def test_comunicado_do_canal(self):
        base = f"/canal/{self.geral}/comunicados"
        r = self.c.post(base, json=self._corpo(), headers=self.fund)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.c.post(base, json=self._corpo(), headers=self.ana).status_code, 403)
        itens = self.c.get(base, headers=self.ana).json()
        self.assertEqual([c["titulo"] for c in itens], ["Aviso"])
        self.assertEqual(self.c.get(base, headers=self.fora).status_code, 404)
        self.assertEqual(self.c.get(f"/gremio/{self.g}/comunicados", headers=self.ana).status_code, 200)


if __name__ == "__main__":
    unittest.main()
