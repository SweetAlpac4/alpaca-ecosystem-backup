# Mayrell untuk Codex CLI

Mayrell memberi TUI bawaan Codex tampilan tema Mayrell, maskot yang mengikuti aktivitas, kolom pesan, dan warna untuk percakapan serta ringkasan aktivitas. Setelah aktivasi, buka dengan `codex`. Sesi, akun, perintah, dan persetujuan memakai alur bawaan Codex.

## Pulihkan kit

Jalankan perintah berikut dari akar repo backup.

```sh
./restore.py --only mayrell
cd ~/.local/share/codex-mayrell
sha256sum -c tests/assets.sha256
```

Kit berisi patch sumber, tema, aset maskot dan skrip build, uji, aktivasi, serta rollback. Pemulihan berkas berjalan luring. Kompilasi menggunakan source dan dependensi Codex dari luar repo. Biner hasil build, konfigurasi pribadi, akun dan riwayat dibuat atau disimpan di laptop masing-masing.

Patch mengubah antarmuka terminal [OpenAI Codex 0.177.4](https://github.com/openai/codex/tree/rust-v0.177.4). Bagian kode yang berasal dari Codex mengikuti [Apache License 2.0](patches/CODEX-LICENSE) dan [pemberitahuan hak cipta Codex](patches/CODEX-NOTICE).

## Bangun dan aktifkan

Gunakan Linux x86-64 dengan instalasi standalone Codex CLI **0.177.4**. Pemasang mengharapkan `~/.local/bin/codex` sebagai symlink ke biner resmi, dengan paket versi aktif di `~/.codex/packages/standalone/current`. Cek versi sebelum membangun.

```sh
~/.codex/packages/standalone/current/bin/codex --version
```

Siapkan Git, Python 3.11+, Bash, tmux, compiler dan linker C, `pkg-config`, serta header OpenSSL, ALSA, libcap dan libseccomp untuk Linux. Gunakan toolchain Rust di `rust-toolchain.toml` dari tag Codex. Cargo memerlukan jaringan jika dependensi belum ada di cache.

Unduh [source Codex rust-v0.177.4](https://github.com/openai/codex/tree/rust-v0.177.4) ke direktori kosong. Kalau sudah punya salinan bersih, sesuaikan `src` dan lewati perintah `git clone`.

```bash
src="$HOME/.cache/codex-mayrell/source-0.177.4"
git clone --depth 1 --branch rust-v0.177.4 https://github.com/openai/codex.git "$src"
```

Setelah unduhan selesai, jalankan langkah berikut di tab yang sama. Proses berhenti jika salah satu perintah gagal.

```bash
cd ~/.local/share/codex-mayrell &&
scripts/prepare.sh "$src" 0.177.4 &&
scripts/build.sh "$src" &&
pkg=$(scripts/stage.sh "$src") &&
python3 scripts/smoke.py "$pkg/bin/codex" &&
ln -sfn "$pkg" active &&
python3 scripts/manage.py install
```

`prepare.sh` memeriksa patch sebelum menerapkannya dan menyelaraskan versi paket lokal di lockfile. Pakai source bersih jika ingin mengulang langkah itu. Build memakai profil Cargo dev tanpa simbol debug, dengan satu pekerjaan secara bawaan. Atur `JOBS` jika mesin bisa membangun secara paralel. Skrip staging mengambil helper dan resource dari paket resmi versi yang sama di laptop. Aktivasi memeriksa SHA-256 biner yang lulus uji.

Buka sesi terminal interaktif baru dan jalankan `codex`. Pada sesi aktif, `/theme`, `/statusline` dan `/pets` tetap tersedia. Jika kamu sudah punya profil `~/.codex-alpaca`, `~/.codex-business`, atau `~/.codex-plus`, installer memasang aset dan pengaturan visual pada profil tersebut juga. Ukuran panel serta dukungan terminal membatasi ruang untuk maskot dan kartu. Pada tmux tanpa dukungan gambar, Mayrell dapat memakai maskot Unicode.

## Pembaruan dan rollback

`codex update` menggunakan biner distribusi. Jika jalur versi resmi berubah sebelum build Mayrell diperbarui, launcher memakai biner resmi yang aktif. Untuk beralih ke patch yang sudah diuji untuk versi baru, jalankan rollback sebelum mengaktifkan build yang baru.

```sh
~/.local/share/codex-mayrell/rollback
```

Rollback mengembalikan symlink Codex yang dikelola installer dan pengaturan visual yang masih cocok dengan hasil pemasangan. Perubahan lain pada konfigurasi dipertahankan. Snapshot privat disimpan di `~/.local/share/codex-mayrell/backup/`.

## Pengujian

`scripts/smoke.py` menggunakan tmux terisolasi, profil Codex sementara, dan layanan respons tiruan di loopback. Uji ini memeriksa bantuan dan versi CLI, perubahan ukuran terminal, menu slash, maskot, aktivitas perintah, percakapan dan batas antar panel. Laporan terminal lokal disimpan di `tests/patched/` di dalam kit.

`python3 scripts/assets.py` membuat ulang aset dengan `rustc` dan libwebp. Jalankan kembali `sha256sum -c tests/assets.sha256` untuk memeriksa hasilnya.
