from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend import handle


class WorkspaceTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

        self.time = datetime.fromisoformat("2026-08-20T03:59:00+08:00")

    def call(self, action: str, **fields) -> dict:
        return handle(self.root, dict(action=action, **fields), self.time)

    def test_removed_activity(self):
        for action in ("activity", "local-activity"):
            with self.assertRaisesRegex(ValueError, "Unknown action"):
                self.call(action)

    def test_edit_lists(self):
        def update(name, items):
            return self.call("save-list", list=name, items=items)["lists"][name]

        habits = update("morning", [{"label": "Water"}])
        self.call("morning", checks=[habits[0]["id"]], weight="60")
        update("morning", [])
        self.assertEqual(str(self.call("load")["weight"]), "60")
        self.time = self.time.replace(hour=5)
        self.call("morning", checks=[], weight="61")
        self.assertEqual(len(self.call("history")["weights"]), 2)
        update("evening", [])
        hobby = update("hobbies", [{"label": "Sketch"}])[0]
        hobby["label"] = "Drawing"
        self.assertEqual(update("hobbies", [hobby]), [hobby])
        self.call("review", hygiene={}, checks={}, note="",
                  practice={hobby["id"]: {"practiced": True, "minutes": "15"}})
        update("hobbies", [])
        self.assertEqual(self.call("load")["retired"][hobby["id"]], "Drawing")
        self.assertTrue(self.call("history")["hobbies"])
        for bad in ["", "a|b", "a\nb"]:
            with self.assertRaises(ValueError):
                update("evening", [{"label": bad}])
        self.assertEqual(self.call("load")["lists"]["evening"], [])

    def test_day_guard(self) -> None:
        old = self.call("load")["day"]
        self.assertEqual(str(old), "2026-08-19")
        self.time = self.time.replace(hour=4)
        self.assertEqual(str(self.call("load")["day"]), "2026-08-20")
        with self.assertRaises(ValueError):
<<<<<<< HEAD
            self.call("morning", day=str(old), checks=["plan", "stretch"], weight="50")

    def test_weight(self) -> None:
        checks = ["stretch", "plan"]
=======
            self.call("morning", day=str(old), checks=["skincare", "brushing"], weight="50")

    def test_weight(self) -> None:
        checks = ["brushing", "skincare"]
>>>>>>> origin/master
        for bad in ["-2", "NaN", "Infinity", "0"]:
            with self.assertRaises(ValueError):
                self.call("morning", checks=checks, weight=bad)
        self.call("morning", checks=checks, weight="60.4")
        self.assertEqual(str(self.call("load")["weight"]), "60.4")

    def test_review(self) -> None:
        day = "2026-08-18"
        note = 'One, "two"\nthree'
<<<<<<< HEAD
        self.call("review", day=day, hygiene={}, practice={"art": {"practiced": True}}, note=note, checks={})
        self.assertFalse(self.call("load")["reviewed"])
        self.assertEqual(self.call("history")["notes"][day], note)
        self.assertEqual(self.call("history")["hobbies"][day]["art"]["minutes"], "")
=======
        self.call("review", day=day, hygiene={}, practice={"guitar": {"practiced": True}}, note=note, checks={})
        self.assertFalse(self.call("load")["reviewed"])
        self.assertEqual(self.call("history")["notes"][day], note)
        self.assertEqual(self.call("history")["hobbies"][day]["guitar"]["minutes"], "")
>>>>>>> origin/master

    def test_rating_edit_and_review(self) -> None:
        day = "2026-08-19"
        for score in range(6):
            result = self.call("highlight", day=day, note="A day", rating=score)
            self.assertFalse(result["reviewed"])
            self.assertEqual(result["entries"][day]["rating"], score)
        self.call("review", day=day, hygiene={}, practice={}, note="Revised", rating=0, checks={})
        result = self.call("load")
        self.assertTrue(result["reviewed"])
        self.assertEqual(result["entries"][day], {"note": "Revised", "rating": 0})
        result = self.call("highlight", day=day, note="Revised", rating=None)
        self.assertIsNone(result["entries"][day]["rating"])
        self.assertTrue(result["reviewed"])

    def test_invalid_rating(self) -> None:
        for score in (-1, 6, False, "3", 2.5):
            with self.assertRaises(ValueError):
                self.call("review", hygiene={}, practice={}, note="", rating=score, checks={})
        self.assertFalse(self.call("load")["reviewed"])
        with self.assertRaises(ValueError):
            self.call("highlight", day="2026-08-20", note="Future", rating=5)

    def test_legacy_highlight(self) -> None:
        data = self.root / "data"
        data.mkdir()
        day = "2026-06-01"
        stamp = "2026-06-01T22:00:00+08:00"
        (data / "reviews.csv").write_text(f"date,reviewed_at\n{day},{stamp}\n")
        legacy = data / "highlights.csv"
        legacy.write_text(f"date,highlight,recorded_at\n{day},Existing,{stamp}\n")
        before = legacy.read_bytes()
        self.assertEqual(self.call("load", day=day)["entries"][day], dict(note="Existing", rating=None))
        self.call("highlight", day=day, note="Existing", rating=5)
        self.assertEqual(self.call("load", day=day)["entries"][day]["rating"], 5)
        self.assertEqual(before, legacy.read_bytes())

    def test_recurring(self) -> None:
        task = self.call("save", schedule="after_days", name="Test", weekday=0, value=2,
                         anchor="2026-08-17", start="2026-08-19", enabled=True)["tasks"][0]
        self.assertTrue(task["due"])
        self.assertFalse(self.call("done", id=task["id"])["tasks"][0]["due"])
        self.time = self.time.replace(day=22)
        self.assertEqual(str(self.call("load")["tasks"][0]["due"]), "2026-08-21")

    def test_study(self) -> None:
        path = self.root / "sessions.csv"
        content = "date,start,end,module,actual_min\n2026-08-18,14:00,14:20,Test,20\n"
        path.write_text(content, encoding="utf-8")
        self.assertEqual(self.call("study", file=str(path))["rows"][0][1], "Test")
        self.assertEqual(path.read_text(encoding="utf-8"), content)