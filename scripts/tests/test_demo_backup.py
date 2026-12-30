import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo_backup


class DemoBackupTest(unittest.TestCase):
    def setUp(self):
        self.data = {
            "version": 1,
            "persons": [{
                "id": 1,
                "fields": {"firstName": "Test", "lastName": "User", "email": None, "phone": None, "bio": None},
            }],
            "organizations": [{"id": 1, "fields": {"name": "Orion"}, "person_ids": [1]}],
        }

    def test_refuses_remote_url(self):
        with self.assertRaises(ValueError):
            demo_backup.api_url("http://example.org")

    def test_refuses_broken_or_duplicate_associations(self):
        for ids in ([2], [1, 1]):
            data = copy.deepcopy(self.data)
            data["organizations"][0]["person_ids"] = ids
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                demo_backup.validate(data)

    def test_nonempty_target_is_not_modified(self):
        with patch.object(demo_backup, "collection", return_value=[{"id": 7}]), \
             patch.object(demo_backup, "create") as create:
            with self.assertRaises(ValueError):
                demo_backup.restore("http://localhost:8080", self.data)
            create.assert_not_called()

    def test_rejects_missing_api_collection(self):
        with patch.object(demo_backup, "request", return_value=({}, {})):
            with self.assertRaises(ValueError):
                demo_backup.collection("http://localhost:8080", "/api/persons", "persons")


if __name__ == "__main__":
    unittest.main()
