# Backup Pinfetch pribadi

Konfigurasi Pinfetch untuk Ghostty dengan GIF Ayame, jam bergradasi pink ke ungu, indikator RAM ungu, disk tembaga, dan baterai teal. Folder `config/` berisi pengaturan Pinfetch, desain `rose.py`, layout cadangan `boxes.conf`, dan GIF. Folder `ghostty/` berisi pengaturan Rosé Pine Moon permanen dan kontras teks.

## Setup di laptop baru

1. Pasang Git, Python 3, Ghostty 1.4 atau lebih baru, `tmux`, `fastfetch`, dan `kitten` dari Kitty. Pastikan `kitten` ada di `PATH`.

2. Clone backup privat dengan akun GitHub yang punya akses. Contoh ini memakai SSH.

   ```sh
   git clone git@github.com:SweetAlpac4/pinfetch-backup.git
   cd pinfetch-backup
   ```

3. Kalau Pinfetch belum terpasang, pakai installer dari repo aslinya. Commit di bawah mendukung Ghostty dan merupakan versi yang dipakai untuk menguji pemulihan.

   ```sh
   git clone https://github.com/Napoleonnnnn/kitty-pinfetch "$HOME/kitty-pinfetch"
   git -C "$HOME/kitty-pinfetch" checkout --detach 8f8e8346ddb461a7a5acde836e993b78ba32e93e
   bash "$HOME/kitty-pinfetch/install.sh" --terminal=ghostty --no-setup
   ```

4. Salin backup dari root `pinfetch-backup`. Jika sudah ada konfigurasi di laptop ini, perintah pertama membuat salinannya sebelum pemulihan.

   ```sh
   if [ -d "$HOME/.config/pinfetch" ]; then
     cp -a "$HOME/.config/pinfetch" "$HOME/.config/pinfetch.before-restore-$(date +%Y%m%d-%H%M%S)"
   fi
   mkdir -p "$HOME/.config/pinfetch"
   cp -a config/. "$HOME/.config/pinfetch/"
   ```

5. Pulihkan pengaturan Ghostty.

   ```sh
   mkdir -p "$HOME/.config/ghostty"
   cp -ai ghostty/. "$HOME/.config/ghostty/"
   ```

   Jika sudah punya konfigurasi sendiri, gabungkan opsi dari `ghostty/config.ghostty` ke file yang ada. Jika timer versi sebelumnya masih aktif, matikan dengan `systemctl --user disable --now ghostty-theme.timer` agar Rosé Pine Moon dipakai sepanjang hari.

6. Buka tab Ghostty baru, lalu periksa dan jalankan panel.

   ```sh
   ~/.local/bin/pinfetch doctor
   ~/.local/bin/pinfetch ghostty
   ```

   Ketik `fv` untuk sembunyikan atau tampilkan panel. `~/.local/bin/pinfetch preview` menampilkan panel sekali.

## Buka otomatis di Ghostty dengan Zsh

Untuk memulihkan perilaku otomatis di laptop lama, tambahkan blok ini sekali di awal `~/.zshrc`.

```zsh
if [[ -o interactive && -t 0 && -t 1 && -x "$HOME/.local/bin/pinfetch" &&
      ( "${TERM_PROGRAM:-}" == ghostty || "${TERM:-}" == xterm-ghostty ) &&
      -z "${TMUX:-}" && -z "${TMUX_PANE:-}" ]]; then
  PATH="$HOME/.local/bin:$PATH" "$HOME/.local/bin/pinfetch" ghostty
fi
```

## Simpan perubahan berikutnya

Salin `config`, `rose.py`, `boxes.conf`, dan `images/` yang berubah dari `~/.config/pinfetch` ke folder `config/` repo. Gunakan `~/.config/pinfetch/images/...` untuk nilai `image` supaya path-nya bisa dipakai di laptop lain. Jika tema berubah, salin juga `config.ghostty` dan `auto/theme.ghostty` dari `~/.config/ghostty` ke folder `ghostty/` repo. Lalu commit dan push.
