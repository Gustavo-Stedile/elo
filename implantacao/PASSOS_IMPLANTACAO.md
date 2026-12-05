# Passos externos de implantação

Estes passos dependem da infraestrutura do servidor e devem ser realizados pelo responsável pela implantação.

1. Obter uma máquina Linux com Python 3.10+, armazenamento persistente e espaço suficiente para dependências e o modelo de moderação.
2. Clonar `ServidorELO` e `ClienteELO` em pastas irmãs; liberar a saída de rede necessária para instalar dependências e baixar o modelo.
3. Definir o domínio e a URL pública do cliente. Configurar `ELO_CORS_ORIGINS` com a origem exata, por exemplo `https://elo.exemplo.edu.br`, sem caminho nem barra final.
4. Configurar DNS e um proxy reverso com certificado TLS válido. Encaminhar a origem do cliente para o servidor de arquivos e a API para Uvicorn; preservar os cabeçalhos e configurar WebSocket somente se vier a ser utilizado.
5. Configurar o proxy/firewall para encaminhar tráfego externo apenas por HTTPS e manter as portas diretas 8000 e 5173 inacessíveis publicamente.
6. Definir `ELO_CLIENT_DIR`, `ELO_DATABASE_URL`, `ELO_CORS_ORIGINS` e os hosts/portas conforme a infraestrutura. O script usa `0.0.0.0` por padrão para escutar interfaces de rede; isso não substitui proxy, TLS ou firewall.
7. Concluir todos os itens de `PENDENCIAS_SEGURANCA.md` e obter as autorizações institucionais aplicáveis antes de cadastrar dados reais.
8. Fazer backup do banco, iniciar `bash implantacao/implantar.sh`, acompanhar os logs e validar login, cadastro, recursos autorizados e acesso a partir do domínio HTTPS.
9. Configurar serviço supervisionado pelo sistema operacional, monitoramento, alertas, rotação de logs, política de atualização e testes periódicos de restauração. O script demonstrativo permanece em primeiro plano e não oferece esses recursos.

## Demonstração na rede local

Para homologação dentro de uma rede confiável, o script pode escutar em `0.0.0.0`; acesse pelo IP privado do servidor e ajuste `ELO_CORS_ORIGINS` para a origem efetivamente usada pelo navegador. Não use HTTP sem TLS para transmitir credenciais por redes não confiáveis.
