# Dados de teste

`breeze-6.33-names.txt`: nomes de ícone do `breeze-icons` 6.33.0 que o
KIconLoader pode trocar por um nome do tema GraphiteBlue (o encurtamento por
hífen é feito tema a tema, antes de passar ao tema herdado; ver
`docs/decisions/0012-kvantum-and-icons.md`). Usado por `tests/test_icons.py`. Para atualizar a uma versão
nova do Breeze, liste os `.svg` de `/usr/share/icons/breeze` e
`/usr/share/icons/breeze-dark`, tire os `-symbolic` e guarde os nomes em que
algum prefixo terminado em hífen (ou o nome inteiro) é um nome de
`src/icons/places.toml`. Renomeie o arquivo com a versão nova.

`breeze-6.8.4-cursors.txt`: os nomes de `cursors_scalable/` do tema de
cursores do pacote `breeze` 6.8.4 (115: 47 cursores e 68 apelidos). Os
aplicativos pedem cursores por esses nomes; `tests/test_cursors.py` confere que
o tema GraphiteBlue tem cada um ou o deixa, de propósito, para o Breeze
herdado. Para atualizar, liste `/usr/share/icons/breeze_cursors/cursors_scalable`
e renomeie o arquivo com a versão nova.
