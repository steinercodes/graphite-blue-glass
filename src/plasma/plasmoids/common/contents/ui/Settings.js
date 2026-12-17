.pragma library

// Abre as Configurações do Matiz (ADR 0020) numa página ou num módulo do KDE ("kcm_pulseaudio"
// abre a página Som; "" abre o app como estava). Sem o app instalado (`make settings-install`),
// abre as Configurações do Sistema do KDE, como antes. O comando é para o executável do Plasma
// (Plasma5Support, que o roda pelo shell); o `kstart` dá ao app o token de ativação do Wayland.
var PROGRAM = "matiz-settings";

// Só nomes de módulo (letras, números, _ . -): nada do que vem de fora chega ao shell.
function validModule(module) {
    return /^[A-Za-z0-9_.-]{1,128}$/.test(String(module));
}

function command(module) {
    var id = validModule(module) ? String(module) : "";
    var matiz = "kstart -- " + PROGRAM + (id ? " --module " + id : "");
    var kde = "kstart -- systemsettings" + (id ? " " + id : "");
    return "if command -v " + PROGRAM + " >/dev/null; then " + matiz + "; else " + kde + "; fi";
}

// O módulo de um resultado das Configurações na busca do lançador, pelo .desktop dele
// ("file:///usr/share/applications/kcm_pulseaudio.desktop"); "" para o resto.
function moduleFromUrl(url) {
    var found = /\/(kcm_[A-Za-z0-9_]+)\.desktop$/.exec(String(url));
    return found ? found[1] : "";
}
