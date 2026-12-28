import unittest

import chitchat
import followup


class Chat(unittest.TestCase):
    def test_small_talk(self):
        for text in ("Hello!", "hiii", "how are you?", "I’m bored", "thanks a lot", "good morning"):
            self.assertTrue(chitchat.reply(text), text)

    def test_real_questions_pass_through(self):
        for text in ("hi what is python", "what is up quark", "2+2", "create a game"):
            self.assertIsNone(chitchat.reply(text), text)

    def test_small_talk_is_not_a_topic(self):
        history = [("user", "what is python"), ("user", "how are you"), ("user", "who created it")]
        self.assertEqual(followup.resolve("who created it", history)[0], "who created python")


if __name__ == "__main__":
    unittest.main()
