from knowledge_base import KnowledgeBase

kb = KnowledgeBase()

print("Native engine:", kb.native.available)

if kb.native.available:
    print(
        "Engine version:",
        kb.native.engine.wipm_engine_version()
    )

tests = [
    (
        "What is photosynthesis?",
        ("Photosynthesis is the process by which green plants "
        "convert sunlight into chemical energy.")
    ),
    (
        "Explain gravity",
        "Gravity is the force of attraction between objects."
    ),
    (
        "Python programming",
        ("Python is a programming language used for software "
        "development and automation.")
    )
]

for question, document in tests:
    native_score = kb.native.score(question, document)

    python_words = kb.words(question)
    document_words = kb.words(document)

    python_score = (
        len(python_words & document_words)
        / max(1, len(python_words))
    )

    print("\nQuestion:", question)
    print("Python score:", python_score)
    print("C++ score:", native_score)
    print(
        "Match:",
        abs(python_score - native_score) < 1e-9
    )

kb.close()