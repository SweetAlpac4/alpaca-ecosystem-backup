# Kustomisasi Ladybird Alpaca Ecosystem

Instalasi aktif memakai paket resmi 2026.51.1 melalui tautan `~/.local/opt/ladybird`. Versi yang dikonfirmasi oleh biner adalah 2026.51.1. Tag resmi menunjuk ke `e73588885f7352287e4211c1596f8a8283cd9472`. Paket sistem di `/opt/ladybird` masih 2026.51.0. [Tag dan catatan rilis](https://github.com/LadybirdBrowser/ladybird/releases/tag/2026.51.1).

| Kustomisasi | Lokasi dan dampak | Risiko saat update dan cara membawa kembali |
|---|---|---|
| Rosé Pine | `rose/`, `systemd/`, `ladybird-rose` dan `install.py` mengelola tab baru lokal, aksen, dan preferensi unload. | Nama pengaturan dan format profil bisa berubah. Gunakan langkah restore, apply, status, dan rollback di [README](README.md). |
| Tombol dan integrasi RAMtop | `controls/controls.cpp`, `controls/run` dan `ladybird-controls` menambahkan tombol Qt, aksi tab dari browser, pembacaan tekanan RAM, dan indikator tab tidur. | Kontrak widget, aksi, dan ABI Qt dapat berubah. Rebuild dengan `controls/build.sh` setelah perubahan ABI dan uji aksi serta hibernasi lewat profil terpisah. |
| Ekstensi percakapan | `controls/chatgpt/` dan `controls/run` memuat ekstensi yang menyembunyikan isi pesan di luar viewport. | Bergantung pada struktur DOM ChatGPT dan izin ekstensi browser. Rilis 2026.51.1 meminta peninjauan ulang ekstensi yang dipasang pada rilis lebih lama. Pertahankan alur konfirmasi bawaan. Uji fixture dengan `python3 -B tests/test_ladybird_chatgpt.py` dari Git root. |

Belum ada patch engine atau perubahan di source upstream pada sesi ini. `benchmark-rendering.py` memakai WebDriver dan profil kosong untuk pengukuran. Potensi kontribusi upstream bergantung pada reproduksi minimal yang mengisolasi perilaku engine.

## Source dan build eksperimental

Source diperoleh terpisah dari monorepo. Sebelum configure, periksa toolchain, RAM tersedia, dan ruang disk. Ubuntu 26.04.1 yang diuji memiliki Ninja dan GCC 15.2, tetapi CMake, ccache dan metadata Qt6Widgets development tidak ditemukan pada PATH atau pkg-config. Build engine belum dikonfigurasi. Perintah berikut merekam jalur build yang akan dipakai setelah prasyarat tag tersedia. CMake dapat memilih compiler melalui opsi yang didokumentasikan upstream.

```sh
git clone --depth 1 --branch 2026.51.1 https://github.com/LadybirdBrowser/ladybird.git /tmp/alpaca-ladybird-source-2026.51.1
cd /tmp/alpaca-ladybird-source-2026.51.1
git rev-parse HEAD
free -h
df -h .
VCPKG_MAX_CONCURRENCY=1 CMAKE_BUILD_PARALLEL_LEVEL=1 cmake --preset Release -B Build/alpaca-experimental -DLAGOM_LINK_POOL_SIZE=1
cmake --build Build/alpaca-experimental --parallel 1
./Build/alpaca-experimental/bin/ladybird --temporary-profile https://alpaca.web.id/
```

Gunakan direktori build yang sama untuk iterasi incremental. Jalur biner mengikuti instruksi manual dari tag. Untuk pengujian standar web, gunakan runner upstream dari build tersebut dan pilih kasus berdasarkan reproduksi minimal. [Instruksi build pada tag 2026.51.1](https://github.com/LadybirdBrowser/ladybird/blob/2026.51.1/Documentation/BuildInstructionsLadybird.md).
