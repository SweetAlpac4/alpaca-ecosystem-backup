# Kustomisasi Ladybird Alpaca Ecosystem

Instalasi aktif memakai paket resmi 2026.51.1 melalui tautan `~/.local/opt/ladybird`. Versi yang dikonfirmasi oleh biner adalah 2026.51.1. Tag resmi menunjuk ke `e73588885f7352287e4211c1596f8a8283cd9472`. Paket sistem di `/opt/ladybird` masih 2026.51.0. [Tag dan catatan rilis](https://github.com/LadybirdBrowser/ladybird/releases/tag/2026.51.1).

| Kustomisasi | Lokasi dan dampak | Risiko saat update dan cara membawa kembali |
|---|---|---|
| Rosé Pine | `rose/`, `systemd/`, `ladybird-rose` dan `install.py` mengelola tab baru lokal, aksen, dan preferensi unload. | Nama pengaturan dan format profil bisa berubah. Gunakan langkah restore, apply, status, dan rollback di [README](README.md). |
| Tombol dan integrasi RAMtop | `controls/controls.cpp`, `controls/run` dan `ladybird-controls` menambahkan tombol Qt, aksi tab dari browser, pembacaan tekanan RAM, dan indikator tab tidur. | Kontrak widget, aksi, dan ABI Qt dapat berubah. Rebuild dengan `controls/build.sh` setelah perubahan ABI dan uji aksi serta hibernasi lewat profil terpisah. |
| Ekstensi percakapan | `controls/chatgpt/` dan `controls/run` memuat ekstensi yang menyembunyikan isi pesan di luar viewport. | Bergantung pada struktur DOM ChatGPT dan izin ekstensi browser. Rilis 2026.51.1 meminta peninjauan ulang ekstensi yang dipasang pada rilis lebih lama. Pertahankan alur konfirmasi bawaan. Uji fixture dengan `python3 -B tests/test_ladybird_chatgpt.py` dari Git root. |

Patch engine pribadi yang persisten adalah `patches/0001-close-exported-dmabuf-fd-after-egl-import.patch`, commit `a41fd7f`. Patch hanya mengubah lifecycle descriptor DMA-BUF saat impor EGL. `benchmark-rendering.py` memakai WebDriver dan profil kosong untuk pengukuran. Tidak ada PR atau bug report upstream.

## Source dan build eksperimental

Source upstream diambil terpisah dari monorepo pada tag 2026.51.1 dan commit `e73588885f7352287e4211c1596f8a8283cd9472`. Workflow manual ada di `.github/workflows/ladybird-dmabuf-experimental.yml`; ia memverifikasi revisi, menerapkan patch persisten, lalu memakai preset Release upstream dengan direktori build Alpaca khusus. Runner Ubuntu 26.04 x86_64 menargetkan runtime Ubuntu 26.04. Build lokal tidak digunakan.

```sh
git clone --depth 1 --branch 2026.51.1 https://github.com/LadybirdBrowser/ladybird.git /tmp/alpaca-ladybird-source-2026.51.1
cd /tmp/alpaca-ladybird-source-2026.51.1
git rev-parse HEAD
git apply --check /path/to/alpaca-ecosystem/apps/ladybird/patches/0001-close-exported-dmabuf-fd-after-egl-import.patch
git apply /path/to/alpaca-ecosystem/apps/ladybird/patches/0001-close-exported-dmabuf-fd-after-egl-import.patch
cmake --preset Release -B Build/alpaca-experimental -DCMAKE_BUILD_TYPE=Release -DLAGOM_LINK_POOL_SIZE=1
cmake --build Build/alpaca-experimental --target ladybird WebDriver --parallel 3
cmake --install Build/alpaca-experimental --component ladybird_Runtime --strip --prefix /path/to/ladybird-runtime
```

Di tag ini, preset upstream `Release` menggunakan `CMAKE_BUILD_TYPE=RelWithDebInfo`; workflow upstream lalu membangun target `all`. Job CI upstream memakai runner Blacksmith 16-vCPU dan image CI yang sudah berisi toolchain. `build-and-test.yml` memakai cache ccache, vcpkg binary cache, dan WebAssembly tests, sedangkan build release menginstal komponen runtime dengan `cmake --install --strip`. Runner Blacksmith dan cache artifact khusus upstream tidak digunakan di sini.

Workflow Alpaca tetap memakai preset Release agar `LADYBIRD_VCPKG_TYPE=release` berasal dari konfigurasi upstream, lalu menimpa `CMAKE_BUILD_TYPE=Release` supaya compilation tidak menghasilkan debug symbols. Ia membangun hanya target `ladybird` dan `WebDriver`, membatasi link pool satu job dan kompilasi tiga job pada runner standar 4-vCPU/16-GB, kemudian menginstal komponen runtime dengan `--strip`. Runtime install mengikuti aturan upstream sehingga membawa helper processes, vcpkg runtime libraries, Qt plugins, dan resource files tanpa menyertakan source atau test targets.

Batas awal disk diperbarui dari 40 GiB menjadi **24 GiB bebas setelah cleanup**. Ini adalah gate perencanaan untuk source 2026.51.1, konfigurasi Release tanpa symbols, dua target yang dibutuhkan, dan runtime install saja; bukan hasil ukur build yang sudah selesai. Workflow mencatat `df` dan ukuran source/build/vcpkg/artifact sesudah cleanup, paket, fetch, configure, compile, dan install; log serta log configure/vcpkg diunggah walaupun job gagal. Pengukuran pertama akan menunjukkan apakah gate 24 GiB cukup atau perlu koreksi. Cleanup hanya menghapus SDK/tool payload yang tidak dibutuhkan dari VM sementara dan cache apt/Docker.

Trigger tetap `workflow_dispatch`, timeout 350 menit, runner `ubuntu-26.04` x86_64 standar, dan artifact runtime ditahan 7 hari. Repo ini public; GitHub mencantumkan runner standar Linux gratis tanpa batas menit untuk repo publik. Artifact storage tetap tunduk pada kuota Actions. Build belum dijalankan; hasil dan artifact belum tersedia.

[CI upstream pada tag 2026.51.1](https://github.com/LadybirdBrowser/ladybird/tree/2026.51.1/.github/workflows), [instruksi build upstream](https://github.com/LadybirdBrowser/ladybird/blob/2026.51.1/Documentation/BuildInstructionsLadybird.md), [spesifikasi runner GitHub-hosted](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), dan [batas waktu/storage Actions](https://docs.github.com/en/actions/reference/limits).
