# -*- coding: utf-8 -*-
"""Tests for the filename parser and for the upload plan built on it.

The panel keeps no list of what is on the server. To find out, it reads the
titles of the existing posts through the same parser and compares type, number
and part. So a title has to be read back as the lecture it was written for:
if two files get one title, the second one looks uploaded and is skipped.
"""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# The tests use the words in patterns.json, also on a computer that has a
# patterns.local.json with its own.
_isfile = os.path.isfile
with mock.patch("os.path.isfile",
                lambda p: os.path.basename(p) != "patterns.local.json" and _isfile(p)):
    import library

import panel


def parse(name):
    """-> (type, number, part, topic)"""
    ttype, _rank, num, part, topic = library.detect(name)
    return ttype, num, part, topic


def make_course(root, files):
    folder = os.path.join(root, "Algorithms")
    os.mkdir(folder)
    for name in files:
        open(os.path.join(folder, name), "wb").close()


def scan(files):
    with tempfile.TemporaryDirectory() as root:
        make_course(root, files)
        return library.scan(root)


class Detect(unittest.TestCase):
    CASES = {
        "Lecture 7.mp4": ("lecture", 7, None, None),
        "lecture 12 - Trees.mp4": ("lecture", 12, None, "Trees"),
        "Tutorial 4 part b.mp4": ("tutorial", 4, 2, None),
        "Lecture 3 part 2.mp4": ("lecture", 3, 2, None),
        "Lecture 3 Part B.mp4": ("lecture", 3, 2, None),
        "LECTURE 3 PART B.mp4": ("lecture", 3, 2, None),
        "3 Lecture.mp4": ("lecture", 3, None, None),
        "Lecture_7.mp4": ("lecture", 7, None, None),
        "Lecture-7.mp4": ("lecture", 7, None, None),
        "Lecture #7.mp4": ("lecture", 7, None, None),
        "Lecture_7 - Trees.mp4": ("lecture", 7, None, "Trees"),
        "web 3 2.mp4": ("lecture", 3, 2, None),
        "Lecture - 2 pointers.mp4": ("lecture", None, None, "2 pointers"),
        "Marathon.mp4": ("marathon", None, None, None),
        "Exam solutions.mp4": ("other", None, None, None),
    }

    def test_names(self):
        for name, expected in self.CASES.items():
            with self.subTest(name):
                self.assertEqual(parse(name), expected)


class Scan(unittest.TestCase):
    def test_order(self):
        rows = scan(["Tutorial 1.mp4", "Lecture 10.mp4", "Lecture 2 part b.mp4",
                     "Lecture 2 part a.mp4", "Lecture 1.mp4"])
        self.assertEqual([r["file"] for r in rows],
                         ["Lecture 1.mp4", "Lecture 2 part a.mp4",
                          "Lecture 2 part b.mp4", "Lecture 10.mp4",
                          "Tutorial 1.mp4"])

    def test_order_without_number(self):
        rows = scan(["Marathon.mp4", "Marathon 1.mp4", "Marathon part b.mp4",
                     "Marathon part a.mp4"])
        self.assertEqual([r["file"] for r in rows],
                         ["Marathon part a.mp4", "Marathon part b.mp4",
                          "Marathon 1.mp4", "Marathon.mp4"])

    def test_only_videos(self):
        rows = scan(["Lecture 1.mp4", "Lecture 2.MP4", "Lecture 1.pdf"])
        self.assertEqual([r["file"] for r in rows],
                         ["Lecture 1.mp4", "Lecture 2.MP4"])


class RoundTrip(unittest.TestCase):
    """The title of a post is read back as the lecture it was written for."""

    NAMES = [
        "Lecture 0 - Introduction.mp4",
        "Lecture 7.mp4",
        "Lecture 12 - Trees.mp4",
        "Lecture 3 part a.mp4",
        "Lecture 3 part b.mp4",
        "Tutorial 4 part b - Joins.mp4",
        "Tutorial 5 Part A.mp4",
        "Tutorial 5 Part B.mp4",
        "Review.mp4",
        "Marathon part a.mp4",
        "Exam solutions.mp4",
    ]

    def test_titles(self):
        for row in scan(self.NAMES):
            with self.subTest(row["file"]):
                self.assertEqual(parse(row["title"])[:3],
                                 (row["type"], row["num"], row["part"]))

    def test_every_file_has_its_own_title(self):
        titles = [row["title"] for row in scan(self.NAMES)]
        self.assertEqual(len(set(titles)), len(titles), titles)


class Plan(unittest.TestCase):
    """What the panel would do when some of the files are on the server."""

    def waiting(self, files, uploaded):
        """The files that still have to be sent."""
        with tempfile.TemporaryDirectory() as root:
            make_course(root, files)
            rows = library.scan(root)
            posts = [{"id": r["file"], "name": r["title"], "has_file": True}
                     for r in rows if r["file"] in uploaded]
            forum = {"id": "1", "name": "algorithms", "tags": [], "threads": posts}
            with mock.patch.object(panel, "rows", rows), \
                    mock.patch.object(panel, "server_info", {"forums": [forum]}):
                plan = panel.build_plan()
        return [p["file"] for p in plan.values() if p["status"] != "already"]

    def test_lecture_zero_is_recognised(self):
        self.assertEqual(
            self.waiting(["Lecture 0 - Introduction.mp4"],
                         ["Lecture 0 - Introduction.mp4"]),
            [])

    def test_next_lecture(self):
        self.assertEqual(
            self.waiting(["Lecture 1.mp4", "Lecture 2.mp4"], ["Lecture 1.mp4"]),
            ["Lecture 2.mp4"])

    def test_next_lecture_with_underscore(self):
        self.assertEqual(
            self.waiting(["Lecture_1.mp4", "Lecture_2.mp4"], ["Lecture_1.mp4"]),
            ["Lecture_2.mp4"])

    def test_second_part(self):
        self.assertEqual(
            self.waiting(["Lecture 3 part a.mp4", "Lecture 3 part b.mp4"],
                         ["Lecture 3 part a.mp4"]),
            ["Lecture 3 part b.mp4"])

    def test_second_part_in_capitals(self):
        self.assertEqual(
            self.waiting(["Lecture 3 Part A.mp4", "Lecture 3 Part B.mp4"],
                         ["Lecture 3 Part A.mp4"]),
            ["Lecture 3 Part B.mp4"])


if __name__ == "__main__":
    unittest.main()
