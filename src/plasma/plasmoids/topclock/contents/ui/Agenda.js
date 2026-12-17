.pragma library

// Lembretes da agenda do relógio. Cada um é guardado na configuração do widget como
// "aaaa-mm-ddThh:mm|título" (o título pode ter "|": só o primeiro separa). Funções puras:
// testadas no qml6 sem sessão.

// Lembretes passados ficam este tanto de dias antes de sair ao gravar um novo.
var KEEP_DAYS = 7;
var MAX_TITLE = 120;

function pad(number) {
    return (number < 10 ? "0" : "") + number;
}

function dayKey(date) {
    return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate());
}

// "9", "10h", "930", "9:30", "09h30", "9.30" -> { hours, minutes }; null se não for uma hora válida.
function parseTime(text) {
    var clean = String(text || "").trim().replace(/[h.]/i, ":").replace(/:$/, "");
    var match = /^(\d{1,2})(?::?(\d{2}))?$/.exec(clean);
    if (!match) {
        return null;
    }
    var hours = Number(match[1]);
    var minutes = match[2] === undefined ? 0 : Number(match[2]);
    return hours < 24 && minutes < 60 ? { hours: hours, minutes: minutes } : null;
}

function cleanTitle(text) {
    return String(text || "").replace(/\s+/g, " ").trim().slice(0, MAX_TITLE);
}

// Um item gravado -> { raw, when, time, title }; null se estiver estragado.
function entry(raw) {
    var text = String(raw);
    var bar = text.indexOf("|");
    var match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(bar < 0 ? "" : text.slice(0, bar));
    var title = cleanTitle(bar < 0 ? "" : text.slice(bar + 1));
    if (!match || title.length === 0) {
        return null;
    }
    var when = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]), Number(match[4]), Number(match[5]));
    if (isNaN(when.getTime()) || when.getDate() !== Number(match[3])) {
        return null;
    }
    return { raw: text, when: when, time: match[4] + ":" + match[5], title: title };
}

// Os lembretes válidos, em ordem de hora.
function parse(list) {
    var result = [];
    var items = list || [];
    for (var i = 0; i < items.length; i++) {
        var item = entry(items[i]);
        if (item) {
            result.push(item);
        }
    }
    return result.sort(function (a, b) {
        return a.when.getTime() - b.when.getTime() || a.title.localeCompare(b.title);
    });
}

function forDay(list, day) {
    var key = dayKey(day);
    return parse(list).filter(function (item) {
        return dayKey(item.when) === key;
    });
}

// Dias com lembrete, para marcar no calendário: { "aaaa-mm-dd": true }.
function marked(list) {
    var days = {};
    parse(list).forEach(function (item) {
        days[dayKey(item.when)] = true;
    });
    return days;
}

// A lista nova com o lembrete, sem os passados há mais de KEEP_DAYS; null se a hora ou o título
// não servirem.
function add(list, day, timeText, title, now) {
    var time = parseTime(timeText);
    var name = cleanTitle(title);
    if (!time || name.length === 0) {
        return null;
    }
    var when = new Date(day.getFullYear(), day.getMonth(), day.getDate(), time.hours, time.minutes);
    // Um horário que já passou não lembraria de nada; o do minuto atual vale (toca na hora).
    if (when.getTime() < minuteOf(now)) {
        return null;
    }
    var oldest = now.getTime() - KEEP_DAYS * 86400000;
    var kept = parse(list).filter(function (item) {
        return item.when.getTime() >= oldest;
    });
    kept.push({ raw: dayKey(when) + "T" + pad(time.hours) + ":" + pad(time.minutes) + "|" + name, when: when });
    return kept.sort(function (a, b) {
        return a.when.getTime() - b.when.getTime();
    }).map(function (item) {
        return item.raw;
    });
}

function remove(list, raw) {
    var items = (list || []).slice();
    var at = items.indexOf(raw);
    if (at >= 0) {
        items.splice(at, 1);
    }
    return items;
}

// Os que vencem depois de `after` e até `until`, inclusive: o relógio avisa deles.
function due(list, after, until) {
    return parse(list).filter(function (item) {
        var time = item.when.getTime();
        return time > after.getTime() && time <= until.getTime();
    });
}

// O começo do minuto de `date`, em milissegundos.
function minuteOf(date) {
    return Math.floor(date.getTime() / 60000) * 60000;
}

// Os lembretes de `after` (que já tocou, ou não conta) a `until`, para tocarem a partir de agora.
// O começo da janela é limitado a KEEP_DAYS antes do fim: com o Plasma fechado por semanas, só os
// lembretes que ainda ficam guardados tocam.
function missed(list, after, until) {
    var oldest = new Date(until.getTime() - KEEP_DAYS * 86400000);
    return due(list, after.getTime() > oldest.getTime() ? after : oldest, until);
}

// Os lembretes gravados agora (em `edited`, não em `saved`) que já deviam ter tocado: os do minuto
// atual, marcados depois do tique do minuto (`checked`).
function justDue(saved, edited, checked) {
    var known = {};
    (saved || []).forEach(function (raw) {
        known[String(raw)] = true;
    });
    return parse(edited).filter(function (item) {
        return known[item.raw] !== true && item.when.getTime() <= checked.getTime();
    });
}

// Se as duas datas são do mesmo dia.
function sameDay(a, b) {
    return dayKey(a) === dayKey(b);
}
