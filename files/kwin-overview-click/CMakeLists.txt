cmake_minimum_required(VERSION 3.16)
project(dvilosoverviewclick)
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_AUTOMOC ON)

find_package(Qt6 REQUIRED COMPONENTS Core Gui DBus Widgets Qml Quick)
find_package(KWin REQUIRED)

set(DVILOS_OVERVIEW_QML_DIR "${CMAKE_INSTALL_PREFIX}/share/dvilos-overview-click")

add_library(dvilosoverviewclick MODULE overviewclick.cpp)
target_compile_definitions(dvilosoverviewclick PRIVATE
    DVILOS_OVERVIEW_QML_MAIN="${DVILOS_OVERVIEW_QML_DIR}/Main.qml"
)
target_link_libraries(dvilosoverviewclick PRIVATE
    KWin::kwin
    Qt6::Core
    Qt6::Gui
    Qt6::DBus
    Qt6::Qml
    Qt6::Quick
)
set_target_properties(dvilosoverviewclick PROPERTIES PREFIX "")

install(TARGETS dvilosoverviewclick DESTINATION lib/qt-6/plugins/kwin/effects/plugins)
install(FILES
    qml/Main.qml
    qml/DesktopBar.qml
    qml/DesktopView.qml
    DESTINATION share/dvilos-overview-click
)
