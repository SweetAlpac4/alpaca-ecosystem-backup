# Backup terminal

Setup terminal harianku di Linux dengan tema Rosé Pine Moon. Pinfetch menampilkan GIF Ayame, info sistem, jam, dan kutipan di atas. Di bawahnya, tmux membagi ruang untuk Zsh atau Codex di kiri (70%) dan pemutar Sonora di kanan (30%). Fokus awal ada di shell kiri.

```text
┌───────────────────────────────────────────────────────────┐
│ Ayame     Sistem       RAM · Disk · Baterai        Jam    │
│                         Kutipan                           │
├─────────────────────────────────────────┬─────────────────┤
│                                         │ Sonora          │
│ Zsh / Codex                             │ Sampul dan lagu │
│                                         │ Lirik / Spektrum│
│                                         │ Cari · Playlist │
└─────────────────────────────────────────┴─────────────────┘
```

## Lupa pintasan?

Tekan **F1** di panel mana pun dalam sesi Pinfetch. Kalau F1 dipakai laptop, tekan **Ctrl+B**, lepas, lalu tekan **h**. Panel bantuan muncul di atas sesi aktif. Coba ketik `emoji`, `lirik`, `subtitle` atau `browser`. Tombol yang ditampilkan hanya untuk dibaca.

| Tombol dalam bantuan | Fungsi |
|---|---|
| Ketik langsung | Cari tombol, nama aplikasi atau fungsi di semua kategori. |
| ← / → atau Tab | Pindah kategori. Pada layar lebar, nama kategori juga bisa diklik. |
| ↑ / ↓ atau roda mouse | Gulir daftar. Gunakan Page Up, Page Down, Home dan End untuk melompat. |
| Ctrl+U | Hapus pencarian dan kembali ke semua kategori. |
| Esc atau F1 | Tutup bantuan dan kembali ke panel tadi. |

Untuk meneruskan **F1** ke aplikasi di dalam tmux, tekan **Ctrl+B** lalu **F1**. Daftar asli tmux tetap tersedia lewat **Ctrl+B** lalu **?**. Di luar tmux, jalankan `pintasan` atau `pintasan emoji`. Gunakan `pintasan --list` untuk keluaran teks.

## Aplikasi dan perintah

| Perintah | Yang terbuka |
|---|---|
| [`nonton`](apps/nonton/) | Pemutar video mpv di panel aktif. Ketik judul untuk mencari di Downloads dan Videos. |
| [`web`](apps/web/) | Browser teks TextSurfer. Coba `web tutorial rust` atau `web --images example.org`. |
| [`web --full`](apps/web/#firefox-opsional) | Firefox di dalam Ghostty untuk halaman yang butuh JavaScript. |
| [`wa`](apps/wa/) | Send-rs untuk WhatsApp. Coba `wa --mock` tanpa akun. Saat mengetik di tmux, tekan `Ctrl+B` lalu `e` untuk memilih emoji. |
| `kota demo` | Pratinjau kota yang muncul saat prompt menganggur. |
| `latar` | Ganti pola latar Ghostty. |

## Pindah ke laptop atau OS baru

Cadangan privat ini diuji di **Ubuntu 26.04 x86-64**. Isi repo mencakup konfigurasi, skrip, paket mpv lokal dan program Rust yang sudah dikompilasi. Pemasang memeriksa checksum sebelum memakai paket. TextSurfer memerlukan glibc 2.43 untuk program yang disertakan. Pada sistem lain lihat [cara membangun ulang dari sumber](apps/web/#memulihkan-browser-saja) dan [opsi mpv sistem](apps/nonton/).

**Data pribadi tetap di perangkat lama.** Pindahkan folder video sendiri, masuk lagi ke Sonora dan tautkan ulang WhatsApp. Jangan menyalin seluruh folder profil ke Git. Token, kunci perangkat, chat, cookie, riwayat, lokasi cuaca dan isi pribadi `.zshrc` tidak disertakan.

### 1. Siapkan Linux

Pasang Ghostty 1.4+, Fastfetch, dan `kitten` dari Kitty. Pastikan ketiganya tersedia di `PATH`. Gunakan Nerd Font untuk ikon. Konfigurasi ini diuji dengan tmux 3.6, Zsh, Python sistem, PipeWire, dan Sonora Flatpak 0.53.0.

Di Ubuntu 26.04, pasang kebutuhan panel, audio, dan pemilih emoji.

```sh
sudo apt install git zsh tmux procps flatpak pipewire-bin python3 python3-gi python3-wcwidth python3-numpy \
    util-linux libasound2t64 unicode-data fonts-noto-color-emoji xclip
```

Pasang [Sonora versi Flatpak](https://github.com/sonorahq/sonora#flatpak), buka aplikasinya, lalu masuk ke akun Spotify dan pilih Spotify sebagai layanan aktif. Login dilakukan di Sonora pada tiap perangkat.

```sh
flatpak install --user https://sonorahq.github.io/sonora/sonora.flatpakref
flatpak run io.github.nolight132.sonora
```

### 2. Ambil backup dan jalankan restore

Pakai akun GitHub yang punya akses ke repo privat ini. Jalankan sebagai pengguna biasa.

```sh
git clone https://github.com/SweetAlpac4/backup.git
cd backup
./restore.py
```

Perintah `./restore.py` bekerja tanpa mengunduh apa pun setelah clone. Ia memasang konfigurasi Ghostty, tmux, Pinfetch, panel Sonora, kota, perintah Zsh dan ketiga aplikasi di direktori pengguna. Buka tab baru supaya Zsh memuat `~/.local/bin`. Instalasi ulang mempertahankan pilihan pola dan pengaturan akun WhatsApp. Berkas lama yang diganti disalin ke `~/.local/state/backup/before-restore-*/`. Folder itu bisa berisi data pribadi.

### 3. Pilih dependensi tambahan

Untuk mengaktifkan **Firefox** siapkan Node.js 20+, npm, dan Pillow. Perintah berikut juga mengizinkan pemasang mengambil paket mpv lewat APT jika paket lokal dan mpv sistem tidak cocok. Jika TextSurfer perlu dibangun dari sumber, siapkan Rust dan Cargo sesuai [panduan web](apps/web/).

```sh
sudo apt install nodejs npm python3-pil
./restore.py --install-deps
```

Firefox dan pemutar video hanya berjalan ketika dipanggil. Jika hanya ingin memperbarui satu bagian, gunakan salah satu perintah ini setelah `git pull --ff-only`.

```sh
./restore.py --only terminal
./restore.py --only nonton
./restore.py --only web
./restore.py --only wa
```

### 4. Cek hasilnya

- Buka tab Ghostty baru. Klik panel kanan dan tekan `o` untuk membuka Sonora. Putar lagu untuk mengecek sampul, lirik, dan spektrum.
- Jalankan `kota demo`, lalu tekan tombol untuk kembali. Coba `nonton` dengan video lokal.
- Jalankan `web`, ketik kata kunci, lalu tekan Enter. Pilih tautan dengan Tab dan Enter. Gunakan Ctrl+Q untuk keluar.
- Jalankan `wa`. Di WhatsApp pada ponsel, buka **Perangkat tertaut → Tautkan perangkat** dan pindai QR. Send-rs adalah klien pihak ketiga dan memiliki sesi sendiri, terpisah dari ZapFast.

Untuk menguji tanpa mengubah home aktif, jalankan `./restore.py --home "$(mktemp -d)"`. Pengujian otomatis tersedia lewat `python3 -B -m unittest discover -s tests`.

## Latar Ghostty

Tekan `Ctrl+b`, lepas, lalu tekan `v` kecil di panel mana pun untuk berganti antara **Kontur** dan **Seigaiha**. Ghostty menggambar satu motif yang menyambung di tiga panel tmux. Perubahan berlaku di semua tab dan jendela Ghostty. Instalasi baru dimulai dengan Seigaiha. Pilihan terakhir tetap tersimpan setelah terminal ditutup atau setelah menjalankan ulang `restore.py`.

Dari prompt Zsh, jalankan `latar` untuk berganti motif atau pilih langsung dengan `latar seigaiha`, `latar kontur`, atau `latar polos`. Perintah `latar status` menunjukkan pilihan tersimpan. Jika Ghostty belum memuat ulang secara otomatis, tekan `Ctrl+Shift+,`.

## Siklus kota saat terminal menganggur

Setelah 60 detik tanpa mengetik di prompt Zsh yang kosong, panel kiri menampilkan kota yang mengikuti jam lokal laptop. Ketik seperti biasa untuk kembali ke terminal. Huruf pertama langsung masuk ke prompt. Pinfetch dan Sonora tetap terlihat.

Untuk melihat semuanya sekarang, jalankan **`kota demo`** di tab Ghostty baru. Di tab lama, muat ulang perintah sekali dengan `source ~/.config/pinfetch/city.zsh`. Tekan `Ctrl+C` untuk kembali ke prompt kosong.

![Demo 36 detik dengan perahu, pesawat, kucing, badai, bintang jatuh, dan kembang api](docs/kota.gif)

| Perintah | Tampilan |
|---|---|
| `kota` | Ikuti jam laptop, fase bulan hari ini, dan cuaca jika lokasi sudah diatur. |
| `kota demo` | Lihat semua efek dalam 36 detik. Badai muncul sekitar detik 13, bintang jatuh detik 22, dan kembang api detik 28. |
| `kota siklus` | Lihat perubahan cahaya selama 24 jam dalam 36 detik, mulai pukul 05.00. |
| `kota pagi`, `kota siang`, `kota sore`, `kota malam` | Lihat suasana pukul 07.00, 12.00, 17.15, atau 21.00. |
| `kota cuaca` | Periksa lokasi, kondisi terakhir, dan waktu pembaruan. |
| `kota hujan`, `kota badai` | Lihat pantulan di jembatan saat hujan atau tunggu kilat di langit malam. |
| `kota kapal`, `kota bulan`, `kota kembang-api` | Lihat perahu saat fajar, percepat fase bulan dalam 12 detik, atau rayakan tahun baru. |

Semua pratinjau berjalan lokal dan hanya berlaku sekali. Saat idle berikutnya, kota kembali mengikuti jam laptop. Panel perlu ruang minimal 44 kolom × 16 baris. Animasi tidak muncul saat Codex, editor, atau program lain berjalan maupun saat perintah masih diketik.

Atur `PINFETCH_IDLE_SECONDS=120` untuk menunggu dua menit atau `PINFETCH_IDLE_SECONDS=0` untuk mematikan pemicu otomatis. Jalankan di prompt untuk tab sekarang atau tambahkan ke `~/.zshrc` untuk tab berikutnya. Perintah `kota` tetap bisa dipakai.

### Jadwal di teluk

Matahari atau bulan dan pantulannya berpindah setiap jam. Warna langit dan air berubah tiap menit mengikuti jadwal tetap. Bentuk bulan mengikuti perkiraan fase pada tanggal sekarang. Bandingkan dengan [tabel fase bulan NASA dalam UTC](https://eclipse.gsfc.nasa.gov/phase/phases2001.html).

- Perahu nelayan berangkat pukul **04.00–06.59** dan pulang pukul **16.00–18.59**.
- Kereta beroperasi pukul **07.00–23.59**. Dari tengah malam sampai 06.59 relnya kosong.
- Lampu apartemen meredup satu per satu mulai pukul 21.00 dan menyala lagi menjelang fajar. Beberapa jendela tetap terang semalaman.
- Sesekali pesawat melintas dengan lampu merah berkedip. Pada malam yang cukup cerah, perhatikan jejak bintang jatuh.
- Kucing di pojok kanan bawah berjalan, duduk, dan tidur. Saat hujan atau tinggi panel kurang dari 20 baris, ia meringkuk.
- Kembang api menyala dari 31 Desember pukul 23.50 sampai 1 Januari pukul 00.14. Untuk menambahkan tanggal tahunan, misalnya 17 Agustus dan 1 Oktober, pakai `export PINFETCH_FIREWORKS_DATES='17-08,01-10'`. Pada tanggal tambahan, perayaan berlangsung pukul 19.00–23.59.

### Cuaca lokal setelah pindah OS

Lokasi disimpan di `~/.config/pinfetch/cuaca.json` dan dikecualikan dari Git. Salin berkas itu sendiri saat pindah OS atau buat kembali dengan nama dan koordinat umum kota. Contoh untuk Jakarta berikut bisa diganti sesuai kebutuhan.

```json
{"city":"Jakarta","latitude":-6.20,"longitude":106.82}
```

Tanpa berkas ini, kota berjalan luring. Saat lokasi diatur, mode otomatis dan `kota cuaca` memakai [data cuaca Open-Meteo](https://open-meteo.com/en/docs) dengan koordinat yang dibulatkan ke dua angka desimal. Cuaca memengaruhi awan, cahaya, gerimis, hujan, pantulan, dan kilat saat badai. Semua tab berbagi cache selama 15 menit. Saat koneksi gagal, Pinfetch mencoba lagi setelah lima menit dan memakai data terakhir hingga dua jam. Animasi tetap berjalan selama pengambilan data.

## Kalender GitHub di Pinfetch

Setiap tab baru menampilkan info sistem. Tekan `Ctrl+b`, lepas, lalu tekan `g` kecil untuk melihat kalender kontribusi di sebelah GIF Ayame. Ulangi untuk kembali ke info sistem. Pilihan hanya berlaku di tab itu dan tinggi panel tetap 10 baris pada ukuran terminal normal.

Untuk memakai kalender, pasang GitHub CLI (`gh`) dan jalankan `gh auth login` untuk GitHub.com. Kalender mengikuti akun yang aktif di `gh`. Satu kolom mewakili satu minggu. Di terminal lebar, grafik mencakup 12 bulan. Saat ruang menyempit, Pinfetch menampilkan minggu terbaru dan menghitung total untuk rentang yang terlihat.

Pinfetch hanya meminta data saat kalender tampil. Semua tab memakai cache lokal `~/.cache/pinfetch/github.json` selama satu jam. Jika koneksi gagal, kalender memakai data terakhir dan mencoba lagi setelah lima menit.

## Kontrol Sonora dan panel tmux

| Tombol | Fungsi |
|---|---|
| `/` | Buka antrean dan kolom pencarian. Ketik judul atau artis, lalu tekan `Enter` untuk mencari. |
| `p` | Buka playlist tersimpan. Tekan `/` untuk mencari playlist lain. |
| `↑` / `↓`, lalu `Enter` | Pilih dan putar lagu atau playlist. Ikon putar di kanan hasil juga bisa diklik. |
| `Esc` | Kembali ke pemutar. |
| `Spasi` | Putar atau jeda. |
| `←` / `→` | Lagu sebelumnya atau berikutnya. |
| `l` / `v` | Lirik atau spektrum audio. Lirik mengikuti posisi lagu jika waktu tiap baris tersedia. |
| `o` | Buka Sonora. |
| `q` | Tutup panel musik. Untuk membukanya lagi dari shell kiri, tekan `Ctrl+b`, lepas, lalu `Shift+s`. |
| `Ctrl+b`, lalu `Shift+s` | Sembunyikan atau buka kembali panel kanan. |
| `Ctrl+b`, lalu `g` | Berganti antara info sistem dan kalender kontribusi GitHub di panel atas. |
| `Ctrl+b`, lalu `v` | Berganti antara latar Kontur dan Seigaiha. |
| `kota` di shell kiri | Tampilkan kota sesuai jam lokal. Coba `kota siklus` untuk melihat perubahan sehari penuh. |
| `fv` di shell kiri | Sembunyikan atau tampilkan Pinfetch di atas. |

Di panel 47 × 28, progres lagu ada di samping sampul. Tampilan lirik memusatkan baris aktif di antara baris sebelumnya dan berikutnya. Jika sumber lirik menyisipkan spasi di antara huruf, panel membaca versi lain dari cache lokal Sonora untuk mencari batas kata yang cocok. Waktu lirik mengikuti versi yang diputar.

Jika Sonora menyediakan romanisasi, panel hanya menampilkan versi huruf Latin seperti romaji Jepang, pinyin Mandarin, atau romanisasi Korea. Baris tanpa romanisasi tetap memakai teks asli. Waktu tiap baris tetap mengikuti Sonora.

## Kalau panel belum muncul

- **Pinfetch** · Jalankan `~/.local/bin/pinfetch doctor` di Ghostty. Cek apakah `kitten` dan `fastfetch` ada di `PATH`. Dari tab Ghostty di luar tmux, `~/.local/bin/pinfetch ghostty` memulai sesi secara manual.
- **Sonora** · Jalankan `~/.local/bin/spotify-panel` dari shell untuk melihat pesan kesalahan. Cek `flatpak run io.github.nolight132.sonora --help` untuk memastikan versi Sonora mendukung `search`, `playlist`, dan `lyrics`.
- **Spektrum** · Putar lagu di Sonora dan pastikan `pw-dump` serta `pw-record` tersedia. Batang bergerak mengikuti output Sonora dari bass sampai treble.
- **Tema** · Jika timer tema lama masih aktif, jalankan `systemctl --user disable --now ghostty-theme.timer` agar Rosé Pine Moon dipakai sepanjang hari.

## Memperbarui backup

| Di laptop | Di repo |
|---|---|
| `~/.config/pinfetch/` | `config/` untuk `config`, `rose.py`, `contributions.py`, `city*.py`, `city.zsh`, `boxes.conf`, `images/`, `ghostty.tmux.conf`, dan `sonora*.py` |
| `~/.local/bin/spotify-panel` | `bin/spotify-panel` |
| `~/.local/bin/pintasan` dan `~/.config/pinfetch/pintasan.*` | `bin/pintasan`, [katalog](config/pintasan.tsv), dan [tombol tmux](config/pintasan.tmux.conf) |
| `~/.local/bin/latar` | `bin/latar` |
| `~/.config/ghostty/` | `ghostty/config.ghostty`, `ghostty/auto/theme.ghostty`, `ghostty/auto/latar.ghostty`, dan `ghostty/motif/` |
| `~/.local/share/kitty-pinfetch/pinfetch/` | `runtime/pinfetch/` untuk kode Pinfetch beserta integrasi tmux |
| `~/.local/bin/nonton` dan mpv | `apps/nonton/` beserta paket dan SHA-256 untuk Ubuntu |
| `~/.local/share/jelajah/` | `apps/web/` untuk skrip, lockfile Playwright, revisi dan patch Rust, serta program TextSurfer |
| `~/.local/bin/wa` dan `~/.local/share/wa-native/emoji.py` | `apps/wa/` beserta pengaturan awal dan program Send-rs |

Gunakan `~/.config/pinfetch/images/...` untuk lokasi GIF dan `$HOME` untuk lokasi panel di tmux. Simpan perubahan startup Zsh di `restore.py`. Tinjau `git diff --cached` sebelum commit dan push. Data akun, token, cache musik, serta isi pribadi `.zshrc` tetap di perangkat.

Folder `runtime/` menyertakan salinan [kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch) yang dipakai di laptop ini beserta [lisensi MIT](runtime/LICENSE). Versi ini memuat `ghostty.tmux.conf` saat membuat sesi. Seluruh kode panel tersedia dari satu clone.
