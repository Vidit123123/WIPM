# ============================================================
# WIPM
# WEB RESEARCH ASSISTANT
# Multi-source research + Memory + Optional local Qwen assistant
# ============================================================

import os
import re
import traceback
import sys
from datetime import datetime
import operator

from brain import MAX_INPUT_CHARS, Brain, Intent, Status
from database import Database
import appbuilder
import assistant
import chitchat
import Code_writer
import coder
import documents
import followup
import localcoder
import officeholder
import reasoning_engine
import websearch
import writter
import writer_plugin

from topic_extractor import extract_topic

try:
    from research_engine import correct_question, research_question
    RESEARCH_AVAILABLE = True
except Exception as research_error:
    RESEARCH_AVAILABLE = False
    RESEARCH_ERROR = str(research_error)

try:
    from common_sense import answer as common_sense_answer
    COMMON_SENSE_AVAILABLE = True
except Exception as common_sense_error:
    COMMON_SENSE_AVAILABLE = False
    COMMON_SENSE_ERROR = str(common_sense_error)


APP_NAME = "WIPM"
VERSION = "9.2"

# ANSI colours are used only in interactive terminals; NO_COLOR is respected.
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    DIM = "\033[2m"


COLOR_ENABLED = (
    sys.stdout.isatty()
    and "NO_COLOR" not in os.environ
    and os.environ.get("TERM", "") != "dumb"
)


def paint(text, color):
    if not COLOR_ENABLED:
        return str(text)
    return f"{color}{text}{Colors.RESET}"


def print_response(message):
    print(f"\n{paint('WIPM:', Colors.BOLD + Colors.CYAN)} {message}\n")


SMALL_TALK = re.compile(
    r"^(hi|hello|hey|thanks|thank you|bye|goodbye|"
    r"good (morning|afternoon|evening|night)|how are you|"
    r"who are you|what is your name|what can you do)\b",
    re.IGNORECASE
)

# ============================================================
# STATE
# ============================================================

db = Database()

active_chat = db.active_conversation_id

# Web research is always enabled when the research engine is available.
web_enabled = True

# GUI progress callback; progress updates are transient and never saved to chat.
progress_callback = lambda text: None

# ============================================================
# WEB RESEARCH (optional)
# ============================================================

def split_questions(message):

    parts = re.split(r"(?<=[?!])\s*", message.strip())

    return [part.strip() for part in parts if part.strip()]


def resolve_followup(question, previous_topic):

    if not previous_topic:
        return question

    lower = question.lower().strip()

    if not re.search(r"\b(it|this|that|they|these|those)\b", lower):
        return question

    if re.search(r"\bin plants\b", lower):
        return f"What is {previous_topic} in plants?"

    if re.search(r"\bin animals\b", lower):
        return f"What is {previous_topic} in animals?"

    if re.search(r"\bin humans\b", lower):
        return f"What is {previous_topic} in humans?"

    return re.sub(
        r"\b(it|this|that|they|these|those)\b",
        previous_topic,
        question,
        count=1,
        flags=re.IGNORECASE
    )


def research_multiple(message, topic_hint=None):

    questions = split_questions(message)

    if not questions:
        return None

    answers = []
    previous_topic = topic_hint

    for index, original in enumerate(questions, start=1):

        question = correct_question(original)

        if previous_topic:
            question = resolve_followup(question, previous_topic)

        topic = topic_hint or extract_topic(question)

        print(f"\n[WIPM] Researching question {index}: {question}")
        print(f"[WIPM] Extracted topic: {topic}")

        result = research_question(question, topic=topic)

        if result:
            answers.append(
                f"ARTICLE: {result['title']}\n"
                f"SOURCE: {result.get('source', 'Wikipedia')}\n"
                f"{result['answer']}"
            )
        else:
            answers.append(
                "I couldn't find a sufficiently relevant article."
            )

        if topic:
            previous_topic = topic

    return "\n\n".join(answers)


# ============================================================
# RESPONSE ENGINE
# ============================================================

def get_response(message):
    named = re.search(r"my name is (\w+)", " ".join(db.get_memories()), re.I)
    friendly = chitchat.reply(message, named.group(1) if named else "")
    if friendly:
        return friendly


    # Handle greetings and simple social messages without web requests.
    small_talk = message.strip().casefold().strip(" .,!?:;")
    small_talk_responses = {
        "hi": "Hello! How can I help you?",
        "hello": "Hello! How can I help you?",
        "hey": "Hey! What would you like to explore?",
        "thanks": "You're welcome!",
        "thank you": "You're welcome!",
        "bye": "Goodbye!",
        "goodbye": "Goodbye!",
        "good morning": "Good morning! How can I help you?",
        "good afternoon": "Good afternoon! How can I help you?",
        "good evening": "Good evening! How can I help you?",
        "good night": "Good night!",
        "how are you": "I'm functioning and ready to help.",
        "who are you": "I'm WIPM, a personal AI assistant project.",
        "what is your name": "My name is WIPM.",
        "what can you do": "I can answer supported questions, use web research when enabled, and work with saved conversations and memories.",
    }
    if small_talk in small_talk_responses:
        return small_talk_responses[small_talk]

    # brain.py rejects very long input, so send that straight to the tools.
    if len(message) > MAX_INPUT_CHARS:
        return answer_with_tools(message)

    result = brain.think(message)

    if result.status is Status.ERROR:
        print("[WIPM]", result.answer)

    return result.answer


# ============================================================
# TOOLS CONNECTED TO THE BRAIN
# ============================================================

NO_ANSWER = "I could not find a reliable answer from available sources or the local assistant."


def web_answer(message, context_summary=""):
    """Search several free sites; use Ollama only for coding explanations."""
    summariser = None
    if localcoder.is_coding(message) and assistant.EXPLAIN.search(message):
        summariser = lambda source: assistant.ask_with_context(
            db, active_chat, message, source, context_summary
        )
    return websearch.answer(message, summariser)


def is_writing_request(message):
    return (
        writter.is_writing_request(message)
        or writer_plugin.is_writing_request(message)
    )


def write_request(message):
    """Research writing resources, then use Groq when configured or the independent writer."""
    if writer_plugin.groq_key():
        return writer_plugin.write(message)
    return writter.write(message)


def answer_with_tools(message):
    """Try local knowledge and documents, then web research and Qwen."""

    if Code_writer.WANTS.match(message):
        return Code_writer.write(message, progress=progress_callback)

    if re.match(r"^(?:please\s+)?(?:create|make|build)\b.*\b(?:app|application)\b",
                message.strip(), re.IGNORECASE):
        return appbuilder.USAGE

    previous = next(
        (content for role, content, *_ in reversed(db.get_messages(active_chat))
         if role == "assistant"), "")
    if localcoder.is_coding(message, previous):
        return localcoder.answer(message, previous)

    if is_writing_request(message):
        return write_request(message)

    # RCIE reasoning analysis with conversation context.
    ctx = reasoning_engine.ConversationContext.from_messages(
        db.recent_messages(10, active_chat)
    )
    analysis = reasoning_engine.analyze_query(message, context=ctx)
    context_summary = ctx.brief()

    if analysis.logic.contradictions:
        return (
            "I detected a contradiction in the statement:\n- "
            + "\n- ".join(analysis.logic.contradictions)
        )

    if analysis.math and analysis.math.solved:
        return analysis.math.answer

    is_code_topic = analysis.domain is reasoning_engine.Domain.PROGRAMMING

    # Questions about you are answered directly from saved notes (no Ollama call).
    if assistant.PERSONAL.search(message):
        memories = db.get_memories(limit=8)
        if memories:
            return "Here is what you asked me to remember:\n" + "\n".join(
                f"- {m}" for m in memories
            )

    # "Why is it important?" -> "Why is photosynthesis important?"
    message, topic, unclear = followup.resolve(
        message, db.get_messages(active_chat)
    )
    if unclear:
        return "What does 'it' refer to? Please name the topic."

    # "Who is the ... ?" needs a name, not the article about the job.
    message = officeholder.expand(message)
    holder = officeholder.answer(message) or officeholder.owner(message) if web_enabled else None
    if holder:
        return holder

    if (
        COMMON_SENSE_AVAILABLE
        and not SMALL_TALK.match(message.strip())
    ):
        common_sense_result = common_sense_answer(message)
        if common_sense_result:
            return common_sense_result

    # Your own documents are checked before the web.
    if not SMALL_TALK.match(message.strip()):
        try:
            document_answer = documents.search(message)
        except Exception as error:
            print("[WIPM] Document search failed:", error)
            document_answer = None
        if document_answer:
            return document_answer

    use_web = (
        web_enabled
        and RESEARCH_AVAILABLE
        and not SMALL_TALK.match(message.strip())
    )

    if use_web:

        found = web_answer(message, context_summary)
        if found:
            return found

        result = research_multiple(message, topic)

        if result == "I couldn't find a sufficiently relevant article.":
            # A small model invents names and facts, so never let it guess "who".
            if re.match(r"\s*(who|when|where)\b", message, re.IGNORECASE):
                return "I couldn't find a reliable source for that, so I won't guess."
            if is_code_topic:
                return assistant.ask_with_context(
                    db, active_chat, message, reasoning_summary=context_summary) or NO_ANSWER
            return NO_ANSWER

        if result:
            if is_code_topic and assistant.EXPLAIN.search(message):
                return assistant.ask_with_context(
                    db, active_chat, message, result, context_summary) or result
            return result

        print("[WIPM] Research found nothing.")

    if is_code_topic:
        return assistant.ask_with_context(
            db, active_chat, message, reasoning_summary=context_summary) or NO_ANSWER
    return NO_ANSWER


# ============================================================
# COMMANDS
# ============================================================

HELP_TEXT = """
WIPM COMMANDS
------------------------------------------------
/help            Show this list
/calc a c b      Calculate a c b (example: /calc 12 + 5)
/time            Show the current local date and time
/version         Show WIPM version
/status          Show web research and local assistant status
/web             Show web research status (always ON)
/remember text   Save a memory
/memory          Show saved memories
/forget          Clear saved memories
/learn file      Learn a .txt or .md file
/docs            List learned documents
/unlearn name    Remove a learned document
/app name: a, b  Build a desktop app that stores records
/run task        Code (add --test f(2) == 4 or --output text)
/review file.py  Static code analysis on a local Python file
/solve examples  Write a function, e.g. /solve 1 -> 2, 3 -> 6
/write prompt    Write an essay, passage, or application (no AI API)
/new             Start a new conversation
/chats           List conversations
/history         Show the current conversation
/exit            Exit WIPM
------------------------------------------------
"""


def command_status():
    lines = [
        "Web research: " + ("available" if RESEARCH_AVAILABLE else "unavailable"),
    ]
    try:
        import model_manager
        lines.append("Ollama: " + ("available" if model_manager.ollama_available() else "not running"))
        lines.append("Local model: " + model_manager.selected_model())
    except Exception:
        lines.append("Local model manager: unavailable")
    return "\n".join(lines)


def command_memory():

    memories = db.get_memories()

    if not memories:
        return "I don't have any saved memories yet."

    return "My saved memories:\n" + "\n".join(
        f"{i}. {m}" for i, m in enumerate(memories, start=1)
    )


def command_new():

    global active_chat

    active_chat = db.create_conversation("New chat")
    db.set_active_conversation(active_chat)

    return "Started a new conversation."


def command_chats():

    conversations = db.list_conversations()

    if not conversations:
        return "No conversations found."

    return "Your conversations:\n" + "\n".join(
        f"{c[0]}: {c[1]}" for c in conversations
    )


def command_open(argument):
    global active_chat
    try:
        conversation_id = int(argument)
    except (TypeError, ValueError):
        return "Usage: /open <conversation_id>"
    if not db.set_active_conversation(conversation_id):
        return f"Conversation {conversation_id} was not found."
    active_chat = conversation_id
    title = db.get_conversation_title(active_chat) or "Untitled"
    return f"Switched to conversation {active_chat}: {title}"


def command_history():

    messages = db.get_messages(active_chat)

    if not messages:
        return "This conversation is empty."

    return "Current conversation:\n" + "\n".join(
        f"\n{role.upper()}: {content}"
        for role, content, _ in messages
    )


def process_command(message):


    text = message.strip()
    lower = text.lower()

    command, _, argument = text.partition(" ")
    command = command.lower()
    argument = argument.strip()

    if lower in ("/exit", "/quit", "exit", "quit"):
        return "EXIT"

    if command == "/help":
        return HELP_TEXT

    if command == "/calc":
        parts = argument.split()
        if len(parts) != 3:
            return "Usage: /calc a operator b (example: /calc 12 + 5)"
        left_text, symbol, right_text = parts
        operations = {
            "+": operator.add,
            "-": operator.sub,
            "*": operator.mul,
            "/": operator.truediv,
            "//": operator.floordiv,
            "%": operator.mod,
            "**": operator.pow,
        }
        if symbol not in operations:
            return "Supported operators: +, -, *, /, //, %, **"
        try:
            left = float(left_text)
            right = float(right_text)
            result = operations[symbol](left, right)
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            return f"{left_text} {symbol} {right_text} = {result}"
        except ZeroDivisionError:
            return "Error: division by zero is not allowed."
        except (ValueError, OverflowError) as error:
            return "Calculation error: " + str(error)

    if command in ("/time", "/titme"):
        return "Local date and time: " + datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

    if command == "/version":
        return f"{APP_NAME} version {VERSION}"

    if command == "/web":
        if argument:
            return web_answer(argument) or "No results. Check your internet connection."
        if not RESEARCH_AVAILABLE:
            return "Web research is unavailable: " + RESEARCH_ERROR
        return "Web research is always ON."

    if command == "/status":
        return command_status()

    if command == "/remember":

        if not argument:
            return "Usage: /remember your information"

        db.remember(argument)

        return "Memory saved."

    if command == "/memory":
        return command_memory()

    if command == "/forget":
        db.forget_memories()
        return "Saved memories have been cleared."

    if command == "/app":
        return appbuilder.build(argument)


    if command == "/run":
        return Code_writer.write(argument, progress=progress_callback)

    if command == "/review":
        if not argument:
            return "Usage: /review path/to/file.py"
        import code_intelligence
        path = os.path.expanduser(argument.strip("\"'"))
        try:
            with open(path, encoding="utf-8") as handle:
                source = handle.read(100_001)
        except (OSError, UnicodeDecodeError) as error:
            return f"Could not read file: {error}"
        if len(source) > 100_000:
            return "File is too large to review (limit: 100 KB)."
        report = code_intelligence.analyze_code(source)
        header = (
            f"Static review of {os.path.basename(path)}: "
            f"{'OK (no critical errors)' if report.ok else 'ISSUES FOUND'}\n"
            f"Functions: {', '.join(report.functions) or 'none'} | "
            f"Classes: {', '.join(report.classes) or 'none'}"
        )
        details = code_intelligence.format_static_issues(report, max_items=15)
        return f"{header}\n{details}" if details else f"{header}\nNo issues detected."

    if command == "/solve":
        return coder.solve(argument)

    if command == "/write":
        return write_request(argument)

    if command == "/learn":
        return documents.learn(argument) if argument else "Usage: /learn path/to/file.txt"

    if command == "/docs":
        return documents.listing()

    if command == "/unlearn":
        return documents.forget(argument) if argument else "Usage: /unlearn file.txt"

    if command == "/new":
        return command_new()

    if command == "/chats":
        return command_chats()

    if command == "/open":
        return command_open(argument)

    if command == "/history":
        return command_history()

    if text.startswith("/"):
        return "Unknown command. Type /help for the list."

    return None


# ============================================================
# BRAIN SETUP
# ============================================================

def brain_handler(understanding):
    """Route recognised requests to WIPM research and local tools."""

    if understanding.expression:
        return None

    return answer_with_tools(understanding.raw)


brain = Brain()

for brain_intent in Intent:
    brain.register_handler(brain_intent, brain_handler)


# ============================================================
# MAIN LOOP
# ============================================================

def main():

    banner = f"{APP_NAME} V-{VERSION}  |  COMMAND LINE AI"
    print(paint("=" * 60, Colors.MAGENTA))
    print(paint(banner.center(60), Colors.BOLD + Colors.CYAN))
    print(paint("=" * 60, Colors.MAGENTA))

    print(paint("Research engine:", Colors.BLUE), "ready when available")
    state_color = Colors.GREEN if RESEARCH_AVAILABLE else Colors.YELLOW
    web_state = "ALWAYS ON" if RESEARCH_AVAILABLE else "UNAVAILABLE"
    print(paint("Web research:", Colors.BLUE), paint(web_state, state_color))
    print(paint("\nType /help for commands, /exit to quit.\n", Colors.DIM))

    while True:

        try:
            message = input(paint("YOU: ", Colors.BOLD + Colors.GREEN)).strip()

            if not message:
                continue

            command_result = process_command(message)

            if command_result == "EXIT":
                print(paint("\n[WIPM] Goodbye!", Colors.GREEN))
                break

            if command_result is not None:
                print_response(command_result)
                continue

            db.save_message("user", message, active_chat)

            response = get_response(message)

            print_response(response)

            db.save_message("assistant", response, active_chat)

        except (KeyboardInterrupt, EOFError):
            print(paint("\n\n[WIPM] Goodbye!", Colors.GREEN))
            break

        except Exception as error:
            print(paint("\n[WIPM ERROR] ", Colors.RED) + str(error))
            traceback.print_exc()

    db.close()


if __name__ == "__main__":
    try:
        from gui import launch
        launch()
    except Exception as error:  # no Tk, or no display
        print("Window unavailable:", error)
        print("Starting command-line mode instead.")
        main()
