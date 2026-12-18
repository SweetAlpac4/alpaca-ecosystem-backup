# Investigasi rendering alpaca.web.id

## Status situs dan pemeriksaan visual

Referensi lokal `~/portfolio` berasal dari `SweetAlpac4/alpaca-portfolio` dengan HEAD `d86d02cd808415108a5c166b3dc296ee16d3adc8`. Repo tersebut hanya dibaca. HTTPS situs publik memberi HTTP 200 dan TLS terverifikasi saat klien dijalankan dengan akses jaringan. Gagal resolusi DNS pada percobaan dari sandbox runner. Ladybird dan Firefox dapat memuat situs pada percobaan dengan akses desktop dan jaringan.

1. Buka situs di profil kosong. Tunggu **Click to Play**, lalu klik. Loading screen, font pixel, latar dan kontrol Overworld muncul pada kedua browser.
2. Gulir ke Cave, Deep Dark, Nether, dan End. Pada kedua browser, konten dan gambar utama terlihat dan posisi gulir mencapai kelipatan tinggi viewport yang sesuai. Jukebox menampilkan status **working** selama observasi. Parallax dan animasi belum diperiksa frame demi frame.
3. Klik ikon Personal Room, tunggu dialog, klik laptop, buka Minigames, pilih Fishing, lalu klik **Start Fishing**. Kedua browser mencapai status Room `ready`. Screenshot menunjukkan model 3D dan WorldCanvas Fishing berisi konten. Source situs meminta WebGL 2 di `src/lib/personalRoom.ts` dan Canvas 2D di `src/components/WorldCanvas.tsx`. Pengujian belum mencakup menyelesaikan permainan, semua jalur transisi, tingkat volume, decoding audio, ataupun ketepatan efek backdrop dibandingkan referensi pada viewport identik.

Screenshot memperlihatkan perbedaan ukuran dan posisi konten antarbrowser dalam viewport yang berbeda. Avatar Overworld sempat terlihat hanya sebagai teks alternatif pada screenshot awal Firefox sedangkan Ladybird sudah menampilkan gambar. Waktu capture aset belum disamakan dan penyebab perbedaan ini belum diisolasi. Bukti lokal ada di `/tmp/alpaca-render-comparison.png` dengan Ladybird di kolom kiri dan Firefox di kanan. Tidak ada bug correctness yang sudah diisolasi untuk diubah pada engine.

## Memori setelah tab ditutup

**Reproduksi.** Jalankan workload di [BENCHMARK.md](BENCHMARK.md). Kembali dari Personal Room ke End, tutup tab portofolio, lalu ukur di tab kosong yang sudah dibuka sebelum navigasi.

**Perilaku.** Putaran awal Ladybird tetap menggunakan 662,79 MiB PSS setelah tab ditutup (sampel 1–5 detik), naik 428,67 MiB dari tab kosong awal. CPU turun dari 31,28% ke 1,36%. Status awal adalah indikasi retensi jangka pendek. Bukti ini belum membedakan alokasi cache, umur proses, dan resource GPU.

**Jalur kode.** WebDriver menjadwalkan penutupan di `Services/WebContent/WebDriverConnection.cpp::close_window`. `Libraries/LibWebView/WebContentPage.cpp::did_close_browsing_context` melepas halaman dari traversable dan memanggil `close()`. `Services/Compositor/ConnectionFromWebContent.cpp` membersihkan konteks saat koneksi render mati. Perlu kontrol tab sederhana dan pengulangan dengan cara menutup lewat UI sebelum menyimpulkan kebocoran atau mengubah lifecycle.

## Media dan GPU

Log Ladybird melaporkan VA-API gagal diinisialisasi. Pesan ini menunjukkan jalur decode video berakselerasi gagal pada sesi uji, sementara model WebGL tetap tampil. OpenGL renderer, painting/compositing dan hardware video memiliki jalur terpisah. Status blocklist, Vulkan, biaya sinkronisasi, upload texture, dan framebuffer belum diukur.

## Smoke test dan regresi

Ladybird 2026.51.1 membuka ChatGPT publik, halaman proyek Ladybird di GitHub, artikel Canvas element di Wikipedia, serta beranda YouTube. Driver mencatat host dan judul serta menyimpan screenshot. Pengujian ini tidak mencakup percakapan akun, playback YouTube, atau interaksi halaman tersebut. Fixture ekstensi ChatGPT yang ada lulus (1 pengujian). Skrip fixture memilih biner pengguna melalui `controls/run` jika tersedia. Runner suite engine upstream belum dijalankan karena belum ada build eksperimental. Dua reftest WPT diperiksa langsung seperti dicatat di bawah.

## Hasil pengulangan

Retensi teramati kembali pada 2026.51.1 dan pada paket sistem 2026.51.0. Pada putaran kedua 2026.51.1, proses GPU dan render yang sudah ada saat blank tetap hidup setelah jendela WebDriver berganti kembali ke tab kosong. Setelah 31–35 detik, kedua proses menyumbang sekitar 315 MiB dari 416 MiB kenaikan PSS terhadap baseline. Belum ada bukti untuk memilih antara cache aktif, memori heap yang masih dicadangkan allocator, resource GPU, dan lifecycle render process gabungan. Pemeriksaan source menunjukkan cache Skia GPU dengan batas 96 MiB dan purge tertunda (`Services/Compositor/SkiaBackendContext.cpp`), serta eviction tile terpisah (`Services/Compositor/Rust/src/presenting/tiles.rs`). Angka PSS mencakup lebih banyak jenis alokasi daripada cache Skia tersebut.

WebGL 2 melaporkan ANGLE pada Mesa Intel ADL-N dan OpenGL ES 3.2 pada paket 2026.51.0 serta 2026.51.1. Proses Qt dan compositor membuka node DRM yang sama. Probe ini tidak menunjukkan llvmpipe pada WebGL dan tidak mengukur jalur GPU setiap frame halaman.

Kontrol `--skip-room` melewati Room dan probe WebGL serta mengonfirmasi hanya satu tab kosong setelah penutupan. Pada 31–35 detik, retensi total masih +255,86 MiB PSS. Pembukaan Room bukan prasyarat gejala, sehingga investigasi memori perlu mencakup painting/compositing umum dan renderer. PSS setelah penutupan dengan Room lebih tinggi pada putaran yang diukur. Perbedaan ini belum mengisolasi biaya WebGL karena alur Room juga membuka Canvas 2D, aset tambahan, dan animasi.

## Reftest backdrop-filter

Dua reftest WPT yang diimpor upstream, `backdrop-filter-basic` dan `backdrop-filter-paint-order`, lolos perbandingan piksel RGB pada paket 2026.51.1 headless 800 × 600, dengan gambar referensi yang dirender oleh biner yang sama. Bukti lokal `/tmp/alpaca-wpt.RO8adB`. Pengukuran ini memakai pasangan referensi langsung tanpa runner `test-web` dan mencakup dua kasus tersebut.

```sh
ref=/tmp/alpaca-ladybird-source-2026.51.1/Tests/LibWeb/Ref
browser=$HOME/.local/opt/ladybird-2026.51.1/bin/ladybird
out=$(mktemp -d /tmp/alpaca-wpt.XXXXXX)
for name in backdrop-filter-basic backdrop-filter-paint-order; do
  QT_QPA_PLATFORM=offscreen "$browser" --temporary-profile --headless --window-width 800 --window-height 600 --screenshot-delay 1 --screenshot-path "$out/$name-input.png" "file://$ref/input/wpt-import/css/filter-effects/$name.html"
  QT_QPA_PLATFORM=offscreen "$browser" --temporary-profile --headless --window-width 800 --window-height 600 --screenshot-delay 1 --screenshot-path "$out/$name-expected.png" "file://$ref/expected/wpt-import/css/filter-effects/$name-ref.html"
done
python3 - "$out" <<'PY'
from pathlib import Path
from PIL import Image, ImageChops
import sys

for actual in sorted(Path(sys.argv[1]).glob('*-input.png')):
    expected = actual.with_name(actual.name.replace('-input.png', '-expected.png'))
    difference = ImageChops.difference(Image.open(actual).convert('RGB'), Image.open(expected).convert('RGB'))
    print(actual.stem, difference.getbbox())
    assert difference.getbbox() is None
PY
```

## Lokalisasi retensi dengan penghitung internal

Cache resource Skia yang terukur menyusut dari 70,90 MiB sebelum tutup ke 8,08 MiB sesudahnya. PSS proses GPU masih sekitar 273 MiB, dibanding 59,51 MiB pada tab kosong. Jadi cache Skia yang diukur tidak dapat menjelaskan sebagian besar kenaikan PSS setelah tutup. Pada proses render, registry event loop masih memiliki satu dokumen bertanda destroyed pada sampel detik 31–35 setelah satu siklus koleksi tambahan sejak fase End. `EventLoop::add_stats` menghitung entri ini, tetapi tidak melaporkan pemilik referensinya. Kedua temuan perlu profil alokasi atau reproduksi minimal sebelum perubahan engine. Belum ada bug yang dibuktikan dari data ini untuk diajukan sebagai patch upstream.

## Jalur lifetime yang ditelusuri untuk retensi

| Resource | Jalur pelepasan pada tag 2026.51.1 | Batas bukti |
|---|---|---|
| Canvas 2D | `HTMLCanvasElement::finalize` memanggil `CanvasRenderingContext2D::discard_backing_storage`. `CanvasHost::destroy_2d_context` melepas context dan surface registry. | PSS tidak memberi tahu apakah pesan pelepasan sebuah canvas dikirim dan dieksekusi. |
| WebGL 2 dan ANGLE | Drop recorder memanggil transport `RemoteContext::destroy_context`, yang mengirim `DestroyWebglContext`. Penerima Rust menghapus state dan command buffer. `CanvasHost::destroy_webgl_context` menghapus konteks native dan surface. `OpenGLContext::~OpenGLContext` melepas framebuffer, renderbuffer, texture/surface internal, unbind EGL, lalu memanggil `eglDestroyContext`. | EGL display pada backend ini diperoleh melalui `eglGetPlatformDisplay`. Tidak ada `eglTerminate` di destructor konteks. Dari source saja tidak bisa ditentukan apakah retensi ada pada EGL display bersama, driver buffer pool, atau referensi lintas compositor. |
| Surface yang sudah dipublikasikan | `OpenGLContext::free_color_buffer` melepas referensi sendiri. Compositor bisa masih memegang painting surface. `BackingStore::shared_surface_is_in_use` mencakup share yang sedang dikirim. `retire_idle_surplus_stores` dan `retire_every_store` bergantung pada state presentasi dan render yang masih berjalan. | PSS dan keberadaan node DRM tidak mengidentifikasi surface atau frame tertentu. |
| IPC dan penutupan konteks | `CompositorCore::destroy_context` membatalkan present tertunda, melepas state context beserta backing stores dan timer, dan melupakan display-list store. `CompositorState::destroy_contexts_for_web_content_client` menangani cleanup tambahan saat koneksi renderer putus. | Browser yang tetap memiliki PID renderer aktif bisa memakai jalur penutupan halaman tanpa memutus koneksi renderer. |
| Dokumen dan GC | `EventLoop::add_stats` membedakan entri registry dokumen dan dokumen yang sudah destroyed. Jendela portofolio sendiri membuang program, tekstur, dan framebuffer serta meminta `WEBGL_lose_context` ketika Personal Room ditutup. | Penghitung heap dan registry tidak mencatat retainer objek atau stack alokasi. |

Pada siklus kedua dari rangkaian berulang, registry renderer sudah kembali ke satu dokumen hidup tanpa dokumen destroyed, `gc.live_external_bytes` kembali ke nol, dan PSS renderer tetap 120,5 MiB, dibanding 27,0 MiB saat awal. Ini membatasi kontribusi dokumen tertinggal dalam menjelaskan retensi stabil. Pelepasan virtual atau reserved arena perlu dibedakan dari pelepasan halaman resident.

### Descriptor DMA-BUF pada impor EGL

Di tag 2026.51.1, `OpenGLContext::allocate_vkimage_color_buffer` memperoleh descriptor baru dari `VulkanImage::get_dma_buf_fd()`, memasukkannya ke atribut `EGL_DMA_BUF_PLANE0_FD_EXT` dan memanggil `eglCreateImage`. Descriptor duplikat itu tidak memiliki owner RAII dan tidak ditutup pada jalur sukses maupun gagal. Issue 3 spesifikasi menyatakan aplikasi bertanggung jawab menutup descriptor; EGL tidak mengambil ownership. Penutupan descriptor berbeda dari lifetime objek DMA-BUF: Vulkan image dan EGLImage dapat tetap merujuk objek setelah descriptor duplikat ditutup. [Khronos EGL_EXT_image_dma_buf_import, issue 3](https://github.com/KhronosGroup/EGL-Registry/blob/main/extensions/EXT/EGL_EXT_image_dma_buf_import.txt).

`VulkanImage::get_dma_buf_fd()` menghasilkan descriptor baru: untuk imported image ia memakai `fcntl(..., F_DUPFD_CLOEXEC, 0)`, dan untuk image buatan lokal memakai `vkGetMemoryFdKHR`. Pemanggil harus menutup hasilnya. Di `SharedImage::duplicate_linux_dmabuf_handle`, fd tersebut diadopsi oleh `IPC::File::adopt_fd`, sehingga lifecycle ditangani RAII saat handle dihancurkan atau dipindahkan. Di `allocate_vkimage_color_buffer`, tidak ada adopsi semacam itu sebelum perbaikan.

Patch investigasi lokal pada source checkout membungkus fd dengan `AK::ScopeGuard` tepat setelah validasi dan menutupnya setelah pemanggilan `eglCreateImage`, pada hasil sukses maupun gagal. Jika ekspor fd gagal, fungsi kembali melalui jalur fallback. Patch belum dibangun atau dijalankan; checkout source ada di `/tmp/alpaca-ladybird-source-2026.51.1` dan belum menjadi perubahan source repo aplikasi.

Pada siklus 7–10, proses GPU menyimpan 115 → 131 → 147 → 163 inode DMA-BUF i915 pada pengukuran idle berturut-turut. Dari 115 inode pada siklus 7, 113 masih tercatat pada siklus 8. Ukuran objek ekspor meningkat sekitar 39,8 MiB per siklus. Temuan descriptor yang tidak ditutup di jalur EGL merupakan kebocoran descriptor terkonfirmasi dan menjelaskan retensi objek yang dirujuk descriptor tersebut. Ukuran ekspor bukan ukuran PSS atau VRAM eksklusif. Temuan ini belum menjelaskan seluruh PSS renderer.
