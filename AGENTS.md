# Panorama da Justi�a do Piau� com dados p�blicos

Projeto pessoal do Guilherme (aluno de Ciência da Computação na UFPI, estagiário no TJ-PI, interesse em engenharia de dados, IA e concurso de TI em tribunal). Foi criado pela fábrica de projetos (`../fabrica-de-projetos`), que roda sessões autônomas do Claude Code neste repositório. O objetivo, o escopo e a lista de tarefas estão em `docs/PLANO.md`.

## Como trabalhar aqui

- Escreva documentação, commits e textos da interface em português do Brasil. Datas no formato AAAA-MM-DD.
- `docs/PLANO.md` é a lista de tarefas; `docs/PROGRESSO.md` é o diário (entrada nova no topo); `docs/DECISOES.md` guarda decisões técnicas com motivo; `PENDENCIAS-PARA-VOCE.md` guarda só o que depende do Guilherme, com passo a passo; `STATUS` tem o estado do projeto na primeira linha (`EM_ANDAMENTO`, `REVISAR`, `CONCLUIDO`, `BLOQUEADO`) e um resumo na segunda.
- Não pergunte nada ao usuário: ninguém acompanha as sessões. Escolha o caminho sensato e registre.
- Não altere outros repositórios da pasta `Repositories` (ler é livre). Não mexa no repositório `Vida`.

## Boas práticas

- Python: 3.12 com `uv` (`pyproject.toml`, `uv.lock`), `ruff` para lint e formatação, `pytest` para testes, código em `src/<pacote>/`. Leia arquivos grandes em streaming; dados brutos e intermediários grandes ficam fora do git (`data/` no `.gitignore`), com script que os recria.
- Front-end: Vite + React + TypeScript (ou Astro para sites de conteúdo), `npm`, ESLint, Vitest para a lógica. Use a skill `frontend-design` para um visual com personalidade, responsivo e acessível, com modo claro e escuro.
- Testes para toda lógica de transformação e análise. Rode testes e lint antes de cada commit.
- GitHub Actions com CI (lint + testes) em todo repositório.
- README com: o que é, pergunta que responde, arquitetura (diagrama em Mermaid), como rodar do zero, resultados principais, limitações.
- Consulte a documentação atual das bibliotecas (Context7 ou a web) antes de usar uma API.

## Segredos e contas

- Segredos ficam em `.env` (já criado quando necessário, fora do git). Nunca imprima o valor de uma chave em logs, commits ou respostas.
- GitHub: repositório privado `guidesiderio/<nome>`. Para segredos de Actions use `gh secret set NOME --body "$valor"` lendo do `.env`.
- Vercel: CLI logada; publicar em produção é permitido (`vercel deploy --prod --yes`). Variáveis de ambiente pela `vercel env add`. Registre a URL publicada no README.
- Neon (Postgres): quando houver `DATABASE_URL` no `.env`, use um schema próprio com o nome do projeto (com `_` no lugar de `-`). Nunca apague nem altere tabelas fora do seu schema (a tabela `public.clima_atual` pertence ao `pipeline_weather`).
- OpenAI: quando houver `OPENAI_API_KEY`, use modelos baratos (`gpt-5-mini` ou `gpt-5-nano`), limite tokens de saída e evite laços que chamem a API sem teto. Em código publicado, a chave fica só no servidor.
- Não contrate serviço pago nem crie conta nova. Prefira planos gratuitos.
