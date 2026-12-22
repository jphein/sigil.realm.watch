"""#21 item 1: the Go build recipe interpolated `git describe` into shell source, so a tag holding ' or $ broke the
quoting at build time (or ran something). go/ldflags.mk checks every value before it reaches the build line.

The witness is the make recipe itself: `make sigil-ldflags` prints the flags through the same shell boundary as a
`go build -ldflags "$(SIGIL_LDFLAGS)"` line. test_the_old_recipe_ran_a_hostile_tag shows that boundary runs a hostile
tag under the old pasted recipe, so the other tests can see a regression.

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
ENV.pop("SIGIL_PKG", None)
SAFE = re.compile(r"^(-X '[A-Za-z0-9./_~+-]+\.(Hash|Branch|Dirty|Built|Describe)=[A-Za-z0-9._/+:-]*' ?)+$")
HOSTILE_TAG = "v1.2.3'$(id>PWNED)"                                   # git refuses a space in a ref; not a quote or $
OLD_RECIPE = """LDFLAGS := -X 'p.Describe=$(shell git describe --tags --match "v[0-9]*.[0-9]*.[0-9]*" --long 2>/dev/null)'
show:
\t@printf '%s\\n' "$(LDFLAGS)"
"""


@unittest.skipUnless(shutil.which("git") and shutil.which("make"), "git and make needed")
class LdflagsTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="sigil-ldflags-")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.git("init", "-q", "-b", "main")
        self.git("commit", "-q", "--allow-empty", "-m", "x")

    def git(self, *a, cwd=None):
        subprocess.run(["git", *a], cwd=cwd or self.d, env=ENV, check=True, capture_output=True)

    def make(self, *args, cwd=None, env=None, mk=MK):
        return subprocess.run(["make", "-s", "-f", mk, *args], cwd=cwd or self.d, env=env or ENV, capture_output=True,
                              text=True, timeout=60)

    def flags(self, *args, cwd=None, env=None):
        r = self.make("sigil-ldflags", *args, cwd=cwd, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        f = r.stdout.strip()
        self.assertRegex(f, SAFE)                                      # nothing that can break the -X quoting
        return f

    def value(self, flags, var):
        return re.search(rf"\.{var}=([^']*)'", flags).group(1)

    def pwned(self, *names):
        return [n for n in names if os.path.exists(os.path.join(self.d, n))]

    def test_the_old_recipe_ran_a_hostile_tag(self):
        self.git("tag", HOSTILE_TAG)
        old = os.path.join(self.d, "old.mk")
        with open(old, "w") as fh:
            fh.write(OLD_RECIPE)
        self.make("show", mk=old)
        self.assertEqual(self.pwned("PWNED"), ["PWNED"])               # the instrument can see an injection

    def test_a_plain_tag_and_branch_pass(self):
        self.git("tag", "v1.2.3")
        f = self.flags()
        self.assertRegex(self.value(f, "Describe"), r"^v1\.2\.3-0-g[0-9a-f]+$")
        self.assertEqual((self.value(f, "Branch"), self.value(f, "Dirty")), ("main", "false"))
        self.assertRegex(self.value(f, "Built"), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_a_hostile_tag_and_branch_never_reach_the_build_line(self):
        self.git("tag", HOSTILE_TAG)
        self.git("checkout", "-q", "-b", "x'$(id>PWNED2)")
        f = self.flags()
        self.assertEqual((self.value(f, "Describe"), self.value(f, "Branch")), ("", "unknown"))
        self.assertEqual(self.pwned("PWNED", "PWNED2"), [])

    def test_a_tag_the_glob_takes_but_the_check_refuses_is_empty(self):
        self.git("tag", "v01.2.3")                                     # matches v[0-9]*.[0-9]*.[0-9]*, not semver
        self.assertEqual(self.value(self.flags(), "Describe"), "")

    def test_a_detached_head_reports_HEAD(self):
        self.git("checkout", "-q", "--detach")
        self.assertEqual(self.value(self.flags(), "Branch"), "HEAD")

    def test_an_untracked_file_is_dirty(self):
        open(os.path.join(self.d, "new.txt"), "w").close()
        self.assertEqual(self.value(self.flags(), "Dirty"), "true")

    def test_a_staged_change_is_dirty(self):
        open(os.path.join(self.d, "new.txt"), "w").close()
        self.git("add", "new.txt")
        self.assertEqual(self.value(self.flags(), "Dirty"), "true")

    def test_a_failed_status_inside_a_work_tree_is_dirty(self):
        with open(os.path.join(self.d, ".git", "index"), "w") as fh:
            fh.write("not an index")
        self.assertEqual(self.value(self.flags(), "Dirty"), "true")

    def test_outside_a_work_tree_is_clean(self):
        self.assertEqual(self.value(self.flags(cwd=os.path.join(self.d, ".git")), "Dirty"), "false")
        bare = os.path.join(self.d, "bare.git")
        self.git("clone", "-q", "--bare", self.d, bare)
        self.assertEqual(self.value(self.flags(cwd=bare), "Dirty"), "false")
        plain = tempfile.mkdtemp(prefix="sigil-ldflags-plain-")
        self.addCleanup(shutil.rmtree, plain, True)
        f = self.flags(cwd=plain, env=dict(ENV, GIT_CEILING_DIRECTORIES=os.path.dirname(plain)))
        self.assertEqual((self.value(f, "Hash"), self.value(f, "Dirty")), ("dev", "false"))

    def test_a_hostile_package_path_stops_the_build(self):
        for pkg in ("x$$(id>PWNED3)", "x'y", "a b"):
            r = self.make("sigil-ldflags", env=dict(ENV, SIGIL_PKG=pkg))
            self.assertNotEqual(r.returncode, 0, pkg)
            self.assertIn("SIGIL_PKG", r.stderr)
        self.assertEqual(self.pwned("PWNED3"), [])

    def test_a_fork_package_path_is_used(self):
        for pkg in ("example.com/fork/sigil_v2/go", "example.com/a+b/go~x"):
            f = self.flags(env=dict(ENV, SIGIL_PKG=pkg))
            self.assertIn(f"-X '{pkg}.Hash=", f)

    def project(self, body):
        p = os.path.join(self.d, "Makefile")
        with open(p, "w") as fh:
            fh.write(body.replace("MK", MK))
        return subprocess.run(["make", "-s"], cwd=self.d, env=ENV, capture_output=True, text=True, timeout=60)

    def test_the_include_keeps_the_projects_default_goal(self):
        r = self.project("include MK\nbuild:\n\t@printf 'built %s\\n' \"$(SIGIL_LDFLAGS)\"\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("built -X '"), r.stdout)
        r = self.project("all:\n\t@echo all\ninclude MK\n")
        self.assertEqual(r.stdout.strip(), "all")

    def test_the_package_set_before_the_include_is_used(self):
        r = self.project("SIGIL_PKG := example.com/fork/go\ninclude MK\nbuild:\n\t@printf '%s\\n' \"$(SIGIL_LDFLAGS)\"\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("-X 'example.com/fork/go.Hash=", r.stdout)

    def test_the_package_changed_after_the_include_stops_the_build(self):
        r = self.project("include MK\nSIGIL_PKG := example.com/fork/go\nbuild:\n\t@printf '%s\\n' \"$(SIGIL_LDFLAGS)\"\n")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("set it before the include", r.stderr)

    def test_the_environment_cannot_replace_a_checked_value_or_the_check(self):
        self.git("tag", "v1.2.3")
        env = dict(ENV, SIGIL_BRANCH="x'y", SIGIL_DESCRIBE="v1'$(id>PWNED5)", SIGIL_PKG_CHARS="a b ' $ ( ) >")
        f = self.flags(env=env)
        self.assertEqual(self.value(f, "Branch"), "main")
        self.assertRegex(self.value(f, "Describe"), r"^v1\.2\.3-0-g")
        r = self.make("sigil-ldflags", "sigil_strip=", "SIGIL_PKG=x'y")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.pwned("PWNED5"), [])

    def test_a_command_line_value_cannot_replace_a_checked_one(self):
        self.git("tag", "v1.2.3")
        f = self.flags("SIGIL_DESCRIBE=v1'$$(id>PWNED4)", "SIGIL_BRANCH=x'y")
        self.assertRegex(self.value(f, "Describe"), r"^v1\.2\.3-0-g")
        self.assertEqual(self.value(f, "Branch"), "main")
        self.assertEqual(self.pwned("PWNED4"), [])


if __name__ == "__main__":
    unittest.main()
