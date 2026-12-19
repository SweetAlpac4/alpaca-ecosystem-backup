# Panel Sonora

Pilih sumber sesuai musik yang ingin kamu putar. Panel berbagi satu daemon lewat soket Unix di direktori runtime pengguna.

| Sumber | Perintah | Pemutar |
| --- | --- | --- |
| Berkas di satu folder | `spotify-panel --local ~/Music` lalu Spasi | GStreamer di daemon panel. Bisa berjalan tanpa X11, Wayland atau Flatpak. |
| Berkas lokal, lanjutkan setelah panel terakhir ditutup | `spotify-panel --local ~/Music --keep-playing` | Antrean berjalan sampai selesai. Buka `spotify-panel` untuk mengendalikan lagi. |
| Spotify | `spotify-panel` | Panel mengikuti Sonora desktop melalui MPRIS dan CLI. Tekan `o` untuk membuka aplikasinya secara eksplisit. |

## Instalasi dan pembaruan

Untuk pemasangan pertama, siapkan [paket Ubuntu sesuai sumber audio](../../REQUIREMENTS.md#sonora) dan jalankan `./restore.py --only sonora`. Tambahkan [Pinfetch](../pinfetch/) untuk sampul album dan panel kanan otomatis di Ghostty.

Jika kedua modul sudah terpasang, jeda pemutaran lokal, tutup semua panel musik dan tunggu dua detik. Dari akar repo jalankan perintah berikut, lalu buka tab baru. Konfigurasi tmux, Ghostty, Zsh dan gambar yang ada tetap dipakai.

```sh
./restore.py --only pinfetch sonora --runtime-only
```

[Arsitektur, pengukuran dan rollback](../../docs/terminal-performance.md)

## Musik lokal tanpa GUI

Pilih folder berisi WAV, FLAC, Ogg, Opus, MP3, M4A atau AAC. Dukungan dekode mengikuti plugin GStreamer. Folder dibaca satu tingkat saat sesi dimulai dengan batas 4.096 lagu dan playlist. `/` mencari nama berkas. Tekan Enter tanpa kata kunci untuk melihat antrean berikutnya. `p` membuka playlist M3U atau M3U8 berisi nama berkas di folder yang sama. Jalur di luar folder, symlink dan URL jaringan diabaikan.

Untuk `lagu.flac`, simpan `lagu.lrc` atau `lagu.txt` di sampingnya. Sampul bisa berupa `lagu.jpg`, `cover.png` atau `folder.jpg` (JPG, JPEG dan PNG). Berkas lirik dan playlist dibatasi 256 KiB per berkas dan 4.096 baris lirik atau entri audio. Daftar ini hanya dibaca. Antrean lokal berada di RAM selama sesi.

Semua panel mengikuti satu sumber. Tutup Sonora desktop sebelum memakai mode lokal. Jika desktop mengambil nama MPRIS Sonora, daemon menghentikan mesin lokal dan mengikuti desktop. Jeda dulu sebelum menekan `o` untuk beralih. Untuk mengganti folder, jeda dan tutup semua panel selama dua detik. Opsi `--keep-playing` berlaku untuk sesi lokal bersama. Jika tidak dipilih, daemon berhenti sekitar 1,2 detik setelah panel terakhir tutup. Menutup satu panel tidak menghentikan panel lain.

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
- **Spektrum** · Putar lagu di Sonora dan pastikan `pw-dump` serta `pw-record` tersedia. Batang bergerak mengikuti output Sonora dari bass sampai treble.
