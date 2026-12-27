# Gate of the Abyss

Web-based Gate of the Abyss game.

## Run the web build

From this directory, start a local HTTP server:

```powershell
python -m http.server 8765 --directory build/web
```

Open <http://127.0.0.1:8765> in a browser. Do not open `index.html` directly
with `file://`; the game loader needs to fetch its assets over HTTP.
The game plays a browser-compatible OGG rendering of the `Diablo - Tristram`
MIDI and generated sound effects; press `M` to mute or unmute them.

## Rebuild

Install the dependencies with `python -m pip install -r requirements.txt`.
On Windows PowerShell, enable UTF-8 before building:

```powershell
$env:PYTHONUTF8 = '1'
python -m pygbag --build --PYBUILD 3.12 --template default.tmpl .
```

The generated web files are written to `build/web`.
