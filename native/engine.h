#pragma once

#include <cstddef>

#ifdef _WIN32
    #define WIPM_API __declspec(dllexport)
#else
    #define WIPM_API
#endif

extern "C" {

    WIPM_API double wipm_score_document(
        const char* query,
        std::size_t query_length,
        const char* document,
        std::size_t document_length
    );

    WIPM_API int wipm_engine_version();

}