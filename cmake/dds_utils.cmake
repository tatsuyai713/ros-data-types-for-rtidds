set(RTIDDS_PREPARE_IDL_SCRIPT
    "${CMAKE_CURRENT_LIST_DIR}/../scripts/prepare_rtidds_idl.py")

macro(COMPILE_IDL _idl_file)
    get_filename_component(_idl "${_idl_file}" NAME_WE)
    get_filename_component(_idl_dir "${_idl_file}" DIRECTORY)
    get_filename_component(_pkg_dir "${_idl_dir}" DIRECTORY)
    get_filename_component(_source_root "${_pkg_dir}" DIRECTORY)
    get_filename_component(_kind "${_idl_dir}" NAME)
    get_filename_component(_pkg "${_pkg_dir}" NAME)
    set(_workingdir "${CMAKE_CURRENT_BINARY_DIR}/${_pkg}/${_kind}")
    file(MAKE_DIRECTORY "${_workingdir}")
    # Keep generator inputs outside each package's installed generated tree.
    set(_prepared_idl
        "${CMAKE_BINARY_DIR}/rtidds_prepared/${_pkg}/${_kind}/${_idl}.idl")
    execute_process(
      COMMAND "${Python3_EXECUTABLE}"
          "${RTIDDS_PREPARE_IDL_SCRIPT}"
          "${_idl_file}"
          "${_prepared_idl}"
          --include "${_source_root}"
          --include "${_pkg_dir}"
          --include "${_idl_dir}"
      RESULT_VARIABLE _prepare_result
      COMMAND_ECHO STDOUT)
    if(NOT _prepare_result EQUAL 0)
        message(FATAL_ERROR "Failed to prepare ${_idl_file} for rtiddsgen")
    endif()
    if(EXISTS "${_workingdir}/${_idl}.cxx" AND
       EXISTS "${_workingdir}/${_idl}Plugin.cxx" AND
       NOT "${_prepared_idl}" IS_NEWER_THAN "${_workingdir}/${_idl}.cxx")
        message(STATUS "Using cached RTI DDS generated type ${_pkg}/${_kind}/${_idl}")
        set(_rtiddsgen_result 0)
    else()
      execute_process(
        COMMAND "${RTIDDSGEN_EXECUTABLE}"
            -language C++11
            -unboundedSupport
            -create typefiles
            -replace
            -I "${_source_root}"
            -I "${_pkg_dir}"
            -I "${_idl_dir}"
            -d "${_workingdir}"
            "${_prepared_idl}"
        RESULT_VARIABLE _rtiddsgen_result
        COMMAND_ECHO STDOUT)
    endif()
    if(NOT _rtiddsgen_result EQUAL 0)
        message(FATAL_ERROR "rtiddsgen failed for ${_idl_file}")
    endif()
endmacro()

macro(COMPILE_IDL_FILES)
    foreach(idl ${ARGN})
        COMPILE_IDL("${idl}")
    endforeach()
endmacro()

function(FILTER_FASTDDS_GENERATED_SOURCES output_var)
    set(valid_generated_sources)
    foreach(idl_file IN LISTS ARGN)
        get_filename_component(idl_dir "${idl_file}" DIRECTORY)
        get_filename_component(idl_name "${idl_file}" NAME_WE)
        file(RELATIVE_PATH idl_rel_dir "${CMAKE_CURRENT_SOURCE_DIR}" "${idl_dir}")
        list(APPEND valid_generated_sources
            "${CMAKE_CURRENT_BINARY_DIR}/${PROJECT_NAME}/${idl_rel_dir}/${idl_name}.cxx"
            "${CMAKE_CURRENT_BINARY_DIR}/${PROJECT_NAME}/${idl_rel_dir}/${idl_name}Plugin.cxx")
    endforeach()

    set(filtered_sources)
    foreach(generated_file IN LISTS ${output_var})
        if(generated_file MATCHES "\\.cxx$")
            list(FIND valid_generated_sources "${generated_file}" valid_index)
            if(valid_index EQUAL -1)
                continue()
            endif()
        endif()
        list(APPEND filtered_sources "${generated_file}")
    endforeach()
    set(${output_var} "${filtered_sources}" PARENT_SCOPE)
endfunction()
