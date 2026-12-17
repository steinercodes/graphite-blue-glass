// Acesso ao tema do app (o JSON de `[[apptheme]]`): cores, opacidades, medidas, fontes e
// símbolos, sempre pelos nomes dos tokens.
import QtQuick

QtObject {
    id: ui
    required property var data
    readonly property var geometry: data.geometry
    readonly property var typography: data.typography
    readonly property bool glass: data.mode === "glass"

    function color(name) {
        const value = data.colors[name];
        if (value === undefined)
            console.warn(i18n.t("token de cor desconhecido: %1").arg(name));
        return value;
    }
    function alpha(name, amount) {
        const c = Qt.color(color(name));
        return Qt.rgba(c.r, c.g, c.b, amount);
    }
    function surface(name, surfaceName) {
        return alpha(name, data.opacity[surfaceName]);
    }
    function glyph(id) {
        return data.glyphs[id] || "";
    }
}
