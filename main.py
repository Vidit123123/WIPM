# ============================================================
# WIPM V-9.1
# COMMAND LINE AI
# Neural model (from scratch) + Memory + Optional web research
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
import coder
import documents
import followup
import localcoder
import officeholder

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

trainer = None
trainer_error = None


# ============================================================
# NEURAL MODEL
# ============================================================

def training_callback(event, *values):

    if event == "message":
        print(paint("[WIPM] ", Colors.CYAN) + str(values[0]))

    elif event == "progress":
        step, total, train_loss, val_loss = values

        print(
            paint("[WIPM] ", Colors.CYAN)
            + paint(f"step {step}/{total}", Colors.BOLD)
            + f" | train loss {train_loss:.3f}"
            + f" | validation loss {val_loss:.3f}"
        )

    elif event == "finished":
        print(paint(f"[WIPM] Training finished at step {values[0]}.", Colors.GREEN))


def get_trainer():
    global trainer, trainer_error

    if trainer is not None:
        return trainer

    if trainer_error:
        return None

    try:
        from trainer import Trainer

        trainer = Trainer(callback=training_callback)
        return trainer

    except Exception as error:
        trainer_error = str(error)
        print("[WIPM] Neural model unavailable:", error)
        return None


def generate_offline_response(question):

    model_trainer = get_trainer()

    if model_trainer is None:
        return (
            "The neural model is unavailable: "
            + str(trainer_error)
        )

    try:
        from tokenizer import chat_context_prompt
        history = db.recent_messages(limit=10, conversation_id=active_chat)
        memories = db.get_memories(limit=20)
        prompt = chat_context_prompt(history, memories)

        response = model_trainer.generate(
            prompt,
            max_new_tokens=120
        )

        return str(response).strip() or (
            "I don't have an answer for that yet."
        )

    except Exception as error:
        return "Neural model problem: " + str(error)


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

    # Handle greetings and simple social messages deterministically.
    # These should never be sent to the untrained neural model or web search.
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

NO_ANSWER = ("I couldn't answer that. Check that Ollama is running "
             "(ollama serve) and a model is downloaded.")


def answer_with_tools(message):
    """Try common sense, then web research, then the neural model."""

    if re.match(r"^(?:please\s+)?(?:create|make|build)\b.*\b(?:app|application)\b",
                message.strip(), re.IGNORECASE):
        return appbuilder.USAGE

    previous = next(
        (content for role, content, *_ in reversed(db.get_messages(active_chat))
         if role == "assistant"), "")
    if localcoder.is_coding(message, previous):
        return localcoder.answer(message, previous)

    # Questions about you are answered from saved notes, not the web.
    if assistant.PERSONAL.search(message) and db.get_memories(limit=1):
        reply = assistant.ask(db, active_chat, message)
        if reply:
            return reply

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

        result = research_multiple(message, topic)

        if result == "I couldn't find a sufficiently relevant article.":
            # A small model invents names and facts, so never let it guess "who".
            if re.match(r"\s*(who|when|where)\b", message, re.IGNORECASE):
                return "I couldn't find a reliable source for that, so I won't guess."
            return assistant.ask(db, active_chat, message) or NO_ANSWER

        if result:
            if assistant.EXPLAIN.search(message):
                return assistant.ask(db, active_chat, message, result) or result
            return result

        print("[WIPM] Research found nothing. Using the neural model.")

    return assistant.ask(db, active_chat, message) or NO_ANSWER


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
/prepare         Build training data from data/raw/
/train [steps]   Train or resume the model (Ctrl+C saves)
/status          Show data and model status
/temp [0-1.5]    Show or set answer randomness
/web             Show web research status (always ON)
/remember text   Save a memory
/memory          Show saved memories
/forget          Clear saved memories
/learn file      Learn a .txt or .md file
/docs            List learned documents
/unlearn name    Remove a learned document
/app name: a, b  Build a desktop app that stores records
/solve examples  Write a function, e.g. /solve 1 -> 2, 3 -> 6
/new             Start a new conversation
/chats           List conversations
/history         Show the current conversation
/exit            Exit WIPM
------------------------------------------------
"""


def command_prepare():

    try:
        import prepare_data

        prepare_data.prepare()

        from trainer import CHECKPOINT_FILE
        if os.path.exists(CHECKPOINT_FILE):
            os.remove(CHECKPOINT_FILE)

        if trainer is not None:
            trainer.reset()

        return "Data prepared. Old checkpoint invalidated. Type /train."

    except Exception as error:
        return "Prepare failed: " + str(error)


def command_train(argument):

    model_trainer = get_trainer()

    if model_trainer is None:
        return "Cannot train: " + str(trainer_error)

    steps = None

    if argument:

        try:
            steps = int(argument)
        except ValueError:
            return "Usage: /train [number of steps]"

        if steps <= 0:
            return "Steps must be a positive number."

    try:
        model_trainer.train(steps)
        return "Training run complete. Try chatting now."

    except Exception as error:
        return "Training failed: " + str(error)


def command_status():

    try:
        from trainer import CHECKPOINT_FILE, TRAIN_BIN, VAL_BIN

        lines = [
            "Training data: "
            + ("ready" if os.path.exists(TRAIN_BIN)
               and os.path.exists(VAL_BIN)
               else "missing (type /prepare)"),
            "Trained model: "
            + ("found" if os.path.exists(CHECKPOINT_FILE)
               else "not trained yet (type /train)"),
            "Web research: "
            + ("ON" if web_enabled else "OFF")
            + ("" if RESEARCH_AVAILABLE
               else " (research_engine.py not available)"),
        ]

        model_trainer = get_trainer()

        if model_trainer is not None:
            lines.append(
                f"Answer randomness: {model_trainer.temperature}"
            )

        return "\n".join(lines)

    except Exception as error:
        return "Status unavailable: " + str(error)


def command_temp(argument):

    model_trainer = get_trainer()

    if model_trainer is None:
        return "The neural model is unavailable."

    if not argument:
        return f"Answer randomness is {model_trainer.temperature}."

    try:
        value = float(argument)
    except ValueError:
        return "Usage: /temp 0.4"

    if not 0.0 <= value <= 1.5:
        return "Choose a value between 0 and 1.5."

    model_trainer.temperature = value

    return f"Answer randomness set to {value}."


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

    global web_enabled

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
        if not RESEARCH_AVAILABLE:
            return "Web research is unavailable: " + RESEARCH_ERROR
        return "Web research is always ON."

    if command == "/prepare":
        return command_prepare()

    if command == "/train":
        return command_train(argument)

    if command == "/status":
        return command_status()

    if command == "/temp":
        return command_temp(argument)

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


    if command == "/solve":
        return coder.solve(argument)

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
    """Let brain.py solve arithmetic; send everything else to the tools."""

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

    print(paint("Neural model:", Colors.BLUE), "loads when you chat or train")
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
