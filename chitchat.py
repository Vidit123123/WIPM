"""Everyday conversation, answered instantly without searching."""
import random
import re

# pattern for the WHOLE message -> possible replies
TALK = [
    (r"(?:hi+|hey+|hello+|helo|hii+|yo|hola|namaste|sup)(?: there| wipm| bro| buddy)?",
     ["Hey{name}! What's on your mind?", "Hello{name}! How can I help?", "Hi{name}! Good to see you."]),
    (r"good (?:morning|afternoon|evening)(?: wipm)?",
     ["{Msg}{name}! What shall we work on?"]),
    (r"(?:how are (?:you|u)(?: doing)?|how r u|how(?:'s| is) it going|what(?:'s| is) up|wassup)",
     ["I'm doing well, thanks for asking. How about you?", "All good here. How's your day going?"]),
    (r"(?:i am|i'm|im) (?:fine|good|great|ok|okay|doing well)(?: thanks| thank you)?",
     ["Glad to hear it! What would you like to do?"]),
    (r"(?:i am|i'm|im|i feel|feeling) (?:sad|tired|bored|stressed|upset)",
     ["Sorry you're feeling that way. Want to talk about it, or would a small coding challenge help?"]),
    (r"(?:thanks|thank you|thx|ty)(?: so much| a lot| wipm)?",
     ["You're welcome!", "Happy to help."]),
    (r"(?:bye|goodbye|good night|see (?:you|ya)(?: later)?)",
     ["Bye{name}! Come back any time.", "See you later!"]),
    (r"(?:who are (?:you|u)|what are you|what(?:'s| is) your name)",
     ["I'm WIPM, your personal assistant. I can chat, look things up, calculate and help with Python."]),
    (r"(?:what can you do|help me)",
     ["I can chat, answer questions, calculate, remember things and write Python. What do you need?"]),
    (r"(?:ok|okay|cool|nice|great|awesome|good job|well done)",
     ["Great! Anything else?", "Glad that helps. What's next?"]),
    (r"(?:tell me a joke|joke)",
     ["Why do programmers prefer dark mode? Because light attracts bugs.",
      "I'd tell you a UDP joke, but you might not get it."]),
]


def reply(message, name=""):
    """A friendly reply if the whole message is small talk, else None."""
    text = " ".join(re.sub(r"[^a-z' ]", " ", message.lower().replace("’", "'")).split())
    if re.search(r"\d", message):
        return None
    for pattern, answers in TALK:
        if re.fullmatch(pattern, text):
            return random.choice(answers).format(
                name=f" {name}" if name else "", Msg=text.replace(" wipm", "").capitalize())
    return None
