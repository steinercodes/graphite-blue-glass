# Módulo QML das Configurações do Matiz (ADR 0020): o que o app em Python não alcança. Hospeda
# um módulo do KDE (KCM em QML) numa página do app e pede ao KWin o blur atrás da janela.
#   cmake -B build-settings -S editor/settingshost && cmake --build build-settings && ctest --test-dir build-settings
cmake_minimum_required(VERSION 3.22)
project(matizsettingshost VERSION 0.1.0 LANGUAGES CXX)

set(QT_MIN_VERSION "6.8.0")
set(KF_MIN_VERSION "6.10.0")

find_package(ECM ${KF_MIN_VERSION} REQUIRED NO_MODULE)
set(CMAKE_MODULE_PATH ${ECM_MODULE_PATH})
include(KDECompilerSettings NO_POLICY_SCOPE)
option(BUILD_TESTING "Testes do hospedeiro (ctest)" ON)

find_package(Qt6 ${QT_MIN_VERSION} REQUIRED COMPONENTS Core Gui Qml Quick Test)
find_package(KF6 ${KF_MIN_VERSION} REQUIRED COMPONENTS CoreAddons KCMUtils WindowSystem)

set(CMAKE_AUTOMOC ON)
qt_policy(SET QTP0001 NEW)

# O PySide6 acha o módulo pela pasta de importação (`qml/` do build), com o plugin e a
# biblioteca do módulo lado a lado.
qt_add_qml_module(matizsettings
    URI org.graphiteblue.settings
    VERSION 1.0
    SHARED
    PLUGIN_TARGET matizsettingsplugin
    OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/qml/org/graphiteblue/settings
    SOURCES src/kcmhost.h src/kcmhost.cpp src/windoweffects.h src/windoweffects.cpp
)
set_target_properties(matizsettings PROPERTIES LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/qml/org/graphiteblue/settings)
target_include_directories(matizsettings PUBLIC src)
target_link_libraries(matizsettings PRIVATE Qt6::Quick KF6::KCMUtilsQuick KF6::CoreAddons KF6::WindowSystem)

if(BUILD_TESTING)
    enable_testing()
    # Fora da tela, com HOME, pastas XDG e barramento D-Bus próprios (o script do Vitral).
    find_program(DBUS_RUN_SESSION dbus-run-session REQUIRED)
    find_program(SETSID setsid REQUIRED)
    add_executable(test_settingshost tests/test_settingshost.cpp)
    target_link_libraries(test_settingshost PRIVATE Qt6::Test Qt6::Quick Qt6::Qml)
    target_compile_definitions(test_settingshost PRIVATE SETTINGS_QML_DIR="${CMAKE_BINARY_DIR}/qml")
    add_dependencies(test_settingshost matizsettingsplugin)
    add_test(NAME test_settingshost
             COMMAND sh ${CMAKE_CURRENT_SOURCE_DIR}/../../vitral/tests/isolated.sh $<TARGET_FILE:test_settingshost>)
    set_tests_properties(test_settingshost PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
endif()

# `make settings-install`: o comando `matiz-settings` (que chama o app deste repositório) e o
# .desktop, em ~/.local, como o Vitral. É por ele que a barra e o lançador abrem o app.
get_filename_component(MATIZ_REPO "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
if(MATIZ_REPO MATCHES "[\"$`\\\\]")
    message(FATAL_ERROR "O caminho do repositório tem aspas, $, ` ou \\: o comando instalado não o citaria certo (${MATIZ_REPO}).")
endif()
configure_file(matiz-settings.in ${CMAKE_BINARY_DIR}/matiz-settings @ONLY)
install(PROGRAMS ${CMAKE_BINARY_DIR}/matiz-settings DESTINATION bin)
install(FILES org.graphiteblue.settings.desktop DESTINATION share/applications)
