# Drag FX for Serpantinum

Drag a text document and little sheets of paper drift down. A Markdown file writes a heading and checks off two tasks. A ZIP opens along its seam, a movie unrolls into film, and a photo scatters into pixels. Unknown extensions get a little pixel companion whose shape and colour depend on the extension. Drag several files to mix their trails. Your file manager still draws the original drag icon and handles the drop.

![The Drag FX gallery and the particle and photo controls](preview.webp)

## Install and try it

Requires Serpantinum 2.8.0 or later. To install directly from this repository:

```sh
serpantinum plugin install MrModelOS/serpantinum-dragfx
```

Open **Settings → Plugins → Drag FX**. Click or drag an icon in the gallery to preview an effect. The gallery works without any permissions or other plugins.

To see trails on your desktop, enable **Effects while dragging**, allow **compositor** and **exec**, then drag a file in Ski or another Wayland application. You need Hyprland with Lua support (tested on 0.57.2) and Python 3. App-internal drags that do not use Wayland drag and drop are not visible to the plugin. Shelf is not required.

## Permissions and privacy

- **Compositor:** temporary, non-consuming mouse bindings track drags. A layer rule disables the compositor's resize animation only for Drag FX. Disabling desktop effects removes the bindings and disables the rule. No compositor files are edited.
- **Exec:** launches the bundled Python helper. It uses local Hyprland and Wayland sockets. A brief invisible surface checks offered formats and, if available, requests the URI list to identify file types. It rejects the drop. Paths stay in the helper. The visual layer does not take input.
- **Use colours from photos** is off by default. With Pillow installed, this option samples the first file if it is a local raster image up to 20 MiB and 24 megapixels. Only the palette goes to the shell. No photos are saved.

Drag FX does not read the clipboard, store a drag history, or send data over the network.

## Custom extensions

Save this as `bells.json` in `${XDG_CONFIG_HOME:-$HOME/.config}/serpantinum/plugins/mrmodel.dragfx/packs/` and disable and re-enable the plugin. Drag a `.bellmix` file to try the audio effect in gold.

```json
{
  "version": 1,
  "effects": [
    {"extensions": ["bellmix"], "effect": "audio", "color": "#FFB743"}
  ]
}
```

Built-in file types take precedence. Packs contain data only. See [packs.py](packs.py) for the effect names and limits. A `sprite` can be a rectangle of up to 16 × 16 characters, one string per row: `.` transparent, `*` effect colour, `#` outline, `W` white.

## По-русски

Откройте **Настройки → Плагины → Drag FX**. Нажмите на значок или потяните его, чтобы попробовать любой из 36 эффектов. У Markdown появляется список задач, в котором по очереди ставятся галочки. У незнакомых расширений свой пиксельный спутник. Для галереи не нужны разрешения. Полка для работы плагина не требуется.

Чтобы эффекты появлялись при переносе файлов, включите **Эффекты при перетаскивании** и разрешите `compositor` и `exec`. Нужны Serpantinum 2.8.0 или новее, Hyprland с Lua и Python 3. Плагин видит только переносы через Wayland. Попробуйте перетащить в Ski документ, архив или несколько разных файлов.

Временные привязки мыши не перехватывают клики. Локальный помощник проверяет предложенные форматы и список URI, но не принимает файлы. Пути не передаются в оболочку. Плагин не читает буфер обмена, не ведёт историю и не обращается к сети. Опция «Брать цвета из фото» по умолчанию выключена. Для неё нужен Pillow. Обрабатывается только первое локальное изображение размером до 20 МиБ и 24 Мп, если оно стоит первым в выделении.

## Local checks

```sh
serpantinum plugin validate "$PWD"
node --test tests/dragfx-*.cjs
python3 -I -B -m unittest discover -s tests -p 'test_dragfx*.py'
luac -p gesture.lua
```

[AGPL-3.0-or-later](LICENSE)
