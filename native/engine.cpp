#include "engine.h"

#include <string>
#include <unordered_set>
#include <cctype>

namespace {

    bool is_word_character(unsigned char c) {
        return (
            (c >= 'a' && c <= 'z') ||
            (c >= 'A' && c <= 'Z') ||
            (c >= '0' && c <= '9') ||
            c == '+' ||
            c == '#'
        );
    }

    std::unordered_set<std::string> extract_words(
        const char* text,
        std::size_t length
    ) {
        std::unordered_set<std::string> words;

        if (!text) return words;

        std::string current;

        for (std::size_t i = 0; i < length; ++i) {
            unsigned char c =
                static_cast<unsigned char>(text[i]);

            if (is_word_character(c)) {
                current.push_back(
                    static_cast<char>(std::tolower(c))
                );
            }
            else if (!current.empty()) {
                words.insert(current);
                current.clear();
            }
        }

        if (!current.empty()) {
            words.insert(current);
        }

        return words;
    }

}

extern "C" {

    double wipm_score_document(
        const char* query,
        std::size_t query_length,
        const char* document,
        std::size_t document_length
    ) {
        if (!query || !document) return -1.0;

        try {
            auto query_words =
                extract_words(query, query_length);

            auto document_words =
                extract_words(document, document_length);

            if (query_words.empty()) return 0.0;

            std::size_t matches = 0;

            for (const auto& word : query_words) {
                if (document_words.count(word)) {
                    ++matches;
                }
            }

            return static_cast<double>(matches) /
                   static_cast<double>(query_words.size());
        }
        catch (...) {
            return -1.0;
        }
    }

    int wipm_engine_version() {
        return 2;
    }

}