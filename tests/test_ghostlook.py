"""python3 tests/test_ghostlook.py: runs in a throwaway home, never touches yours."""
import importlib.util, os, shutil, subprocess, sys, tempfile, unittest
import xml.etree.ElementTree as ET
from importlib.machinery import SourceFileLoader
from pathlib import Path

HOME = Path(tempfile.mkdtemp(prefix="ghostlook-test-"))
os.environ["HOME"] = str(HOME)
for var in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR", "GHOSTLOOK_WINDOW"):
    os.environ.pop(var, None)
os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/nonexistent"  # no reloads
sys.dont_write_bytecode = True
loader = SourceFileLoader("ghostlook", str(Path(__file__).parents[1] / "ghostlook"))
g = importlib.util.module_from_spec(importlib.util.spec_from_loader("ghostlook", loader))
loader.exec_module(g)
g.systemctl = lambda *a: None

CONFIG = "# mine\ntheme = Foo\nbackground = #0f111a\ncursor-color = #eab308\ngtk-custom-css = tabs.css\n"
THEME = "".join(f"palette = {i}=#{c}\n" for i, c in enumerate(
    "000000 cc0000 00cc00 cccc00 0066ff cc00cc 00cccc ffffff".split() * 2)) + \
    "background = #101020\nforeground = #eeeeee\ncursor-color = #ff00ff\n"
have_ghostty = shutil.which("ghostty") and shutil.which("gresource")


class Look(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(HOME / ".config", ignore_errors=True)
        g.GHOSTTY.mkdir(parents=True)
        self.conf = g.GHOSTTY / "config.ghostty"
        self.conf.write_text(CONFIG)
        (HOME / "T").write_text(THEME)
        self.paths = {"T": str(HOME / "T")}

    def test_theme_replaces_only_pinned_colors(self):
        text = g.render({"theme": "T"}, self.paths)
        self.assertIn("background = #101020", text)
        self.assertIn("cursor-color = #ff00ff", text)
        self.assertNotIn("foreground", text)  # not pinned, the theme already sets it

    def test_keeping_my_colors(self):
        text, css = g.files({"theme": "T", "colors": False, "opacity": .8}, self.paths)
        self.assertNotIn("background =", text)
        self.assertIsNone(css)
        g.write(text, css)
        self.assertEqual(g.load_look(), {"theme": "T", "colors": False, "opacity": .8})

    def test_tab_bar_css_only_when_the_user_has_css(self):
        self.assertIsNotNone(g.files({"theme": "T"}, self.paths)[1])
        self.conf.write_text("theme = Foo\n")
        text, css = g.files({"theme": "T"}, self.paths)
        self.assertIsNone(css)
        self.assertNotIn("gtk-custom-css", text)

    def test_snapshot_restores_both_files(self):
        g.write(*g.files({"theme": "T"}, self.paths))
        before = g.snapshot()
        g.write(None, None)
        self.assertEqual(g.snapshot(), (None, None))
        g.write(*before)
        self.assertEqual(g.snapshot(), before)

    def test_themed_window_leaves_everything_else_alone(self):
        g.write(*g.files({"theme": "T"}, self.paths))
        shared = (g.LOOK, g.CSS)
        before = [p.read_text() for p in (self.conf, *shared)]
        try:
            g.use_window(g.WINDOWS / "999999999.ghostty")
            g.write(*g.files({"theme": "T", "opacity": .5}, self.paths))
            self.assertIn("opacity = 0.50", g.LOOK.read_text())
            self.assertIn(str(g.CSS), g.LOOK.read_text())
            g.write(None, None)
        finally:
            g.LOOK, g.CSS = shared
        self.assertEqual([p.read_text() for p in (self.conf, *shared)], before)

    def test_reload_never_signals_a_process_that_is_not_ghostty(self):
        other, shared = subprocess.Popen(["sleep", "30"]), (g.LOOK, g.CSS)
        try:
            g.use_window(g.WINDOWS / f"{other.pid}.ghostty")
            g.reload()
            with self.assertRaises(subprocess.TimeoutExpired):
                other.wait(.3)
        finally:
            g.LOOK, g.CSS = shared
            other.kill(); other.wait()

    def test_themed_window_gives_up_global_shortcuts(self):
        self.conf.write_text("keybind = global:super+enter=toggle_quick_terminal\nkeybind = ctrl+t=new_tab\n")
        args = g.window_args("/x", True)
        self.assertEqual([a for a in args if "keybind" in a], ["--keybind=super+enter=unbind"])
        self.assertEqual(args[-3:], ["-e", str(g.SELF), "first"])

    def test_menu_tools_find_interpreters_only_the_shell_knows(self):
        """A `#!/usr/bin/env bun` tool, with bun on the PATH only through .bashrc."""
        hidden, bin_ = HOME / "hidden", HOME / ".local/bin"
        for d in (hidden, bin_):
            d.mkdir(parents=True, exist_ok=True)
        for path, text in ((hidden / "fakebun", "#!/bin/sh\necho it ran\n"), (bin_ / "fakefx", "#!/usr/bin/env fakebun\n")):
            path.write_text(text); path.chmod(0o755)
        for rc in (".bashrc", ".bash_profile"):
            (HOME / rc).write_text(f'echo noise\nexport PATH="{hidden}:$PATH"\n')
        out = subprocess.run([sys.executable, str(g.SELF), "run", "fakefx"], capture_output=True, text=True,
                             env={"HOME": str(HOME), "PATH": "/usr/bin:/bin", "SHELL": shutil.which("bash")})
        self.assertEqual(out.stdout, "it ran\n", out.stderr)

    @unittest.skipUnless(have_ghostty, "needs ghostty")
    def test_install_twice_then_uninstall(self):
        g.install(); once = self.conf.read_text()
        g.install()
        self.assertEqual(self.conf.read_text(), once)
        self.assertEqual(once.count("ghostlook.ghostty"), 1)
        g.uninstall()
        self.assertEqual(self.conf.read_text(), CONFIG)
        self.assertFalse(g.DROPIN.exists() or g.ENV.exists() or g.DATA.exists() or g.LINK.is_symlink())

    @unittest.skipUnless(have_ghostty, "needs ghostty")
    def test_menu_patch_only_adds_our_submenu(self):
        g.build()
        for file in ("surface.ui", "window.ui"):
            ours = ET.parse(next((g.DATA / "ui").rglob(file))).getroot()
            names = subprocess.run(["gresource", "list", shutil.which("ghostty")], capture_output=True, text=True).stdout.split()
            stock = ET.fromstring(subprocess.run(["gresource", "extract", shutil.which("ghostty"), next(
                n for n in names if n.endswith("/" + file))], capture_output=True).stdout)
            added = [(p, c) for p in ours.iter() for c in p if c.tag == "submenu" and c[0].text == "Appearance"]
            self.assertEqual(len(added), 1)
            added[0][0].remove(added[0][1])
            self.assertEqual(ET.tostring(ours), ET.tostring(stock))

    @unittest.skipUnless(have_ghostty, "needs ghostty")
    def test_tab_text_is_readable_in_every_theme(self):
        bad = []
        for name, path in g.themes().items():
            bg, fg, _ = g.palette(path)
            if g.contrast(bg, fg) >= 4.5 and g.contrast(bg, g.mix(bg, fg, .72)) < 2.5:
                bad.append(name)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        shutil.rmtree(HOME, ignore_errors=True)
