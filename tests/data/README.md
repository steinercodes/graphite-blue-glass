# Dados de teste

`breeze-6.33-names.txt`: nomes de ícone do `breeze-icons` 6.33.0 que o
KIconLoader pode trocar por um nome do tema GraphiteBlue (o encurtamento por
hífen é feito tema a tema, antes de passar ao tema herdado; ver
`docs/decisions/0012-kvantum-and-icons.md`). Usado por `tests/test_icons.py`. Para atualizar a uma versão
nova do Breeze, liste os `.svg` de `/usr/share/icons/breeze` e
`/usr/share/icons/breeze-dark`, tire os `-symbolic` e guarde os nomes em que
algum prefixo terminado em hífen (ou o nome inteiro) é um nome de
`src/icons/places.toml`. Renomeie o arquivo com a versão nova.
