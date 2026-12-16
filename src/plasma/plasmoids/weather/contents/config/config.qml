import QtQuick
import org.kde.plasma.configuration
import "Strings.js" as S

ConfigModel {
    ConfigCategory {
        name: S.t("Local")
        icon: "find-location"
        source: "ConfigLocation.qml"
    }
}
