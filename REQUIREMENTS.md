# Kebutuhan per modul

[Dari panduan utama](README.md), pilih modul lalu siapkan hanya paket yang diperlukan di bawah. Contoh paket mengikuti Ubuntu 26.04 x86-64, sistem tempat backup ini diuji. Untuk laptop lain, cek `uname -m`, `ldd --version` dan `/usr/bin/python3 --version`. Gunakan direktori standar Linux di bawah `$HOME`.

## Dasar

- Gunakan Git untuk mengambil repo dan Python sistem 3.11+ untuk seluruh koleksi. Catur memakai `tomllib`, `curses` dan `lzma` dari pustaka standar Python.
- Gunakan `./restore.py --pick --dry-run` untuk melihat pilihan di laptop baru. Jalankan installer sebagai pengguna biasa dan tambahkan `~/.local/bin` ke PATH. Contoh `sudo apt install` di bawah hanya untuk menyiapkan sistem.
- Tidak perlu virtualenv atau pip untuk restore standar. Modul Sonora menggunakan paket Python dari distro. Akses jaringan diperlukan saat clone, saat memasang dependensi yang belum ada dan untuk layanan daring.

```sh
sudo apt install git python3
export PATH="$HOME/.local/bin:$PATH"
```

## Catur

Linux x86-64, glibc 2.39+, ALSA, libgcc, libstdc++, Python 3.11+ dan terminal UTF-8. Sediakan sekitar 100 MB untuk program hasil ekstraksi di luar ukuran clone. Semua bot sudah ada di repo. Build Rust dan compiler C hanya untuk membangun ulang program.

```sh
sudo apt install libasound2t64 libgcc-s1 libstdc++6
./restore.py --only catur
catur bot --list
```

## Mayrell Codex

Pemulihan [kit Mayrell Codex](apps/mayrell/) berjalan luring dengan Python sistem. Untuk mengaktifkan tampilannya, gunakan instalasi standalone Codex CLI 0.177.4 dan source tag `rust-v0.177.4`. Kompilasi Linux x86-64 memerlukan toolchain Rust sesuai tag, pustaka pengembangan sistem dan cache Cargo atau jaringan. Python 3.11+, Git dan tmux dipakai untuk persiapan, pengelolaan konfigurasi dan pengujian.

```sh
./restore.py --only mayrell
cd ~/.local/share/codex-mayrell
sha256sum -c tests/assets.sha256
```

Lihat [langkah kompilasi dan aktivasi](apps/mayrell/#bangun-dan-aktifkan) untuk daftar dependensi dan cara kembali ke Codex resmi.

## Nonton

Gunakan mpv dengan keluaran Kitty dan opsi pengaturan ukuran Kitty. Paket lokal dipakai di Ubuntu 26.04 amd64 dengan `dpkg-deb` jika cocok. Beberapa pustaka media sistem mungkin masih diperlukan. Mode panel memakai Ghostty, tmux dengan passthrough dan `/dev/shm` yang dapat ditulis. Lihat [alternatif mpv dan mode jendela](apps/nonton/).

```sh
./restore.py --only nonton
# Jika pustaka mpv masih kurang di Debian atau Ubuntu
./restore.py --only nonton --install-deps
```

## Web

TextSurfer bawaan memerlukan Linux x86-64 dengan glibc 2.43. Untuk sistem lain, lihat [build dari sumber](apps/web/#memulihkan-browser-saja). Firefox bersifat opsional dan memerlukan Node.js 20+, npm, Pillow atau TurboJPEG, Ghostty dan `/dev/shm`.

```sh
./restore.py --only web
# Tambahan khusus Firefox
sudo apt install nodejs npm python3-pil
python3 apps/web/install.py --full
```

## WhatsApp

Send-rs bawaan memakai Linux x86-64, glibc, ALSA, Bash dan `flock`. Untuk emoji, siapkan juga data Unicode, font emoji, tmux dan xclip untuk clipboard X11. Tautkan akun di [WhatsApp](apps/wa/) setelah mencoba mode demo.

```sh
sudo apt install bash util-linux libasound2t64 unicode-data fonts-noto-color-emoji tmux xclip
./restore.py --only wa
wa --mock
```

## Ramtop

[Ramtop](apps/ramtop/) memakai Linux dengan `/proc`, GTK 4.16+ dan Cairo. Biner Rust disertakan untuk Linux x86-64 dengan glibc 2.36+. Python sistem dipakai untuk pemulihan, pendaftaran pintasan dan versi cadangan. Jalankan pemulihan dari sesi GNOME untuk mendaftarkan `Ctrl+Alt+M`. Di desktop lain, gunakan perintah `ramtop`.

```sh
sudo apt install python3-gi python3-cairo python3-gi-cairo gir1.2-gtk-4.0
./restore.py --only ramtop
ramtop
```

## Ladybird

[Ladybird Rosé Pine](apps/ladybird/) memerlukan Ladybird dengan profil `default`, Python 3, systemd pengguna, dan port lokal `127.0.0.1:27461` yang tersedia. Gunakan FontAwesome, Ubuntu Sans dan Ubuntu Mono untuk tampilan seperti pratinjau. Modul `ghostty` menyediakan berkas tema dan motif. Aset PNG sudah disertakan.

Tombol jendela opsional memakai plugin Qt 6. Peluncur mencari Ladybird di `~/.local/opt/ladybird/bin/ladybird` dan `/opt/ladybird/bin/ladybird`. Biner plugin disertakan untuk Linux x86-64 dan diuji dengan Qt 6.10.2. Untuk membangun ulang, pasang `g++`, `pkg-config`, `qt6-base-dev` dan `qt6-base-dev-tools`, lalu jalankan `~/.local/share/ladybird-rose/controls/build.sh`.

## ZapFast

Modul tema memerlukan [ZapFast untuk Linux](https://zapfast.rocks/download/) dan Python 3. Konfigurasi memakai format ZapFast 0.22.1. Lihat [petunjuk pemulihan tema](apps/zapfast/).

## Ghostty

Pasang Ghostty 1.4+ dan Nerd Font untuk ikon. Konfigurasi menjalankan `/usr/bin/zsh`. Perintah latar memakai procps.

```sh
sudo apt install zsh procps
./restore.py --only ghostty
```

## Pinfetch

Siapkan Ghostty dengan Zsh, tmux (diuji dengan 3.6), Fastfetch dan `kitten` dari Kitty di PATH. Untuk kalender kontribusi, pasang GitHub CLI lalu jalankan `gh auth login`. Modul ini menambahkan startup Zsh dan dapat digunakan dengan tema Ghostty milikmu sendiri.

```sh
sudo apt install zsh tmux procps
./restore.py --only pinfetch
pinfetch doctor
```

## Kota dan Pintasan

Keduanya cukup dengan Python sistem dan terminal UTF-8. Kota memerlukan warna 24-bit dan minimal 44 × 16 sel. Pintasan menggunakan curses. Tambahkan Pinfetch untuk kota otomatis dan bantuan F1 di tmux. Pengaturan [cuaca lokal](terminal/kota/#cuaca-lokal-setelah-pindah-os) opsional.

```sh
./restore.py --only kota pintasan
kota demo
pintasan catur
```

## Sonora

[Panel Sonora](terminal/sonora/) memakai Python 3.11+, GI, wcwidth dan util-linux. Spektrum memakai PipeWire dan NumPy. Pasang Pinfetch untuk sampul album. Untuk memperbarui kedua program yang sudah terpasang tanpa mengganti konfigurasi tmux, gunakan `./restore.py --only pinfetch sonora --runtime-only`.

**Pemutar lokal** memakai GStreamer dan PulseAudio atau pipewire-pulse. Codec tambahan mengikuti format koleksimu. D-Bus sesi mengaktifkan kontrol MPRIS.

```sh
sudo apt install util-linux pipewire-bin python3-gi python3-wcwidth python3-numpy gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good
./restore.py --only sonora
spotify-panel --local ~/Music
```

**Spotify Soloist** memakai Linux, procfs, util-linux (setpriv), Soup 3, PipeWire dengan pipewire-pulse, Python GI dan [Spotify Soloist 2.x](https://developer.spotify.com/personal/documentation/soloist). Binary tidak disertakan. Untuk katalog Web API opsional, siapkan Secret Service, gir1.2-secret-1 dan browser untuk login sementara. [Pairing dan pilihan profil](terminal/sonora/#spotify-tanpa-gui).

```sh
sudo apt install util-linux pipewire-bin python3-gi python3-wcwidth python3-numpy gir1.2-soup-3.0 gir1.2-secret-1
./restore.py --only sonora
```

**Spotify via Sonora desktop** memerlukan sesi desktop dengan D-Bus dan Sonora Flatpak yang sudah login. Audit memakai versi 0.55.0. GStreamer lokal tidak diperlukan untuk jalur ini.

```sh
sudo apt install flatpak util-linux pipewire-bin python3-gi python3-wcwidth python3-numpy
flatpak install --user https://sonorahq.github.io/sonora/sonora.flatpakref
./restore.py --only sonora
spotify-panel
```

## Alpaca Feed

[Alpaca Git dan Feed](apps/alpaca-feed/) memakai Git, sesi gh dengan akses repo privat SweetAlpac4/alpaca-git, SQLite sistem, xdg-open dan terminal UTF-8. Siapkan Rust stable terbaru dengan Cargo (diuji dengan rustc 1.99.1), build-essential, pkg-config dan libsqlite3-dev. Untuk modul lokal pasang LazyGit. Neovim, bat dan delta opsional.

```sh
gh auth status
./restore.py --only alpaca-git --install-deps
alpaca-git
alpaca-feed
```

Nama lama `--only alpaca-feed` tetap berlaku. Restore standar tidak mengakses jaringan dan mempertahankan instalasi yang ada. Peluncur baru mengunduh revisi yang dipatok dan membangun dua binary saat pertama dibuka. Lihat [panduan revisi dan mode lokal](apps/alpaca-feed/README.md).

## Alpaca Splash

[Alpaca Splash](apps/alpaca-splash/#bahasa-indonesia) memerlukan GNOME Shell 50 dan perintah `gnome-extensions` untuk aktivasi. Proyek menguji ekstensi di Ubuntu 26.04.1 dengan GNOME Shell 50.1 pada Wayland. Git dan Python 3.11+ cukup untuk menjalankan restore. Gunakan jaringan untuk mengambil revisi dari repo Alpaca Splash atau siapkan checkout Git lokal yang berisi revisi tersebut untuk pemulihan luring.

```sh
gnome-shell --version
./restore.py --only alpaca-splash --install-deps
gnome-extensions enable alpaca-splash@alpaca.web.id
```
