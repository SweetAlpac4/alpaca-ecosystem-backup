# Alpaca Ecosystem Backup

Ini setup terminal Linux yang kupakai sehari-hari. Di Ghostty, Pinfetch menampilkan info sistem di atas, Sonora memutar musik di kanan, dan kota kecil muncul saat prompt di kiri menganggur. Ada kucing di ketiga panel.

Saat pindah laptop, pilih sendiri dari **14 modul**. Kamu bisa mengambil animasi Kota saja, memasang semua panel, atau membawa aplikasi tertentu. Modul yang dilewati tetap seperti semula.

[Galeri](#galeri) · [Pindah laptop](#pindah-laptop) · [Isi backup](#isi-backup) · [Kebutuhan sistem](REQUIREMENTS.md) · [Pintasan](#pintasan-di-ghostty) · [Unduh sebagian](#unduh-sebagian-repo) · [Lisensi dan kredit](#lisensi-dan-kredit)

![Ghostty dan tmux dengan panel Pinfetch di atas dan Sonora di kanan](desktop-efficiency-20261217/final-terminal.png)

*Ghostty dengan tema Rosé Pine Moon, Pinfetch, dan Sonora.*

**Pinfetch** adalah proyek kolaborasi [SweetAlpac4](https://github.com/SweetAlpac4) dan [Napoleonnnnn](https://github.com/Napoleonnnnn). Kode asalnya ada di [Napoleonnnnn/kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch). Backup ini menyertakan [versi yang terintegrasi dengan Ghostty, tmux dan Zsh](terminal/pinfetch/).

## Galeri

Klik gambar untuk membuka versi penuh.

| Alpaca Git | Alpaca Feed |
| --- | --- |
| [![Status Git dan riwayat commit dari worktree uji](docs/previews/alpaca-git.png)](docs/previews/alpaca-git.png) | [![Timeline Alpaca Feed dengan artikel dan panel preview](docs/previews/alpaca-feed.png)](docs/previews/alpaca-feed.png) |
| Worktree, staging dan riwayat di Alpaca Mode. [Pasang atau pulihkan](apps/alpaca-feed/) | RSS, Atom dan aktivitas GitHub. [Panduan Feed](https://github.com/SweetAlpac4/alpaca-git/blob/main/FEED.md) *(perlu akses repo)* |

| Catur | Pintasan |
| --- | --- |
| [![Partai catur lokal di Ghostty](docs/previews/catur.png)](docs/previews/catur.png) | [![Katalog Pintasan dengan hasil pencarian lirik](docs/previews/pintasan.png)](docs/previews/pintasan.png) |
| [Panduan Catur](apps/catur/) | [Panduan Pintasan](terminal/pintasan/) |

| Kota | Ladybird |
| --- | --- |
| [![Kota tepi teluk di panel Ghostty](desktop-efficiency-20261217/final-city.png)](desktop-efficiency-20261217/final-city.png) | [![Tab baru Ladybird dengan tema Rosé Pine](apps/ladybird/preview.png)](apps/ladybird/preview.png) |
| Jalankan `kota demo` atau [lihat animasi 36 detik](docs/kota.gif). | [Panduan tema dan kontrol jendela](apps/ladybird/) |

## Pindah laptop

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

## Isi backup

Grup `terminal` berisi modul 1–5 dan `apps` berisi modul 6–14. Klik nama modul untuk petunjuk pemasangan, pengaturan, dan pemakaian.

| No. | Modul | Isi | Coba setelah pemasangan |
|---|---|---|---|
| 1 | [ghostty](terminal/ghostty/) | Tema Rosé Pine Moon dan latar Seigaiha, Kontur atau polos | `latar status` |
| 2 | [pinfetch](terminal/pinfetch/) | Panel atas dengan si belang, info sistem, kalender GitHub, tmux dan startup Zsh | `pinfetch doctor` |
| 3 | [kota](terminal/kota/) | Animasi kota tepi teluk mengikuti jam lokal, fase bulan dan cuaca opsional | `kota demo` |
| 4 | [sonora](terminal/sonora/) | Panel musik dengan si oren, pencarian, playlist, sampul, lirik dan spektrum | `spotify-panel` |
| 5 | [pintasan](terminal/pintasan/) | Katalog perintah yang bisa dicari dan bantuan F1 di tmux | `pintasan catur` |
| 6 | [catur](apps/catur/) | Chess TUI, empat bot luring, Lichess, PGN dan tayangan ulang partai | `catur bot acak` |
| 7 | [mayrell](apps/mayrell/) | Patch tampilan, tema dan maskot untuk TUI Codex CLI 0.177.4 | `codex` setelah [aktivasi](apps/mayrell/#bangun-dan-aktifkan) |
| 8 | [nonton](apps/nonton/) | Pemutar video mpv di panel, mode ASCII atau jendela terpisah | `nonton ~/Videos` |
| 9 | [web](apps/web/) | Browser teks TextSurfer dan opsi Firefox | `web --version` |
| 10 | [wa](apps/wa/) | WhatsApp lewat Send-rs dan pemilih emoji | `wa --mock` |
| 11 | [ramtop](apps/ramtop/) | Popup kucing piksel untuk melihat RAM dan menghentikan aplikasi | `Ctrl+Alt+M` di GNOME atau `ramtop` |
| 12 | [ladybird](apps/ladybird/) | Tab baru Rosé Pine, tombol ala macOS, hibernasi tab dan integrasi RAMtop | Tutup Ladybird lalu jalankan `ladybird-rose apply` dan `ladybird-controls apply` |
| 13 | [zapfast](apps/zapfast/) | Palet Ghostty Rosé Pine Moon dan wallpaper chat Kucing dan Kota | Keluar penuh dari ZapFast, jalankan `./restore.py --only zapfast`, lalu buka lagi |
| 14 | [Alpaca Git dan Feed](apps/alpaca-feed/) | Workspace GitHub, LazyGit, RSS dan Atom dari repo privat terpisah | `alpaca-git` atau `alpaca-feed` |

Untuk memulihkan integrasi kedua aplikasi, jalankan `./restore.py --only ladybird ramtop` dan aktifkan Ladybird sesuai tabel. Klik kanan ikon kucing untuk melihat pemakaian RAM dan mengatur hibernasi otomatis.

**Mayrell untuk Codex CLI** mengubah tampilan terminal bawaan Codex. Installer menyalin kit ke `~/.local/share/codex-mayrell/` dan membiarkan instalasi Codex saat ini tetap berjalan. Ikuti [panduan kompilasi, aktivasi dan rollback](apps/mayrell/#bangun-dan-aktifkan) untuk memakainya.

## Pintasan di Ghostty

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

## Pasang langsung lewat perintah

| Tujuan | Perintah |
|---|---|
| Pratinjau pilihan | `./restore.py --only pinfetch kota --dry-run` |
| Hanya panel atas | `./restore.py --only pinfetch` |
| Hanya Catur dan pemutar video | `./restore.py --only catur nonton` |
| Terminal lengkap dengan Mayrell | `./restore.py --only terminal mayrell` |
| Tema kedua aplikasi desktop | `./restore.py --only ladybird zapfast` |
| Seluruh tampilan terminal kecuali panel musik | `./restore.py --only terminal --exclude sonora` |
| Aplikasi saja | `./restore.py --only apps` |
| Semua kecuali WhatsApp dan Web | `./restore.py --all --exclude wa web` |
| Seluruh modul | `./restore.py --all` |
| Uji pemasangan ke folder sementara | `./restore.py --all --home "$(mktemp -d)"` |

Perintah `--only` dan `--all` langsung memasang pilihan. Restore standar berjalan luring setelah berkas modul diunduh. Opsi `--install-deps` mengizinkan Web, Nonton dan Alpaca Git mengunduh dependensi. Restore luring menyiapkan peluncur untuk mengambil Alpaca Git saat pertama dipakai dan mempertahankan binary yang ada. Untuk mengambil revisi tertentu langsung, gunakan `./restore.py --only alpaca-git --alpaca-git-rev SHA --install-deps`. Siapkan paket sistem dan aplikasi desktop secara terpisah.

## Pencarian GNOME Software

Untuk mencegah menu Super memanggil katalog GNOME Software saat mencari aplikasi, jalankan `./config/gnome-software-search.py disable` dari sesi GNOME. Gunakan `status` untuk memeriksa pilihan dan `enable` untuk mengizinkan katalog kembali.

[Skrip ini](config/gnome-software-search.py) memakai Python sistem dan PyGObject (`python3-gi` di Ubuntu). Pengaturan ini opsional dan terpisah dari `restore.py --all`. Penyedia pencarian lain, peluncur aplikasi dan pemeriksaan pembaruan saat login tetap mengikuti pengaturan laptop.

## Unduh sebagian repo

Untuk menghemat kuota, gunakan cara ini sebagai pengganti clone penuh. Contoh ini mengambil Web dan Kota saja.

```sh
git clone --filter=blob:none --sparse https://github.com/SweetAlpac4/alpaca-ecosystem-backup.git
cd alpaca-ecosystem-backup
git sparse-checkout set apps/web terminal/kota
./restore.py --only web kota
```

Untuk menambah Catur, jalankan `git sparse-checkout add apps/catur` lalu `./restore.py --only catur`. Menu menandai modul yang belum diunduh. Gunakan `git sparse-checkout disable` untuk mengambil semuanya.

## Perbarui tanpa kehilangan pengaturan

Jalankan `git pull --ff-only` lalu ulangi `./restore.py --pick` atau `./restore.py --only` dengan nama modul yang ingin diperbarui. Installer menyimpan salinan berkas lama yang diganti di `~/.local/state/backup/before-restore-*/`.

- Hanya Pinfetch yang menambahkan blok startup ke `.zshrc`. Pengaturan pengguna di `~/.config/pinfetch/config` dan `boxes.conf` dipertahankan saat memperbarui.
- Ghostty mempertahankan pilihan latar. Catur mempertahankan konfigurasi, tema dan partai lokal. WhatsApp mempertahankan profil lokal.
- Setelah pindah laptop, masuk ulang ke layanan yang dipakai, termasuk GitHub, Codex, Sonora dan Lichess. Tautkan ulang WhatsApp dari ponsel. Salin video, PGN dan partai tersimpan secara terpisah bila perlu.
- Simpan token, sesi, cache, lokasi cuaca, profil dan cadangan lokal di luar Git.

Untuk menguji instalasi dari clone lengkap, jalankan `python3 -B -m unittest discover -s tests -v`. Pengujian memakai direktori sementara.

## Lisensi dan kredit

[Lisensi MIT](LICENSE) berlaku untuk kode dan dokumentasi asli SweetAlpac4 di repo backup ini. Komponen dan aset pihak ketiga tetap mengikuti ketentuan pemiliknya masing-masing.

- [kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch) menyertakan [lisensi MIT kontributor Pinfetch](terminal/pinfetch/runtime/LICENSE).
- Kode Chess TUI mengikuti [GPLv3](apps/catur/LICENSE). Bagian patch Mayrell yang berasal dari Codex mengikuti [Apache 2.0](apps/mayrell/patches/CODEX-LICENSE).
- Lihat [sumber dan kredit pihak ketiga](THIRD_PARTY.md) untuk GIF dari Tenor, paket Ubuntu, TextSurfer, Send-rs dan komponen lainnya. Lisensi MIT backup ini tidak mencakup GIF pihak ketiga.
