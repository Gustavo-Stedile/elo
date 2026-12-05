# ELO

## Como rodar

Os pacotes da aplicação ficam em `src/`. O script de desenvolvimento adiciona
essa pasta ao caminho de importação automaticamente:

```cmd
python executar.py
```

Para executar Uvicorn diretamente, configure o caminho de importação:

```cmd
set PYTHONPATH=src
python -m uvicorn main:app --reload
```

O script `executar.py` usa o ambiente virtual `.venv` quando disponível.
Instale as dependências com `pip install -r requirements.txt`.

## Estrutura

- `src/application`, `src/domain`, `src/infra` e `src/presentation`: camadas do servidor.
- `src/modelos`: arquivos locais do modelo de moderação (baixados sob demanda e ignorados pelo Git).
- `tests`: testes automatizados do servidor.
- `implantacao`: script e guia de implantação demonstrativa.

## Testes

Os testes ficam em `tests/api`, `tests/services`, `tests/rules` e
`tests/persistence`; os suportes compartilhados permanecem em `tests/`.
Execute a suíte com `python -m unittest discover -s tests` ou use
`python tests/executar_testes.py` para também gerar o relatório de cobertura.

## Implantação

Consulte `implantacao/GUIA_IMPLANTACAO.pdf` e execute `bash implantacao/implantar.sh`
em Linux ou macOS. O script prepara um ambiente virtual local e inicia a API e
o cliente escutando em `0.0.0.0`. Antes de expor o sistema, siga
`implantacao/PASSOS_IMPLANTACAO.md` e resolva os itens de
`implantacao/PENDENCIAS_SEGURANCA.md`; escutar na rede não configura HTTPS,
proxy reverso nem firewall.

Ao iniciar, o backend baixa o modelo local
`Horizon-Labs/multilingual-toxicity-small` (checkpoint ONNX quantizado de cerca
de 268 MB e tokenizer de cerca de 34 MB) se os arquivos ainda não estiverem
baixados ou não passarem na verificação SHA-256. As mensagens são avaliadas
localmente; as que atingem o limiar de 0,5
(0,4 para ameaças e 0,3 para ataques a identidade, para compensar pontuações
mais baixas em idiomas diferentes do inglês) em uma ou mais categorias são
registradas em `log_mensagem_inadequada.txt` como JSON Lines. O arquivo fica na
raiz do servidor e não é incluído no Git. A classificação é probabilística,
sinaliza, mas não bloqueia, mensagens, e deve ser avaliada com exemplos reais
em português antes de ser usada como decisão automática. A categoria
`ataque_a_identidade` é ampla e não determina especificamente se o ataque é
racista ou misógino. O log guarda o texto integral da mensagem e deve ter acesso
restrito. Mensagens sinalizadas ficam ocultas para membros sem permissão até
serem avaliadas; administradores do grêmio podem avaliá-las, e a permissão
`AVALIAR_MENSAGENS` pode ser concedida a outros cargos.
