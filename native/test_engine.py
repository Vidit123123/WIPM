import ctypes
from pathlib import Path

dll_path = Path(__file__).with_name("wipm_native.dll")

engine = ctypes.CDLL(str(dll_path))

engine.wipm_engine_version.restype = ctypes.c_int

engine.wipm_score_document.argtypes = [
    ctypes.c_char_p,
    ctypes.c_size_t,
    ctypes.c_char_p,
    ctypes.c_size_t,
]
engine.wipm_score_document.restype = ctypes.c_double

engine.wipm_count_words.argtypes = [
    ctypes.c_char_p,
    ctypes.c_size_t,
]
engine.wipm_count_words.restype = ctypes.c_size_t


def score_document(query, document):
    query_bytes = query.encode("utf-8")
    document_bytes = document.encode("utf-8")

    return engine.wipm_score_document(
        query_bytes,
        len(query_bytes),
        document_bytes,
        len(document_bytes),
    )


def count_words(text):
    data = text.encode("utf-8")
    return engine.wipm_count_words(data, len(data))


query = "What is photosynthesis?"

documents = [
    "Photosynthesis is the process by which green plants convert light energy into chemical energy.",
    "Gravity is the force of attraction between objects.",
    "Plants use sunlight, carbon dioxide and water during photosynthesis.",
]

print("WIPM Native Engine:", engine.wipm_engine_version())

for document in documents:
    score = score_document(query, document)
    print(f"\nScore: {score:.3f}")
    print(document)

print("\nUnique words:", count_words(
    "Python python C++ programming programming"
))