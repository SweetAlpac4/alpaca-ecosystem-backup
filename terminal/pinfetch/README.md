# Pinfetch

[kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch) adalah proyek kolaborasi [SweetAlpac4](https://github.com/SweetAlpac4) dan [Napoleonnnnn](https://github.com/Napoleonnnnn). Versi di sini mengintegrasikan panel dengan Ghostty, tmux dan Zsh. Kode panel ada di [runtime/](runtime/) bersama [lisensi MIT kontributor Pinfetch](runtime/LICENSE).

`./restore.py --only pinfetch` memasang panel atas, runtime, GIF dan konfigurasi tmux. Pemasang menambahkan blok startup ke `~/.zshrc` sambil mempertahankan konfigurasi pengguna. Buka tab baru di Ghostty dengan Zsh. Lihat [kebutuhan sistem](../../REQUIREMENTS.md#pinfetch).

Untuk menambahkan panel kanan, jalankan `./restore.py --only sonora`. Tema, kota dan bantuan F1 dapat dipasang terpisah. Perintah `./restore.py --only terminal` memulihkan kelima modul sekaligus.

## Contoh sesi lengkap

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

## Kucing panel atas

Kucing putih belang tiga sesekali berjalan di atas info dan rebahan di ujung kanan. Klik kiri si belang supaya dia melompat kecil lalu berjalan santai ke tepi. Fokus ketikan tetap di panel yang sama. Kalau tempat tidurnya terisi tanggal atau kalender kontribusi, dia istirahat di luar layar.

Atur `cat = yes` untuk menampilkan si belang atau `cat = no` untuk menyembunyikannya di `~/.config/pinfetch/config`. Tambahkan baris itu kalau konfigurasi lama belum memilikinya. Panel Ghostty membaca perubahan secara otomatis. Pemasangan ulang mempertahankan `config` dan `boxes.conf` yang sudah ada.

## Kalender GitHub di Pinfetch

Setiap tab baru menampilkan info sistem. Tekan `Ctrl+b`, lepas, lalu tekan `g` kecil untuk melihat kalender kontribusi di sebelah GIF Ayame. Ulangi untuk kembali ke info sistem. Pilihan hanya berlaku di tab itu dan tinggi panel tetap 10 baris pada ukuran terminal normal.

Untuk memakai kalender, pasang GitHub CLI (`gh`) dan jalankan `gh auth login` untuk GitHub.com. Kalender mengikuti akun yang aktif di `gh`. Satu kolom mewakili satu minggu. Di terminal lebar, grafik mencakup 12 bulan. Saat ruang menyempit, Pinfetch menampilkan minggu terbaru dan menghitung total untuk rentang yang terlihat.

Pinfetch hanya meminta data saat kalender tampil. Semua tab memakai cache lokal `~/.cache/pinfetch/github.json` selama satu jam. Jika koneksi gagal, kalender memakai data terakhir dan mencoba lagi setelah lima menit.

## Kalau panel belum muncul

Jalankan `~/.local/bin/pinfetch doctor` di Ghostty. Cek apakah `kitten` dan `fastfetch` ada di `PATH`. Dari tab Ghostty di luar tmux, `~/.local/bin/pinfetch ghostty` memulai sesi secara manual dan memuat `ghostty.tmux.conf`.

## Gambar dan siklus hidup

`pinfetch image PATH` menyalin GIF, PNG, atau JPEG apa adanya. Jika memang ingin salinan kecil, `pinfetch image --shrink PATH` memakai konversi lama yang bisa mengurangi resolusi, warna, dan jumlah frame. Simpan sumber aslinya di luar folder gambar.

Panel Ghostty lokal menyimpan piksel GIF hasil dekode `kitten icat` di `$XDG_CACHE_HOME/pinfetch/icat-v1` (default `~/.cache/pinfetch/icat-v1`). Kunci mencakup isi GIF, versi berkas kitten, geometri dan opsi tampilan. Frame yang identik berbagi piksel dengan waktu tayang masing-masing. Tiap panel memakai ID gambar sendiri. Cache ini berisi piksel asli yang dapat dibaca oleh pemilik akun.

- Batas total 96 MiB dan maksimum 48 MiB per entri. Saat ruang kurang, entri terlama yang tidak digunakan dalam 60 detik terakhir dikeluarkan lebih dulu. Berkas sementara yang terputus dibersihkan saat akses berikutnya.
- Jika format, ukuran, izin atau ruang cache tidak sesuai, panel memakai jalur icat biasa. SSH tetap memakai stream. Untuk menonaktifkan cache, ekspor `PINFETCH_GIF_CACHE=0` sebelum memulai sesi baru. Setelah semua panel tutup, folder `icat-v1` aman dihapus.
- Kucing berjalan dalam loop panel. Saat PTY ditutup, panel menghentikan grup proses perintah konten yang sedang aktif. Hindari perintah kustom yang sengaja membuat layanan terpisah dengan `setsid`.
