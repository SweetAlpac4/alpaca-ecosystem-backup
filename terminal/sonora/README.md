# Panel Sonora

Pasang dengan `./restore.py --only sonora` lalu jalankan `spotify-panel` dari terminal. Pasang juga [Pinfetch](../pinfetch/) untuk sampul album dan panel kanan otomatis di Ghostty. Panel tunggal tetap bisa menampilkan kontrol dan lirik.

Panel pertama memulai satu daemon untuk metadata MPRIS, lirik, dan spektrum PipeWire. Panel lain terhubung melalui soket Unix di direktori runtime pengguna. Daemon berhenti otomatis 1,2 detik setelah panel terakhir ditutup.

Siapkan Flatpak, Python GI, wcwidth, NumPy, PipeWire dan sesi desktop dengan D-Bus. Lihat [paket Ubuntu](../../REQUIREMENTS.md#sonora).

Pasang [Sonora versi Flatpak](https://github.com/sonorahq/sonora#flatpak), buka aplikasinya, lalu masuk ke akun Spotify dan pilih Spotify sebagai layanan aktif. Login dilakukan di Sonora pada tiap perangkat.

```sh
flatpak install --user https://sonorahq.github.io/sonora/sonora.flatpakref
flatpak run io.github.nolight132.sonora
```

## Kontrol Sonora dan panel tmux

Saat Sonora tutup, kucing oren tidur di atas radio kaset. Tekan `o` atau klik **Buka Sonora** untuk beralih ke pemutar. Si oren ikut bernyanyi saat lagu diputar, lalu memejamkan mata dan sesekali mengintip saat dijeda. Lagu Radiohead punya suasana hujan tersendiri. Ukuran gambar mengikuti panel. Untuk maskot diam, jalankan `SONORA_REDUCED_MOTION=1 spotify-panel`.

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
