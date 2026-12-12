# Pendências para o Guilherme

O projeto está concluído com dados de demonstração (decisão de 2026-12-11) e nada aqui é
obrigatório. Os itens abaixo são opcionais, para manutenção futura caso queira rodar a coleta
real ou automatizar o deploy mensal.

## Chave da API do DataJud (opcional)

**Situação:** nada bloqueia o projeto, que está concluído com dados de demonstração. Este item
só interessa se você quiser rodar a coleta real como manutenção. A única chave pública divulgada
(na wiki do CNJ, a mesma repetida em sites de tribunais e projetos no GitHub) responde
`HTTP 401 ... api key [...] has been invalidated` desde pelo menos 2026-12-09, em todos os
tribunais.

**Última verificação:** 2026-12-10 12:30 — a wiki ainda publica a mesma chave do `.env`, que o
servidor recusa com HTTP 401. Uma busca na web não achou anúncio de chave nova. O workflow
"Atualização mensal", rodado à mão em 2026-12-10, também deu 401 e terminou com aviso, sem mexer
em nada.

**Passo a passo (se surgir uma chave válida):**

1. Abra https://datajud-wiki.cnj.jus.br/api-publica/acesso/ e veja se a chave mudou.
   Teste rápido no terminal (troque `CHAVE`):
   ```bash
   curl -s -X POST https://api-publica.datajud.cnj.jus.br/api_publica_tjpi/_search \
     -H "Authorization: APIKey CHAVE" -H "Content-Type: application/json" -d '{"size":1}'
   ```
   Se vier JSON com `hits`, a chave funciona.
2. Se funcionar, grave no `.env` do projeto: `DATAJUD_API_KEY=<chave>` (sem aspas). Se a wiki
   tiver sido atualizada, nem precisa: o pipeline lê a chave da wiki quando o `.env` não tem uma,
   mas o `.env` atual tem a chave antiga, então apague essa linha ou troque o valor.
3. Se a wiki continuar com a chave invalidada, você pode avisar o CNJ pelo canal de atendimento
   do DataJud (formulário em https://www.cnj.jus.br/sistemas/datajud/ ou e-mail indicado no
   portal), ou perguntar à equipe de TI do TJ-PI se há chave nova divulgada.
4. Com a chave funcionando, basta abrir o agente neste repositório e pedir a coleta real como
   manutenção.

## Token da Vercel para o deploy automático da atualização mensal (opcional)

**Situação:** opcional de manutenção; nada bloqueia o projeto. O painel já está publicado na
Vercel; o segredo `VERCEL_TOKEN` no repositório do GitHub só é necessário para que o workflow
"Atualização mensal" faça deploy automático depois de uma coleta nova.

**Por que:** o workflow "Atualização mensal" commita os JSON novos do painel, mas só publica na
Vercel com um token. Sem ele, o workflow avisa e o deploy fica manual
(`cd web && vercel deploy --prod --yes`). Criar token de acesso é decisão sua. As variáveis
`VERCEL_ORG_ID` e `VERCEL_PROJECT_ID` já estão no repositório.

**Passo a passo:**

1. Abra https://vercel.com/account/settings/tokens e crie um token com escopo só no time do
   projeto `panorama-justica-pi` e validade de 1 ano (anote a data de expiração).
2. No terminal, dentro do repositório:
   ```bash
   gh secret set VERCEL_TOKEN   # cole o token quando pedir
   ```
3. Opcional: se houver chave nova do DataJud, grave também `gh secret set DATAJUD_API_KEY` (sem
   o segredo, o workflow usa a chave publicada na wiki).
4. Para testar: *Actions → Atualização mensal → Run workflow*.
