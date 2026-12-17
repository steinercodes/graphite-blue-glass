.pragma library

// Tipos de conexão do NetworkManagerQt (ConnectionSettings::ConnectionType) usados aqui.
var WIRED = 13;
var WIRELESS = 14;
// Estado de uma conexão ativa (ActiveConnection::State): ligando e ligada.
var ACTIVATING = 1;
var ACTIVATED = 2;

// Glifo da barra a partir do nome de ícone que o Plasma escolhe para a conexão principal
// ("network-wired-activated", "network-wireless-60-locked", "network-disconnect"...).
// Sem conexão: o Wi-Fi cortado se há placa Wi-Fi, senão o cabo cortado.
function glyphFor(iconName, wirelessAvailable) {
    var name = String(iconName);
    var off = name.indexOf("disconnect") !== -1 || name.indexOf("offline") !== -1
        || name.indexOf("unavailable") !== -1 || name.indexOf("airplane") !== -1 || name.length === 0;
    if (name.indexOf("wireless") !== -1 || name.indexOf("wifi") !== -1) {
        return off ? "wifi-off" : "wifi";
    }
    if (name.indexOf("wired") !== -1) {
        return off ? "ethernet-off" : "ethernet";
    }
    if (off) {
        return wirelessAvailable ? "wifi-off" : "ethernet-off";
    }
    return "globe";
}

function glyphForType(type) {
    return type === WIRELESS ? "wifi" : type === WIRED ? "ethernet" : "globe";
}

// Uma conexão da lista do Plasma (papéis do NetworkModel), pelo Handler do plasma-nm: ligada,
// desliga; conhecida, liga; Wi-Fi nova, cria e liga (a senha vem pela janela do Plasma).
function toggle(handler, connection) {
    if (connection.ConnectionState === ACTIVATED || connection.ConnectionState === ACTIVATING) {
        handler.deactivateConnection(connection.ConnectionPath, connection.DevicePath);
    } else if (String(connection.ConnectionPath).length > 0) {
        handler.activateConnection(connection.ConnectionPath, connection.DevicePath, connection.SpecificPath);
    } else {
        handler.addAndActivateConnection(connection.DevicePath, connection.SpecificPath);
    }
}
