# RA : Game Downloader

A desktop app to search and download games. Minimal dark UI, built with Python and PyQt6.

**Developer:** Reza Afrasyabi · [rezaafrasyabi.com](https://rezaafrasyabi.com)

---

## Features

- Search games from a built-in list
- View game info and open download pages
- Download manager: select required/optional parts, choose folder, resume support
- Modern minimal dark theme

## Free downloadable games

All games in `game_list.json` are available to download **for free** via RA Game Downloader. Examples:

- Grand Theft Auto V
- The Genesis Order
- Marvel’s Spider-Man 2
- Red Dead Redemption 2
- The Last of Us Part II Remastered
- The Last of Us Part I
- Forza Horizon 5
- Clair Obscur: Expedition 33
- Ghost of Tsushima Director’s Cut
- Cyberpunk 2077
- God of War Ragnarök
- Call of Duty: Modern Warfare 3
- Call of Duty: Vanguard
- Uncharted: Legacy of Thieves Collection
- Assassin’s Creed Mirage
- Elden Ring
- Grand Theft Auto IV Complete Edition
- Rise of the Ronin
- Mortal Kombat 1 (Switch)
- FIFA 23
- Days Gone
- House Party
- Honey Select 2 Libido
- God of War (2018)
- Hitman: World of Assassination
- Marvel’s Spider-Man Remastered
- WWE 2K25
- Red Dead Redemption (PC)

## Requirements

- Python 3.9+
- Windows (tested on Windows 10/11)

## Install & Run (from source)

1. Clone or download this repository.
2. Create a virtual environment (recommended):
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Ensure `game_list.json` is in the same folder as `main.py`.
5. Run:
   ```bash
   python main.py
   ```

## Project layout

```
.
├── main.py            # Application entry and UI
├── game_list.json     # Game list (required at run/build)
├── requirements.txt   # Python dependencies
└── .gitignore
```

## Version

See `__version__` in `main.py` (e.g. 2.0). Update it before releasing a new build.

## License

All rights reserved. See [rezaafrasyabi.com](https://rezaafrasyabi.com) site for terms.

