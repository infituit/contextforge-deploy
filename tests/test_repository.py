from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RepositoryTest(unittest.TestCase):
    def test_markdown_links_resolve(self):
        for path in ROOT.rglob("*.md"):
            text = re.sub(r"```.*?```", "", path.read_text(), flags=re.S)
            text = re.sub(r"`[^`]*`", "", text)
            for link in re.findall(r"\[[^\]\n]+\]\(([^)]+)\)", text):
                if "://" in link or link.startswith("#"):
                    continue
                self.assertTrue(
                    (path.parent / link.split("#")[0]).exists(), (path, link)
                )

    def test_skill_frontmatter(self):
        path = ROOT / "skills/contextforge-manage/SKILL.md"
        text = path.read_text()
        self.assertTrue(
            text.startswith("---\nname: contextforge-manage\ndescription: ")
        )
        self.assertEqual(len(re.findall(r"^```", text, re.M)) % 2, 0)


if __name__ == "__main__":
    unittest.main()
