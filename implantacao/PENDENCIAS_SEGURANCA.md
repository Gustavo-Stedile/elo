# Pendências de segurança antes da operação pública

O script de implantação escuta em `0.0.0.0` para aceitar conexões pela rede. Isso **não** torna o sistema seguro para exposição direta à Internet. Trate os itens abaixo antes de usar dados reais ou publicar o serviço.

- [ ] Remover a chave JWT fixa de `src/presentation/security.py`; carregar segredo forte de configuração protegida e definir processo de rotação e invalidação de sessões.
- [ ] Remover `app.db` do versionamento Git, adicioná-lo ao `.gitignore` e avaliar se o histórico contém dados pessoais; se foi publicado com dados reais, restringir acesso e seguir resposta institucional a incidente.
- [ ] Criar rotina automatizada de backup protegido do banco e testar restauração.
- [ ] Configurar HTTPS/TLS com proxy reverso; não transmitir credenciais e tokens em HTTP público.
- [ ] Configurar firewall para expor somente as portas necessárias e evitar acesso direto público às portas de desenvolvimento 8000 e 5173.
- [ ] Definir política de retenção e acesso para logs de moderação, que incluem conteúdo integral das mensagens.
- [ ] Avaliar tratamento de dados pessoais, finalidade, minimização, retenção e controles institucionais, especialmente se houver menores de idade.
- [ ] Adicionar limitação de tentativas de login e proteção contra abuso de recursos.
- [ ] Definir atualização, monitoramento, reinício automático e resposta a incidentes.
- [ ] Testar a contingência de inicialização e operação quando o modelo de moderação estiver indisponível.

Não considerar a lista exaustiva nem substituta de revisão de segurança e aprovação institucional antes de produção.
