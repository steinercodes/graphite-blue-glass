.pragma library

// Regras dos ícones de apps (StatusNotifierItem) e do menu deles (com.canonical.dbusmenu), sem
// QML, para os testes. Tudo o que vem de um app é de fora: nomes viram texto puro e ids passam
// por uma lista fechada de caracteres antes de entrar num script.

var PASSIVE = 1;
var ACTIVE = 2;
var NEEDS_ATTENTION = 3;

// "org.kde.StatusNotifierItem-1185-1/StatusNotifierItem" -> serviço e caminho no D-Bus.
function splitSource(source) {
    var text = String(source || "");
    var cut = text.indexOf("/");
    if (cut <= 0) {
        return { service: "", path: "" };
    }
    return { service: text.slice(0, cut), path: text.slice(cut) };
}

// Itens do próprio Matiz, ao lado dos apps: começam dentro da bandeja.
var CLIPBOARD = "matiz:clipboard";
var KDECONNECT = "matiz:kdeconnect";
// Quantos ids cada lista guarda, contando apps que não estão rodando agora.
var REMEMBERED = 64;
// Tipo do dado que um item arrastado leva (a chave dele). No Wayland, o arrasto precisa oferecer
// algum tipo: quem recebe aceita um deles, e o compositor cancela a soltura quando nenhum foi
// aceito (wl_data_source.cancelled, protocolo do Wayland). Sem tipo, o item não saía do lugar.
var DRAG_TYPE = "application/x-matiz-tray-item";

// Ativo ou pedindo atenção: o app quer aparecer. Passivo começa dentro da bandeja.
function shown(status) {
    return status === ACTIVE || status === NEEDS_ATTENTION;
}

function clean(list) {
    var seen = Object.create(null);
    return (list || []).map(String).filter(function (key) {
        var fresh = validId(key) && seen[key] !== true;
        seen[key] = true;
        return fresh;
    });
}

// Onde cada item fica, a partir das escolhas guardadas (`bar` e `tray`, listas de ids na ordem da
// pessoa) e dos itens presentes agora ({ key, status, builtin }). Quem nunca foi arrastado vai
// para a barra, menos os itens do Matiz e os apps passivos, que começam dentro da bandeja; os
// novos entram no fim, na ordem em que chegaram. Devolve { bar, tray } com os ids na ordem.
function arrange(entries, bar, tray) {
    var keep = clean(tray);
    var pinned = clean(bar).filter(function (key) { return keep.indexOf(key) === -1; });
    var present = Object.create(null);
    var fresh = { bar: [], tray: [] };
    entries.forEach(function (entry) {
        if (!validId(entry.key) || present[entry.key] === true) {
            return;
        }
        present[entry.key] = true;
        if (keep.indexOf(entry.key) === -1 && pinned.indexOf(entry.key) === -1) {
            var inside = entry.builtin === true || !shown(entry.status);
            fresh[inside ? "tray" : "bar"].push(entry.key);
        }
    });
    var here = function (key) { return present[key] === true; };
    return { bar: pinned.filter(here).concat(fresh.bar), tray: keep.filter(here).concat(fresh.tray) };
}

// As listas guardadas depois de soltar `key` em `place` ("bar" ou "tray") na posição `index`
// entre os que aparecem lá (`arranged`, o resultado de `arrange`), contada com o próprio item, que
// fica na fila durante o arrasto. A lista de destino passa a ter a ordem que se vê, mais os ids
// lembrados de apps fechados; a outra só perde o item.
function move(config, arranged, key, place, index) {
    var other = place === "bar" ? "tray" : "bar";
    var from = arranged[place].indexOf(key);
    var visible = arranged[place].filter(function (item) { return item !== key; });
    var wanted = Math.floor(Number(index) || 0);
    // Movido para a direita na mesma fila: a casa dele, que sai, contava antes do ponto de soltar.
    if (from !== -1 && from < wanted) {
        wanted -= 1;
    }
    var at = Math.max(0, Math.min(wanted, visible.length));
    visible.splice(at, 0, key);
    var absent = clean(config[place]).filter(function (item) { return visible.indexOf(item) === -1; });
    var result = {};
    result[place] = clean(visible.concat(absent)).slice(0, REMEMBERED);
    result[other] = clean(config[other]).filter(function (item) { return item !== key; }).slice(0, REMEMBERED);
    return result;
}

// Posição de soltar numa fila de ícones: quantos centros ficam antes de `x`.
function dropIndex(centers, x) {
    return centers.filter(function (center) { return center < x; }).length;
}

// Posição de soltar em apps (o que `move` conta), a partir da posição em ícones: um app com dois
// ícones (o mesmo Id) conta uma vez; um ícone sem chave (o de um app que saiu) não conta.
function keyIndex(iconKeys, index) {
    var seen = [];
    iconKeys.slice(0, Math.max(0, index)).forEach(function (key) {
        if (key && seen.indexOf(key) === -1) {
            seen.push(key);
        }
    });
    return seen.length;
}

// O contrário de `keyIndex`: o primeiro ícone do app na posição `keys` (ou o fim da fila), onde a
// marca de soltar aparece; ela nunca cai entre dois ícones do mesmo app.
function iconStart(iconKeys, keys) {
    var seen = [];
    for (var i = 0; i < iconKeys.length; i++) {
        var key = iconKeys[i];
        if (key && seen.indexOf(key) === -1) {
            if (seen.length === keys) {
                return i;
            }
            seen.push(key);
        }
    }
    return iconKeys.length;
}

// Id que pode entrar no script da bandeja: letras, números e poucos sinais, até 128.
function validId(id) {
    return typeof id === "string" && /^[A-Za-z0-9_.@:+ -]{1,128}$/.test(id);
}

// Chave de um app na configuração: o próprio Id (como na bandeja do Plasma) ou, quando ele tem
// outros caracteres (acentos, "/", parênteses) ou é longo demais, uma versão com esses trocados
// por "_". O app aparece do mesmo jeito; só não é escondido na bandeja do Plasma, que o conhece
// pelo Id de verdade. Vazio só quando o app não tem Id.
// O prefixo "matiz:" é dos itens do Matiz (área de transferência, KDE Connect): um app com esse
// Id também ganha a versão trocada.
function keyFor(id) {
    var text = String(id || "");
    if (validId(text) && text.indexOf("matiz:") !== 0) {
        return text;
    }
    var safe = text.replace(/[^A-Za-z0-9_.@:+ -]/g, "_").slice(0, 120);
    return safe.length > 0 ? "sni:" + safe : "";
}

// Deixa `model` (um ListModel com o papel `uid`) com as linhas de `uids`, na ordem, mexendo só
// no que mudou: a linha de quem continua não é refeita. Assim o ícone de um app não é recriado a
// cada mudança de outro (o que também derrubaria um arrasto em andamento).
function sync(model, uids) {
    for (var i = 0; i < uids.length; i++) {
        if (i < model.count && model.get(i).uid === uids[i]) {
            continue;
        }
        var from = -1;
        for (var j = i + 1; j < model.count; j++) {
            if (model.get(j).uid === uids[i]) {
                from = j;
                break;
            }
        }
        if (from >= 0) {
            model.move(from, i, 1);
        } else {
            model.insert(i, { uid: uids[i] });
        }
    }
    if (model.count > uids.length) {
        model.remove(uids.length, model.count - uids.length);
    }
}

// O módulo D-Bus do Plasma embrulha números e variantes em { value: ... }.
function unwrap(value) {
    var current = value;
    while (current !== null && typeof current === "object" && typeof current.length !== "number"
           && Object.keys(current).length === 1 && "value" in current) {
        current = current.value;
    }
    return current;
}

// As listas do D-Bus chegam como sequências do Qt, que não são Array (Array.isArray dá falso).
function list(value) {
    var current = unwrap(value);
    if (current === null || typeof current !== "object" || typeof current.length !== "number") {
        return null;
    }
    return Array.prototype.slice.call(current);
}

// Caminho do menu de um app (a propriedade Menu do StatusNotifierItem), ou vazio sem menu de
// verdade: "/" e "/NO_DBUSMENU" (o caminho que o Qt e o KDE exportam quando não há menu).
function menuPathOf(value) {
    var path = String(value === null || value === undefined ? "" : value);
    return path.length > 1 && path !== "/NO_DBUSMENU" ? path : "";
}

// Rótulo do dbusmenu: "_" marca a tecla de atalho e "__" é um sublinhado de verdade.
function cleanLabel(label) {
    return String(label || "").split("__").map(function (part) {
        return part.replace(/_/g, "");
    }).join("_");
}

// Um nó do GetLayout: [id, propriedades, filhos]. Devolve as linhas visíveis do menu.
function menuRows(node) {
    var parts = list(node);
    var children = parts && list(parts[2]) ? list(parts[2]) : [];
    var rows = [];
    children.forEach(function (child) {
        var item = list(child);
        if (!item) {
            return;
        }
        var props = unwrap(item[1]) || {};
        var get = function (key, fallback) {
            var value = unwrap(props[key]);
            return value === undefined || value === null ? fallback : value;
        };
        if (get("visible", true) === false) {
            return;
        }
        var grandchildren = list(item[2]);
        rows.push({
            id: Number(unwrap(item[0])),
            label: cleanLabel(get("label", "")),
            enabled: get("enabled", true) !== false,
            separator: get("type", "standard") === "separator",
            toggle: String(get("toggle-type", "")),
            checked: Number(get("toggle-state", 0)) === 1,
            submenu: get("children-display", "") === "submenu"
                     || (grandchildren !== null && grandchildren.length > 0)
        });
    });
    return rows;
}

// Script do Plasma (a mesma API do layout) que esconde na bandeja padrão, atrás da seta, os apps
// que este widget mostra, para não aparecerem duas vezes. Só nos painéis com este widget; um app
// que a pessoa fixou na bandeja (shownItems) fica como está. Imprime quantas bandejas achou: com
// zero (a barra do Matiz não tem a do Plasma), o widget para de mandar o script na sessão.
function hideScript(ids) {
    var safe = ids.filter(validId);
    if (safe.length === 0) {
        return "";
    }
    return [
        "var ids = " + JSON.stringify(safe) + ";",
        "function list(widget, key) {",
        "    var value = widget.readConfig(key, []);",
        "    var items = typeof value === 'string' ? value.split(',') : (value || []);",
        "    return items.filter(function (item) { return item.length > 0; });",
        "}",
        "var trays = 0;",
        "panels().forEach(function (panel) {",
        "    if (panel.widgets('org.graphiteblue.appicons').length === 0) { return; }",
        "    panel.widgets('org.kde.plasma.systemtray').forEach(function (tray) {",
        "        trays++;",
        "        tray.currentConfigGroup = ['General'];",
        "        var hidden = list(tray, 'hiddenItems');",
        "        var shown = list(tray, 'shownItems');",
        "        var added = ids.filter(function (id) { return hidden.indexOf(id) === -1 && shown.indexOf(id) === -1; });",
        "        if (added.length > 0) {",
        "            tray.writeConfig('hiddenItems', hidden.concat(added));",
        "            tray.reloadConfig();",
        "        }",
        "    });",
        "});",
        "print(trays);"
    ].join("\n");
}

// Posição de soltar numa grade de `columns` colunas com células quadradas de `size`: a casa sob o
// ponteiro, ou a seguinte se ele passou da metade dela; nunca depois do último item.
function gridIndex(x, y, size, columns, count) {
    var column = Math.max(0, Math.min(Math.floor(x / size), columns - 1));
    var line = Math.max(0, Math.floor(y / size));
    var index = line * columns + column + (x - column * size > size / 2 ? 1 : 0);
    return Math.max(0, Math.min(index, count));
}
