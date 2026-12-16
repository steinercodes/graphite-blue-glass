# Vitral, gerenciador de arquivos do Matiz (ADR 0014).
# Build com CMake e extra-cmake-modules, como os aplicativos do KDE:
#   cmake -B build/vitral -S vitral -G Ninja && cmake --build build/vitral && ctest --test-dir build/vitral
cmake_minimum_required(VERSION 3.22)
project(vitral VERSION 0.1.0 LANGUAGES CXX)

set(QT_MIN_VERSION "6.8.0")
set(KF_MIN_VERSION "6.10.0")

find_package(ECM ${KF_MIN_VERSION} REQUIRED NO_MODULE)
set(CMAKE_MODULE_PATH ${ECM_MODULE_PATH})

include(KDEInstallDirs)
include(KDECMakeSettings)
include(KDECompilerSettings NO_POLICY_SCOPE)
include(ECMAddTests)

find_package(Qt6 ${QT_MIN_VERSION} REQUIRED COMPONENTS Core DBus Gui Widgets Qml Quick QuickControls2 Test)
find_package(KF6 ${KF_MIN_VERSION} REQUIRED COMPONENTS CoreAddons DBusAddons KIO Service WindowSystem ItemViews JobWidgets)

set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)

# Núcleo (modelos, operações, tema): ligado ao app e aos testes.
add_library(vitralcore STATIC
    src/dircounter.cpp
    src/filemanagerservice.cpp
    src/foldermodel.cpp
    src/gitstatus.cpp
    src/i18n.cpp
    src/operations.cpp
    src/placesmodel.cpp
    src/tabmodel.cpp
    src/text.cpp
    src/theme.cpp
    src/thumbnails.cpp
)
target_include_directories(vitralcore PUBLIC src)
target_link_libraries(vitralcore PUBLIC
    Qt6::DBus Qt6::Widgets Qt6::Quick
    KF6::CoreAddons KF6::KIOCore KF6::KIOGui KF6::KIOWidgets KF6::KIOFileWidgets KF6::ItemViews KF6::JobWidgets
)

add_executable(vitral src/main.cpp qml.qrc i18n.qrc)
target_link_libraries(vitral PRIVATE vitralcore Qt6::QuickControls2 KF6::DBusAddons KF6::Service KF6::WindowSystem)
install(TARGETS vitral ${KDE_INSTALL_TARGETS_DEFAULT_ARGS})
install(FILES org.graphiteblue.vitral.desktop DESTINATION ${KDE_INSTALL_APPDIR})

if(BUILD_TESTING)
    # Os testes rodam fora da tela, com o HOME temporário que o próprio teste cria, e por
    # tests/isolated.sh: barramento D-Bus próprio, que só ativa os serviços do KIO, e HOME
    # temporário também para eles. No barramento da sessão do usuário, as cópias e exclusões de
    # teste apareceriam nas notificações do Plasma, e os plugins do menu de contexto ativariam
    # o KDE Connect e as Atividades com o perfil real.
    find_program(DBUS_RUN_SESSION dbus-run-session REQUIRED)
    find_program(SETSID setsid REQUIRED)
    add_executable(test_vitral tests/test_vitral.cpp i18n.qrc)
    target_link_libraries(test_vitral PRIVATE vitralcore Qt6::Test)
    add_test(NAME test_vitral COMMAND sh ${CMAKE_CURRENT_SOURCE_DIR}/tests/isolated.sh $<TARGET_FILE:test_vitral>)
    set_tests_properties(test_vitral PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
endif()
