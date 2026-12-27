import os
import sqlite3
import threading

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_FILE = os.path.join(BASE_DIR, "wipm_v87.db")


class Database:

    def __init__(self):
        self.lock = threading.RLock()

        self.connection = sqlite3.connect(
            DATABASE_FILE,
            check_same_thread=False
        )

        self.connection.execute("PRAGMA foreign_keys = ON")

        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT 'New chat',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Safely migrate the existing messages table.
        columns = {
            row[1]
            for row in self.connection.execute(
                "PRAGMA table_info(messages)"
            ).fetchall()
        }

        if "conversation_id" not in columns:
            self.connection.execute("""
                ALTER TABLE messages
                ADD COLUMN conversation_id INTEGER
            """)

        # Preserve old messages by moving them into one
        # automatically created legacy conversation.
        old_messages = self.connection.execute("""
            SELECT COUNT(*)
            FROM messages
            WHERE conversation_id IS NULL
        """).fetchone()[0]

        if old_messages:
            cursor = self.connection.execute("""
                INSERT INTO conversations (title)
                VALUES ('Previous conversations')
            """)

            legacy_id = cursor.lastrowid

            self.connection.execute("""
                UPDATE messages
                SET conversation_id = ?
                WHERE conversation_id IS NULL
            """, (legacy_id,))

        self.connection.commit()

        self.active_conversation_id = None

        conversations = self.list_conversations()

        if conversations:
            self.active_conversation_id = conversations[0][0]
        else:
            self.active_conversation_id = self.create_conversation()

    # --------------------------------------------------------
    # CONVERSATIONS
    # --------------------------------------------------------

    def create_conversation(self, title="New chat"):

        with self.lock:
            cursor = self.connection.execute("""
                INSERT INTO conversations (title)
                VALUES (?)
            """, (title,))

            conversation_id = cursor.lastrowid
            self.connection.commit()

            self.active_conversation_id = conversation_id

            return conversation_id

    def list_conversations(self):

        with self.lock:
            return self.connection.execute("""
                SELECT id, title, updated_at
                FROM conversations
                ORDER BY updated_at DESC, id DESC
            """).fetchall()

    def set_active_conversation(self, conversation_id):

        with self.lock:
            row = self.connection.execute("""
                SELECT id
                FROM conversations
                WHERE id = ?
            """, (conversation_id,)).fetchone()

            if not row:
                return False

            self.active_conversation_id = conversation_id
            return True

    def get_conversation_title(self, conversation_id):

        with self.lock:
            row = self.connection.execute("""
                SELECT title
                FROM conversations
                WHERE id = ?
            """, (conversation_id,)).fetchone()

        return row[0] if row else None

    def rename_conversation(self, conversation_id, title):

        title = title.strip()

        if not title:
            return False

        with self.lock:
            self.connection.execute("""
                UPDATE conversations
                SET title = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (title, conversation_id))

            self.connection.commit()

        return True

    def delete_conversation(self, conversation_id):

        with self.lock:
            self.connection.execute("""
                DELETE FROM messages
                WHERE conversation_id = ?
            """, (conversation_id,))

            self.connection.execute("""
                DELETE FROM conversations
                WHERE id = ?
            """, (conversation_id,))

            self.connection.commit()

            if self.active_conversation_id == conversation_id:
                self.active_conversation_id = None

            remaining = self.connection.execute("""
                SELECT id
                FROM conversations
                ORDER BY updated_at DESC, id DESC
                LIMIT 1
            """).fetchone()

            if remaining:
                if self.active_conversation_id is None:
                    self.active_conversation_id = remaining[0]
            else:
                self.active_conversation_id = self.create_conversation()

    # --------------------------------------------------------
    # MESSAGES
    # --------------------------------------------------------

    def save_message(
        self,
        role,
        content,
        conversation_id=None
    ):

        content = str(content)

        with self.lock:

            if conversation_id is None:
                conversation_id = self.active_conversation_id

            if conversation_id is None:
                conversation_id = self.create_conversation()

            self.connection.execute("""
                INSERT INTO messages
                (role, content, conversation_id)
                VALUES (?, ?, ?)
            """, (
                role,
                content,
                conversation_id
            ))

            # Give a new conversation a title based on its
            # first user message.
            if role == "user":
                row = self.connection.execute("""
                    SELECT title
                    FROM conversations
                    WHERE id = ?
                """, (conversation_id,)).fetchone()

                if row and row[0] == "New chat":

                    title = content.strip().replace("\n", " ")

                    if len(title) > 38:
                        title = title[:35] + "..."

                    self.connection.execute("""
                        UPDATE conversations
                        SET title = ?
                        WHERE id = ?
                    """, (title or "New chat", conversation_id))

            self.connection.execute("""
                UPDATE conversations
                SET updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (conversation_id,))

            self.connection.commit()

    def edit_last_user_message(self, old_content, new_content, conversation_id=None):
        """Edit the latest matching user message and remove its later replies."""
        with self.lock:
            if conversation_id is None:
                conversation_id = self.active_conversation_id

            row = self.connection.execute("""
                SELECT id
                FROM messages
                WHERE conversation_id = ? AND role = 'user' AND content = ?
                ORDER BY id DESC
                LIMIT 1
            """, (conversation_id, old_content)).fetchone()

            if not row:
                return False

            message_id = row[0]
            self.connection.execute("""
                DELETE FROM messages
                WHERE conversation_id = ? AND id > ?
            """, (conversation_id, message_id))
            self.connection.execute("""
                UPDATE messages
                SET content = ?
                WHERE id = ?
            """, (str(new_content), message_id))

            title = str(new_content).strip().replace("\n", " ")
            if len(title) > 38:
                title = title[:35] + "..."
            # Only the first message names the chat.
            first = self.connection.execute(
                "SELECT MIN(id) FROM messages WHERE conversation_id = ?",
                (conversation_id,)).fetchone()[0]
            self.connection.execute("""
                UPDATE conversations
                SET title = CASE WHEN ? THEN ? ELSE title END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (message_id == first, title or "New chat", conversation_id))
            self.connection.commit()
            return True

    def get_messages(self, conversation_id):

        with self.lock:
            return self.connection.execute("""
                SELECT role, content, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY id ASC
            """, (conversation_id,)).fetchall()

    def recent_messages(self, limit=10, conversation_id=None):

        with self.lock:

            if conversation_id is None:
                conversation_id = self.active_conversation_id

            rows = self.connection.execute("""
                SELECT role, content
                FROM messages
                WHERE conversation_id = ?
                ORDER BY id DESC
                LIMIT ?
            """, (
                conversation_id,
                limit
            )).fetchall()

        return list(reversed(rows))

    # --------------------------------------------------------
    # MEMORIES
    # --------------------------------------------------------

    def remember(self, content):

        content = content.strip()

        if not content:
            return

        with self.lock:
            self.connection.execute("""
                INSERT INTO memories (content)
                VALUES (?)
            """, (content,))

            self.connection.commit()

    def get_memories(self, limit=30):

        with self.lock:
            rows = self.connection.execute("""
                SELECT content
                FROM memories
                ORDER BY id DESC
                LIMIT ?
            """, (limit,)).fetchall()

        return [row[0] for row in rows]

    def forget_memories(self):

        with self.lock:
            self.connection.execute(
                "DELETE FROM memories"
            )

            self.connection.commit()

    # --------------------------------------------------------
    # CLOSE
    # --------------------------------------------------------

    def close(self):

        with self.lock:
            self.connection.close()