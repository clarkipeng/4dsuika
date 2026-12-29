cmake_minimum_required(VERSION 3.14)
set(CMAKE_POLICY_VERSION_MINIMUM 3.5)
cmake_policy(VERSION 3.14)
if(POLICY CMP0135)
    cmake_policy(SET CMP0135 NEW) # rebuild when an archive changes
endif()

# Release builds for players (on by default in GitHub Actions): every
# dependency built from source and linked statically, never taken from the
# machine (Homebrew dylibs would not exist on a player's Mac), and one
# universal app for Apple Silicon and Intel Macs.
if(DEFINED ENV{GITHUB_ACTIONS})
    set(SUIKA_PORTABLE_DEFAULT ON)
else()
    set(SUIKA_PORTABLE_DEFAULT OFF)
endif()
option(SUIKA_PORTABLE "Self-contained release build" ${SUIKA_PORTABLE_DEFAULT})
if(SUIKA_PORTABLE)
    # PNG, BZip2, HarfBuzz and Brotli are freetype's optional extras (off below).
    foreach(pkg PNG BZip2 HarfBuzz BrotliDec)
        set(CMAKE_DISABLE_FIND_PACKAGE_${pkg} ON)
    endforeach()
    if(CMAKE_HOST_APPLE)
        set(CMAKE_OSX_ARCHITECTURES "arm64;x86_64" CACHE STRING "")
        set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "")
    endif()
endif()

project(Suika4D VERSION 1.1.1)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include(FetchContent)

# --- Dependencies ---

# A CI cache hit supplies only the install trees of these exact dependencies.
# Never fall through to system packages in a portable build.
if(SUIKA_PORTABLE)
    foreach(pkg glm glfw3 SDL2 SDL2_mixer Freetype)
        if(SUIKA_DEPS_PREFIX)
            find_package(${pkg} CONFIG REQUIRED PATHS "${SUIKA_DEPS_PREFIX}" NO_DEFAULT_PATH)
        endif()
        set(CMAKE_DISABLE_FIND_PACKAGE_${pkg} ON)
    endforeach()
    set(BUILD_SHARED_LIBS OFF)
    set(GLM_BUILD_INSTALL ON CACHE BOOL "" FORCE)
    set(SDL2_DISABLE_INSTALL OFF CACHE BOOL "" FORCE)
endif()

find_package(glm CONFIG QUIET)
if(NOT TARGET glm::glm)
    FetchContent_Declare(
        glm
        URL https://codeload.github.com/g-truc/glm/tar.gz/refs/tags/1.0.1
        URL_HASH SHA256=9f3174561fd26904b23f0db5e560971cbf9b3cbda0b280f04d5c379d03bf234c
    )
    FetchContent_MakeAvailable(glm)
endif()

if(NOT EMSCRIPTEN)
    find_package(glfw3 CONFIG QUIET)
    if(TARGET glfw)
        set(SUIKA_GLFW_TARGET glfw)
    else()
        FetchContent_Declare(
            glfw
            URL https://codeload.github.com/glfw/glfw/tar.gz/refs/tags/3.3.8
            URL_HASH SHA256=f30f42e05f11e5fc62483e513b0488d5bceeab7d9c5da0ffe2252ad81816c713
        )
        set(GLFW_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
        set(GLFW_BUILD_TESTS OFF CACHE BOOL "" FORCE)
        set(GLFW_BUILD_DOCS OFF CACHE BOOL "" FORCE)
        set(GLFW_INSTALL ${SUIKA_PORTABLE} CACHE BOOL "" FORCE)
        FetchContent_MakeAvailable(glfw)
        set(SUIKA_GLFW_TARGET glfw)
    endif()

    find_package(SDL2 CONFIG QUIET)
    if(TARGET SDL2::SDL2)
        set(SUIKA_SDL2_TARGET SDL2::SDL2)
    elseif(TARGET SDL2::SDL2-static)
        set(SUIKA_SDL2_TARGET SDL2::SDL2-static)
    else()
        FetchContent_Declare(
            SDL2
            URL https://codeload.github.com/libsdl-org/SDL/tar.gz/refs/tags/release-2.30.3
            URL_HASH SHA256=ba67e012a3b0cfba2987f486ebbff13a517905e32bae627f07a327edb10dfd85
        )
        set(SDL_STATIC ON CACHE BOOL "" FORCE)
        set(SDL_SHARED OFF CACHE BOOL "" FORCE)
        set(SDL_TEST OFF CACHE BOOL "" FORCE)
        FetchContent_MakeAvailable(SDL2)
        set(SUIKA_SDL2_TARGET SDL2::SDL2-static)
    endif()

    find_package(SDL2_mixer CONFIG QUIET)
    if(TARGET SDL2_mixer::SDL2_mixer)
        set(SUIKA_SDL2_MIXER_TARGET SDL2_mixer::SDL2_mixer)
    elseif(TARGET SDL2_mixer::SDL2_mixer-static)
        set(SUIKA_SDL2_MIXER_TARGET SDL2_mixer::SDL2_mixer-static)
    else()
        FetchContent_Declare(
            SDL2_mixer
            URL https://codeload.github.com/libsdl-org/SDL_mixer/tar.gz/refs/tags/release-2.6.3
            URL_HASH SHA256=91dd065e9e63f499e5317350b110184b0ba96bc5f63c39b3a9939a136c40c035
        )
        set(SDL2_MIXER_VENDORED ON CACHE BOOL "" FORCE)
        set(SDL2_MIXER_SAMPLES OFF CACHE BOOL "" FORCE)
        set(SDL2_MIXER_OPUS OFF CACHE BOOL "" FORCE)
        set(SDL2_MIXER_FLAC OFF CACHE BOOL "" FORCE)
        set(SDL2_MIXER_MOD_MIKMOD OFF CACHE BOOL "" FORCE)
        set(SDL2MIXER_OPUS OFF CACHE BOOL "" FORCE)
        set(SDL2MIXER_FLAC OFF CACHE BOOL "" FORCE)
        set(SDL2MIXER_MOD_MIKMOD OFF CACHE BOOL "" FORCE)
        set(SDL2MIXER_MOD_MODPLUG OFF CACHE BOOL "" FORCE)
        set(SDL2MIXER_MIDI_FLUIDSYNTH OFF CACHE BOOL "" FORCE)
        set(SDL2MIXER_MIDI_TIMIDITY OFF CACHE BOOL "" FORCE)
        set(SDL2MIXER_MIDI_NATIVE OFF CACHE BOOL "" FORCE)
        set(SDL2MIXER_MOD OFF CACHE BOOL "" FORCE)
        set(SDL2MIXER_MIDI OFF CACHE BOOL "" FORCE)
        FetchContent_MakeAvailable(SDL2_mixer)
        set(SUIKA_SDL2_MIXER_TARGET SDL2_mixer::SDL2_mixer-static)
    endif()

    find_package(Freetype QUIET)
    if(TARGET Freetype::Freetype)
        set(SUIKA_FREETYPE_TARGET Freetype::Freetype)
    elseif(TARGET freetype)
        set(SUIKA_FREETYPE_TARGET freetype)
    else()
        FetchContent_Declare(
            freetype
            URL https://codeload.github.com/freetype/freetype/tar.gz/refs/tags/VER-2-13-2
            URL_HASH SHA256=427201f5d5151670d05c1f5b45bef5dda1f2e7dd971ef54f0feaaa7ffd2ab90c
        )
        set(FT_WITH_ZLIB ON CACHE BOOL "" FORCE)
        set(FT_WITH_BZIP2 OFF CACHE BOOL "" FORCE)
        set(FT_WITH_PNG OFF CACHE BOOL "" FORCE)
        set(FT_WITH_HARFBUZZ OFF CACHE BOOL "" FORCE)
        set(FT_WITH_BROTLI OFF CACHE BOOL "" FORCE)
        foreach(ft PNG BZIP2 HARFBUZZ BROTLI)
            set(FT_DISABLE_${ft} ON CACHE BOOL "" FORCE)
        endforeach()
        FetchContent_MakeAvailable(freetype)
        set(SUIKA_FREETYPE_TARGET freetype)
    endif()
endif()

# --- Core Libraries ---
if(NOT EMSCRIPTEN)
    add_library(GLAD STATIC src/glad.c)
    target_include_directories(GLAD PRIVATE includes)
endif()

# --- Executable ---
file(GLOB_RECURSE SOURCES 
    "src/4d_game/*.cpp" 
    "src/4d_game/*.h" 
    "src/4d_game/*.hpp"
    "src/4d_game/*.vs" 
    "src/4d_game/*.fs"
)
add_executable(4d_game ${SOURCES})

target_include_directories(4d_game PRIVATE 
    src/platform
    includes
    ${CMAKE_BINARY_DIR}/configuration
)

# Configuration header
configure_file(configuration/root_directory.h.in configuration/root_directory.h)

# Link Libraries
target_link_libraries(4d_game PRIVATE
    glm::glm
)

if(EMSCRIPTEN)
    # Browser build (make web): the same code as desktop, with Emscripten's
    # ports of GLFW, SDL2_mixer and FreeType. WebGL2 is GLES 3.0.
    set(SUIKA_WEB_PORTS "-sUSE_SDL=2" "-sUSE_SDL_MIXER=2" "-sSDL2_MIXER_FORMATS=[\"ogg\"]" "-sUSE_FREETYPE=1")
    target_compile_options(4d_game PRIVATE ${SUIKA_WEB_PORTS})
    target_link_options(4d_game PRIVATE
        ${SUIKA_WEB_PORTS}
        "-sUSE_GLFW=3"
        "-sMIN_WEBGL_VERSION=2"
        "-sMAX_WEBGL_VERSION=2"
        "-sALLOW_MEMORY_GROWTH=1"
        "-sINITIAL_MEMORY=128MB"
        "-sENVIRONMENT=web"
        "-lidbfs.js"
        "--preload-file" "${CMAKE_SOURCE_DIR}/resources@resources"
        "--shell-file" "${CMAKE_SOURCE_DIR}/web_template.html"
    )
    set_target_properties(4d_game PROPERTIES
        OUTPUT_NAME "index"
        SUFFIX ".html"
        LINK_DEPENDS "${CMAKE_SOURCE_DIR}/web_template.html"
    )
else()
    target_link_libraries(4d_game PRIVATE
        GLAD
        ${SUIKA_GLFW_TARGET}
        ${SUIKA_SDL2_TARGET}
        ${SUIKA_SDL2_MIXER_TARGET}
        ${SUIKA_FREETYPE_TARGET}
    )
endif()

if(EMSCRIPTEN)
    # Browser build is configured entirely by the Emscripten link options above.
elseif(WIN32)
    target_link_libraries(4d_game PRIVATE opengl32)
    target_compile_definitions(4d_game PRIVATE _CRT_SECURE_NO_WARNINGS)
elseif(APPLE)
    target_link_libraries(4d_game PRIVATE
        "-framework Cocoa"
        "-framework IOKit"
        "-framework CoreVideo"
        "-framework CoreAudio"
        "-framework AudioToolbox"
        "-framework AudioUnit"
        "-framework CoreMIDI"
        "-framework OpenGL"
        "iconv"
    )
    set_target_properties(4d_game PROPERTIES 
        MACOSX_BUNDLE TRUE
        MACOSX_BUNDLE_INFO_PLIST "${CMAKE_CURRENT_SOURCE_DIR}/Info.plist"
        MACOSX_BUNDLE_RESOURCES "${CMAKE_SOURCE_DIR}/resources"
    )
endif()

# Installation: only the game goes in the release zip (component "game"),
# not the headers and libraries the fetched dependencies install. The game
# finds resources/ next to the executable, or inside the macOS bundle.
install(TARGETS 4d_game
    BUNDLE DESTINATION . COMPONENT game
    RUNTIME DESTINATION . COMPONENT game
)
if(APPLE)
    install(DIRECTORY resources/ DESTINATION 4d_game.app/Contents/Resources/resources COMPONENT game)
else()
    install(DIRECTORY resources/ DESTINATION resources COMPONENT game)
endif()
if(WIN32)
    # Ship the MSVC runtime so the game starts without the VC++ redistributable.
    set(CMAKE_INSTALL_SYSTEM_RUNTIME_DESTINATION .)
    set(CMAKE_INSTALL_SYSTEM_RUNTIME_COMPONENT game)
    include(InstallRequiredSystemLibraries)
endif()

if(NOT EMSCRIPTEN)
    add_custom_target(check-gameplay
        COMMAND "${CMAKE_COMMAND}" "-DGAME=$<TARGET_FILE:4d_game>" -P "${CMAKE_SOURCE_DIR}/cmake/playtest.cmake"
        DEPENDS 4d_game VERBATIM)
endif()

# Packaging: 4D-Suika-<version>-windows.zip / -macos.zip
if(WIN32 OR APPLE)
    set(CPACK_GENERATOR "ZIP")
    set(CPACK_ARCHIVE_COMPONENT_INSTALL ON)
    set(CPACK_COMPONENTS_ALL game)
    if(WIN32)
        set(CPACK_ARCHIVE_GAME_FILE_NAME "4D-Suika-${PROJECT_VERSION}-windows")
    else()
        set(CPACK_ARCHIVE_GAME_FILE_NAME "4D-Suika-${PROJECT_VERSION}-macos")
    endif()
    # Smoke test the zip as a player gets it, right after cpack makes it: a
    # 120 s scripted playtest from the unpacked copy, ignoring the source tree.
    # The simulation runs without a display on both platforms.
    if(DEFINED ENV{GITHUB_ACTIONS})
        set(SUIKA_SMOKE_DEFAULT ON)
    else()
        set(SUIKA_SMOKE_DEFAULT OFF)
    endif()
    option(SUIKA_SMOKE "Smoke test the release zip after packaging" ${SUIKA_SMOKE_DEFAULT})
    if(SUIKA_SMOKE)
        set(CPACK_SUIKA_PORTABLE "${SUIKA_PORTABLE}")
        set(CPACK_SUIKA_RESOURCES "${CMAKE_SOURCE_DIR}/resources")
        if(APPLE OR NOT DEFINED ENV{GITHUB_ACTIONS})
            set(CPACK_SUIKA_RENDER ON)
        endif()
        set(CPACK_POST_BUILD_SCRIPTS "${CMAKE_SOURCE_DIR}/cmake/smoke-zip.cmake")
    endif()
endif()
include(CPack)
