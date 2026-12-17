.pragma library

// Regras das notificações, sem QML, para os testes: Não perturbe, texto e ícone de fora.

// Não perturbe está ligado: até uma hora futura, ou porque um aplicativo pediu (vídeo, jogo).
function dndActive(until, byApplication, now) {
    var time = until instanceof Date ? until.getTime() : NaN;
    return byApplication === true || (!isNaN(time) && time > now.getTime());
}

// Liga ou desliga o Não perturbe nas configurações de notificação do Plasma
// (NotificationManager.Settings): desligar também revoga o pedido dos apps (vídeo, jogo); ligar
// vale até ser desligado, que é uma data bem no futuro, como uma pausa sem prazo.
function toggleQuiet(settings, now) {
    var active = dndActive(settings.notificationsInhibitedUntil, settings.notificationsInhibitedByApplication, now);
    if (active) {
        settings.notificationsInhibitedUntil = new Date(NaN);
        settings.revokeApplicationInhibitions();
    } else {
        var until = new Date(now.getTime());
        until.setFullYear(until.getFullYear() + 10);
        settings.notificationsInhibitedUntil = until;
    }
    settings.save();
    return !active;
}

// Quanto texto de fora é lido: o resto nunca caberia na tela, e um texto enorme não pode travar
// o Plasma (um aviso pode vir de qualquer programa da sessão).
var TEXT_LIMIT = 4000;
// Marcas de formatação que a especificação do freedesktop permite no corpo (e que alguns apps põem
// no título ou na dica), mais o invólucro que o servidor do Plasma põe em todo corpo
// ('<?xml version="1.0"?><html>…</html>', verificado no Plasma 6.8.4): saem. Uma marca só conta
// com atributos de verdade (nome=valor) depois do nome: qualquer outro "<...>" é texto
// ("x<5 e y>3", "Reunião <importante>", "<i will be late>") e fica. Os valores param em "<" e ">",
// e um atributo precisa de um nome depois do espaço: a busca é linear, mesmo com milhares de "<".
var XML_DECLARATION = /<\?xml[^<>]*\?>/gi;
var ATTRIBUTES = "(?:\\s+[A-Za-z_:][\\w:.-]*\\s*=\\s*(?:\"[^\"<>]*\"|'[^'<>]*'|[^\\s\"'<>]+))*\\s*/?>";
// Marcas de bloco (parágrafo, linha, item, célula) viram espaço: "<p>a</p><p>b</p>" é "a b".
var BLOCK = new RegExp("</?(?:br|p|div|ul|ol|li|pre|table|tr|td|th|html|body)" + ATTRIBUTES, "gi");
var MARKUP = new RegExp("</?(?:a|b|i|u|s|em|strong|img|span|font|code|tt|sub|sup)" + ATTRIBUTES, "gi");

// Texto de um aviso, título de app ou item da área de transferência, para mostrar como texto puro:
// sem as marcas de formatação, com as entidades comuns traduzidas e os espaços juntados.
function plain(text) {
    var quote = String.fromCharCode(34);
    var apostrophe = String.fromCharCode(39);
    var entities = { "amp": "&", "lt": "<", "gt": ">", "quot": quote, "apos": apostrophe, "nbsp": " ", "#39": apostrophe };
    return String(text || "")
        .slice(0, TEXT_LIMIT)
        .replace(XML_DECLARATION, "")
        .replace(BLOCK, " ")
        .replace(MARKUP, "")
        .replace(/&(amp|lt|gt|quot|apos|nbsp|#39);/g, function (all, name) {
            return entities[name];
        })
        .replace(/\s+/g, " ")
        .trim();
}

// Ícone de uma notificação ou de um app: um nome do tema de ícones ou um arquivo local. Um
// endereço da rede nunca vira ícone (o Qt o buscaria); aí fica o ícone de reserva.
function iconSource(name, fallback) {
    var value = String(name || "");
    if (value.length === 0 || (/^[a-z][a-z0-9+.-]*:/i.test(value) && value.toLowerCase().indexOf("file://") !== 0)) {
        return fallback || "";
    }
    return value;
}
