# Shared by make test and the unpacked release. Try rendering on macOS,
# then require a full CPU run if the hosted runner cannot open a window.
set(modes cpu)
if(FRAMES)
    set(modes render cpu)
endif()
foreach(mode IN LISTS modes)
    set(args)
    if(mode STREQUAL "render")
        list(APPEND args --playtest-render "${FRAMES}")
    endif()
    execute_process(
        COMMAND "${CMAKE_COMMAND}" -E env --unset=LOGL_ROOT_PATH SUIKA_SHIPPED=1
                "${GAME}" --headless --mute --playtest-seconds 120 --size 640x360 ${args}
        RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err TIMEOUT 900)
    message(STATUS "${mode} playtest: exit ${rc}\n${out}${err}")
    string(STRIP "${err}" err)
    if(mode STREQUAL "render" AND CMAKE_HOST_APPLE AND DEFINED ENV{GITHUB_ACTIONS} AND rc STREQUAL "255"
       AND out STREQUAL "" AND err STREQUAL "Failed to create GLFW window")
        message(WARNING "No OpenGL window on macOS runner. Rendering unavailable, running gameplay without a display.")
        continue()
    endif()
    if(NOT rc STREQUAL "0" OR "${out}${err}" MATCHES "ERROR"
       OR NOT out MATCHES "scripted playtest 120[.]0s: frames 7200, attempts 160, hit [0-9]+, placed [1-9][0-9]*, .*merges [1-9][0-9]*,")
        message(FATAL_ERROR "Failed scripted gameplay check for ${GAME}")
    endif()
    if(mode STREQUAL "render")
        if(NOT out MATCHES "playtest render 640x360: 720 frames,")
            message(FATAL_ERROR "Incomplete render")
        endif()
        foreach(t 0000 0030 0060 0090)
            if(NOT EXISTS "${FRAMES}/t${t}.png")
                message(FATAL_ERROR "Missing rendered frame t${t}.png")
            endif()
        endforeach()
    endif()
    break()
endforeach()
