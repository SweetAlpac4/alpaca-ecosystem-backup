# Pinfetch di Ghostty + Sonora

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

## Pindah ke laptop atau OS baru

### 1. Siapkan Linux

Pasang Ghostty 1.4+, Fastfetch, dan `kitten` dari Kitty. Pastikan ketiganya tersedia di `PATH`. Gunakan Nerd Font untuk ikon. Konfigurasi ini diuji dengan tmux 3.6, Zsh, Python sistem, PipeWire, dan Sonora Flatpak 0.53.0.

Di Ubuntu, pasang dependensi panel dengan perintah berikut.

```sh
sudo apt install git zsh tmux flatpak pipewire-bin python3 python3-gi python3-wcwidth python3-numpy
```

Pasang [Sonora versi Flatpak](https://github.com/sonorahq/sonora#flatpak), buka aplikasinya, lalu masuk ke akun Spotify dan pilih Spotify sebagai layanan aktif. Login dilakukan di Sonora pada tiap perangkat.

```sh
flatpak install --user https://sonorahq.github.io/sonora/sonora.flatpakref
flatpak run io.github.nolight132.sonora
```

### 2. Ambil backup dan jalankan restore

Pakai akun GitHub yang punya akses ke repo privat ini. Jalankan sebagai pengguna biasa.

```sh
git clone git@github.com:SweetAlpac4/pinfetch-backup.git
cd pinfetch-backup
./restore.py
```

Skrip memasang Pinfetch, panel musik, konfigurasi Ghostty dan tmux, lalu menambahkan startup otomatis serta perintah `fv` ke `.zshrc`. Salinan berkas yang diganti disimpan di `~/.local/state/pinfetch-backup/before-restore-*/`. Skrip bisa dijalankan ulang setelah `git pull`.

Buka tab Ghostty baru. Klik panel kanan dan tekan `o` untuk membuka Sonora. Putar satu lagu untuk mengecek sampul, lirik, dan spektrum.

## Kontrol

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
| `fv` di shell kiri | Sembunyikan atau tampilkan Pinfetch di atas. |

Di panel 47 × 28, progres lagu ada di samping sampul. Tampilan lirik memusatkan baris aktif di antara baris sebelumnya dan berikutnya. Jika sumber lirik menyisipkan spasi di antara huruf, panel membaca versi lain dari cache lokal Sonora untuk mencari batas kata yang cocok. Waktu lirik mengikuti versi yang diputar.

## Kalau panel belum muncul

- **Pinfetch** · Jalankan `~/.local/bin/pinfetch doctor` di Ghostty. Cek apakah `kitten` dan `fastfetch` ada di `PATH`. Dari tab Ghostty di luar tmux, `~/.local/bin/pinfetch ghostty` memulai sesi secara manual.
- **Sonora** · Jalankan `~/.local/bin/spotify-panel` dari shell untuk melihat pesan kesalahan. Cek `flatpak run io.github.nolight132.sonora --help` untuk memastikan versi Sonora mendukung `search`, `playlist`, dan `lyrics`.
- **Spektrum** · Putar lagu di Sonora dan pastikan `pw-dump` serta `pw-record` tersedia. Batang bergerak mengikuti output Sonora dari bass sampai treble.
- **Tema** · Jika timer tema lama masih aktif, jalankan `systemctl --user disable --now ghostty-theme.timer` agar Rosé Pine Moon dipakai sepanjang hari.

## Memperbarui backup

| Di laptop | Di repo |
|---|---|
| `~/.config/pinfetch/` | `config/` untuk `config`, `rose.py`, `boxes.conf`, `images/`, `ghostty.tmux.conf`, dan `sonora*.py` |
| `~/.local/bin/spotify-panel` | `bin/spotify-panel` |
| `~/.config/ghostty/` | `ghostty/config.ghostty` dan `ghostty/auto/theme.ghostty` |
| `~/.local/share/kitty-pinfetch/pinfetch/` | `runtime/pinfetch/` untuk kode Pinfetch beserta integrasi tmux |

Gunakan `~/.config/pinfetch/images/...` untuk lokasi GIF dan `$HOME` untuk lokasi panel di tmux. Simpan perubahan startup Zsh di `restore.py`. Tinjau `git diff --cached` sebelum commit dan push. Data akun, token, cache musik, serta isi pribadi `.zshrc` tetap di perangkat.

Folder `runtime/` menyertakan salinan [kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch) yang dipakai di laptop ini beserta [lisensi MIT](runtime/LICENSE). Versi ini memuat `ghostty.tmux.conf` saat membuat sesi. Seluruh kode panel tersedia dari satu clone.
