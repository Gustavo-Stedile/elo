"""Executa os testes e mede a cobertura de código.

Uso (na raiz do projeto):
    .\\.venv\\Scripts\\python.exe tests\\executar_testes.py
"""
import importlib.util
import os
import sys
import tempfile
import threading
import traceback
import unittest
from pathlib import Path

COBERTURA_MINIMA = 0.8
PACOTES_FONTE = ("application", "domain", "infra", "presentation")
ARQUIVOS_FONTE = ("main.py",)
LARGURA = 100


class Cor:
    VERDE = "\033[92m"
    VERMELHO = "\033[91m"
    AMARELO = "\033[93m"
    NEGRITO = "\033[1m"
    RESET = "\033[0m"


def cor(texto, codigo):
    return f"{codigo}{texto}{Cor.RESET}"


def _linhas_executaveis(codigo):
    linhas = set()
    for inicio, fim, linha in codigo.co_lines():
        if linha and inicio < fim:
            linhas.add(linha)
    for constante in codigo.co_consts:
        if hasattr(constante, "co_lines") and constante.co_name != "__annotate__":
            linhas.update(_linhas_executaveis(constante))
    return linhas


def _formatar_faixas(linhas):
    faixas = []
    for linha in sorted(linhas):
        if faixas and linha - faixas[-1][1] <= 1:
            faixas[-1][1] = linha
        else:
            faixas.append([linha, linha])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in faixas)


def _arquivos_fonte(raiz):
    arquivos = [raiz / nome for nome in ARQUIVOS_FONTE if (raiz / nome).exists()]
    for pacote in PACOTES_FONTE:
        arquivos.extend(sorted((raiz / "src" / pacote).rglob("*.py")))
    return [a for a in arquivos if a.name != "__init__.py"]


def _relatorio_cobertura(raiz, linhas_cobertas):
    por_modulo = {}
    abaixo_minimo = []
    total_cobrir = total_coberto = 0

    for arquivo in _arquivos_fonte(raiz):
        try:
            codigo = compile(arquivo.read_bytes(), str(arquivo), "exec")
        except (OSError, SyntaxError) as erro:
            print(cor(f"Não foi possível medir {arquivo}: {erro}", Cor.AMARELO))
            continue

        linhas = _linhas_executaveis(codigo)
        if not linhas:
            continue

        cobertas = linhas & linhas_cobertas.get(arquivo.resolve(), set())
        relativo = arquivo.relative_to(raiz)
        modulo = relativo.parts[0] if len(relativo.parts) > 1 else "raiz"
        por_modulo.setdefault(modulo, []).append((relativo, len(linhas), len(cobertas)))
        if len(cobertas) / len(linhas) < COBERTURA_MINIMA:
            abaixo_minimo.append((relativo, _formatar_faixas(linhas - cobertas)))
        total_cobrir += len(linhas)
        total_coberto += len(cobertas)

    print("\n" + "=" * LARGURA)
    print(cor(" COBERTURA DE CÓDIGO-FONTE ", Cor.NEGRITO))
    print("=" * LARGURA)
    print(f"{'Módulo / arquivo':<65} {'Cobertas / total':>17} {'Cobertura':>12}")
    print("-" * LARGURA)

    for modulo, arquivos in sorted(por_modulo.items()):
        mod_total = sum(t for _, t, _ in arquivos)
        mod_coberto = sum(c for _, _, c in arquivos)
        print(f"{modulo:<65} {mod_coberto:>7} / {mod_total:<9} {mod_coberto / mod_total * 100:>10.2f}%")
        for relativo, total, coberto in arquivos:
            print(f"  {str(relativo):<63} {coberto:>7} / {total:<9} {coberto / total * 100:>10.2f}%")

    percentual = total_coberto / total_cobrir * 100 if total_cobrir else 0
    print("-" * LARGURA)
    print(f"{'TOTAL':<65} {total_coberto:>7} / {total_cobrir:<9} {percentual:>10.2f}%")
    minimo = int(COBERTURA_MINIMA * 100)
    if abaixo_minimo:
        print(cor(f"Arquivos abaixo da cobertura mínima de {minimo}%:", Cor.VERMELHO))
        for arquivo, faltantes in abaixo_minimo:
            print(f"  {arquivo}  (linhas sem cobertura: {faltantes})")
    else:
        print(cor(f"Todos os arquivos atingiram a cobertura mínima de {minimo}%.", Cor.VERDE))
    return not abaixo_minimo


class ResultadoTestes(unittest.TestResult):
    def __init__(self, modulos):
        super().__init__()
        self.modulos = modulos
        self.registros = []
        self.atual = {}

    def startTest(self, test):
        super().startTest(test)
        registro = {
            "teste": test,
            "pacote": self.modulos.get(test.__class__.__module__, "Raiz"),
            "classe": test.__class__.__name__,
            "status": "Executando",
            "traceback": None,
        }
        self.registros.append(registro)
        self.atual[id(test)] = registro

    def addSuccess(self, test):
        super().addSuccess(test)
        self.atual[id(test)]["status"] = "Passou"

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._falha(test, err, "Falhou")

    def addError(self, test, err):
        super().addError(test, err)
        self._falha(test, err, "Erro")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.atual[id(test)]["status"] = "Ignorado"
        self.atual[id(test)]["traceback"] = reason

    def _falha(self, test, err, status):
        self.atual[id(test)]["status"] = status
        self.atual[id(test)]["traceback"] = "".join(traceback.format_exception(*err))


def _imprimir_relatorio(resultado):
    pacotes = {}
    for r in resultado.registros:
        pacotes.setdefault(r["pacote"], {}).setdefault(r["classe"], []).append(r)

    print("\n" + "=" * 65)
    print(cor(" RELATÓRIO DE TESTES ", Cor.NEGRITO))
    print("=" * 65)

    for nome_pacote, classes in sorted(pacotes.items()):
        registros = [r for testes in classes.values() for r in testes]
        ok = sum(r["status"] == "Passou" for r in registros)
        print()
        print(cor(f"Pacote {nome_pacote} ({ok}/{len(registros)})",
                  Cor.VERDE if ok == len(registros) else Cor.VERMELHO))
        for nome_classe, testes in sorted(classes.items()):
            ok_classe = sum(r["status"] == "Passou" for r in testes)
            print("    " + cor(f"{nome_classe} ({ok_classe}/{len(testes)})",
                               Cor.VERDE if ok_classe == len(testes) else Cor.VERMELHO))
            for r in testes:
                if r["status"] != "Passou":
                    print("        " + cor(
                        f"{r['teste']._testMethodName}() -> {r['status']}",
                        Cor.AMARELO if r["status"] == "Ignorado" else Cor.VERMELHO,
                    ))

    total = len(resultado.registros)
    passaram = sum(r["status"] == "Passou" for r in resultado.registros)
    falharam = sum(r["status"] in ("Falhou", "Erro") for r in resultado.registros)
    ignorados = sum(r["status"] == "Ignorado" for r in resultado.registros)
    print("\n" + "=" * 65)
    print(cor(" RESUMO FINAL ", Cor.NEGRITO))
    print(f"Testes executados: {total}")
    print(cor(f"Passaram: {passaram}", Cor.VERDE))
    print(cor(f"Falharam: {falharam}", Cor.VERMELHO))
    print(cor(f"Ignorados: {ignorados}", Cor.AMARELO))
    print("=" * 65)

    falhas = [r for r in resultado.registros if r["traceback"]]
    if falhas:
        print("\n" + cor(" TRACEBACKS DAS FALHAS ", Cor.VERMELHO))
        for r in falhas:
            print("\n" + "-" * 65)
            print(cor(f"{r['pacote']} > {r['classe']} > {r['teste']._testMethodName}", Cor.VERMELHO))
            print(r["traceback"])


def executar_testes():
    diretorio_testes = Path(__file__).resolve().parent
    raiz = diretorio_testes.parent
    sys.path.insert(0, str(raiz))
    sys.path.insert(0, str(raiz / "src"))
    # Banco temporário: os testes nunca tocam no app.db do projeto.
    diretorio_temporario = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    os.environ["ELO_DATABASE_URL"] = f"sqlite:///{diretorio_temporario.name}/testes.db"
    os.environ["ELO_RESET_DB"] = "1"
    try:
        return _executar(diretorio_testes, raiz)
    finally:
        try:
            import infra.database
            infra.database.engine.dispose()
        except ImportError:
            pass
        diretorio_temporario.cleanup()


def _executar(diretorio_testes, raiz):
    permitidos = {a.resolve() for a in _arquivos_fonte(raiz)}
    permitidos.update(a.resolve() for a in raiz.glob("*.py"))
    linhas_cobertas = {}
    arquivos_codigo = {}

    def rastrear(frame, evento, argumento):
        if evento == "line":
            codigo = frame.f_code
            chave = id(codigo)
            entrada = arquivos_codigo.get(chave)
            if entrada is None:
                try:
                    caminho = Path(codigo.co_filename).resolve()
                except (OSError, ValueError):
                    caminho = None
                arquivo = caminho if caminho in permitidos else False
                # Guarda o código para o id não ser reaproveitado.
                arquivos_codigo[chave] = (codigo, arquivo)
            else:
                arquivo = entrada[1]
            if arquivo is not False:
                linhas_cobertas.setdefault(arquivo, set()).add(frame.f_lineno)
        return rastrear

    padrao = sys.argv[1] if len(sys.argv) > 1 else "test_*.py"
    arquivos = sorted(diretorio_testes.rglob(padrao))
    if not arquivos:
        print(cor("Nenhum arquivo test_*.py encontrado.", Cor.AMARELO))
        return 1

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    modulos = {}

    threading.settrace(rastrear)
    sys.settrace(rastrear)
    try:
        for indice, arquivo in enumerate(arquivos):
            nome_modulo = f"teste_{arquivo.stem}_{indice}"
            spec = importlib.util.spec_from_file_location(nome_modulo, arquivo)
            if spec is None or spec.loader is None:
                print(cor(f"Não foi possível carregar: {arquivo}", Cor.VERMELHO))
                return 1
            modulo = importlib.util.module_from_spec(spec)
            sys.modules[nome_modulo] = modulo
            try:
                spec.loader.exec_module(modulo)
            except Exception:
                print(cor(f"\nErro ao importar {arquivo}:", Cor.VERMELHO))
                traceback.print_exc()
                return 1

            relativo = arquivo.parent.relative_to(diretorio_testes)
            modulos[nome_modulo] = "Raiz" if relativo == Path("") else str(relativo)

            testes_modulo = loader.loadTestsFromModule(modulo)
            if testes_modulo.countTestCases() == 0:
                print(cor(f"Arquivo sem testes: {arquivo}", Cor.VERMELHO))
                return 1
            suite.addTests(testes_modulo)

        resultado = ResultadoTestes(modulos)
        suite.run(resultado)
    finally:
        sys.settrace(None)
        threading.settrace(None)

    _imprimir_relatorio(resultado)
    cobertura_ok = _relatorio_cobertura(raiz, linhas_cobertas)
    return 0 if resultado.wasSuccessful() and cobertura_ok else 1


if __name__ == "__main__":
    raise SystemExit(executar_testes())
