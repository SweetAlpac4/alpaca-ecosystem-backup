# Ghostty dan latar

`./restore.py --only ghostty` menyalin konfigurasi ke `~/.config/ghostty`, memasang perintah `latar` dan menyediakan tombol tmux untuk Pinfetch. Siapkan Ghostty, Zsh di `/usr/bin/zsh`, Python 3 dan procps. Modul ini tidak mengubah `.zshrc`.

Untuk melihat pola aktif, jalankan `latar status`. Pintasan tmux di bawah berlaku jika [Pinfetch](../pinfetch/) juga terpasang.

## Latar Ghostty

Tekan `Ctrl+b`, lepas, lalu tekan `v` kecil di panel mana pun untuk berganti antara **Kontur** dan **Seigaiha**. Ghostty menggambar satu motif yang menyambung di tiga panel tmux. Perubahan berlaku di semua tab dan jendela Ghostty. Instalasi baru dimulai dengan Seigaiha. Pilihan terakhir tetap tersimpan setelah terminal ditutup atau setelah menjalankan ulang `restore.py`.

Dari prompt Zsh, jalankan `latar` untuk berganti motif atau pilih langsung dengan `latar seigaiha`, `latar kontur`, atau `latar polos`. Perintah `latar status` menunjukkan pilihan tersimpan. Jika Ghostty belum memuat ulang secara otomatis, tekan `Ctrl+Shift+,`.
