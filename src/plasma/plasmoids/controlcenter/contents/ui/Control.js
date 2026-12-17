.pragma library

// Perfis do power-profiles-daemon, na ordem em que o botão de energia os percorre.
var PROFILES = ["power-saver", "balanced", "performance"];

function profileGlyph(profile) {
    return profile === "power-saver" ? "leaf" : profile === "performance" ? "bolt" : "gauge";
}

// Os perfis que a máquina tem, na ordem de PROFILES (a da lista de perfis).
function availableProfiles(available) {
    return PROFILES.filter(function (p) { return available.indexOf(p) !== -1; });
}

// O próximo perfil disponível depois de `active`, dando a volta; "" sem pelo menos dois perfis.
function nextProfile(available, active) {
    var order = availableProfiles(available);
    if (order.length < 2) {
        return "";
    }
    var at = order.indexOf(active);
    return order[(at + 1) % order.length];
}

// Estado da Luz noturna a partir das propriedades do KWin (org.kde.KWin.NightLight):
// "unavailable" sem suporte, "off" desligada nas configurações, "paused" pausada, "on" ligada.
function nightState(available, enabled, inhibited) {
    if (!available) {
        return "unavailable";
    }
    if (!enabled) {
        return "off";
    }
    return inhibited ? "paused" : "on";
}


// Os botões das configurações rápidas em linhas de `size`: a lista de um botão abre embaixo da
// linha dele.
function rows(items, size) {
    var out = [];
    for (var i = 0; i < items.length; i += size) {
        out.push(items.slice(i, i + size));
    }
    return out;
}
