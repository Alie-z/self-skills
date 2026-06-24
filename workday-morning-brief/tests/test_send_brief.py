#!/usr/bin/env python3
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPT_PATH = Path.home() / ".codex" / "skills" / "workday-morning-brief" / "scripts" / "send_brief.py"
SPEC = importlib.util.spec_from_file_location("send_brief_module", SCRIPT_PATH)
send_brief = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(send_brief)


class SendBriefTests(unittest.TestCase):
    def test_pick_state_dir_falls_back_when_tmp_unwritable(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime_dir = Path(tmpdir) / "runtime"
            runtime_dir.mkdir()

            def fake_access(path, mode):
                if str(path) == "/tmp":
                    return False
                return True

            with mock.patch.object(send_brief.os, "access", side_effect=fake_access):
                picked = send_brief.pick_state_dir(
                    preferred=None,
                    candidates=["/tmp", str(runtime_dir)],
                )

            self.assertEqual(Path(picked), runtime_dir)

    def test_main_succeeds_even_without_persisting_json_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            brief_file = Path(tmpdir) / "brief.md"
            brief_file.write_text("smoke", encoding="utf-8")

            responses = iter(
                [
                    {"items": [{"domain_account": "juntao.mei"}]},
                    {"dry_run": True},
                    {"msg_id": "om_test"},
                    {"items": [{"message": {"msg_id": "om_test"}, "receiver": {"id": "ou_x", "id_type": "union_id"}}]},
                ]
            )

            def fake_run_json(cmd):
                return next(responses)

            with mock.patch.object(send_brief, "run_json", side_effect=fake_run_json), \
                mock.patch.object(send_brief, "pick_state_dir", return_value=None), \
                mock.patch("sys.argv", ["send_brief.py", "--brief-file", str(brief_file)]):
                with mock.patch("sys.stdout") as fake_stdout:
                    exit_code = send_brief.main()

            written = "".join(call.args[0] for call in fake_stdout.write.call_args_list)
            payload = json.loads(written)
            self.assertEqual(exit_code, 0)
            self.assertEqual(payload["send_status"], "success")
            self.assertEqual(payload["msg_id"], "om_test")
            self.assertTrue(payload["verified"])


if __name__ == "__main__":
    unittest.main()
