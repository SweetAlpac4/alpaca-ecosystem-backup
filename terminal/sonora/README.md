<p align="center"><img src="desktop/alpacasonora.png" width="170" alt="Kucing oren tertidur di atas radio kaset merah muda"></p>

<h1 align="center">Sonora</h1>

Pilih sumber sesuai musik yang ingin kamu putar. Panel berbagi satu daemon lewat soket Unix di direktori runtime pengguna.

| Sumber | Perintah | Pemutar |
| --- | --- | --- |
| Berkas di satu folder | `spotify-panel --local ~/Music` lalu Spasi | GStreamer di daemon panel. Bisa berjalan tanpa X11, Wayland atau Flatpak. |
| Berkas lokal, lanjutkan setelah panel terakhir ditutup | `spotify-panel --local ~/Music --keep-playing` | Antrean berjalan sampai selesai. Buka `spotify-panel` untuk mengendalikan lagi. |
| Spotify dengan pairing Flatpak | `spotify-panel --spotify-sonora` | Soloist, tanpa GUI. Tutup Sonora lewat Quit dahulu. |
| Spotify dengan pairing terpisah | `spotify-panel --spotify` | Soloist mandiri. |
| Spotify desktop | `spotify-panel` | Panel mengikuti Sonora desktop melalui MPRIS dan CLI. Tekan `o` untuk membuka aplikasinya secara eksplisit. |

## Instalasi dan pembaruan

Untuk pemasangan pertama, siapkan [paket Ubuntu sesuai sumber audio](../../REQUIREMENTS.md#sonora) dan jalankan `./restore.py --only sonora`. Tambahkan [Pinfetch](../pinfetch/) untuk sampul album dan panel kanan otomatis di Ghostty.

Untuk memperbarui instalasi Sonora, jeda pemutaran, tutup semua panel musik dan tunggu dua detik. Jalankan perintah berikut dari akar checkout di branch `main`, lalu buka sesi Sonora baru.

```sh
git pull --ff-only origin main
./restore.py --only sonora --runtime-only
```

Gunakan `./restore.py --only pinfetch sonora --runtime-only` jika ingin memperbarui runtime kedua modul sekaligus. Installer mencadangkan runtime lama dan memakai konfigurasi pengguna yang sudah ada. Untuk memperbarui binary visualizer Rust, ikuti langkah build di bawah.

[Benchmark Spotify live](../../docs/sonora-spotify-live-ab.md) · [Audit headless dan rollback](../../docs/sonora-headless-audit.md) · [Riwayat pengukuran terminal](../../docs/terminal-performance.md)

Ikon kucing dan radio untuk pengontrol media GNOME berasal dari `alpacasonora.desktop` dan `alpacasonora.png` di direktori data pengguna. Identitas MPRIS ini dipakai untuk Spotify headless dan musik lokal. Jika masih terlihat ikon lama setelah pembaruan, tutup semua panel, hentikan pemutaran yang ditinggalkan berjalan dan buka kembali panel. Konfigurasi ekstensi GNOME tidak perlu diubah.

## Musik lokal tanpa GUI

Pilih folder berisi WAV, FLAC, Ogg, Opus, MP3, M4A atau AAC. Dukungan dekode mengikuti plugin GStreamer. Secara default, folder dibaca satu tingkat saat sesi dimulai dengan batas 4.096 lagu dan playlist. `/` mencari nama berkas. Tekan Enter tanpa kata kunci untuk melihat antrean berikutnya. `p` membuka playlist M3U atau M3U8 berisi nama berkas di folder yang sama. Jalur di luar folder, symlink dan URL jaringan diabaikan.

Untuk `lagu.flac`, simpan `lagu.lrc` atau `lagu.txt` di sampingnya. Sampul bisa berupa `lagu.jpg`, `cover.png` atau `folder.jpg` (JPG, JPEG dan PNG). Berkas lirik dan playlist dibatasi 256 KiB per berkas dan 4.096 baris lirik atau entri audio. Daftar ini hanya dibaca. Antrean lokal berada di RAM selama sesi. Untuk menyertakan subfolder, isi `library-recursive` dengan `on` pada direktori konfigurasi Sonora. Pemindaian dibatasi 4.096 folder, mengabaikan symlink, dan membaca jalur M3U relatif terhadap berkas playlist. Isi `library-fuzzy` dengan `on` untuk menampilkan hingga 30 kecocokan ejaan saat pencarian biasa kosong.

Semua panel mengikuti satu sumber. Tutup Sonora desktop sebelum memakai mode lokal. Jika desktop mengambil nama MPRIS Sonora, daemon menghentikan mesin lokal dan mengikuti desktop. Jeda dulu sebelum menekan `o` untuk beralih. Untuk mengganti folder, jeda dan tutup semua panel selama dua detik. Opsi `--keep-playing` berlaku untuk sesi lokal bersama. Jika tidak dipilih, daemon berhenti sekitar 1,2 detik setelah panel terakhir tutup. Menutup satu panel tidak menghentikan panel lain.

## Mode putar

Tekan **`p`**, pilih playlist dengan `↑` atau `↓`, lalu tekan **`S` untuk acak** atau **`0` untuk berurutan**. Kedua pilihan memulai playlist dengan pengulangan dimatikan. `Enter` tetap memutar pilihan seperti biasa. Saat mengetik di kolom pencarian, huruf dan angka masuk ke kueri. Tekan `↓` untuk beralih ke daftar.

Di pemutar, klik nama mode atau gunakan tombol berikut. Sorotan merah muda menunjukkan mode yang aktif. Acak bisa dipakai bersama ulang satu atau ulang semua.

<p align="center">
  <img src="../../docs/previews/sonora-playlist.png" width="340" alt="Daftar playlist dengan pilihan 0 Putar urut, S Putar acak dan i Isi playlist">
  <img src="../../docs/previews/sonora-modes.png" width="340" alt="Pemutar dengan mode acak dan ulang satu aktif di bawah spektrum">
</p>

*Pratinjau panel tmux 47 × 28 di Ghostty dengan data dan spektrum contoh.*

| Tombol | Saat lagu diputar atau dijeda |
| --- | --- |
| `S` (Shift+s) | Aktifkan atau matikan acak pada antrean aktif. |
| `1` | Ulangi lagu saat ini. Tekan lagi untuk mematikan pengulangan. |
| `R` (Shift+r) | Ganti pengulangan dari nonaktif ke seluruh playlist, satu lagu, lalu nonaktif lagi. |
| `0` (angka nol) | Kembali ke urutan asli dan matikan pengulangan. |

**Musik lokal.** Acak menyimpan urutan sementara untuk playlist atau folder aktif. Tombol `←` dan `→` mengikuti urutan tersebut, termasuk saat ulang satu aktif. Setiap entri mendapat satu giliran per putaran, termasuk lagu yang sengaja dicantumkan dua kali. Ulang semua memakai kembali urutan yang sama. Perubahan mode mempertahankan lagu dan posisi. Sesi lokal baru dimulai berurutan, termasuk saat memulihkan posisi.

**Spotify Soloist.** Pada playlist, tekan `i` untuk melihat isinya. Di sana, `S` dan `0` memutar **seluruh playlist**, sedangkan `Enter` memutar satu lagu yang disorot. Tekan `Esc` untuk kembali ke daftar semula. Gunakan `Page Up`, `Page Down`, `Home`, dan `End` untuk navigasi cepat. Sonora menunggu konfirmasi konteks playlist sebelum mengatur urutan. Spotify menentukan lagu pertama dan ketersediaan mode melalui [API resmi Soloist](https://developer.spotify.com/personal/documentation/soloist/reference/websocket-api).

Semua panel berbagi mode lewat daemon. Aplikasi pengontrol MPRIS bisa membaca dan menulis `Shuffle` serta `LoopStatus` pada `AlpacaSonora`. Saat mengikuti Sonora desktop, kontrol di pemutar bergantung pada dukungan properti MPRIS aplikasi desktop.

## Spotify tanpa GUI

Mode Soloist opsional sudah diuji dengan pairing Sonora Flatpak. [Hasil uji akun aktif dan batas fitur](../../docs/sonora-spotify.md) · [Persyaratan Ubuntu](../../REQUIREMENTS.md#sonora)

### Memakai pairing Soloist dari Sonora Flatpak

Jika Soloist sudah dipasangkan lewat Sonora 0.55.0, gunakan **Quit** dari tray untuk menutup aplikasi sepenuhnya. Menutup jendela saja dapat meninggalkan aplikasi di tray. Tutup seluruh panel musik selama dua detik bila baru memperbarui kode daemon. Dari akar repo gunakan perintah berikut.

```sh
./restore.py --only sonora --runtime-only
spotify-panel --spotify-sonora
```

Tekan Spasi untuk mengaktifkan pemutar di komputer ini. Musik dapat berpindah dari perangkat Spotify lain. Untuk memilih lagu tertentu, tekan `/`, tempel URI seperti `spotify:track:…` atau tautan `https://open.spotify.com/track/…`, lalu Enter dua kali. Tautan album, artis dan playlist juga diterima. Tekan panah atas atau bawah untuk memilih dari antrean yang tampil setelah menekan `/`.

Opsi ini menggunakan executable Soloist dari Flatpak di host dan folder pairing akun Spotify utama. Soloist membaca sesi sendiri. Aplikasi desktop tidak perlu berjalan. Gunakan mode ini hanya jika kamu memercayai instalasi tersebut dan mengizinkan Soloist memperbarui sesinya. Untuk beralih ke desktop, jeda lagu lalu tekan `o`. Hindari membuka dua pemutar bersamaan.

### Pairing terpisah tanpa Flatpak

Unduh binary Linux dari [Spotify Soloist](https://developer.spotify.com/personal/documentation/soloist), ekstrak, lalu pasang sebagai `~/.local/bin/soloist`. Versi yang diuji 2.0.0.40. Build Spotify kedaluwarsa setelah 90 hari. Perbarui binary dari sumber resmi. Jangan membagikan arsip, key atau folder pairing.

Siapkan API key sendiri dari [dashboard Spotify](https://developer.spotify.com/dashboard/soloist). Jalankan di terminal pribadi. Masukkan key hanya pada prompt tersembunyi milik Soloist.

```sh
data="${XDG_DATA_HOME:-$HOME/.local/share}/alpaca-sonora/soloist"
install -d -m 700 "$data"
~/.local/bin/soloist setup-api-key --data-dir "$data"
spotify-panel --spotify
```

Saat diminta, pilih **Sonora Soloist** dari aplikasi Spotify resmi pada jaringan yang sama. Setelah pairing, Soloist menyimpan sesi. Mode ini tidak memakai data, preferensi kualitas atau lirik dari Flatpak. Ketersediaan akun, kualitas dan fitur mengikuti Spotify.

### Katalog dan playlist

Antrean dan pemutaran URI tetap tersedia tanpa Web API. Untuk pencarian dan playlist, gunakan salah satu perintah ini di desktop dengan Secret Service.

| Aplikasi Developer | Redirect URI yang harus terdaftar | Login |
|---|---|---|
| Alpi’s Jukebox milik sendiri | `http://127.0.0.1:4389/callback` | `spotify-panel --catalog-login --jukebox` |
| Aplikasi terpisah | `http://127.0.0.1:8989/login` | `spotify-panel --catalog-login` |

Masukkan hanya Client ID saat diminta. Setujui akses baca di browser lalu tutup tab. Jangan jalankan skrip login portfolio bersamaan karena port callback sama. Tidak perlu menyalin token atau mengubah Vercel. Jalankan ulang perintah yang sama jika izin kedaluwarsa.

Untuk keluar dari katalog di komputer ini, jeda musik, tutup semua panel hingga daemon berhenti lalu hapus hanya entri **Alpaca Sonora catalog** di keyring. Mencabut izin seluruh aplikasi di Spotify bisa memutus akses portfolio. Batas API berlaku bersama untuk satu aplikasi. Spotify dapat membatasi isi playlist menurut kepemilikan dan kolaborasi.

### Lirik tanpa desktop

Profil bersama mencari lirik di cache Sonora lebih dahulu. Untuk mengizinkan kedua profil Soloist mencari lirik yang belum tersedia melalui [LRCLIB](https://lrclib.net/docs), buat berkas `${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-sonora/lyrics` berisi satu baris `lrclib`. Opsi ini nonaktif pada instalasi baru. Saat lirik terlihat, daemon bisa mengirim judul, artis pertama, album dan durasi lewat HTTPS. Isi `lyrics-prefetch` dengan `on` untuk memuat lirik juga saat tampilan spektrum aktif. Permintaan LRCLIB hanya membawa metadata lagu. Tekan `l` untuk membaca. Hapus berkas pilihan tersebut untuk menonaktifkan pencarian berikutnya.

| Tombol dalam mode Soloist | Fungsi |
|---|---|
| `/` dan Enter tanpa kueri | Antrean saat perangkat aktif |
| `/` lalu judul | Pencarian Web API. Awali kueri dengan `artist:`, `album:` atau `playlist:` untuk kategori lain. |
| `p` | Playlist Web API |
| `i` pada hasil | Lihat album artis, lagu album atau isi playlist jika diizinkan |
| `u` pada hasil | Tampilkan URI Spotify |
| `a` pada lagu | Tambahkan ke antrean saat Soloist aktif |
| `[` dan `]` | Mundur atau maju 10 detik |
| `-` dan `+` | Volume turun atau naik 5 poin |
| `S`, `1`, `R`, `0` | [Acak, ulang satu, siklus ulang, atau kembali berurutan](#mode-putar) |

### Startup, pembaruan dan rollback

Tambahkan `--keep-playing` untuk melanjutkan pemutaran saat panel terakhir ditutup. Buka `spotify-panel` untuk menyambung kembali. Jeda dan tutup semua panel untuk menghentikan sesi. Tombol `l`, `v`, Spasi, panah dan `q` tetap berlaku.

Agar panel kanan otomatis memilih profil, buat berkas `${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-sonora/profile` berisi satu baris `spotify-sonora` atau `spotify`. Tanpa berkas ini panel mengikuti sesi yang tersedia. `spotify-panel --desktop` mengabaikan pilihan default dan tetap menunggu `o` bila GUI belum berjalan. `spotify-panel --local ~/Music` memilih folder seperti sebelumnya. Saat masih ada backend aktif, semua panel berbagi sumber tersebut.

Untuk kembali ke perilaku lama, hentikan sesi dan hapus hanya berkas pilihan profil tadi jika dibuat. Untuk memulihkan versi sebelum Soloist, jalankan `git worktree add --detach ../sonora-lama 053e9da`, kemudian `(cd ../sonora-lama && ./restore.py --only sonora --runtime-only)`. Hapus checkout sementara dengan `git worktree remove ../sonora-lama` setelah verifikasi. Modul tambahan yang tersisa tidak diimpor versi lama. Installer juga mencetak lokasi backup program sebelumnya. Setelah panel ditutup, cache yang bisa dibangun ulang berada di `${XDG_CACHE_HOME:-$HOME/.cache}/alpaca-sonora`. Jangan hapus direktori data Soloist atau data Sonora untuk rollback.

## Kontrol tanpa panel

```sh
spotify-panel --local ~/Music --headless
spotify-panel --remote status
spotify-panel --remote diagnostics
spotify-panel --remote pause
spotify-panel --sleep 1800
spotify-panel --sleep 0
```

`--headless` mulai memutar folder lokal dan mempertahankan daemon tanpa tmux. `--remote` mengendalikan sesi Sonora yang sudah ada. Selain `status` dan `pause`, tersedia `play`, `toggle`, `next`, `previous`, dan `stop`. Timer tidur menerima detik dan menjeda sesi aktif. Nilai `0` membatalkannya. `--remote diagnostics` melaporkan format PCM, sample rate, sink, periode buffer stream dan hitungan gabungan xrun/error graph PipeWire.

Untuk skrip, gunakan perintah eksplisit seperti `spotify-panel --remote shuffle-on`, `--remote shuffle-off`, `--remote repeat-one`, `--remote repeat-all`, atau `--remote repeat-off`. Perintah `--remote shuffle` dan `--remote repeat` mengikuti siklus tombol panel. `--remote sequential` mereset keduanya. Periksa `Shuffle` dan `LoopStatus` lewat `--remote status` untuk melihat keadaan yang sudah dikonfirmasi pemutar.

### Preferensi headless

Simpan tiap nilai dalam berkas satu baris di `${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-sonora`. Buka sesi baru untuk menerapkan perubahan profil, pustaka, atau backend audio.

| Berkas | Nilai dan perilaku |
| --- | --- |
| `performance` | `eco` menargetkan spektrum 10 Hz, `balanced` 20 Hz, dan `performance` 25 Hz. `auto` memilih Eco saat baterai melepas daya dan Balanced dalam kondisi lain saat proses mulai. Default Balanced. |
| `audio-cache-mb` | `100`, `128`, `256`, atau `512` MB. Default 512. Versi Soloist yang diuji menetapkan minimum 100 MB. |
| `audio-cache-dir` | Jalur absolut direktori privat. Default `${XDG_CACHE_HOME:-$HOME/.cache}/alpaca-sonora/audio`. Gunakan folder privat pada tmpfs jika ingin cache hilang saat reboot. |
| `resume-local` | `on` memulihkan track, posisi, dan playlist lokal terakhir untuk folder yang sama. Posisi disimpan pada pergantian dan jeda playback, serta setiap 30 detik selama pemutaran. |
| `listening-stats` | `on` mencatat lama status Playing dan awal trek teramati per hari serta sumber di SQLite lokal selama setahun. Baca JSON dengan `spotify-panel --listening-stats`. Penyimpanan memakai `${XDG_DATA_HOME:-$HOME/.local/share}/alpaca-sonora/listening.sqlite3`. |

Profil mengatur ritme tampilan. Backend memakai konfigurasi output audio yang sama. Spotify tetap mengikuti kualitas streaming dari binary Soloist dan layanan.

### Visualizer Rust opsional

Pada Linux, pasang compiler Rust, `pkg-config`, `libpipewire-0.3-dev`, dan `libclang-dev`. Dari akar repo:

```sh
cargo build --release --locked --manifest-path terminal/sonora/native-wave/Cargo.toml
install -Dm755 terminal/sonora/native-wave/target/release/sonora-wave "$HOME/.local/bin/sonora-wave"
sonora_config="${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-sonora"
install -d -m 700 "$sonora_config"
printf '%s\n' "$HOME/.local/bin/sonora-wave" > "$sonora_config/native-wave"
```

Buka sesi baru. Untuk uji satu sesi dari terminal gunakan `SONORA_NATIVE_WAVE=/jalur/absolut/sonora-wave spotify-panel`. Fallback Python otomatis tersedia ketika worker gagal. Untuk kembali ke jalur Python, hapus preferensi `native-wave` lalu mulai sesi baru.

## Spotify lewat Sonora desktop

Pasang [Sonora versi Flatpak](https://github.com/sonorahq/sonora#flatpak), buka aplikasinya, lalu masuk ke akun Spotify dan pilih Spotify sebagai layanan aktif. Login dilakukan di Sonora pada tiap perangkat.

```sh
flatpak install --user https://sonorahq.github.io/sonora/sonora.flatpakref
flatpak run io.github.nolight132.sonora
```

## Kontrol Sonora dan panel tmux

Saat Sonora desktop tutup dan mode lokal tidak aktif, kucing oren tidur di atas radio kaset. Tekan `o` atau klik **Buka Sonora** untuk beralih ke pemutar. Si oren ikut bernyanyi saat lagu diputar, lalu memejamkan mata dan sesekali mengintip saat dijeda. Lagu Radiohead punya suasana hujan tersendiri. Ukuran gambar mengikuti panel. Untuk maskot diam, jalankan `SONORA_REDUCED_MOTION=1 spotify-panel`.

Pintasan Ctrl+B berlaku dalam sesi Pinfetch dengan modul terkait.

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

- **Sonora** · Jalankan `~/.local/bin/spotify-panel` dari shell untuk melihat pesan kesalahan. Cek `flatpak run --no-documents-portal io.github.nolight132.sonora --help` untuk memastikan versi Sonora mendukung `search`, `playlist`, dan `lyrics`.
- **Lirik** · Jika panel menampilkan “Gagal memuat lirik, mencoba lagi…”, panel akan mencoba lagi setelah 15 detik. Untuk memeriksa respons Sonora saat lagu diputar, jalankan `flatpak run --no-documents-portal io.github.nolight132.sonora --json lyrics`. Opsi ini membuat perintah panel tetap berfungsi saat portal dokumen Flatpak bermasalah.
- **Spektrum** · Putar lagu di Sonora dan pastikan PipeWire tersedia. Backend Python memerlukan `pw-dump` dan `pw-record`. Batang bergerak mengikuti output Sonora dari bass sampai treble.
