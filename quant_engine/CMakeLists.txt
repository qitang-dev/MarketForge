cmake_minimum_required(VERSION 3.16)

project(QuantLab
    VERSION 2.0
    LANGUAGES CXX
)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

set(SOURCES
    src/main.cpp
    src/strategy/moving_average_strategy.cpp
    src/execution/full_position_sizer.cpp
    src/execution/order_manager.cpp
    src/execution/execution_engine.cpp
    src/execution/execution_model.cpp
    src/execution/order_validator.cpp
    src/indicator/moving_average.cpp
    src/data/data_loader.cpp
    src/data/data_utils.cpp
    src/backtest/backtester.cpp
    src/data/market_data.cpp
    src/performance/performance_analyzer.cpp
    src/strategy/bollinger_strategy.cpp
    src/indicator/volatility.cpp
    src/strategy/rsi_strategy.cpp
    src/indicator/rsi.cpp
    src/backtest/run_backtest.cpp
    src/backtest/analyze_parameter_sensitivity.cpp
)

add_executable(
    quantlab
    ${SOURCES}
)

target_include_directories(
    quantlab
    PRIVATE
    ${PROJECT_SOURCE_DIR}/include
)

if (CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(
        quantlab
        PRIVATE
        -Wall
        -Wextra
        -Wpedantic
    )
endif()
