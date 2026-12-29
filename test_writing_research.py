import unittest
from unittest.mock import patch

import writing_research


class WritingResearchTests(unittest.TestCase):
    @patch("writing_research.websearch.search")
    def test_code_requests_are_not_sent_to_writing_search(self, search):
        result = writing_research.research("Write a Python program to sort a list")
        search.assert_not_called()
        self.assertEqual(result["sources"], [])

    @patch("writing_research.websearch.page_text", return_value=(
        "A formal application usually begins with the recipient and date. "
        "The subject line briefly explains the purpose of the application. "
        "The body should clearly state the request and provide relevant details."
    ))
    @patch("writing_research.websearch.search")
    def test_writing_search_returns_sources_and_context(self, search, page_text):
        search.return_value = [{
            "title": "Formal application format",
            "url": "https://example.org/application-format",
            "text": "A guide to writing a formal application."
        }]
        result = writing_research.research("Write a formal application for leave")
        self.assertEqual(result["kind"], "application")
        self.assertTrue(result["sources"])
        self.assertIn("application-format", result["context"])
        page_text.assert_called_once()

    def test_source_formatter_returns_clickable_urls_as_text(self):
        result = {
            "sources": [{
                "title": "Email format",
                "url": "https://example.org/email",
                "excerpt": "Structure"
            }]
        }
        formatted = writing_research.format_sources(result)
        self.assertIn("https://example.org/email", formatted)


if __name__ == "__main__":
    unittest.main()
