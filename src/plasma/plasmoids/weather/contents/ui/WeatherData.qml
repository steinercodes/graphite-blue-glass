pragma ComponentBehavior: Bound

import QtQuick

// Interpretação dos dados do motor de clima do Plasma (formatos verificados no Plasma 6.8.4).
// Só funções puras: testadas no qml6 sem sessão.
QtObject {
    // Unidades do KUnitConversion usadas pelo motor.
    readonly property int kelvin: 6000
    readonly property int celsius: 6001
    readonly property int fahrenheit: 6002

    // Ícone de clima do freedesktop -> glifo próprio.
    function glyphFor(icon) {
        var name = String(icon || "");
        if (name.indexOf("storm") !== -1) {
            return "storm";
        }
        if (/snow|hail|freezing/.test(name)) {
            return "snow";
        }
        if (/shower|rain/.test(name)) {
            return "rain";
        }
        if (/mist|fog/.test(name)) {
            return "fog";
        }
        if (name.indexOf("few-clouds") !== -1) {
            return "cloud-sun";
        }
        if (/clouds|overcast/.test(name)) {
            return "cloud";
        }
        if (name.indexOf("clear-night") !== -1) {
            return "moon";
        }
        if (name.indexOf("clear") !== -1) {
            return "sun";
        }
        return "";
    }

    function convert(value, unit, imperial) {
        var number = Number(value);
        if (value === undefined || value === null || value === "" || isNaN(number)) {
            return NaN;
        }
        var c = unit === fahrenheit ? (number - 32) * 5 / 9 : unit === kelvin ? number - 273.15 : number;
        return Math.round(imperial ? c * 9 / 5 + 32 : c);
    }

    // "qua." -> "Qua"; "Hoje" fica igual.
    function dayName(text) {
        var clean = String(text).replace(/\.$/, "");
        return clean.charAt(0).toUpperCase() + clean.slice(1);
    }

    function sentence(text) {
        var clean = String(text || "").trim();
        return clean.charAt(0).toUpperCase() + clean.slice(1);
    }

    // "dia|ícone|condição|máxima|mínima|chuva%"; "N/A" vira NaN.
    function forecast(text, unit, imperial) {
        var parts = String(text).split("|");
        if (parts.length < 5) {
            return null;
        }
        return {
            day: dayName(parts[0]),
            glyph: glyphFor(parts[1]),
            condition: sentence(parts[2]),
            high: convert(parts[3], unit, imperial),
            low: convert(parts[4], unit, imperial)
        };
    }

    // Dados de uma fonte "provedor|weather|..." -> resumo para a view, ou null sem temperatura.
    function summary(data, imperial) {
        if (!data || data["Temperature"] === undefined) {
            return null;
        }
        var unit = Number(data["Temperature Unit"]);
        var days = [];
        for (let i = 0; i < Number(data["Total Weather Days"] || 0); i++) {
            const day = forecast(data["Short Forecast Day " + i] || "", unit, imperial);
            if (day) {
                days.push(day);
            }
        }
        var today = days.length > 0 ? days[0] : null;
        var glyph = glyphFor(data["Condition Icon"]) || (today ? today.glyph : "");
        return {
            place: String(data["Place"] || "").split(",")[0],
            temperature: convert(data["Temperature"], unit, imperial),
            condition: sentence(data["Current Conditions"]) || (today ? today.condition : ""),
            glyph: glyph || "cloud",
            high: today ? today.high : NaN,
            low: today ? today.low : NaN,
            days: days.slice(1, 4)
        };
    }

    // Resposta de "provedor|validate|texto" -> [{ place, provider, source }].
    // Formato: provedor|valid|single ou multiple|place|NOME|extra|ID|place|...
    function places(text, providerName) {
        var parts = String(text).split("|");
        if (parts.length < 4 || parts[1] !== "valid") {
            return [];
        }
        var ion = parts[0];
        var result = [];
        for (let i = 3; i < parts.length; i++) {
            if (parts[i] !== "place" || i + 1 >= parts.length) {
                continue;
            }
            const place = parts[i + 1];
            const extra = parts[i + 2] === "extra" && i + 3 < parts.length ? parts[i + 3] : "";
            result.push({
                place: place,
                provider: providerName || ion,
                // Sem identificador (NOAA), a fonte termina no lugar.
                source: [ion, "weather", place].concat(extra ? [extra] : []).join("|")
            });
        }
        return result;
    }

    function degrees(value) {
        return isNaN(value) ? "–" : value + "°";
    }
}
