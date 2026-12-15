# Kota

Pasang dengan `./restore.py --only kota`. Jalankan `kota demo` di terminal warna 24-bit dengan Python 3.10+. Saat dijalankan sendiri, tekan satu tombol untuk keluar. Jalankan `kota cuaca` untuk memeriksa lokasi.

Untuk mode otomatis di prompt Zsh, pasang juga [Pinfetch](../pinfetch/) dan buka sesi baru di Ghostty. Pengaturan waktu menganggur di bawah berlaku di sesi itu.

## Siklus kota saat terminal menganggur

Setelah 60 detik tanpa mengetik di prompt Zsh yang kosong, panel kiri menampilkan kota yang mengikuti jam lokal laptop. Ketik seperti biasa untuk kembali ke terminal. Huruf pertama langsung masuk ke prompt. Pinfetch dan Sonora tetap terlihat.

Untuk melihat semuanya sekarang, jalankan **`kota demo`** di tab Ghostty baru. Di tab lama, muat ulang perintah sekali dengan `source ~/.config/pinfetch/city.zsh`. Tekan `Ctrl+C` untuk kembali ke prompt kosong.

![Demo 36 detik dengan perahu, pesawat, kucing, badai, bintang jatuh, dan kembang api](../../docs/kota.gif)

| Perintah | Tampilan |
|---|---|
| `kota` | Ikuti jam laptop, fase bulan hari ini, dan cuaca jika lokasi sudah diatur. |
| `kota demo` | Lihat semua efek dalam 36 detik. Badai muncul sekitar detik 13, bintang jatuh detik 22, dan kembang api detik 28. |
| `kota siklus` | Lihat perubahan cahaya selama 24 jam dalam 36 detik, mulai pukul 05.00. |
| `kota pagi`, `kota siang`, `kota sore`, `kota malam` | Lihat suasana pukul 07.00, 12.00, 17.15, atau 21.00. |
| `kota cuaca` | Periksa lokasi, kondisi terakhir, dan waktu pembaruan. |
| `kota hujan`, `kota badai` | Lihat pantulan di jembatan saat hujan atau tunggu kilat di langit malam. |
| `kota kapal`, `kota bulan`, `kota kembang-api` | Lihat perahu saat fajar, percepat fase bulan dalam 12 detik, atau rayakan tahun baru. |

Semua pratinjau berjalan lokal dan hanya berlaku sekali. Saat idle berikutnya, kota kembali mengikuti jam laptop. Panel perlu ruang minimal 44 kolom × 16 baris. Animasi tidak muncul saat Codex, editor, atau program lain berjalan maupun saat perintah masih diketik.

Atur `PINFETCH_IDLE_SECONDS=120` untuk menunggu dua menit atau `PINFETCH_IDLE_SECONDS=0` untuk mematikan pemicu otomatis. Jalankan di prompt untuk tab sekarang atau tambahkan ke `~/.zshrc` untuk tab berikutnya. Perintah `kota` tetap bisa dipakai.

### Jadwal di teluk

Matahari atau bulan dan pantulannya berpindah setiap jam. Warna langit dan air berubah tiap menit mengikuti jadwal tetap. Bentuk bulan mengikuti perkiraan fase pada tanggal sekarang. Bandingkan dengan [tabel fase bulan NASA dalam UTC](https://eclipse.gsfc.nasa.gov/phase/phases2001.html).

- Perahu nelayan berangkat pukul **04.00–06.59** dan pulang pukul **16.00–18.59**.
- Kereta beroperasi pukul **07.00–23.59**. Dari tengah malam sampai 06.59 relnya kosong.
- Lampu apartemen meredup satu per satu mulai pukul 21.00 dan menyala lagi menjelang fajar. Beberapa jendela tetap terang semalaman.
- Sesekali pesawat melintas dengan lampu merah berkedip. Pada malam yang cukup cerah, perhatikan jejak bintang jatuh.
- Kucing di pojok kanan bawah berjalan, duduk, dan tidur. Saat hujan atau tinggi panel kurang dari 20 baris, ia meringkuk.
- Kembang api menyala dari 31 Desember pukul 23.50 sampai 1 Januari pukul 00.14. Untuk menambahkan tanggal tahunan, misalnya 17 Agustus dan 1 Oktober, pakai `export PINFETCH_FIREWORKS_DATES='17-08,01-10'`. Pada tanggal tambahan, perayaan berlangsung pukul 19.00–23.59.

### Cuaca lokal setelah pindah OS

Lokasi disimpan di `~/.config/pinfetch/cuaca.json` dan dikecualikan dari Git. Salin berkas itu sendiri saat pindah OS atau buat kembali dengan nama dan koordinat umum kota. Contoh untuk Jakarta berikut bisa diganti sesuai kebutuhan.

```json
{"city":"Jakarta","latitude":-6.20,"longitude":106.82}
```

Tanpa berkas ini, kota berjalan luring. Saat lokasi diatur, mode otomatis dan `kota cuaca` memakai [data cuaca Open-Meteo](https://open-meteo.com/en/docs) dengan koordinat yang dibulatkan ke dua angka desimal. Cuaca memengaruhi awan, cahaya, gerimis, hujan, pantulan, dan kilat saat badai. Semua tab berbagi cache selama 15 menit. Saat koneksi gagal, Pinfetch mencoba lagi setelah lima menit dan memakai data terakhir hingga dua jam. Animasi tetap berjalan selama pengambilan data.
