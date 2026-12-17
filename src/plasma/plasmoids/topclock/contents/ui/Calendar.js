.pragma library

// Contas do calendário do popup do relógio, sem QML, para os testes. Meses de 0 a 11, como no
// Date do JavaScript; dias da semana de 0 (domingo) a 6, como em Date.getDay e no
// Locale.firstDayOfWeek do QML.

// O mês `delta` meses depois de (year, month), dando a volta no ano.
function shiftMonth(year, month, delta) {
    var total = year * 12 + month + delta;
    return { year: Math.floor(total / 12), month: ((total % 12) + 12) % 12 };
}

// Os 42 dias (6 semanas) que a grade mostra para o mês, começando no dia `firstDay` da semana:
// os do fim do mês anterior, os do mês e os do começo do seguinte. Seis semanas sempre, para o
// popup não mudar de altura ao trocar de mês.
function monthDays(year, month, firstDay, today) {
    var first = new Date(year, month, 1);
    var lead = (first.getDay() - firstDay + 7) % 7;
    var days = [];
    for (var i = 0; i < 42; i++) {
        // Meio-dia: a troca de horário de verão nunca empurra a data para o dia vizinho.
        var date = new Date(year, month, 1 - lead + i, 12);
        days.push({
            day: date.getDate(),
            month: date.getMonth(),
            year: date.getFullYear(),
            inMonth: date.getMonth() === month,
            today: today instanceof Date && date.toDateString() === today.toDateString()
        });
    }
    return days;
}

// Os dias da semana na ordem da grade, de 0 a 6.
function weekOrder(firstDay) {
    var order = [];
    for (var i = 0; i < 7; i++) {
        order.push((firstDay + i) % 7);
    }
    return order;
}

// Primeira letra maiúscula: "dezembro de 2026" -> "Dezembro de 2026".
function capitalize(text) {
    var value = String(text || "");
    return value.length > 0 ? value.charAt(0).toUpperCase() + value.slice(1) : value;
}

// Palavras de três letras ou mais com maiúscula, sem o ponto das abreviações:
// "17 de dezembro de 2026" -> "17 de Dezembro de 2026"; "qui., 17 de dez." -> "Qui, 17 de Dez".
function titleCase(text) {
    return String(text || "").split(" ").map(function (word) {
        var clean = word.replace(/\.(,?)$/, "$1");
        // Só letras têm maiúscula e minúscula diferentes (o \p{L} não existe no JavaScript do QML).
        var first = clean.charAt(0);
        return clean.length > 2 && first.toUpperCase() !== first.toLowerCase()
            ? first.toUpperCase() + clean.slice(1) : clean;
    }).join(" ");
}

// Só as semanas que têm dias do mês: a grade não mostra semanas inteiras de outro mês.
function visibleDays(days) {
    var last = -1;
    for (var i = 0; i < days.length; i++) {
        if (days[i].inMonth) {
            last = i;
        }
    }
    return days.slice(0, Math.ceil((last + 1) / 7) * 7);
}
