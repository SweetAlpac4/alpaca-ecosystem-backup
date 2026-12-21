# Alpaca Splash

[Alpaca Splash](https://github.com/SweetAlpac4/alpaca-splash) is an optional GNOME Shell 50 extension. The backup contains this restore bootstrap and the source revision. GNOME activation is a separate action.

```sh
./restore.py --only alpaca-splash --install-deps
```

For an offline restore from a trusted checkout, set `ALPACA_SPLASH_SOURCE` to its absolute path. Set `ALPACA_SPLASH_REV` to a trusted SHA, tag or branch to override the pinned commit. Standard offline restores skip the module when no local source was supplied.

To back up custom messages or settings, save `${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-splash/config.json` with your backups. To restore it, set `ALPACA_SPLASH_CONFIG` to that file's path during restore. The installer saves the previous configuration if it replaces it.

```sh
ALPACA_SPLASH_SOURCE="$HOME/alpaca-splash" \
ALPACA_SPLASH_CONFIG="$HOME/my-backup/alpaca-splash.json" \
./restore.py --only alpaca-splash
```

Once the extension is available in a GNOME Shell session, enable `alpaca-splash@alpaca.web.id` from Extensions or with `gnome-extensions enable`.

## Bahasa Indonesia

Untuk pemulihan daring, jalankan `./restore.py --only alpaca-splash --install-deps`. Untuk luring, gunakan `ALPACA_SPLASH_SOURCE` dengan jalur absolut checkout Git tepercaya. Simpan `~/.config/alpaca-splash/config.json` ke cadangan pribadi dan gunakan `ALPACA_SPLASH_CONFIG` saat ingin memulihkannya. Aktifkan extension melalui GNOME Extensions pada sesi yang telah memuatnya.
