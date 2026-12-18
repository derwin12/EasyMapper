# EasyMapper

(The code and the commands are still called `seqmapper`.)

Map a vendor xLights sequence (`.xsqz`, `.zip` or `.xsq`) onto **your** layout and
render the `.fseq`, on your own machine.

EasyMapper does the mapping itself and hands the rendering to the xLights you already
have installed (`xLights --headless`). It doesn't change xLights or link against it.

## Using it

1. **Vendor sequence** (left): click *Browse…* and pick the package you bought.
2. **Your show folder** (right): *Browse…* to the folder that holds your `xlights_rgbeffects.xml`.
3. Click **Open & auto map**. The page shows how much of the vendor's work found a home, and
   *Where things go*: your layout (left) and the vendor's (right), drawn light by light from the front
   and coloured by the vendor row that drives each prop. Grey props get nothing of their own.
   Point at a prop or a row to trace where it goes.
4. Review the **Mapping** table. Low-confidence picks are marked; tick *Only rows to review* to see
   just those. Add or remove targets on any row, or ignore a vendor row.
5. **Save .xmap** to use the mapping in xLights' own Import dialog, or render the `.fseq` here.

### How it matches

Packages that include the vendor's `xlights_rgbeffects.xml` get the full matcher (`matcher.py`,
shared with the `vendor-mapping` skill of xlights-mcp-server). In short, it goes by:

- same names first, then prop type, size, shape and shared submodel names;
- whole-house groups by what they leave out, and by their place in the master view
  (a background is never mapped to your "Override" group);
- house lines by direction, measured in the layout (railings never follow verticals);
- singing faces: voices are shared over your singers, matrices stay matrices;
- groups before single props, and parts (submodels) like to like.

A bare `.xsq` without the vendor layout gets name-based suggestions only.

### Settings for your show

Put a `show_mapping.json` in your show folder for choices the names can't tell, used for every song:

```json
{"voices": {"Nelly Gnome": "female", "Nellis Gnome": "male"},
 "ignore_sources": [],
 "skip_targets": []}
```

`voices` matches your singers with the vendor's male and female ones (`Singing Tree Female`).

### Your changes are kept

Every change you make to a song's mapping (a target added or removed, a vendor row ignored) is saved
in the same file, under `songs` and the package's file name. Only the differences from auto map are kept,
so auto map can still improve the rest. Open the song again and your changes are laid back over it.
The Mapping card shows how many changes are kept; **Forget** drops them.

```json
{"songs": {"SS A-Christmas-Twist.zip": {
   "ignore_sources": [],
   "targets": {"AA Mega Tree": ["03.3.0Mod MEGA TREE 16 x 50"], "Arches-1-Left": []}}}}
```

`[]` means "leave this prop empty".

## Requirements

- xLights 2026.x installed (`--headless` support). It's found at the usual install
  location, or set `SEQMAPPER_XLIGHTS` to the executable.
- Python 3.11+
- Node 20+ (only to build or develop the UI)

## Run it

```powershell
# backend
cd backend
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"

# UI (build once; the backend serves it)
cd ..\frontend
npm install
npm run build

# start: open http://127.0.0.1:8765
..\backend\.venv\Scripts\seqmapper
```

### macOS

Run it from source as above (`.venv/bin/seqmapper`). Browse uses the Finder's own file and folder chooser.
xLights is sandboxed on a Mac and can only read folders it has opened before, so EasyMapper unpacks and renders
inside your show folder (see below). If a render still fails at once, open that show folder in xLights once.

### The desktop app (EasyMapper.exe / EasyMapper.app)

One program with its own window, for Windows or Mac: no Python or Node needed to run it. It uses the xLights you
have installed, as the browser version does.

```powershell
backend\.venv\Scripts\pip install -e "backend[app]"
backend\.venv\Scripts\python packaging\build_app.py      # -> dist\EasyMapper.exe
```

On a Mac the same command (`backend/.venv/bin/python packaging/build_app.py`) makes `dist/EasyMapper.app` and
`dist/EasyMapper-mac.zip`. Each system's app has to be built on that system.

Releases are built by GitHub Actions (`.github/workflows/release.yml`): push a tag such as `v0.2.0` and the
tested `EasyMapper.exe` and `EasyMapper-mac.zip` (Apple Silicon) are attached to a new GitHub Release. *Run
workflow* by hand builds both without releasing. The Mac app is not signed by Apple: the first start needs
*System Settings > Privacy & Security > Open Anyway*.
xLights runs sandboxed on a Mac and may only read folders opened in it, so there the app unpacks and renders in a
hidden `.easymapper` folder inside your show folder (cleared after a day) instead of its own working folder.

If xLights is installed somewhere unusual, the page shows **Find xLights…**; the program you pick (on a Mac, `xLights.app`) is remembered.

`seqmapper-app` runs the same window from source. Without a window library it opens your browser instead.
A log goes to `%LOCALAPPDATA%\seqmapper\easymapper.log`.

### Develop

- Backend: `cd backend && .venv\Scripts\seqmapper` (port 8765, `SEQMAPPER_PORT` to change)
- UI with hot reload: `cd frontend && npm run dev` (http://localhost:5173, proxies `/api`)
- Tests: `cd backend && .venv\Scripts\python -m pytest`
- Real render test against installed xLights: set `SEQMAPPER_IT=1` and run pytest again

Working files (extracted packages, staged show folders, renders) go to
`%LOCALAPPDATA%\seqmapper` (`SEQMAPPER_WORK` to change). The only file written to your
show folder is `show_mapping.json`, which keeps your changes (see below).

## Scorecard

`python -m seqmapper.scorecard <show folder> <folder with packages>` maps every package onto your layout and
onto the vendor's own layout (which should come back close to 100%). Run it before and after changing the matcher.

## How it works

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Changing the matcher or releasing: [docs/DEVELOPING.md](docs/DEVELOPING.md).
