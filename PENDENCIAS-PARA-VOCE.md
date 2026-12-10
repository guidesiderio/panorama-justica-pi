# Pendências para o Guilherme

Só o que depende dele, com passo a passo. Itens resolvidos saem daqui.

## Chave da API do DataJud invalidada (desde pelo menos 2026-12-09)

**O que falta:** uma chave da API Pública do DataJud que o servidor aceite. A única chave
publicada (na wiki do CNJ, a mesma repetida em sites de tribunais e projetos no GitHub) responde
`HTTP 401 ... api key [p6Gc9YkBZuTDd2BzwPmv] has been invalidated`, em todos os tribunais.

**Última verificação:** 2026-12-10 12:30 — a wiki ainda publica a mesma chave do `.env`
(em base64, `cDZHYzlZa0JadVREZDJCendQbXY6...`), que o servidor recusa com HTTP 401. Uma
busca na web não achou anúncio de chave nova. O workflow "Atualização mensal", rodado à mão
em 2026-12-10, também deu 401 e terminou com aviso, sem mexer em nada.

**Por que bloqueia:** sem ela não dá para fazer a coleta real (itens "primeiro passo", "coleta
real", análise e painel com números reais). O código, os testes e a transformação seguem com
dados sintéticos no formato oficial.

**Passo a passo:**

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
3. Se a wiki continuar com a chave invalidada por mais alguns dias, vale avisar o CNJ pelo
   canal de atendimento do DataJud (formulário em https://www.cnj.jus.br/sistemas/datajud/ ou
   e-mail indicado no portal), já que outros usuários devem estar na mesma situação. Como
   estagiário do TJ-PI, você também pode perguntar à equipe de TI do tribunal, que envia os dados
   ao DataJud, se há chave nova divulgada.
4. Nada mais: a próxima sessão da fábrica testa a chave e segue com a coleta.

## Token da Vercel para o deploy automático da atualização mensal (opcional)

**O que falta:** o segredo `VERCEL_TOKEN` no repositório do GitHub.

**Por que:** o workflow "Atualização mensal" commita os JSON novos do painel, mas só publica na
Vercel com um token. Sem ele, o workflow avisa e o deploy fica manual
(`cd web && vercel deploy --prod --yes`). Criar token de acesso é decisão sua, por isso não
criei. As variáveis `VERCEL_ORG_ID` e `VERCEL_PROJECT_ID` já estão no repositório.

**Passo a passo:**

1. Abra https://vercel.com/account/settings/tokens e crie um token com escopo só no time do
   projeto `panorama-justica-pi` e validade de 1 ano (anote a data de expiração).
2. No terminal, dentro do repositório:
   ```bash
   gh secret set VERCEL_TOKEN   # cole o token quando pedir
   ```
3. Opcional: quando houver chave nova do DataJud, grave também
   `gh secret set DATAJUD_API_KEY` (sem o segredo, o workflow usa a chave publicada na wiki).
4. Para testar: *Actions → Atualização mensal → Run workflow*.
