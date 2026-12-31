# ghostlook 👻🎨

**Change how Ghostty looks from Ghostty's own menu.**

![Ghostty's right-click menu with an Appearance submenu: Themes, Shaders, Reactive Shaders](docs/menu.png)

Right-click the terminal, choose **Appearance › Themes…**, and every open window changes as you move through the list.

![The theme picker applying Dracula and Gruvbox Light to every window](docs/picker.png)

- **A real menu entry**, in the right-click menu and the ☰ menu. No patched or rebuilt Ghostty.
- **Live.** You see each theme on your own windows, not on a sample. `Esc` puts everything back.
- **The whole theme.** Colors pinned in your config (a `background`, a `cursor-color`) normally win over any theme. ghostlook swaps those too, and recolors your custom tab bar CSS, keeping its shapes.
- **Your config stays yours.** It gains two include lines. Your choices live in a separate file, and uninstalling removes it all.

## Install

Linux, Ghostty 1.4 and Python 3.9 or newer. Nothing else to download.

```sh
git clone https://github.com/etensor/ghostlook
cd ghostlook
./ghostlook install
```

Keep the folder where it is. The menu appears once Ghostty has fully restarted: log out and in, or run this, which **closes all your Ghostty windows**:

```sh
systemctl --user restart app-com.mitchellh.ghostty.service
```

The picker works right away: run `ghostlook`.

## The picker

| Key | Does |
|---|---|
| type, `↑` `↓` | search, try themes |
| `←` `→` | opacity |
| `Tab` | all, dark, light, favorites |
| `Ctrl+F` | favorite |
| `Ctrl+T` | the theme's colors, or the ones pinned in your config |
| `Ctrl+R` | back to your config |
| `Enter` `Esc` | keep, cancel |

For scripts: `ghostlook set "Rose Pine"` and `ghostlook reset`.

If you have [ghostfx](https://github.com/etensor/ghostfx) or [afterglow](https://github.com/etensor/afterglow), the menu gets **Shaders…** and **Reactive Shaders…** too.

## How it works

Ghostty's menus are GTK interface files stored inside its program file, and GLib can swap such files at startup (`G_RESOURCE_OVERLAYS`). Each time Ghostty's systemd service starts, ghostlook takes the menus from the Ghostty you have installed, adds one submenu and hands them back. If an update changes them too much to recognize, Ghostty simply shows its normal menus.

The menu needs Ghostty to be started by its systemd user service, which is how desktop launchers start it on most distributions. If yours doesn't, the picker still works.

## Uninstall

```sh
./ghostlook uninstall
```

## Tests

```sh
python3 tests/test_ghostlook.py
```

They run in a throwaway home folder.

MIT licensed. Not affiliated with Ghostty.
