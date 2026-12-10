# Fixtures de teste

- `resposta_wiki_exemplo1.json`: resposta de exemplo publicada na wiki do CNJ
  (https://datajud-wiki.cnj.jus.br/api-publica/exemplos/exemplo1), copiada sem alterações
  além da remoção do trecho `...` que a wiki usa para encurtar a lista de movimentos.
- `resposta_401_chave_invalidada.json`: corpo real devolvido pela API em 2026-12-09 quando a
  chave pública da wiki estava invalidada.
- Os demais documentos usados nos testes são gerados por `tests/servidor_falso.py`
  no mesmo formato, com valores sintéticos. Quando a chave voltar a funcionar, as
  respostas reais gravadas por `uv run panorama amostra` podem substituir os sintéticos.
