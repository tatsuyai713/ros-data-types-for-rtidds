add_subdirectory(builtin_interfaces)
add_subdirectory(rosgraph_msgs)
add_subdirectory(unique_identifier_msgs)
add_subdirectory(std_msgs)
add_subdirectory(std_srvs)
add_subdirectory(diagnostic_msgs)
add_subdirectory(action_msgs)
add_subdirectory(example_interfaces)
add_subdirectory(fixedsized_msgs)
add_subdirectory(geometry_msgs)
add_subdirectory(trajectory_msgs)
add_subdirectory(gazebo_msgs)
add_subdirectory(lifecycle_msgs)
add_subdirectory(nav_msgs)
add_subdirectory(sensor_msgs)
add_subdirectory(pendulum_msgs)
add_subdirectory(shape_msgs)
add_subdirectory(stereo_msgs)
add_subdirectory(test_msgs)
add_subdirectory(tf2_msgs)
add_subdirectory(visualization_msgs)
add_subdirectory(rcl_interfaces)

install(FILES
    ${CMAKE_CURRENT_SOURCE_DIR}/../scripts/update_headers.sh
    ${CMAKE_CURRENT_SOURCE_DIR}/../scripts/expose_idl_members.py
    ${CMAKE_CURRENT_SOURCE_DIR}/../scripts/patch_rtidds.py
    DESTINATION bin/)
install(DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/rosidl_runtime_cpp DESTINATION include/)
