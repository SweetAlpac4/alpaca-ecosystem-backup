# WhatsApp di terminal

Perintah `wa` menjalankan [Send-rs 0.12.0](https://github.com/pedromarquetti/send-rs/releases/tag/v0.12.0), klien pihak ketiga berbasis Rust. Profilnya terpisah dari ZapFast. Hanya WhatsApp yang aktif pada konfigurasi awal. Notifikasi desktop dan suara mati.

## Pemulihan

Jalankan dari akar repositori. Pada Linux x86-64, pemulihan memasang peluncur, pemilih emoji, konfigurasi awal, dan program Send-rs tanpa koneksi internet.

```sh
python3 apps/wa/install.py --home "$HOME"
wa --mock
```

Penginstal membuka arsip XZ, memeriksa SHA-256 program, dan menjalankan `--version` di direktori sementara. Penginstal tidak menautkan akun. Opsi `--install-deps` juga diterima untuk pemulihan bersama. Pada arsitektur lain, penginstal hanya menyiapkan skrip dan konfigurasi.

Pastikan `~/.local/bin` ada di `PATH`. Peluncur membutuhkan Bash dan `flock`. Program memakai glibc dan ALSA. Pemilih emoji memakai Python 3 dengan modul `curses`, data Unicode di `/usr/share/unicode/emoji/emoji-test.txt`, serta terminal dengan dukungan emoji. Di Ubuntu paket yang relevan meliputi `util-linux`, `libasound2t64`, `unicode-data`, `fonts-noto-color-emoji`, `tmux`, dan `xclip`. Penginstal tidak mengubah paket sistem.

Konfigurasi lama di `~/.local/share/wa-native/profile/senders/config.toml` selalu dipertahankan. Sebelum mengganti peluncur, pemilih emoji, atau program yang berbeda, penginstal membuat salinan di `~/.local/state/backup/before-restore-wa-*/`. Sesi, kunci perangkat, akun, pesan, lampiran, dan log tidak disertakan dalam repositori.

## Pemakaian

Jalankan `wa`, lalu pilih **Perangkat tertaut** → **Tautkan perangkat** di WhatsApp pada ponsel. Pindai kode QR pada terminal pribadi. Saat menautkan akun di panel tmux pendek, peluncur dapat memperbesar panel sementara. Gunakan **Ctrl+B** lalu **z** untuk mengubah ukuran panel. Jika kode masih terpotong, perkecil font.

| Tombol | Fungsi |
| --- | --- |
| `j` / `k` | Pilih percakapan |
| `Enter` | Buka percakapan atau kirim pesan saat menulis |
| `i` | Tulis pesan |
| `Alt+Enter` | Sisipkan baris baru |
| `/` | Cari |
| `Esc` | Kembali |
| `?` | Bantuan |
| `Ctrl+C` | Keluar |

Saat menulis di tmux, tekan awalan tmux (biasanya **Ctrl+B**) lalu **e**. Cari emoji dengan nama atau kata seperti `nangis`, `wkwk`, atau `fire`, lalu tekan **Enter**. Peluncur memakai pintasan ini hanya jika tersedia dan melepasnya saat keluar. Untuk menyalin emoji ke clipboard X11 melalui `xclip`, gunakan `wa emoji` di panel lain.

`wa --mock` membuka demo dengan data contoh. Untuk menghapus tautan akun sungguhan, gunakan menu **Perangkat tertaut** di ponsel. Jaga kerahasiaan data lokal di `~/.local/share/wa-native/profile/`.


## Asal program

Arsip `send-rs-0.12.0-Linux-X64.xz` hanya berisi berkas program dari [rilis Linux x86-64](https://github.com/pedromarquetti/send-rs/releases/tag/v0.12.0). Untuk membuat ulang arsip, cocokkan SHA-256 paket resmi `send-rs-0.12.0-Linux-X64.tar.gz` dengan `823b67321941ca023e84fdb395b889c41537e09701fe2c3d89ee9c867b0a9831`. Kompres hanya `send-rs-0.12.0-Linux-X64/send-rs` dengan `xz --threads=1 -6c`. Nilai SHA-256 program yang diperiksa saat pemulihan ada di `install.py`.
