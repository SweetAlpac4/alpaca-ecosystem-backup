# Pintasan

`./restore.py --only pintasan` memasang pencarian perintah berbasis Python dan curses. Jalankan `pintasan catur` atau `pintasan --list`. Katalog mencakup seluruh modul walaupun hanya sebagian yang terpasang. Tombol F1 dimuat otomatis saat membuka sesi [Pinfetch](../pinfetch/) baru dengan tmux.

## Lupa pintasan?

Tekan **F1** di panel mana pun dalam sesi Pinfetch. Kalau F1 dipakai laptop, tekan **Ctrl+B**, lepas, lalu tekan **h**. Panel bantuan muncul di atas sesi aktif. Coba ketik `emoji`, `lirik`, `subtitle` atau `browser`. Tombol yang ditampilkan hanya untuk dibaca.

| Tombol dalam bantuan | Fungsi |
|---|---|
| Ketik langsung | Cari tombol, nama aplikasi atau fungsi di semua kategori. |
| ← / → atau Tab | Pindah kategori. Pada layar lebar, nama kategori juga bisa diklik. |
| ↑ / ↓ atau roda mouse | Gulir daftar. Gunakan Page Up, Page Down, Home dan End untuk melompat. |
| Ctrl+U | Hapus pencarian dan kembali ke semua kategori. |
| Esc atau F1 | Tutup bantuan dan kembali ke panel tadi. |

Untuk meneruskan **F1** ke aplikasi di dalam tmux, tekan **Ctrl+B** lalu **F1**. Daftar asli tmux tetap tersedia lewat **Ctrl+B** lalu **?**. Di luar tmux, jalankan `pintasan` atau `pintasan emoji`. Cari `alpaca git` atau `alpaca feed` untuk melihat perintah dan tombol di masing-masing aplikasi. Gunakan `pintasan --list` untuk keluaran teks.
