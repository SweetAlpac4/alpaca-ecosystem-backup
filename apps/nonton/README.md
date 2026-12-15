# Nonton

Putar video di panel kiri Ghostty sambil mempertahankan gambar Pinfetch dan Sonora. Di dalam tmux, `nonton` menyesuaikan resolusi dengan ukuran panel saat pemutaran dimulai, hingga 2.073.600 piksel per frame. Panel 111 × 30 sel dengan ukuran sel 12 × 26 piksel menghasilkan gambar sekitar 1332 × 749 untuk film 16∶9.

## Pemulihan

Dari direktori utama repo, jalankan salah satu perintah berikut untuk memulihkan pemutar saja.

```sh
python3 apps/nonton/install.py
python3 apps/nonton/install.py --install-deps
```

Perintah pertama berjalan luring. Keduanya memasang `~/.local/bin/nonton` dan menyimpan peluncur lama yang berbeda di `~/.local/state/backup/before-restore-nonton-*/`. Opsi `--home /lokasi/tujuan` memungkinkan uji instalasi ke direktori terpisah.

Pemutar memakai Python 3.10+ beserta curses. Gunakan tmux dengan `allow-passthrough on` dan Ghostty yang mendukung protokol grafis Kitty. Pemutaran di panel memerlukan `/dev/shm` yang bisa ditulis. Sepuluh berkas RGB sementara bergantian dipakai, hingga sekitar 60 MiB pada 1080p. Pemutar membersihkannya saat keluar normal.

Saat pemulihan, skrip memilih mpv dengan urutan berikut.

1. Gunakan mpv yang sudah cocok di `~/.local/share/nonton/usr/bin/mpv` atau di `PATH`. Skrip memeriksa keluaran Kitty serta opsi `--vo-kitty-width` dan `--vo-kitty-height`.
2. Pada Ubuntu 26.04 x86-64, periksa SHA-256 paket dalam `ubuntu-26.04-amd64/`, ekstrak dengan `dpkg-deb`, lalu uji mpv sebelum menyimpan di direktori pengguna. Enam paket asli dari arsip Ubuntu memuat mpv 0.41.0, Lua 5.2, MuJS, libsixel, sndio dan libXpresent. Mesin sumber sudah memiliki pustaka lain seperti FFmpeg, libplacebo dan pustaka tampilan serta audio.
3. Bila pustaka masih kurang, gunakan `--install-deps` pada Debian atau Ubuntu. Skrip menyimulasikan pemasangan, menjalankan `apt-get download` untuk paket yang diperlukan, dan mengekstraknya secara lokal tanpa sudo. Daftar paket APT harus mutakhir. Jika repositori hanya menyediakan versi lama, pasang sendiri mpv yang mendukung Kitty di `PATH`. Salinan mpv lokal yang sudah ada tetap utuh.

## Pemakaian

```sh
nonton
nonton ~/Videos
nonton "$HOME/Downloads/film saya.mp4"
nonton --ascii
nonton --window
```

Tanpa argumen, daftar menampilkan video dari `~/Downloads` dan `~/Videos`, diurutkan dari yang terbaru. Ketik untuk mencari, gunakan ↑ dan ↓ untuk memilih, tekan Enter untuk memutar, lalu Esc untuk menutup daftar. Spasi menjeda, ← dan → melompat, 9 dan 0 mengatur volume, `j` berganti takarir, dan `q` berhenti.

Opsi `--ascii` memakai blok warna dengan keluaran mpv `tct`. Opsi `--window` membuka jendela mpv. Backup ini hanya membawa peluncur dan paket pemutar. Salin koleksi video dan takarir secara terpisah.
