# Catur di terminal

Main berdua, lawan bot luring, buka PGN, atau main lewat Lichess. Versi Chess TUI 2.9.0 di sini mengunci giliran bot untuk mouse, keyboard dan input notasi. Saat dilanjutkan, partai bot yang terdampak bug lama dibersihkan dari langkah identik yang berurutan.

## Pemasangan

Siapkan [Python 3.11+, Linux x86-64, glibc 2.39+ dan pustaka audio](../../REQUIREMENTS.md#catur). Dari akar repo jalankan perintah berikut. Catur bisa dipasang sendiri tanpa Ghostty, Pinfetch, Rust atau internet setelah clone.

```sh
./restore.py --only catur
export PATH="$HOME/.local/bin:$PATH"
catur bot
```

Kalau hanya menyalin folder ini, jalankan `python3 install.py` dari folder tersebut. Pemasang memeriksa SHA-256, mengekstrak program ke `~/.local/share/catur`, dan membuat tautan `~/.local/bin/catur`. Konfigurasi dan tema awal dibuat hanya jika belum ada. Konfigurasi, token, PGN dan partai tersimpan dari perangkat lama tidak disertakan. Untuk membawa partai pribadi, salin sendiri `~/.config/chess-tui/resume_bot.json` atau `resume_local.json`. Periksa lokasi mesin di bagian `bot.path` jika nama pengguna berubah.

## Pemakaian

| Perintah | Fungsi |
|---|---|
| `catur` | Menu utama, main lokal dan Lichess |
| `catur bot` | Pilih Toga, Ethereal, Glaurung, Stockfish atau acak |
| `catur bot toga` | Langsung atur partai dengan Toga |
| `catur bot acak` | Pilih bot lain secara acak |
| `catur tema ikon` atau `catur tema nama` | Ubah tampilan bidak |
| `catur pgn partai.pgn` | Buka berkas atau folder PGN |
| `catur replay hikaru 2025-02` | Unduh hingga 25 partai publik dari Chess.com |
| `catur replay` | Buka arsip terakhir secara luring |

Gunakan ← → untuk mengatur waktu, warna, kedalaman dan kesulitan. Tekan Enter untuk lanjut atau `r` di menu Play Bot untuk melanjutkan partai tersimpan. Saat giliranmu, klik bidak dan tujuan atau gunakan panah dan Enter. Tekan `m` untuk notasi seperti `e4` atau `Nf3`, Esc untuk kembali, `s` untuk tema, `?` untuk bantuan dan `q` untuk keluar.

## Sumber dan pemeriksaan

- [Chess TUI 2.9.0](https://crates.io/crates/chess-tui/2.9.0) dengan [patch giliran](source/bot-turn.patch) dan [arsip kode yang sudah diperbaiki](source/chess-tui-2.9.0-patched.tar.gz). Lisensi ada di [LICENSE](LICENSE).
- [Paket mesin Ubuntu](source/Ubuntu-sources), [checksum paket asli](source/Ubuntu-SHA256) dan [keterangan hak cipta](source/copyright.tar.gz). Berkas hasil pengemasan untuk pemasang memakai [checksum tersendiri](linux-x86_64/SHA256SUMS).
- `bot-setup.c` meneruskan input melalui terminal virtual. Kompilasi ulang bila diperlukan dengan `cc -O2 -Wall -Wextra bot-setup.c -o bot-setup -lutil`.
- Untuk menguji giliran dari dua warna setelah instalasi, siapkan `python3-pexpect` lalu jalankan `python3 apps/catur/source/turn_test.py` dari akar repo. Pengujian memakai mesin simulasi dan direktori sementara.

Untuk membangun ulang Chess TUI dari folder ini, siapkan Rust dan Cargo 1.99.1, compiler C, pkg-config serta libasound2-dev. Cargo memerlukan jaringan jika dependensi belum tersimpan.

```sh
tar xzf source/chess-tui-2.9.0-patched.tar.gz
cd chess-tui-2.9.0
CARGO_PROFILE_RELEASE_LTO=false CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16 cargo build --locked --release
```
