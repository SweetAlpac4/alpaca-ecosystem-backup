# Sumber dan kredit pihak ketiga

[Lisensi MIT backup](LICENSE) berlaku untuk karya asli SweetAlpac4. Daftar ini menjelaskan asal komponen lain agar kamu bisa memeriksa kode, kredit, dan ketentuannya sebelum memakai atau membagikannya kembali.

## Pinfetch dan gambar

[kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch) adalah proyek kolaborasi [SweetAlpac4](https://github.com/SweetAlpac4) dan [Napoleonnnnn](https://github.com/Napoleonnnnn). Versi untuk Ghostty dan tmux di [runtime Pinfetch](terminal/pinfetch/runtime/) menyertakan [lisensi MIT asli](terminal/pinfetch/runtime/LICENSE) © 2026 kitty-pinfetch contributors.

| Berkas di [folder gambar Pinfetch](terminal/pinfetch/config/images/) | Asal |
|---|---|
| `sample.gif` | [Salinan dari kitty-pinfetch](https://github.com/Napoleonnnnn/kitty-pinfetch/blob/main/assets/sample.gif) |
| `adodance.gif`, `ado2dance.gif`, `ayame.gif`, `chiyoono.gif` | [Tenor](https://tenor.com/). Tautan unggahan asli dan nama kreator tiap GIF tidak tersimpan di backup. |

Hak atas GIF tetap pada pemilik masing-masing. Kredit platform tidak memberi izin untuk mendistribusikan ulang gambar. Lihat [ketentuan Tenor](https://tenor.com/legal-terms). Untuk memakai gambar sendiri, ubah nilai `image` di `~/.config/pinfetch/config`.

## Kode dan aplikasi

| Modul | Komponen dan sumber |
|---|---|
| [Ghostty](terminal/ghostty/) | Konfigurasi memilih tema [Rosé Pine Moon](https://rosepinetheme.com/) di Ghostty. |
| [Sonora](terminal/sonora/) | Panel berkomunikasi dengan [Sonora](https://github.com/sonorahq/sonora) yang dipasang terpisah melalui Flatpak. |
| [Mayrell](apps/mayrell/) | [Patch antarmuka](apps/mayrell/patches/0.177.4.patch) untuk [OpenAI Codex 0.177.4](https://github.com/openai/codex/tree/rust-v0.177.4). Kit menyertakan [Apache License 2.0](apps/mayrell/patches/CODEX-LICENSE) dan [NOTICE](apps/mayrell/patches/CODEX-NOTICE) dari versi tersebut. |
| [Alpaca Splash](apps/alpaca-splash/) | [Gambar pratinjau](docs/previews/alpaca-splash.png) berasal dari [repo Alpaca Splash](https://github.com/SweetAlpac4/alpaca-splash). Lihat [lisensi MIT](https://github.com/SweetAlpac4/alpaca-splash/blob/main/LICENSE) dan [kredit aset Mayrell dan latar](https://github.com/SweetAlpac4/alpaca-splash/blob/main/THIRD_PARTY.md). |
| [Catur](apps/catur/) | [Chess TUI 2.9.0](https://crates.io/crates/chess-tui/2.9.0) dengan [perbaikan giliran bot](apps/catur/source/bot-turn.patch), [kode sumber hasil modifikasi](apps/catur/source/chess-tui-2.9.0-patched.tar.gz) dan [GPLv3](apps/catur/LICENSE). |
| [Web](apps/web/) | Biner [TextSurfer pada revisi `c671be8`](https://github.com/srad/TextSurfer/tree/c671be8175734418d304f15bee34dc79e542f479) dengan [patch lokal](apps/web/textsurfer.patch). Mode Firefox memakai [Playwright](https://github.com/microsoft/playwright) yang diunduh saat pemasangan opsional. |
| [WhatsApp](apps/wa/) | Biner Linux x86-64 dari [Send-rs v0.12.0](https://github.com/pedromarquetti/send-rs/releases/tag/v0.12.0). Lihat [cara memeriksa arsip](apps/wa/#asal-program). |

Lisensi distribusi TextSurfer dan Send-rs belum terverifikasi untuk versi di atas. Periksa ketentuan proyek asal sebelum mendistribusikan binernya.

## Paket Ubuntu

Tautan berikut membuka berkas deskripsi sumber `.dsc` untuk versi yang dibundel. Berkas ini memuat nama arsip sumber dan checksum. Untuk mengunduh sekaligus mengekstraknya dengan `dget` dari paket `devscripts`, jalankan `dget -x URL_DSC` di direktori kosong dengan URL yang dipilih.

### Catur

[Paket biner asal](apps/catur/source/Ubuntu-sources) · [SHA-256 paket](apps/catur/source/Ubuntu-SHA256) · [Pemberitahuan hak cipta](apps/catur/source/copyright.tar.gz)

- [stockfish 17-1build1](https://archive.ubuntu.com/ubuntu/pool/universe/s/stockfish/stockfish_17-1build1.dsc)
- [ethereal-chess 12.00+ds1-1build1](https://archive.ubuntu.com/ubuntu/pool/universe/e/ethereal-chess/ethereal-chess_12.00+ds1-1build1.dsc)
- [glaurung 2.2-6build1](https://archive.ubuntu.com/ubuntu/pool/universe/g/glaurung/glaurung_2.2-6build1.dsc)
- [toga2 3.0.0.1SE1-4build1](https://archive.ubuntu.com/ubuntu/pool/universe/t/toga2/toga2_3.0.0.1SE1-4build1.dsc)
- [fathom 1.0+git.20190811.97fb5c-1build2](https://archive.ubuntu.com/ubuntu/pool/universe/f/fathom/fathom_1.0+git.20190811.97fb5c-1build2.dsc) untuk libfathom1

### Nonton

[Paket mpv dan pustaka pendukung](apps/nonton/ubuntu-26.04-amd64/) · [SHA-256 paket](apps/nonton/ubuntu-26.04-amd64/SHA256SUMS)

Setiap paket `.deb` memuat keterangan hak cipta di `usr/share/doc/`. Gunakan `dpkg-deb -x NAMA_PAKET.deb tujuan` untuk melihat isinya tanpa memasang paket ke sistem.

- [mpv 0.41.0-2ubuntu4](https://archive.ubuntu.com/ubuntu/pool/universe/m/mpv/mpv_0.41.0-2ubuntu4.dsc)
- [lua5.2 5.2.4-4](https://archive.ubuntu.com/ubuntu/pool/universe/l/lua5.2/lua5.2_5.2.4-4.dsc) untuk liblua5.2-0
- [mujs 1.3.8-2](https://archive.ubuntu.com/ubuntu/pool/universe/m/mujs/mujs_1.3.8-2.dsc) untuk libmujs3
- [libsixel 1.10.5-1build1](https://archive.ubuntu.com/ubuntu/pool/universe/libs/libsixel/libsixel_1.10.5-1build1.dsc) untuk libsixel1
- [sndio 1.10.0-0.2](https://archive.ubuntu.com/ubuntu/pool/universe/s/sndio/sndio_1.10.0-0.2.dsc) untuk libsndio7.0
- [libxpresent 1.0.1-1build1](https://archive.ubuntu.com/ubuntu/pool/universe/libx/libxpresent/libxpresent_1.0.1-1build1.dsc) untuk libxpresent1
