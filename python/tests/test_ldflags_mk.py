"""#21 item 1: the Go build recipe interpolated `git describe` into shell source, so a tag holding ' or $ broke the
quoting at build time (or ran something). go/ldflags.mk checks every value before it reaches the build line.

Run: python3 -m unittest discover -s python/tests
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MK = os.path.join(ROOT, "go", "ldflags.mk")
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
           GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
SAFE = re.compile(r"^(-X '[A-Za-z0-9./]+\.(Hash|Branch|Dirty|Built|Describe)=[A-Za-z0-9._/+:-]*' ?)+$")


@unittest.skipUnless(shutil.which("git") and shutil.which("make"), "git and make needed")
class LdflagsTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="sigil-ldflags-")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.git("init", "-q", "-b", "main")
        self.git("commit", "-q", "--allow-empty", "-m", "x")

    def git(self, *a):
        subprocess.run(["git", *a], cwd=self.d, env=ENV, check=True, capture_output=True)

    def flags(self):
        r = subprocess.run(["make", "-s", "-f", MK, "sigil-ldflags"], cwd=self.d, env=ENV, capture_output=True, text=True,
                           timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def value(self, flags, var):
        return re.search(rf"\.{var}=([^']*)'", flags).group(1)

    def test_a_plain_tag_and_branch_pass(self):
        self.git("tag", "v1.2.3")
        f = self.flags()
        self.assertRegex(f, SAFE)
        self.assertRegex(self.value(f, "Describe"), r"^v1\.2\.3-0-g[0-9a-f]+$")
        self.assertEqual((self.value(f, "Branch"), self.value(f, "Dirty")), ("main", "false"))

    def test_a_hostile_tag_and_branch_never_reach_the_build_line(self):
        self.git("tag", "v1.2.3'$(id>PWNED)")                           # git refuses a space in a ref; not a quote or $
        self.git("checkout", "-q", "-b", "x'$(id>PWNED2)")
        f = self.flags()
        self.assertRegex(f, SAFE)                                      # nothing that can break the -X quoting
        self.assertEqual((self.value(f, "Describe"), self.value(f, "Branch")), ("", "unknown"))
        sh = subprocess.run(["sh", "-c", 'printf "%s" "$1" >/dev/null && echo ok', "_", f], cwd=self.d,
                            capture_output=True, text=True)
        self.assertEqual(sh.stdout.strip(), "ok")
        self.assertFalse(any(os.path.exists(os.path.join(self.d, n)) for n in ("PWNED", "PWNED2")))

    def test_an_untracked_file_is_dirty(self):
        open(os.path.join(self.d, "new.txt"), "w").close()
        self.assertEqual(self.value(self.flags(), "Dirty"), "true")


if __name__ == "__main__":
    unittest.main()
