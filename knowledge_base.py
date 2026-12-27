import ctypes
import os
import re
import sqlite3
import threading

# ============================================================
# PATHS
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

KNOWLEDGE_FILE = os.path.join(
    BASE_DIR,
    "knowledge_v87.db"
)

if os.name == "nt":
    NATIVE_LIBRARY = os.path.join(BASE_DIR, "native", "wipm_native.dll")
elif os.name == "posix" and hasattr(os, "uname") and os.uname().sysname == "Darwin":
    NATIVE_LIBRARY = os.path.join(BASE_DIR, "native", "libwipm_native.dylib")
else:
    NATIVE_LIBRARY = os.path.join(BASE_DIR, "native", "libwipm_native.so")

MINGW_RUNTIME = r"C:\msys64\ucrt64\bin"


# ============================================================
# NATIVE C++ ENGINE
# ============================================================

class NativeEngine:

    def __init__(self):

        self.available = False
        self.error = None
        self.lib = None
        self._dll_directory = None

        try:

            if not os.path.exists(NATIVE_LIBRARY):
                raise FileNotFoundError(
                    "Native DLL not found: " + NATIVE_LIBRARY
                )

            # Allow Windows to find libwinpthread-1.dll.
            if os.name == 'nt' and os.path.isdir(MINGW_RUNTIME):

                self._dll_directory = os.add_dll_directory(
                    MINGW_RUNTIME
                )

            # Load our compiled C++ library.
            self.lib = ctypes.CDLL(
                os.path.abspath(NATIVE_LIBRARY)
            )

            # Configure C++ scoring function.
            self.lib.wipm_score_document.argtypes = [
                ctypes.c_char_p,
                ctypes.c_size_t,
                ctypes.c_char_p,
                ctypes.c_size_t
            ]

            self.lib.wipm_score_document.restype = (
                ctypes.c_double
            )

            # Configure engine version function.
            self.lib.wipm_engine_version.argtypes = []

            self.lib.wipm_engine_version.restype = (
                ctypes.c_int
            )

            self.available = True

        except Exception as error:

            self.error = str(error)
            self.lib = None
            self.available = False

    def version(self):

        if not self.available:
            return None

        return self.lib.wipm_engine_version()

    def score(self, query, document):

        if not self.available:
            return None

        query_bytes = query.encode("utf-8")
        document_bytes = document.encode("utf-8")

        return self.lib.wipm_score_document(
            query_bytes,
            len(query_bytes),
            document_bytes,
            len(document_bytes)
        )


# ============================================================
# KNOWLEDGE BASE
# ============================================================

class KnowledgeBase:

    def __init__(self):

        self.lock = threading.RLock()

        # Initialize native C++ engine.
        self.native = NativeEngine()

        # Connect to existing knowledge database.
        self.connection = sqlite3.connect(
            KNOWLEDGE_FILE,
            check_same_thread=False
        )

        # Create table if it does not exist.
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                title TEXT,

                body TEXT,

                source TEXT,

                url TEXT,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

            )
        """)

        self.connection.commit()

    # ========================================================
    # TOKENIZATION
    # ========================================================

    def words(self, text):

        return set(
            re.findall(
                r"[a-zA-Z0-9+#]+",
                text.lower()
            )
        )

    # ========================================================
    # ADD DOCUMENT
    # ========================================================

    def add_document(
        self,
        title,
        body,
        source="",
        url=""
    ):

        if not body or len(body.strip()) < 30:
            return False

        with self.lock:

            existing = self.connection.execute(
                """
                SELECT id
                FROM documents
                WHERE title = ? AND url = ?
                """,
                (title, url)
            ).fetchone()

            if existing:

                self.connection.execute(
                    """
                    UPDATE documents
                    SET body = ?, source = ?
                    WHERE id = ?
                    """,
                    (
                        body,
                        source,
                        existing[0]
                    )
                )

            else:

                self.connection.execute(
                    """
                    INSERT INTO documents
                    (title, body, source, url)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        title,
                        body,
                        source,
                        url
                    )
                )

            self.connection.commit()

        return True

    # ========================================================
    # SEARCH DOCUMENTS
    # ========================================================

    def search(
        self,
        question,
        threshold=0.12
    ):

        query_words = self.words(question)

        if not query_words:
            return None

        with self.lock:

            rows = self.connection.execute(
                """
                SELECT id, title, body, source, url
                FROM documents
                """
            ).fetchall()

        best = None
        best_score = 0.0

        # Prepare query once for the native engine.
        query_text = question

        for row in rows:

            title = str(row[1] or "")
            body = str(row[2] or "")

            document_text = (
                title + " " + body[:4000]
            )

            # ================================================
            # C++ SCORING
            # ================================================

            if self.native.available:

                score = self.native.score(
                    query_text,
                    document_text
                )

            else:

                score = None

            # ================================================
            # PYTHON FALLBACK
            # ================================================

            if score is None:

                document_words = self.words(
                    document_text
                )

                overlap = len(
                    query_words & document_words
                )

                score = (
                    overlap /
                    max(1, len(query_words))
                )

            # ================================================
            # BEST MATCH
            # ================================================

            if score > best_score:

                best_score = score
                best = row

        if best is None or best_score < threshold:
            return None

        return {

            "id": best[0],

            "title": best[1],

            "body": best[2],

            "source": best[3],

            "url": best[4],

            "score": best_score

        }

    # ========================================================
    # GENERATE KNOWLEDGE ANSWER
    # ========================================================

    def answer(self, question, result):

        if not result:
            return None

        return result["body"][:1600]

    # ========================================================
    # LIST SAVED DOCUMENTS
    # ========================================================

    def list_documents(self):

        with self.lock:

            return self.connection.execute(
                """
                SELECT id, title, source
                FROM documents
                ORDER BY id DESC
                """
            ).fetchall()

    # ========================================================
    # DELETE DOCUMENT
    # ========================================================

    def delete_document(self, document_id):

        with self.lock:

            self.connection.execute(
                """
                DELETE FROM documents
                WHERE id = ?
                """,
                (document_id,)
            )

            self.connection.commit()

    # ========================================================
    # SELF TEST
    # ========================================================

    def self_test(self):

        with self.lock:

            self.connection.execute(
                "SELECT 1"
            ).fetchone()

        return True

    # ========================================================
    # CLOSE DATABASE
    # ========================================================

    def close(self):

        with self.lock:

            self.connection.close()