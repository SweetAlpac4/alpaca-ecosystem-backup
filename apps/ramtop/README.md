# Ramtop

Si oren menampilkan pemakaian RAM sistem dan lima aplikasi terberat di akunmu. Ramtop membaca memori saat dibuka, lalu membaca ulang setelah kamu menghentikan aplikasi. Proses Ramtop selesai saat jendelanya ditutup.

Siapkan [paket GTK dan Cairo](../../REQUIREMENTS.md#ramtop), lalu jalankan `./restore.py --only ramtop` dari akar repo. Untuk menyertakan katalog bantuan F1, pilih `./restore.py --only ramtop pintasan`.

| Kontrol | Fungsi |
|---|---|
| `Ctrl+Alt+M` di GNOME atau `ramtop` di terminal | Buka popup RAM. |
| Seret kepala kucing | Pindahkan jendela. |
| × di baris aplikasi | Pilih **Hentikan** untuk mengirim SIGTERM ke proses aplikasi yang dipilih. Simpan pekerjaan dulu. |
| `Esc` | Batalkan konfirmasi atau tutup popup. |
| Pita di telinga | Tutup Ramtop. |

Saat dipasang dari sesi GNOME, installer mendaftarkan `Ctrl+Alt+M` untuk `~/.local/bin/ramtop` dan menghormati pintasan khusus yang sudah terdaftar. Jika tombolnya sudah dipakai, pilih kombinasi lain di pengaturan keyboard. Opsi `--home` hanya menyalin peluncur ke direktori uji.
