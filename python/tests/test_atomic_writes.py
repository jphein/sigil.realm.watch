"""#21 item 3: published metadata (.git_info from deploy-banner.sh, version.json from static/build.sh) is written through a
temp file in the same directory and a rename, so a reader never sees half a file and a failed write leaves the old one.
The behavioural witness: a file hard-linked to the old one is untouched, where writing in place changed it too.

Run: python3 -m unittest discover -s python/tests
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "git and bash needed")
class AtomicMetadataTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="sigil-atomic-")
        self.addCleanup(shutil.rmtree, self.d, True)
        for args in (["init", "-q"], ["commit", "-q", "--allow-empty", "-m", "x"]):
            subprocess.run(["git", *args], cwd=self.d, env=GIT_ENV, check=True, capture_output=True)

    def linked(self, path):
        with open(path, "w") as f:
            f.write("OLD\n")
        other = path + ".other"
        os.link(path, other)
        return other

    def leftovers(self, d):
        return sorted(n for n in os.listdir(d) if n.startswith(".") and n not in (".git", ".git_info", ".git_info.other"))

    def test_git_info_is_replaced_not_rewritten_in_place(self):
        out = os.path.join(self.d, ".git_info")
        other = self.linked(out)
        subprocess.run(["bash", "-c", 'source "$1" && realm_sigil_git_info "$2"', "_", os.path.join(ROOT, "deploy-banner.sh"),
                        out], cwd=self.d, env=GIT_ENV, check=True, capture_output=True, timeout=60)
        with open(other) as f:
            self.assertEqual(f.read(), "OLD\n")
        with open(out) as f:
            self.assertIn("hash", json.load(f))
        self.assertEqual(self.leftovers(self.d), [])

    def test_version_json_is_replaced_not_rewritten_in_place(self):
        site = os.path.join(self.d, "site")
        os.makedirs(site)
        other = self.linked(os.path.join(site, "version.json"))
        r = subprocess.run(["bash", os.path.join(ROOT, "static", "build.sh"), "--name", "n", "--description", "d",
                            "--realm", "fantasy", "--repo", "https://example.invalid/r", "--dir", site],
                           cwd=self.d, env=GIT_ENV, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(other) as f:
            self.assertEqual(f.read(), "OLD\n")
        with open(os.path.join(site, "version.json")) as f:
            self.assertEqual(json.load(f)["name"], "n")
        self.assertEqual(sorted(os.listdir(site)), ["version.json", "version.json.other"])


if __name__ == "__main__":
    unittest.main()
