# Alpaca Ecosystem Backup

[English](#english) · [Bahasa Indonesia](#bahasa-indonesia)

## English

This is the Linux terminal setup I use every day. In Ghostty, Pinfetch shows system information at the top, Sonora plays music on the right, and a small city appears when the prompt on the left is idle. There are cats in all three panes.

When moving to another laptop, choose from **15 modules**. You can install just the Kota animation, set up all the panes, or bring over individual apps.

[Gallery](#gallery) · [Move to a new laptop](#move-to-a-new-laptop) · [Included modules](#included-modules) · [System requirements](REQUIREMENTS.md) · [Shortcuts](#ghostty-shortcuts) · [Partial checkout](#partial-checkout) · [License and credits](#license-and-credits)

![Ghostty and tmux with Pinfetch at the top and Sonora on the right](desktop-efficiency-20261217/final-terminal.png)

*Ghostty with the Rosé Pine Moon theme, Pinfetch, and Sonora.*

**Pinfetch** is a collaboration between [SweetAlpac4](https://github.com/SweetAlpac4) and [Napoleonnnnn](https://github.com/Napoleonnnnn). The original code is in [Napoleonnnnn/kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch). This backup includes the [version integrated with Ghostty, tmux, and Zsh](terminal/pinfetch/).

### Gallery

Click an image to see it at full size.

| Alpaca Git | Alpaca Feed | Alpaca Splash |
| --- | --- | --- |
| [![Git status and commit history in a test worktree](docs/previews/alpaca-git.png)](docs/previews/alpaca-git.png) | [![Alpaca Feed timeline with articles and a preview pane](docs/previews/alpaca-feed.png)](docs/previews/alpaca-feed.png) | [![Mayrell above green hills on the GNOME startup card](docs/previews/alpaca-splash.png)](docs/previews/alpaca-splash.png) |
| Worktrees, staging, and history in Alpaca Mode. [Install or restore](apps/alpaca-feed/) | RSS, Atom, and GitHub activity. [Feed guide](https://github.com/SweetAlpac4/alpaca-git/blob/main/FEED.md) *(requires repository access)* | Mayrell greets you while an app starts. [Install or restore](apps/alpaca-splash/) · [Source repository](https://github.com/SweetAlpac4/alpaca-splash) |

| Catur | Pintasan |
| --- | --- |
| [![A local chess game in Ghostty](docs/previews/catur.png)](docs/previews/catur.png) | [![Pintasan command catalog showing lyrics search results](docs/previews/pintasan.png)](docs/previews/pintasan.png) |
| [Catur guide](apps/catur/) | [Pintasan guide](terminal/pintasan/) |

| Kota | Ladybird |
| --- | --- |
| [![A bayside city in a Ghostty pane](desktop-efficiency-20261217/final-city.png)](desktop-efficiency-20261217/final-city.png) | [![Ladybird new tab with the Rosé Pine theme](apps/ladybird/preview.png)](apps/ladybird/preview.png) |
| Run `kota demo` or [watch the 36-second animation](docs/kota.gif). | [Theme and window controls guide](apps/ladybird/) |

| Ramtop · Memory Inspector | Ramtop · Anonymous memory |
| --- | --- |
| [![Physical RAM with the anonymous memory segment highlighted](docs/previews/ramtop-memory.png)](docs/previews/ramtop-memory.png) | [![Processes ranked by anonymous PSS with the readable PID count](docs/previews/ramtop-anonymous.png)](docs/previews/ramtop-anonymous.png) |
| Pick a slice or its label in **RAM fisik**. [Ramtop guide](apps/ramtop/) | **Anonim** shows which processes account for the largest shares and how much remains unexplained. |

**Headless music with Sonora** · Run `spotify-panel --local ~/Music --headless` to play local music without opening the panel. Use `spotify-panel --remote pause` from another terminal. For Spotify, quit Sonora desktop and run `spotify-panel --spotify-sonora` with an existing Flatpak pairing. Press `p` to pick a playlist, then `S` to shuffle or `0` to play in order. Press `1` in the player to [repeat one track](terminal/sonora/#mode-putar). The optional Rust visualizer falls back to Python if the worker fails. [Setup and updates](terminal/sonora/) · [Live Spotify benchmark](docs/sonora-spotify-live-ab.md) · [Headless audit](docs/sonora-headless-audit.md)

### Move to a new laptop

Install **Git and Python 3.11 or newer** on Linux and run the setup as a regular user. The setup was tested on Ubuntu 26.04 x86-64. Some modules ship executables built for specific architectures and library versions. Check the [requirements for your chosen modules](REQUIREMENTS.md) before installing.

```sh
git clone https://github.com/SweetAlpac4/alpaca-ecosystem-backup.git
cd alpaca-ecosystem-backup
./restore.py --pick
```

1. Enter module numbers or names, such as `1 2 3 4 5 7` or `terminal mayrell`. Both select the five terminal modules and the Mayrell kit for Codex.
2. Review the destination and the modules selected for installation. The menu also prints the equivalent command so you can save it for the next laptop.
3. Type `y` to install your selection. Press Enter with an empty input to cancel.

<details>
<summary>Restore menu screenshot</summary>

![Restore menu with terminal and app modules](docs/previews/restore.png)

</details>

In an interactive terminal, `./restore.py` opens the menu directly. Run `./restore.py --list` to list modules. Add `--dry-run` to preview the restore without writing files.

Open a new tab after installation. If a command is unavailable, run `export PATH="$HOME/.local/bin:$PATH"` and add the line to `~/.zshrc` or `~/.bashrc`. Pinfetch already sets this up for Zsh.

### Included modules

The `terminal` group covers modules 1–5, and `apps` covers modules 6–15. Select a module name for installation, configuration, and usage instructions.

| No. | Module | Includes | Try after installing |
|---|---|---|---|
| 1 | [ghostty](terminal/ghostty/) | Rosé Pine Moon theme with Seigaiha, Contour, or plain backgrounds | `latar status` |
| 2 | [pinfetch](terminal/pinfetch/) | Top pane with a calico cat, system information, GitHub calendar, tmux, and Zsh startup | `pinfetch doctor` |
| 3 | [kota](terminal/kota/) | A bayside city animation with local time, moon phases, and optional weather | `kota demo` |
| 4 | [sonora](terminal/sonora/) | Spotify via Soloist or Sonora desktop, local playback, playlists, artwork, lyrics and spectrum | `spotify-panel` |
| 5 | [pintasan](terminal/pintasan/) | Searchable command catalog and F1 help in tmux | `pintasan catur` |
| 6 | [catur](apps/catur/) | Chess TUI with four offline bots, Lichess, PGN, and game replays | `catur bot acak` |
| 7 | [mayrell](apps/mayrell/) | UI patch, theme, and mascot for the Codex CLI 0.177.4 TUI | `codex` after [activation](apps/mayrell/#bangun-dan-aktifkan) |
| 8 | [nonton](apps/nonton/) | mpv video player in a pane, in ASCII mode, or in a separate window | `nonton ~/Videos` |
| 9 | [web](apps/web/) | TextSurfer text browser and an option to use Firefox | `web --version` |
| 10 | [wa](apps/wa/) | WhatsApp through Send-rs with an emoji picker | `wa --mock` |
| 11 | [ramtop](apps/ramtop/) | Interactive RAM chart, per-process breakdown, PSS history, and controls to stop apps | `Ctrl+Alt+M` in GNOME or `ramtop` |
| 12 | [ladybird](apps/ladybird/) | Rosé Pine new tab, macOS-style controls, tab hibernation, and RAMtop integration | Close Ladybird, then run `ladybird-rose apply` and `ladybird-controls apply` |
| 13 | [zapfast](apps/zapfast/) | Ghostty Rosé Pine Moon palette and Kucing dan Kota chat wallpaper | Quit ZapFast completely, run `./restore.py --only zapfast`, then reopen it |
| 14 | [Alpaca Git and Feed](apps/alpaca-feed/) | GitHub workspace, LazyGit, RSS, and Atom from a separate private repository | `alpaca-git` or `alpaca-feed` |
| 15 | [Alpaca Splash](apps/alpaca-splash/) | Optional Mayrell startup splash for GNOME Shell 50 from a separate repository | Enable **Alpaca Splash** in GNOME Extensions |

To restore the Ladybird and RAMtop integration, run `./restore.py --only ladybird ramtop` and activate Ladybird as shown in the table. Right-click the cat icon to check RAM usage and configure automatic tab hibernation.

**Mayrell for Codex CLI** changes the look of the Codex terminal UI. The installer copies the kit to `~/.local/share/codex-mayrell/`. Follow the [build, activation, and rollback guide](apps/mayrell/#bangun-dan-aktifkan) to use it.

### Ghostty shortcuts

For the [three-pane session](terminal/pinfetch/#contoh-sesi-lengkap), install the [terminal dependencies](REQUIREMENTS.md#pinfetch), run `./restore.py --only terminal`, and open a new Ghostty tab. Pinfetch starts tmux in Zsh. You can also run Kota, Sonora, and Pintasan separately using the commands in the module table.

| Where | Action | Result |
|---|---|---|
| Top pane | Click the calico cat | The cat steps aside if it covers the information. |
| Left shell | Leave the prompt empty for 60 seconds | Kota appears. Type to return to the shell and keep your first keystroke. |
| Left shell | `fv` | Hide or show the top pane. |
| Right pane | `o`, then `/` | Open Sonora and search for a song. When Sonora closes, the orange cat sleeps on the radio. |
| Right pane | `Space`, `l`, `v` | Play or pause, show lyrics, or view the audio spectrum. |
| Any pane | `Ctrl+b`, release, then `g` | Switch from system information to the GitHub contribution calendar after running `gh auth login`. |
| Any pane | `Ctrl+b`, release, then `v` | Switch the Ghostty background pattern. |
| Any pane | `Ctrl+b`, release, then `Shift+s` | Close or reopen the Sonora pane. |
| Any pane | `F1` | Search shortcuts with terms such as `lirik`, `emoji`, or `subtitle`. |

### Install from the command line

| Goal | Command |
|---|---|
| Preview a selection | `./restore.py --only pinfetch kota --dry-run` |
| Update installed panels without changing tmux, Zsh or artwork | `./restore.py --only pinfetch sonora --runtime-only` |
| Top pane only | `./restore.py --only pinfetch` |
| Catur and video player only | `./restore.py --only catur nonton` |
| Full terminal setup with Mayrell | `./restore.py --only terminal mayrell` |
| Both desktop app themes | `./restore.py --only ladybird zapfast` |
| Alpaca Splash for GNOME | `./restore.py --only alpaca-splash --install-deps` |
| Full terminal setup except the music pane | `./restore.py --only terminal --exclude sonora` |
| Apps only | `./restore.py --only apps` |
| Everything except WhatsApp and Web | `./restore.py --all --exclude wa web` |
| All modules | `./restore.py --all` |
| Test an installation in a temporary directory | `./restore.py --all --home "$(mktemp -d)"` |

The `--only` and `--all` flags start restoring the selection immediately. The standard restore runs offline once the module files are downloaded. Pass `--install-deps` to let Web, Nonton, Alpaca Git, and Alpaca Splash fetch source or dependencies. An offline restore sets up a launcher that fetches Alpaca Git on first use and keeps any existing binaries. To fetch a specific Git revision immediately, run `./restore.py --only alpaca-git --alpaca-git-rev SHA --install-deps`. An offline restore skips Alpaca Splash unless `ALPACA_SPLASH_SOURCE` points to a local Git checkout. See the [Splash guide](apps/alpaca-splash/) for activation and revision selection. Install system packages and desktop apps separately.

### GNOME Software search

To keep the Super overview from querying the GNOME Software catalog when you search for an app, run `./config/gnome-software-search.py disable` from a GNOME session. Use `status` to check the current setting and `enable` to re-enable the catalog.

The [script](config/gnome-software-search.py) uses system Python and PyGObject (`python3-gi` on Ubuntu). This optional setting is separate from `restore.py --all`. Other search providers, app launchers, and login-time update checks follow your system settings.

### Partial checkout

Save bandwidth by checking out only the modules you need. This example fetches Web and Kota.

```sh
git clone --filter=blob:none --sparse https://github.com/SweetAlpac4/alpaca-ecosystem-backup.git
cd alpaca-ecosystem-backup
git sparse-checkout set apps/web terminal/kota
./restore.py --only web kota
```

To add Catur, run `git sparse-checkout add apps/catur` followed by `./restore.py --only catur`. The menu marks modules that have yet to be downloaded. Run `git sparse-checkout disable` to fetch everything.

### Update and keep your settings

Run `git pull --ff-only`, then repeat `./restore.py --pick` or use `./restore.py --only` with the modules you want to update. The installer saves copies of replaced files under `~/.local/state/backup/before-restore-*/`.

- Pinfetch is the only module that adds a startup block to `.zshrc`. Updates keep your settings in `~/.config/pinfetch/config` and `boxes.conf`.
- Ghostty keeps your background selection. Catur keeps its configuration, theme, and local games. WhatsApp keeps its local profile.
- On a new laptop, sign in again to the services you use, including GitHub, Codex, Sonora, and Lichess. Relink WhatsApp from your phone. Copy videos, PGN files, and saved games separately as needed.
- Keep tokens, sessions, caches, weather location, profiles, and local backups outside Git.

To test installation from a full checkout, run `python3 -B -m unittest discover -s tests -v`. The tests use temporary directories.

### License and credits

The [MIT license](LICENSE) covers SweetAlpac4's original code and documentation in this backup. Third-party components and assets follow their respective licenses.

- [kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch) includes the [MIT license for the Pinfetch contributors](terminal/pinfetch/runtime/LICENSE).
- Chess TUI code is licensed under [GPLv3](apps/catur/LICENSE). The parts of the Mayrell patch derived from Codex are licensed under [Apache 2.0](apps/mayrell/patches/CODEX-LICENSE).
- See [third-party sources and credits](THIRD_PARTY.md) for Tenor GIFs, Ubuntu packages, TextSurfer, Send-rs, and other components. Third-party GIFs follow their own terms.

## Bahasa Indonesia

Ini setup terminal Linux yang kupakai sehari-hari. Di Ghostty, Pinfetch menampilkan info sistem di atas, Sonora memutar musik di kanan, dan kota kecil muncul saat prompt di kiri menganggur. Ada kucing di ketiga panel.

Saat pindah laptop, pilih sendiri dari **15 modul**. Kamu bisa mengambil animasi Kota saja, memasang semua panel, atau membawa aplikasi tertentu. Modul yang dilewati tetap seperti semula.

[Galeri](#galeri) · [Pindah laptop](#pindah-laptop) · [Isi backup](#isi-backup) · [Kebutuhan sistem](REQUIREMENTS.md) · [Pintasan](#pintasan-di-ghostty) · [Unduh sebagian](#unduh-sebagian-repo) · [Lisensi dan kredit](#lisensi-dan-kredit)

![Ghostty dan tmux dengan panel Pinfetch di atas dan Sonora di kanan](desktop-efficiency-20261217/final-terminal.png)

*Ghostty dengan tema Rosé Pine Moon, Pinfetch, dan Sonora.*

**Pinfetch** adalah proyek kolaborasi [SweetAlpac4](https://github.com/SweetAlpac4) dan [Napoleonnnnn](https://github.com/Napoleonnnnn). Kode asalnya ada di [Napoleonnnnn/kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch). Backup ini menyertakan [versi yang terintegrasi dengan Ghostty, tmux dan Zsh](terminal/pinfetch/).

### Galeri

Klik gambar untuk membuka versi penuh.

| Alpaca Git | Alpaca Feed | Alpaca Splash |
| --- | --- | --- |
| [![Status Git dan riwayat commit dari worktree uji](docs/previews/alpaca-git.png)](docs/previews/alpaca-git.png) | [![Timeline Alpaca Feed dengan artikel dan panel preview](docs/previews/alpaca-feed.png)](docs/previews/alpaca-feed.png) | [![Mayrell di atas bukit hijau pada kartu startup GNOME](docs/previews/alpaca-splash.png)](docs/previews/alpaca-splash.png) |
| Worktree, staging dan riwayat di Alpaca Mode. [Pasang atau pulihkan](apps/alpaca-feed/#bahasa-indonesia) | RSS, Atom dan aktivitas GitHub. [Panduan Feed](https://github.com/SweetAlpac4/alpaca-git/blob/main/FEED.md#bahasa-indonesia) *(perlu akses repo)* | Mayrell menyambutmu saat aplikasi mulai dibuka. [Pasang atau pulihkan](apps/alpaca-splash/#bahasa-indonesia) · [Repo sumber](https://github.com/SweetAlpac4/alpaca-splash) |

| Catur | Pintasan |
| --- | --- |
| [![Partai catur lokal di Ghostty](docs/previews/catur.png)](docs/previews/catur.png) | [![Katalog Pintasan dengan hasil pencarian lirik](docs/previews/pintasan.png)](docs/previews/pintasan.png) |
| [Panduan Catur](apps/catur/) | [Panduan Pintasan](terminal/pintasan/) |

| Kota | Ladybird |
| --- | --- |
| [![Kota tepi teluk di panel Ghostty](desktop-efficiency-20261217/final-city.png)](desktop-efficiency-20261217/final-city.png) | [![Tab baru Ladybird dengan tema Rosé Pine](apps/ladybird/preview.png)](apps/ladybird/preview.png) |
| Jalankan `kota demo` atau [lihat animasi 36 detik](docs/kota.gif). | [Panduan tema dan kontrol jendela](apps/ladybird/) |

| Ramtop · Memory Inspector | Ramtop · Memori anonim |
| --- | --- |
| [![Diagram RAM fisik dengan segmen Anonim disorot](docs/previews/ramtop-memory.png)](docs/previews/ramtop-memory.png) | [![Peringkat proses berdasarkan PSS anonim dan jumlah PID yang terbaca](docs/previews/ramtop-anonymous.png)](docs/previews/ramtop-anonymous.png) |
| Klik segmen atau nama kategori di **RAM fisik**. [Panduan Ramtop](apps/ramtop/#bahasa-indonesia) | **Anonim** menampilkan proses dengan kontribusi terbesar dan berapa banyak RAM yang belum bisa ditelusuri. |

**Musik headless dengan Sonora** · Jalankan `spotify-panel --local ~/Music --headless` untuk memutar musik lokal tanpa membuka panel. Gunakan `spotify-panel --remote pause` dari terminal lain. Untuk Spotify, tutup Sonora desktop lalu jalankan `spotify-panel --spotify-sonora` dengan pairing Flatpak yang sudah ada. Tekan `p` untuk memilih playlist, lalu `S` untuk acak atau `0` untuk berurutan. Tekan `1` di pemutar untuk [mengulang satu lagu](terminal/sonora/#mode-putar). Visualizer Rust opsional beralih otomatis ke Python jika worker gagal. [Panduan pemasangan dan pembaruan](terminal/sonora/) · [Benchmark Spotify live](docs/sonora-spotify-live-ab.md) · [Audit headless](docs/sonora-headless-audit.md)

### Pindah laptop

Siapkan **Git dan Python 3.11+** di Linux. Jalankan sebagai pengguna biasa. Setup ini diuji di Ubuntu 26.04 x86-64. Beberapa modul membawa program siap pakai untuk arsitektur dan versi pustaka tertentu. Cek [kebutuhan modul pilihanmu](REQUIREMENTS.md) sebelum memasang.

```sh
git clone https://github.com/SweetAlpac4/alpaca-ecosystem-backup.git
cd alpaca-ecosystem-backup
./restore.py --pick
```

1. Ketik nomor atau nama modul, misalnya `1 2 3 4 5 7` atau `terminal mayrell`. Keduanya memilih lima modul terminal dan kit Mayrell untuk Codex.
2. Periksa folder tujuan dan daftar yang akan dipasang. Menu juga mencetak perintah yang bisa disimpan untuk laptop berikutnya.
3. Ketik `y` untuk memasang pilihan. Tekan Enter tanpa mengetik apa pun untuk batal.

<details>
<summary>Lihat screenshot menu restore</summary>

![Menu restore dengan pilihan modul terminal dan aplikasi](docs/previews/restore.png)

</details>

Di terminal interaktif, `./restore.py` langsung membuka menu. Gunakan `./restore.py --list` untuk melihat daftar saja. Tambahkan `--dry-run` untuk melihat rencana tanpa menulis berkas.

Setelah pemasangan, buka tab baru. Jika perintah belum dikenali, jalankan `export PATH="$HOME/.local/bin:$PATH"` dan tambahkan baris itu ke `~/.zshrc` atau `~/.bashrc`. Pinfetch sudah mengaturnya untuk Zsh.

### Isi backup

Grup `terminal` berisi modul 1–5 dan `apps` berisi modul 6–15. Klik nama modul untuk petunjuk pemasangan, pengaturan, dan pemakaian.

| No. | Modul | Isi | Coba setelah pemasangan |
|---|---|---|---|
| 1 | [ghostty](terminal/ghostty/) | Tema Rosé Pine Moon dan latar Seigaiha, Kontur atau polos | `latar status` |
| 2 | [pinfetch](terminal/pinfetch/) | Panel atas dengan si belang, info sistem, kalender GitHub, tmux dan startup Zsh | `pinfetch doctor` |
| 3 | [kota](terminal/kota/) | Animasi kota tepi teluk mengikuti jam lokal, fase bulan dan cuaca opsional | `kota demo` |
| 4 | [sonora](terminal/sonora/) | Spotify lewat Soloist atau Sonora desktop, musik lokal, playlist, sampul, lirik dan spektrum | `spotify-panel` |
| 5 | [pintasan](terminal/pintasan/) | Katalog perintah yang bisa dicari dan bantuan F1 di tmux | `pintasan catur` |
| 6 | [catur](apps/catur/) | Chess TUI, empat bot luring, Lichess, PGN dan tayangan ulang partai | `catur bot acak` |
| 7 | [mayrell](apps/mayrell/) | Patch tampilan, tema dan maskot untuk TUI Codex CLI 0.177.4 | `codex` setelah [aktivasi](apps/mayrell/#bangun-dan-aktifkan) |
| 8 | [nonton](apps/nonton/) | Pemutar video mpv di panel, mode ASCII atau jendela terpisah | `nonton ~/Videos` |
| 9 | [web](apps/web/) | Browser teks TextSurfer dan opsi Firefox | `web --version` |
| 10 | [wa](apps/wa/) | WhatsApp lewat Send-rs dan pemilih emoji | `wa --mock` |
| 11 | [ramtop](apps/ramtop/#bahasa-indonesia) | Diagram RAM interaktif, rincian per proses, riwayat PSS, dan tombol untuk menghentikan aplikasi | `Ctrl+Alt+M` di GNOME atau `ramtop` |
| 12 | [ladybird](apps/ladybird/) | Tab baru Rosé Pine, tombol ala macOS, hibernasi tab dan integrasi RAMtop | Tutup Ladybird lalu jalankan `ladybird-rose apply` dan `ladybird-controls apply` |
| 13 | [zapfast](apps/zapfast/) | Palet Ghostty Rosé Pine Moon dan wallpaper chat Kucing dan Kota | Keluar penuh dari ZapFast, jalankan `./restore.py --only zapfast`, lalu buka lagi |
| 14 | [Alpaca Git dan Feed](apps/alpaca-feed/#bahasa-indonesia) | Workspace GitHub, LazyGit, RSS dan Atom dari repo privat terpisah | `alpaca-git` atau `alpaca-feed` |
| 15 | [Alpaca Splash](apps/alpaca-splash/#bahasa-indonesia) | Splash startup Mayrell opsional untuk GNOME Shell 50 dari repo terpisah | Aktifkan **Alpaca Splash** lewat GNOME Extensions |

Untuk memulihkan integrasi kedua aplikasi, jalankan `./restore.py --only ladybird ramtop` dan aktifkan Ladybird sesuai tabel. Klik kanan ikon kucing untuk melihat pemakaian RAM dan mengatur hibernasi otomatis.

**Mayrell untuk Codex CLI** mengubah tampilan terminal bawaan Codex. Installer menyalin kit ke `~/.local/share/codex-mayrell/` dan membiarkan instalasi Codex saat ini tetap berjalan. Ikuti [panduan kompilasi, aktivasi dan rollback](apps/mayrell/#bangun-dan-aktifkan) untuk memakainya.

### Pintasan di Ghostty

Untuk [sesi tiga panel](terminal/pinfetch/#contoh-sesi-lengkap), siapkan [dependensi terminal](REQUIREMENTS.md#pinfetch), pasang `./restore.py --only terminal` dan buka tab Ghostty baru. Pinfetch memulai tmux di Zsh. Kota, Sonora dan Pintasan juga bisa dijalankan sendiri dengan perintah di tabel.

| Lokasi | Tindakan | Hasil |
|---|---|---|
| Panel atas | Klik kucing putih belang tiga | Si belang menepi kalau menutupi informasi. |
| Shell kiri | Biarkan prompt kosong 60 detik | Kota muncul. Ketik untuk kembali tanpa kehilangan huruf pertama. |
| Shell kiri | `fv` | Sembunyikan atau tampilkan panel atas. |
| Panel kanan | `o`, lalu `/` | Buka Sonora dan cari lagu. Saat Sonora tutup, si oren tidur di atas radio. |
| Panel kanan | `Spasi`, `l`, `v` | Putar atau jeda, tampilkan lirik, atau lihat spektrum audio. |
| Semua panel | `Ctrl+b`, lepas, lalu `g` | Ganti info sistem dengan kalender kontribusi GitHub setelah `gh auth login`. |
| Semua panel | `Ctrl+b`, lepas, lalu `v` | Ganti motif latar Ghostty. |
| Semua panel | `Ctrl+b`, lepas, lalu `Shift+s` | Tutup atau buka kembali panel Sonora. |
| Semua panel | `F1` | Cari pintasan dengan kata seperti `lirik`, `emoji` atau `subtitle`. |

### Pasang langsung lewat perintah

| Tujuan | Perintah |
|---|---|
| Pratinjau pilihan | `./restore.py --only pinfetch kota --dry-run` |
| Perbarui program panel tanpa mengubah tmux, Zsh atau gambar | `./restore.py --only pinfetch sonora --runtime-only` |
| Hanya panel atas | `./restore.py --only pinfetch` |
| Hanya Catur dan pemutar video | `./restore.py --only catur nonton` |
| Terminal lengkap dengan Mayrell | `./restore.py --only terminal mayrell` |
| Tema kedua aplikasi desktop | `./restore.py --only ladybird zapfast` |
| Alpaca Splash untuk GNOME | `./restore.py --only alpaca-splash --install-deps` |
| Seluruh tampilan terminal kecuali panel musik | `./restore.py --only terminal --exclude sonora` |
| Aplikasi saja | `./restore.py --only apps` |
| Semua kecuali WhatsApp dan Web | `./restore.py --all --exclude wa web` |
| Seluruh modul | `./restore.py --all` |
| Uji pemasangan ke folder sementara | `./restore.py --all --home "$(mktemp -d)"` |

Perintah `--only` dan `--all` langsung memulai pemulihan pilihan. Restore standar berjalan luring setelah berkas modul diunduh. Opsi `--install-deps` mengizinkan Web, Nonton, Alpaca Git dan Alpaca Splash mengunduh sumber atau dependensi. Restore luring menyiapkan peluncur untuk mengambil Alpaca Git saat pertama dipakai dan mempertahankan binary yang ada. Untuk mengambil revisi Alpaca Git tertentu langsung, gunakan `./restore.py --only alpaca-git --alpaca-git-rev SHA --install-deps`. Restore luring melewati Alpaca Splash kecuali `ALPACA_SPLASH_SOURCE` menunjuk ke checkout Git lokal. Lihat [panduan Splash](apps/alpaca-splash/#bahasa-indonesia) untuk aktivasi dan pemilihan revisi. Siapkan paket sistem dan aplikasi desktop secara terpisah.

### Pencarian GNOME Software

Untuk mencegah menu Super memanggil katalog GNOME Software saat mencari aplikasi, jalankan `./config/gnome-software-search.py disable` dari sesi GNOME. Gunakan `status` untuk memeriksa pilihan dan `enable` untuk mengizinkan katalog kembali.

[Skrip ini](config/gnome-software-search.py) memakai Python sistem dan PyGObject (`python3-gi` di Ubuntu). Pengaturan ini opsional dan terpisah dari `restore.py --all`. Penyedia pencarian lain, peluncur aplikasi dan pemeriksaan pembaruan saat login tetap mengikuti pengaturan laptop.

### Unduh sebagian repo

Untuk menghemat kuota, gunakan cara ini sebagai pengganti clone penuh. Contoh ini mengambil Web dan Kota saja.

```sh
git clone --filter=blob:none --sparse https://github.com/SweetAlpac4/alpaca-ecosystem-backup.git
cd alpaca-ecosystem-backup
git sparse-checkout set apps/web terminal/kota
./restore.py --only web kota
```

Untuk menambah Catur, jalankan `git sparse-checkout add apps/catur` lalu `./restore.py --only catur`. Menu menandai modul yang belum diunduh. Gunakan `git sparse-checkout disable` untuk mengambil semuanya.

### Perbarui tanpa kehilangan pengaturan

Jalankan `git pull --ff-only` lalu ulangi `./restore.py --pick` atau `./restore.py --only` dengan nama modul yang ingin diperbarui. Installer menyimpan salinan berkas lama yang diganti di `~/.local/state/backup/before-restore-*/`.

- Hanya Pinfetch yang menambahkan blok startup ke `.zshrc`. Pengaturan pengguna di `~/.config/pinfetch/config` dan `boxes.conf` dipertahankan saat memperbarui.
- Ghostty mempertahankan pilihan latar. Catur mempertahankan konfigurasi, tema dan partai lokal. WhatsApp mempertahankan profil lokal.
- Setelah pindah laptop, masuk ulang ke layanan yang dipakai, termasuk GitHub, Codex, Sonora dan Lichess. Tautkan ulang WhatsApp dari ponsel. Salin video, PGN dan partai tersimpan secara terpisah bila perlu.
- Simpan token, sesi, cache, lokasi cuaca, profil dan cadangan lokal di luar Git.

Untuk menguji instalasi dari clone lengkap, jalankan `python3 -B -m unittest discover -s tests -v`. Pengujian memakai direktori sementara.

### Lisensi dan kredit

[Lisensi MIT](LICENSE) berlaku untuk kode dan dokumentasi asli SweetAlpac4 di repo backup ini. Komponen dan aset pihak ketiga tetap mengikuti ketentuan pemiliknya masing-masing.

- [kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch) menyertakan [lisensi MIT kontributor Pinfetch](terminal/pinfetch/runtime/LICENSE).
- Kode Chess TUI mengikuti [GPLv3](apps/catur/LICENSE). Bagian patch Mayrell yang berasal dari Codex mengikuti [Apache 2.0](apps/mayrell/patches/CODEX-LICENSE).
- Lihat [sumber dan kredit pihak ketiga](THIRD_PARTY.md) untuk GIF dari Tenor, paket Ubuntu, TextSurfer, Send-rs dan komponen lainnya. Lisensi MIT backup ini tidak mencakup GIF pihak ketiga.
