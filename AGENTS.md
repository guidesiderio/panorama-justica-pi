# Panorama da Justiça do Piauí com dados públicos

Projeto de portfólio do Guilherme (aluno de Ciência da Computação na UFPI, estagiário no TJ-PI, interesse em engenharia de dados, IA e concurso de TI em tribunal). Criado em 2026-12-09 por sessões autônomas (a "fábrica de projetos", já encerrada e apagada). Hoje o Guilherme abre o agente nesta pasta e pede uma tarefa do Linear pelo número.

O objetivo, a **definição de pronto** e o que fica fora do escopo estão em `docs/PLANO.md`. O projeto tem fim: quando a definição de pronto estiver completa, só entra manutenção (algo que quebrou), não melhorias novas.

## Tarefas no Linear

- Workspace **Portfólio Orca**, time **Projetos** (chave `PRO`), projeto `panorama-justica-pi`.
- **Acesso só pelo Composio, com a conta `portfolio`** (ferramentas `LINEAR_*`, por exemplo `LINEAR_RUN_QUERY_OR_MUTATION`, sempre com `account: "portfolio"`). O conector direto do Linear (`mcp__claude_ai_Linear__*`), a outra conta do Composio e o `orca linear` apontam para outro workspace, o "Projetos em Dupla", que **também tem um time `PRO`**. Por isso o número da tarefa sozinho não basta: antes de ler ou escrever, confirme com `query { organization { name } }` que a organização é "Portfólio Orca". Nunca escreva no "Projetos em Dupla".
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
