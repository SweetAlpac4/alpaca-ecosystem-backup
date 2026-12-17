# Ramtop

Si oren menampilkan pemakaian RAM sistem dan lima aplikasi terberat di akunmu. Ramtop membaca memori saat dibuka, lalu membaca ulang setelah kamu menghentikan aplikasi. Proses Ramtop selesai saat jendelanya ditutup.

Siapkan [paket GTK dan Cairo](../../REQUIREMENTS.md#ramtop), lalu jalankan `./restore.py --only ramtop` dari akar repo. Untuk menyertakan katalog bantuan F1, pilih `./restore.py --only ramtop pintasan`.

Di Linux x86-64 dengan glibc 2.36+, installer memakai [Ramtop Rust](rust/) siap pakai. Versi ini menyimpan sprite kucing di cache dan memperbarui baris yang berubah. Untuk membangun ulang dengan rustc 1.93 dan pustaka pengembangan GTK 4, jalankan `apps/ramtop/rust/build.sh` dari akar repo lalu ulangi pemulihan.

Installer memakai [versi Python](ramtop) pada arsitektur lain atau glibc yang lebih lama. Untuk kembali ke versi Python secara manual, tutup Ramtop lalu jalankan `install -m755 apps/ramtop/ramtop ~/.local/bin/ramtop` dari akar repo.

| Kontrol | Fungsi |
|---|---|
| `Ctrl+Alt+M` di GNOME atau `ramtop` di terminal | Buka popup RAM. |
| Seret kepala kucing | Pindahkan jendela. |
| `F5` | Perbarui penggunaan memori dan daftar aplikasi saat tidak ada konfirmasi atau proses penghentian. |
| × di baris aplikasi | Pilih **Hentikan** untuk mengirim SIGTERM ke proses aplikasi yang dipilih. Simpan pekerjaan dulu. |
| `Esc` | Batalkan konfirmasi atau tutup popup. |
| Pita di telinga | Tutup Ramtop. |

Ramtop menggabungkan memori antarmuka dan proses pendukung Ladybird dalam satu baris. Gunakan `ramtop --ladybird` untuk melihat total PSS dan jumlah proses, termasuk ketika Ladybird berada di luar lima aplikasi terberat. Tombol × meminta konfirmasi untuk menghentikan aplikasi di seluruh profil yang terdeteksi. Untuk melepas satu tab, gunakan [hibernasi di Ladybird](../ladybird/#ramtop-dan-hibernasi-tab).

Saat dipasang dari sesi GNOME, installer mendaftarkan `Ctrl+Alt+M` untuk `~/.local/bin/ramtop` dan menghormati pintasan khusus yang sudah terdaftar. Jika tombolnya sudah dipakai, pilih kombinasi lain di pengaturan keyboard. Opsi `--home` hanya menyalin peluncur ke direktori uji.
