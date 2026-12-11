# Panorama da Justiça do Piauí com dados públicos

Projeto de portfólio do Guilherme (aluno de Ciência da Computação na UFPI, estagiário no TJ-PI, interesse em engenharia de dados, IA e concurso de TI em tribunal). Criado em 2026-12-09 por sessões autônomas (a "fábrica de projetos", já encerrada e apagada). Hoje o Guilherme abre o agente nesta pasta e pede uma tarefa do Linear pelo número.

O objetivo, a **definição de pronto** e o que fica fora do escopo estão em `docs/PLANO.md`. O projeto tem fim: quando a definição de pronto estiver completa, só entra manutenção (algo que quebrou), não melhorias novas.

## Tarefas no Linear

- Workspace **Portfólio Orca**, time **Projetos** (chave `PRO`), projeto `panorama-justica-pi`.
- **Acesso:** o conector do Linear (`mcp__claude_ai_Linear__*`), o Composio (`LINEAR_*`) e o `orca linear` estão todos ligados a esse workspace. Prefira o conector do Linear; para arquivar ou apagar, que ele não faz, use o Composio. Antes de escrever, confirme que o workspace é "Portfólio Orca" (o `whoami` do conector mostra). O Guilherme tem outro workspace, o "Projetos em Dupla", hoje desconectado dos agentes. Ele também tem um time `PRO`, então, se for reconectado um dia, o número da tarefa sozinho não identifica o workspace.
- Etiquetas: `Agente` é tarefa sua; `Você` é tarefa que só o Guilherme pode fazer (conta, chave, decisão). Não faça tarefas `Você`; ajude com elas se ele pedir.
- Estados: `Todo` (pode ser feita), `Backlog` (esperando algo, normalmente bloqueada por uma tarefa `Você`), `In Progress`, `Done`, `Canceled`.

## Como fazer uma tarefa

Quando o Guilherme disser o número (ex.: "faz a PRO-11"):

1. Leia a tarefa e os comentários. Confira que ela é do projeto `panorama-justica-pi`; se for de outro, avise e pare.
2. Mova para `In Progress`.
3. Implemente, com testes. Rode testes e lint.
4. Antes de publicar, faça uma revisão independente do diff (um subagente que compare a mudança com a tarefa: bugs, escopo, segredos, dados pessoais). Corrija o que ele achar. O Guilherme não revisa: os testes e essa revisão são a garantia.
5. Commit em português e push na `main`. Publique em produção se o projeto tiver site (a Vercel publica pelo GitHub quando o projeto está ligado; senão, `vercel deploy --prod --yes`).
6. Confira em produção que a mudança está lá e que nada quebrou. Se quebrou, reverta e volte ao passo 3.
7. Atualize `docs/PLANO.md` (marque o item da definição de pronto), `docs/PROGRESSO.md` (entrada nova no topo) e, se houver decisão técnica, `docs/DECISOES.md`.
8. Comente na tarefa o que foi feito, com o link de produção ou do commit, e mova para `Done`. Se alguma tarefa `Agente` estava bloqueada só por ela, mova a dependente de `Backlog` para `Todo`.
9. Se travar (depende do Guilherme, ou os testes não passam depois de tentativas razoáveis): não publique nada pela metade. Comente na tarefa o que falta, deixe-a em `Todo` e diga ao Guilherme.

Outros pedidos comuns:

- "Fiz a PRO-8": mova para `Done` e libere as tarefas `Agente` que dependiam dela.
- Ideia nova: se estiver dentro da definição de pronto, crie a tarefa no projeto `panorama-justica-pi` com a etiqueta certa, em `Todo`. Se estiver fora do escopo, diga isso e pergunte se ele quer mudar a definição de pronto antes de criar.
- Definição de pronto completa: avise. Com o "ok" dele, mude o status do projeto no Linear para `Completed` e o `STATUS` para `CONCLUIDO`.

## Modo Antigravity

Quando o Guilherme pedir uma tarefa "com o Antigravity" (ex.: "faz a PRO-9 com o Antigravity"), o Claude é o tech lead e o Antigravity (`agy`, assinatura do Guilherme, cota separada da do Claude Code) é quem implementa. Só use este modo quando ele pedir. Se a tarefa for pequena (trocar texto, status, uma linha de configuração), diga que é mais barato fazer direto e pergunte antes de chamar o `agy`.

Para os detalhes do `agy` (flags, modelos, permissões no Windows 10, armadilhas), carregue a skill `antigravity-cli`.

**Divisão de papéis**

- **Claude:** ler a tarefa e o código, escrever a especificação, revisar, rodar testes e lint, commit e push, publicar, conferir produção, atualizar `docs/` e o Linear.
- **Antigravity:** só implementar e rodar testes e lint locais.
- **Proibido para o Antigravity** (escreva isso no prompt): `git commit`, `git push` ou qualquer comando que mude o histórico; `vercel` ou qualquer publicação; acessar o Linear; abrir, ler ou imprimir o `.env` ou qualquer segredo (o que ele lê vai para a nuvem do Google); mexer fora desta pasta; apagar dados em `data/`.

**Roteiro** (substitui os passos 3 e 4 de "Como fazer uma tarefa"; os demais passos continuam iguais)

1. Confira que a árvore de trabalho está limpa (`git status`), para o diff do Antigravity ficar isolado. Rode `agy usage`; se a cota Gemini estiver no fim, use um modelo Claude do próprio `agy` (cota separada).
2. Escreva a especificação, autocontida, porque o `agy` não vê esta conversa:
   - contexto: o que é o projeto (aponte para `README.md` e `docs/PLANO.md`);
   - objetivo da tarefa e critérios de aceite verificáveis;
   - arquivos a criar ou alterar e o padrão do código ao redor;
   - testes esperados e os comandos de teste e lint deste projeto;
   - a lista de proibições acima;
   - o formato da resposta final: arquivos alterados, testes e lint rodados com o resultado, e dúvidas ou decisões tomadas.
3. Rode na raiz do repositório, em segundo plano, com a saída em arquivo:
   `agy -p "<especificação>" --model gemini-4-neon-high --output-format json --print-timeout 1800s --dangerously-skip-permissions`
   (use `gemini-4-neon-xhigh` para tarefas difíceis ou `claude-opus-5-5-high` se a cota Gemini acabar; `--mode auto` não funciona neste Windows).
4. Ao terminar, leia o JSON: `status`, `denied_actions` e `conversation_id`. Revise o `git diff` contra a especificação e rode você mesmo os testes e o lint. Esta revisão já é a revisão independente (outro modelo), então o subagente revisor do passo 4 normal é opcional.
5. Se algo estiver errado ou faltando, devolva ao Antigravity na mesma conversa (`agy -p "<correções>" --conversation <conversation_id> ...`), no máximo 2 vezes. Se ainda não ficar bom, termine você mesmo ou descarte o diff e siga o passo 9 de "Como fazer uma tarefa".
6. Siga do passo 5 de "Como fazer uma tarefa" em diante. No corpo do commit, no `docs/PROGRESSO.md` e no comentário do Linear, registre "Implementado com o Antigravity (`<modelo>`), N rodada(s) de correção", para o Guilherme comparar resultado e cota com as tarefas feitas só pelo Claude.

## Como trabalhar aqui

- Escreva documentação, commits e textos da interface em português do Brasil. Datas no formato AAAA-MM-DD.
- `docs/PLANO.md` tem o objetivo, a definição de pronto e o histórico das tarefas; `docs/PROGRESSO.md` é o diário (entrada nova no topo); `docs/DECISOES.md` guarda decisões técnicas com motivo; `PENDENCIAS-PARA-VOCE.md` guarda o passo a passo do que depende do Guilherme; `STATUS` tem o estado do projeto na primeira linha (`EM_ANDAMENTO`, `CONCLUIDO` ou `BLOQUEADO`) e um resumo na segunda.
- O Guilherme abre a sessão e acompanha. Pergunte quando a decisão for dele (escopo, conta, gasto, publicar algo pessoal); no resto, escolha o caminho sensato e registre.
- Não altere outros repositórios da pasta `Repositories` (ler é livre). Não mexa no repositório `Vida`.

## Boas práticas

- Python: 3.12 com `uv` (`pyproject.toml`, `uv.lock`), `ruff` para lint e formatação, `pytest` para testes, código em `src/<pacote>/`. Leia arquivos grandes em streaming; dados brutos e intermediários grandes ficam fora do git (`data/` no `.gitignore`), com script que os recria.
- Front-end: Vite + React + TypeScript (ou Astro para sites de conteúdo), `npm`, ESLint, Vitest para a lógica. Use a skill `frontend-design` para um visual com personalidade, responsivo e acessível, com modo claro e escuro.
- Testes para toda lógica de transformação e análise. Rode testes e lint antes de cada commit.
- GitHub Actions com CI (lint + testes).
- README com: o que é, pergunta que responde, arquitetura (diagrama em Mermaid), como rodar do zero, resultados principais, limitações.
- Consulte a documentação atual das bibliotecas (Context7 ou a web) antes de usar uma API.

## Segredos e contas

- Segredos ficam em `.env` (fora do git). Nunca imprima o valor de uma chave em logs, commits, comentários do Linear ou respostas.
- GitHub: `guidesiderio/panorama-justica-pi`, privado até a tarefa de torná-lo público. Para segredos de Actions use `gh secret set NOME --body "$valor"` lendo do `.env`.
- Vercel: CLI logada; publicar em produção é permitido. Variáveis de ambiente pela `vercel env add`. Registre a URL publicada no README.
- Neon (Postgres): quando houver `DATABASE_URL` no `.env`, use o schema com o nome do projeto (com `_` no lugar de `-`). Nunca apague nem altere tabelas fora dele (a tabela `public.clima_atual` pertence ao `pipeline_weather`).
- OpenAI: quando houver `OPENAI_API_KEY`, use modelos baratos (`gpt-5-mini` ou `gpt-5-nano`), limite tokens de saída e evite laços que chamem a API sem teto. Em código publicado, a chave fica só no servidor.
- Não contrate serviço pago nem crie conta nova. Prefira planos gratuitos.
