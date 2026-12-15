# Vitral, gerenciador de arquivos do Graphite Blue Glass (ADR 0014).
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

add_executable(vitral src/main.cpp qml.qrc)
target_link_libraries(vitral PRIVATE vitralcore Qt6::QuickControls2 KF6::DBusAddons KF6::Service KF6::WindowSystem)
install(TARGETS vitral ${KDE_INSTALL_TARGETS_DEFAULT_ARGS})
install(FILES org.graphiteblue.vitral.desktop DESTINATION ${KDE_INSTALL_APPDIR})

if(BUILD_TESTING)
    ecm_add_test(tests/test_vitral.cpp LINK_LIBRARIES vitralcore Qt6::Test TEST_NAME test_vitral)
    # Os testes rodam fora da tela; o HOME temporário é criado pelo próprio teste.
    set_tests_properties(test_vitral PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
endif()
