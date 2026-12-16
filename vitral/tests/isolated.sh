#!/bin/sh
# Roda um teste do Vitral isolado da sessão do usuário (chamado pelo ctest):
# - barramento D-Bus próprio, que só ativa os serviços do KIO. Sem isso, o menu de contexto
#   carrega plugins que ativam o kdeconnectd e o kactivitymanagerd no barramento de teste;
# - HOME e pastas XDG temporários também para o que o barramento ativar (o teste troca o
#   próprio HOME, mas o dbus-daemon e os serviços herdariam o HOME real);
# - ao final, encerra o que o barramento ativou e continuou vivo (esses serviços não saem
#   quando o barramento fecha, e segurariam a saída do ctest).
set -eu

if [ "$#" -lt 1 ] || [ ! -x "$1" ]; then
	echo "uso: isolated.sh PROGRAMA-DE-TESTE [argumentos]" >&2
	exit 2
fi
for tool in dbus-run-session setsid pgrep; do
	if ! command -v "$tool" >/dev/null; then
		echo "isolated.sh: falta $tool" >&2
		exit 2
	fi
done

base=$(mktemp -d "${TMPDIR:-/tmp}/vitral-teste.XXXXXX")
group=""
# shellcheck disable=SC2329 # chamada pelo trap abaixo
cleanup() {
	if [ -n "$group" ] && pgrep -g "$group" >/dev/null; then
		# O último processo pode sair entre o pgrep e o kill ("processo inexistente"): só é
		# erro se, depois do kill, ainda houver alguém no grupo.
		if ! kill -TERM -- "-$group" 2>/dev/null && pgrep -g "$group" >/dev/null; then
			echo "isolated.sh: o grupo $group não pôde ser encerrado" >&2
			rm -rf -- "$base"
			return 1
		fi
	fi
	rm -rf -- "$base"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

mkdir -m 700 "$base/home" "$base/runtime" "$base/services"
for name in org.kde.kiod6 org.kde.kioexecd6 org.kde.kpasswdserver6; do
	for dir in /usr/local/share/dbus-1/services /usr/share/dbus-1/services; do
		if [ -f "$dir/$name.service" ]; then
			ln -s "$dir/$name.service" "$base/services/$name.service"
			break
		fi
	done
done
# Sem <standard_session_servicedirs/>: só os serviços ligados acima podem ser ativados.
cat >"$base/session.conf" <<EOF
<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig>
  <type>session</type>
  <keep_umask/>
  <listen>unix:dir=$base/runtime</listen>
  <auth>EXTERNAL</auth>
  <servicedir>$base/services</servicedir>
  <policy context="default">
    <allow send_destination="*" eavesdrop="true"/>
    <allow eavesdrop="true"/>
    <allow own="*"/>
  </policy>
</busconfig>
EOF
export HOME="$base/home"
export XDG_CONFIG_HOME="$base/home/.config"
export XDG_DATA_HOME="$base/home/.local/share"
export XDG_CACHE_HOME="$base/home/.cache"
export XDG_STATE_HOME="$base/home/.local/state"
export XDG_RUNTIME_DIR="$base/runtime"
unset DBUS_SESSION_BUS_ADDRESS

# Um grupo de processos novo: o que o barramento ativar herda o grupo, e o cleanup o encerra.
setsid -w sh -c 'echo "$$" >"$0/group"; exec dbus-run-session --config-file="$0/session.conf" -- "$@"' "$base" "$@" &
child=$!
status=0
wait "$child" || status=$?
if [ -f "$base/group" ]; then
	group=$(cat "$base/group")
fi
exit "$status"
