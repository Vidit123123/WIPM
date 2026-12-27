import time

from knowledge_base import KnowledgeBase

RUNS = 30

TEST_QUESTIONS = [
    "photosynthesis plants",
    "gravity",
    "black hole",
    "python programming",
    "machine learning",
    "water",
    "science",
    "computer"
]


def python_search(kb, rows, question):
    query_words = kb.words(question)

    best = None
    best_score = 0.0

    for row in rows:
        document = (
            str(row[1] or "")
            + " "
            + str(row[2] or "")[:4000]
        )

        document_words = kb.words(document)

        score = (
            len(query_words & document_words)
            / max(1, len(query_words))
        )

        if score > best_score:
            best_score = score
            best = row

    return best, best_score


def cpp_search(kb, rows, question):
    best = None
    best_score = 0.0

    for row in rows:
        document = (
            str(row[1] or "")
            + " "
            + str(row[2] or "")[:4000]
        )

        score = kb.native.score(question, document)

        if score > best_score:
            best_score = score
            best = row

    return best, best_score


def benchmark(function, kb, rows, question):
    # Warm-up
    function(kb, rows, question)

    start = time.perf_counter()

    for _ in range(RUNS):
        function(kb, rows, question)

    elapsed = time.perf_counter() - start

    return elapsed / RUNS


def main():
    kb = KnowledgeBase()

    try:
        print("=" * 55)
        print("WIPM NATIVE ENGINE BENCHMARK")
        print("=" * 55)

        print("Native available:", kb.native.available)
        print("Native version:", kb.native.version())

        if not kb.native.available:
            print("ERROR:", kb.native.error)
            return

        rows = kb.connection.execute(
            """
            SELECT id, title, body, source, url
            FROM documents
            """
        ).fetchall()

        print("Documents:", len(rows))
        print("Runs per question:", RUNS)

        if not rows:
            print("No documents found. Add knowledge first.")
            return

        python_total = 0.0
        cpp_total = 0.0

        for question in TEST_QUESTIONS:

            python_result, python_score = python_search(
                kb, rows, question
            )

            cpp_result, cpp_score = cpp_search(
                kb, rows, question
            )

            python_time = benchmark(
                python_search, kb, rows, question
            )

            cpp_time = benchmark(
                cpp_search, kb, rows, question
            )

            python_total += python_time
            cpp_total += cpp_time

            same_result = (
                python_result is not None
                and cpp_result is not None
                and python_result[0] == cpp_result[0]
            )

            speedup = (
                python_time / cpp_time
                if cpp_time > 0 else 0
            )

            print("\nQuestion:", question)
            print("Python:", round(python_time * 1000, 4), "ms")
            print("C++:", round(cpp_time * 1000, 4), "ms")
            print("Speedup:", round(speedup, 2), "x")
            print("Same best document:", same_result)
            print("Python score:", round(python_score, 4))
            print("C++ score:", round(cpp_score, 4))

        print("\n" + "=" * 55)
        print("FINAL RESULTS")
        print("=" * 55)

        print(
            "Python average:",
            round(python_total / len(TEST_QUESTIONS) * 1000, 4),
            "ms"
        )

        print(
            "C++ average:",
            round(cpp_total / len(TEST_QUESTIONS) * 1000, 4),
            "ms"
        )

        if cpp_total > 0:
            print(
                "Overall speedup:",
                round(python_total / cpp_total, 2),
                "x"
            )

    finally:
        kb.close()


if __name__ == "__main__":
    main()