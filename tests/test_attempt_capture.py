import copy, json, os, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
from token_guard.attempt_capture import AttemptCapture, CaptureError, captured_assessment, split_row
from token_guard.core import Invalid
from capture_fixtures import sample

class CaptureTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'capture.db'
        self.args = sample()
        self.j = AttemptCapture.create(self.path, self.args[2], self.args[4])
        self.row = self.args[3][0]
        self.s, self.f = split_row(self.row)

    def fill(self):
        for row in self.args[3]:
            s, f = split_row(row)
            self.j.finish(self.j.begin(s), f)

    def test_empty_cannot_seal(self):
        self.assertRaises(CaptureError, self.j.seal)

    def test_incomplete_coverage(self):
        self.j.finish(self.j.begin(self.s), self.f)
        self.assertRaises(CaptureError, self.j.seal)

    def test_unresolved_after_reopen(self):
        self.j.begin(self.s)
        j = AttemptCapture(self.path)
        self.assertEqual(j.status()['unresolved'], 1)
        self.assertRaises(CaptureError, j.seal)
        self.assertRaises(CaptureError, j.begin, self.s)

    def test_duplicate_begin(self):
        self.j.begin(self.s)
        self.assertRaises(CaptureError, self.j.begin, self.s)

    def test_conflicting_slot(self):
        self.j.begin(self.s)
        s = copy.deepcopy(self.s)
        s['physical']['attempt'] = 'other'
        self.assertRaises(CaptureError, self.j.begin, s)

    def test_retry_while_unresolved(self):
        self.j.begin(self.s)
        s = copy.deepcopy(self.s)
        s['physical']['attempt'] = 'other'
        s['evidence']['attempt'] = 1
        self.assertRaises(CaptureError, self.j.begin, s)

    def test_retry_after_terminal(self):
        self.j.finish(self.j.begin(self.s), self.f)
        s = copy.deepcopy(self.s)
        s['physical']['attempt'] = 'other'
        s['evidence']['attempt'] = 1
        self.assertRaises(CaptureError, self.j.begin, s)

    def test_first_ordinal(self):
        self.s['evidence']['attempt'] = 1
        self.assertRaises(CaptureError, self.j.begin, self.s)

    def test_finish_unknown(self):
        self.assertRaises(CaptureError, self.j.finish, 'unknown', self.f)

    def test_finish_idempotent(self):
        a = self.j.begin(self.s)
        self.j.finish(a, self.f)
        self.j.finish(a, self.f)
        self.assertEqual(self.j.status()['completed'], 1)

    def test_finish_conflict(self):
        a = self.j.begin(self.s)
        self.j.finish(a, self.f)
        self.f['request'] = 'other'
        self.assertRaises(CaptureError, self.j.finish, a, self.f)

    def test_duplicate_request(self):
        self.j.finish(self.j.begin(self.s), self.f)
        s, f = split_row(self.args[3][1])
        a = self.j.begin(s)
        f['request'] = self.f['request']
        self.assertRaises(CaptureError, self.j.finish, a, f)

    def test_unknown_task(self):
        self.s['evidence']['task'] = 'unknown'
        self.assertRaises(CaptureError, self.j.begin, self.s)

    def test_wrong_model(self):
        self.s['physical']['model'] = 'unknown'
        self.assertRaises(CaptureError, self.j.begin, self.s)

    def test_wrong_input_digest(self):
        self.s['evidence']['runtime_sha256'] = 'b' * 64
        self.assertRaises(CaptureError, self.j.begin, self.s)

    def test_no_extra_payload(self):
        self.s['physical']['prompt'] = 'private'
        self.assertRaises(Invalid, self.j.begin, self.s)

    def test_unknown_overhead(self):
        self.j.begin(self.s)
        self.f['overhead']['human'] = None
        self.assertRaises(Invalid, self.j.finish, self.s['physical']['attempt'], self.f)

    def test_missing_final(self):
        self.f['terminal'] = False
        self.f['outcome'] = 'incomplete'
        self.j.finish(self.j.begin(self.s), self.f)
        for row in self.args[3][1:]:
            s, f = split_row(row)
            self.j.finish(self.j.begin(s), f)
        self.assertRaises(CaptureError, self.j.seal)

    def test_sealed_immutable(self):
        self.fill()
        seal = self.j.seal()
        self.assertEqual(self.j.seal(), seal)
        self.assertRaises(CaptureError, self.j.begin, self.s)
        self.assertRaises(CaptureError, self.j.finish, self.s['physical']['attempt'], self.f)

    def test_external_digest(self):
        self.fill()
        self.j.seal()
        self.assertRaises(CaptureError, self.j.snapshot, expected_seal='0' * 64)

    def test_postseal_db_edit(self):
        self.fill()
        self.j.seal()
        self.f['overhead']['human'] = '0.1'
        from contextlib import closing
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE finishes SET payload=? WHERE id=?', (json.dumps(self.f), self.s['physical']['attempt']))
        self.assertRaises(CaptureError, self.j.snapshot)

    def test_no_silent_recreate(self):
        self.path.unlink()
        self.assertRaises(sqlite3.Error, AttemptCapture, self.path)

    def test_create_exclusive(self):
        self.assertRaises(FileExistsError, AttemptCapture.create, self.path, self.args[2], self.args[4])

    def test_crash_before_completion(self):
        code = 'import json,os,sys;from token_guard.attempt_capture import AttemptCapture;AttemptCapture(sys.argv[1]).begin(json.loads(sys.argv[2]));os._exit(17)'
        r = subprocess.run([sys.executable, '-c', code, str(self.path), json.dumps(self.s)])
        self.assertEqual(r.returncode, 17)
        self.assertEqual(AttemptCapture(self.path).status()['unresolved'], 1)

    def test_concurrent_same_slot(self):
        code = 'import json,sys;from token_guard.attempt_capture import AttemptCapture,CaptureError\ntry: AttemptCapture(sys.argv[1]).begin(json.loads(sys.argv[2]))\nexcept CaptureError: sys.exit(3)'
        ps = []
        for i in range(8):
            s = copy.deepcopy(self.s)
            s['physical']['attempt'] = 'race' + str(i)
            ps.append(subprocess.Popen([sys.executable, '-c', code, str(self.path), json.dumps(s)]))
        codes = [p.wait() for p in ps]
        self.assertEqual(codes.count(0), 1)
        self.assertEqual(codes.count(3), 7)
        self.assertEqual(self.j.status()['registered'], 1)
