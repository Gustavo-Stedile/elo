import hashlib
import tempfile
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import numpy as np

from application import moderacao_mensagem as modulo
from application.moderacao_mensagem import ModeradorMensagem


def _moderador_com_sessao(entradas, logits, ids=(1, 2)):
    moderador = ModeradorMensagem()
    moderador._tokenizer = Mock()
    moderador._tokenizer.encode.return_value = SimpleNamespace(ids=list(ids))
    moderador._sessao = Mock()
    moderador._sessao.get_inputs.return_value = [SimpleNamespace(name=n) for n in entradas]
    moderador._sessao.run.return_value = [np.asarray([logits])]
    return moderador


class AvaliacaoCaminhosTest(unittest.TestCase):
    def test_texto_sem_tokens_retorna_vazio(self):
        moderador = _moderador_com_sessao(["input_ids"], [0.0] * 7, ids=())
        self.assertEqual({}, moderador.avaliar(""))

    def test_entrada_onnx_desconhecida(self):
        moderador = _moderador_com_sessao(["token_type_ids"], [0.0] * 7)
        with self.assertRaises(RuntimeError):
            moderador.avaliar("oi")

    def test_quantidade_inesperada_de_categorias(self):
        moderador = _moderador_com_sessao(["input_ids"], [0.0] * 3)
        with self.assertRaises(RuntimeError):
            moderador.avaliar("oi")

    def test_registrar_sem_categorias_nao_cria_log(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "log.txt"
            ModeradorMensagem(arquivo_log=log).registrar_se_inadequada("x", 1, 1, {})
            self.assertFalse(log.exists())


class CarregarModeloTest(unittest.TestCase):
    def test_preparar_carrega_o_modelo(self):
        moderador = ModeradorMensagem(diretorio_modelo=Path("inexistente"))
        with patch.object(moderador, "_carregar_modelo") as carregar:
            moderador.preparar()
        carregar.assert_called_once()

    def test_carrega_modelo_uma_unica_vez(self):
        moderador = ModeradorMensagem(diretorio_modelo=Path("inexistente"))
        with patch.object(moderador, "_baixar_se_necessario") as baixar, \
                patch.object(modulo.Tokenizer, "from_file") as from_file, \
                patch.object(modulo.onnxruntime, "InferenceSession") as sessao:
            moderador._carregar_modelo()
            moderador._carregar_modelo()
        self.assertEqual(2, baixar.call_count)
        from_file.assert_called_once()
        from_file.return_value.enable_truncation.assert_called_once()
        sessao.assert_called_once()
        self.assertIs(sessao.return_value, moderador._sessao)


class BaixarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sha256(self):
        arq = self.dir / "a.bin"
        arq.write_bytes(b"abc")
        self.assertEqual(hashlib.sha256(b"abc").hexdigest(), ModeradorMensagem._sha256(arq))

    def test_arquivo_valido_nao_baixa(self):
        arq = self.dir / "a.bin"
        arq.write_bytes(b"abc")
        esperado = hashlib.sha256(b"abc").hexdigest()
        with patch.object(modulo.urllib.request, "urlopen") as urlopen:
            ModeradorMensagem()._baixar_se_necessario(arq, "a.bin", esperado)
        urlopen.assert_not_called()

    def _resposta(self, conteudo):
        resposta = MagicMock()
        resposta.__enter__.return_value = resposta
        blocos = [conteudo, b""]
        resposta.read.side_effect = lambda n: blocos.pop(0)
        return resposta

    def test_baixa_e_verifica(self):
        destino = self.dir / "sub" / "m.onnx"
        esperado = hashlib.sha256(b"dados").hexdigest()
        with patch.object(modulo.urllib.request, "urlopen", return_value=self._resposta(b"dados")):
            ModeradorMensagem()._baixar_se_necessario(destino, "m.onnx", esperado)
        self.assertEqual(b"dados", destino.read_bytes())
        self.assertFalse(destino.with_name("m.onnx.download").exists())

    def test_hash_incorreto_falha_e_limpa(self):
        destino = self.dir / "m.onnx"
        with patch.object(modulo.urllib.request, "urlopen", return_value=self._resposta(b"x")):
            with self.assertRaises(RuntimeError):
                ModeradorMensagem()._baixar_se_necessario(destino, "m.onnx", "0" * 64)
        self.assertFalse(destino.exists())
        self.assertFalse(destino.with_name("m.onnx.download").exists())

    def test_erro_de_rede_vira_runtime_error(self):
        destino = self.dir / "m.onnx"
        with patch.object(modulo.urllib.request, "urlopen", side_effect=urllib.error.URLError("sem rede")):
            with self.assertRaises(RuntimeError):
                ModeradorMensagem()._baixar_se_necessario(destino, "m.onnx", "0" * 64)


if __name__ == "__main__":
    unittest.main()
