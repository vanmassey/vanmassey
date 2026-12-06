import unittest
from pathlib import Path

from scripts.update_writing import Entry, FeedError, parse_feed, render_entries, replace_section, update_readme

ATOM = "http://www.w3.org/2005/Atom"


def feed(entries):
    body = "".join(
        f'<entry><title>{title}</title><updated>{date}T00:00:00Z</updated><link href="https://vanmassey.github.io/notes/{path}" /></entry>'
        for title, date, path in entries
    )
    return f'<feed xmlns="{ATOM}">{body}</feed>'


class UpdateWritingTests(unittest.TestCase):
    def test_reads_atom_entries_and_limits_to_three(self):
        xml = feed([(f"Post {n}", f"2026-12-0{n}", f"til/post-{n}.html") for n in range(1, 5)])
        entries = parse_feed(xml)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0].title, "Post 1")
        self.assertEqual(entries[0].date, "2026-12-01")

    def test_rejects_malformed_or_external_feed_links(self):
        with self.assertRaisesRegex(FeedError, "Invalid Atom"):
            parse_feed("<not xml")
        with self.assertRaisesRegex(FeedError, "within the notes site"):
            parse_feed(f'<feed xmlns="{ATOM}"><entry><title>Elsewhere</title><updated>2026-12-06T00:00:00Z</updated><link href="https://example.com/post" /></entry></feed>')

    def test_renders_titles_safely_and_preserves_other_readme_text(self):
        readme = "intro\n<!-- latest-blog-start -->\nold\n<!-- latest-blog-end -->\noutro"
        updated = replace_section(readme, "blog", [Entry("A [small] note", "https://vanmassey.github.io/notes/blog/a.html", "2026-12-06")])
        self.assertIn(r"[A \[small\] note](https://vanmassey.github.io/notes/blog/a.html)", updated)
        self.assertTrue(updated.startswith("intro\n"))
        self.assertTrue(updated.endswith("\noutro"))

    def test_requires_exactly_one_marker_pair(self):
        with self.assertRaisesRegex(FeedError, "exactly one"):
            replace_section("no markers", "til", [])

    def test_updates_both_writing_sections(self):
        readme = "<!-- latest-blog-start -->\n<!-- latest-blog-end -->\n<!-- latest-til-start -->\n<!-- latest-til-end -->"
        result = update_readme(readme, feed([("Essay", "2026-12-06", "blog/essay.html")]), feed([("Tip", "2026-12-06", "til/tip.html")]))
        self.assertIn("[Essay]", result)
        self.assertIn("[Tip]", result)

    def test_profile_readme_contains_one_marker_pair_for_each_feed(self):
        readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
        for start, end in (("<!-- latest-blog-start -->", "<!-- latest-blog-end -->"), ("<!-- latest-til-start -->", "<!-- latest-til-end -->")):
            self.assertEqual(readme.count(start), 1)
            self.assertEqual(readme.count(end), 1)


if __name__ == "__main__":
    unittest.main()
