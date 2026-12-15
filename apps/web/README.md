# Jelajah di Ghostty

Jalankan `web` untuk membuka TextSurfer. Ketik URL atau kata kunci di kolom alamat, lalu tekan Enter. Pencarian memakai Bing. Hasil yang dikenali ditampilkan sebagai daftar ringkas dengan tautan langsung.

```sh
web
web cuaca Banda Aceh
web --images example.org
web --dump example.org
web --full example.org
```

| Tombol | Fungsi |
|---|---|
| Ctrl+L | Kosongkan kolom alamat untuk pencarian baru |
| Tab lalu Enter | Pilih dan buka tautan |
| Ctrl+B atau Alt+← | Kembali di TextSurfer |
| Ctrl+F | Maju |
| Ctrl+Q | Keluar |

Jika tmux memakai Ctrl+B sebagai awalan, tekan dua kali untuk meneruskannya ke browser. Mode teks melewati pengunduhan gambar halaman dan cocok untuk membaca halaman publik. Gunakan `--images` untuk memuat gambar dan `--dump` untuk mencetak teks ke keluaran standar. TextSurfer di sini tidak menjalankan JavaScript atau membuka URL `file://`.

## Memulihkan browser saja

Jalankan dari direktori utama repo. Gunakan Python 3.9+ dengan modul `lzma` dan pastikan `~/.local/bin` ada di `PATH`.

```sh
python3 apps/web/install.py
web --version
```

Pemulihan ini berjalan offline. Skrip memasang berkas di `~/.local/share/jelajah`, membuat pintasan `~/.local/bin/web`, serta menyimpan berkas lama yang berubah di `~/.local/state/backup/before-restore-web-*/`. Opsi `--home DIREKTORI` dapat digunakan untuk menguji di direktori terpisah. Instalasi ulang mempertahankan binary hasil build lokal dan paket Node yang terpasang.

Paket bawaan `textsurfer-linux-x86_64.xz` dibuat di Ubuntu 26.04 untuk Linux x86_64 dengan glibc 2.43. Skrip memeriksa SHA-256 hasil ekstraksi dan menjalankan `--version` sebelum memasangnya. Jika paket tidak cocok dengan laptop baru, bangun dari sumber menggunakan perintah berikut.

```sh
python3 apps/web/install.py --build
```

Siapkan Git, compiler C, Python 3, `nice`, Cargo dan Rust. Versi Rust yang dipakai sebelumnya ialah 1.93.1. Installer mengambil commit [TextSurfer](https://github.com/srad/TextSurfer) yang ditentukan dalam `revision`, menerapkan `textsurfer.patch` termasuk modul Bing, lalu mengompilasi dengan `Cargo.lock`, satu pekerjaan dan prioritas rendah. Siapkan koneksi internet, ruang sementara beberapa GB, dan waktu untuk kompilasi. Sumber sementara dibersihkan setelah build. Cargo dapat menyimpan cache dependensinya.

## Firefox opsional

Untuk halaman yang memerlukan JavaScript gunakan `web --full`. Mode ini memakai Ghostty, Node.js 20+, npm, Playwright Firefox, `/usr/bin/python3` dan `/dev/shm`. Dekoder memakai TurboJPEG bila tersedia dan bisa memakai Pillow sebagai cadangan. Contoh pemasangan di Ubuntu dengan Node.js dan npm yang sudah tersedia di `PATH`.

```sh
sudo apt install python3-pil libturbojpeg0
python3 apps/web/install.py --full
web --full --help
```

Opsi `--full` mengunduh Playwright sesuai `package-lock.json` dan Firefox yang cocok. Pasang pustaka sistem yang diminta Playwright bila instalasi Linux masih minimal. Opsi `--install-deps` menggabungkan pemulihan browser teks dan pemasangan Firefox, serta membangun TextSurfer bila paket bawaan tidak cocok.

Firefox hanya berjalan saat dipanggil dengan `web --full`. Profilnya sementara dan pengunduhan berkas dinonaktifkan. Repo ini tidak menyimpan profil Firefox, cookie, riwayat penjelajahan, cache Playwright, atau `node_modules`.
