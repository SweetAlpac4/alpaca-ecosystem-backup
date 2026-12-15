#!/usr/bin/python3
"""Search installed Unicode data only while the popup is visible."""
import curses
from pathlib import Path
import re
import subprocess
import sys

aliases = {
 '😂': 'joy wkwk ngakak ketawa', '🤣': 'rofl lol wkwk ngakak', '😭': 'sob nangis sedih',
 '❤️': 'heart hati cinta sayang love', '🥰': 'sayang cinta', '😎': 'cool keren',
 '🔥': 'api keren', '🙏': 'doa makasih tolong', '👍': 'ok jempol', '🥹': 'haru',
 '😅': 'hehe', '😔': 'sedih', '🐱': 'kucing', '💀': 'tengkorak', '🫠': 'meleleh',
 '🤔': 'hmm mikir', '🦙': 'alpaca', '😊': 'senyum', '🫶': 'love hati', '🎉': 'pesta',
}
def entries():
    rows = {}
    for line in Path('/usr/share/unicode/emoji/emoji-test.txt').read_text().splitlines():
        if '; fully-qualified' in line:
            symbol, version, name = line.partition('# ')[2].split(' ', 2)
            rows[symbol] = name
    return [(key, rows.get(key, words), words) for key, words in aliases.items()] + [
        (key, name, '') for key,name in rows.items() if key not in aliases]

def picker(win):
    items=entries()
    curses.set_escdelay(40)
    curses.curs_set(0)
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_CYAN, -1)
    query, pos = '', 0
    while True:
        h,w=win.getmaxyx()
        size=max(h-4, 1)
        win.erase()
        words=query.lower().strip(':').replace('_',' ').split()
        hits=[(emoji,name) for emoji,name,extra in items if all(k in name.lower()+' '+extra for k in words)]
        def label(y,s,attr=0):
            try: win.addnstr(y,1,s,max(1,w-4),attr)
            except curses.error: pass
        label(0,'Emoji   '+query[-max(1,w-15):]+'_',curses.color_pair(1)|curses.A_BOLD)
        start=max(0,pos-size+1)
        for i,(emoji,name) in enumerate(hits[start:start+size],start):
            label(2+i-start, ' '+emoji+'  '+name, curses.A_REVERSE if i==pos else 0)
        label(h-1,'↑↓ pindah   Enter pilih    Esc batal',curses.color_pair(1))
        k=win.get_wch()
        if k in ('\x1b','\x03'): return None
        if k in ('\n','\r',curses.KEY_ENTER) and hits: return hits[pos][0]
        if k in (curses.KEY_UP,curses.KEY_DOWN) and hits: pos=(pos+(1 if k==curses.KEY_DOWN else -1))%len(hits)
        elif k in ('\b','\x7f',curses.KEY_BACKSPACE): query,pos=query[:-1],0
        elif isinstance(k,str) and k.isprintable(): query,pos=query+k,0

def insert(pane, parent, symbol):
    # Wait until the popup returns focus before injecting the selected character.
    import time
    time.sleep(.14)
    if not re.fullmatch(r'%[0-9]+',pane) or not parent.isdecimal(): return
    if symbol not in {e[0] for e in entries()}: return
    # tmux may report the enclosing shell instead of the running client.
    # Never insert text into a pane that has returned to the prompt.
    tty=subprocess.check_output(['tmux','display-message','-t',pane,'-p','#{pane_tty}'],text=True).strip()
    exe=Path(__file__).parent/'send-rs-0.12.0-Linux-X64/send-rs'
    def active(child):
        proc=Path('/proc')/child
        try:
            if not (proc/'exe').samefile(exe) or str((proc/'fd/0').readlink())!=tty: return False
            fields=(proc/'stat').read_text().split()
            return fields[4]==fields[7]
        except OSError: return False
    children=Path(f'/proc/{parent}/task/{parent}/children').read_text().split()
    if any(active(child) for child in children):
        subprocess.run(['tmux','send-keys','-t',pane,'-l',symbol],check=True)

if __name__=='__main__':
    if len(sys.argv)==4:
        insert(*sys.argv[1:])
        raise SystemExit
    try: symbol=curses.wrapper(picker)
    except KeyboardInterrupt: symbol=None
    if symbol and len(sys.argv)==3:
        subprocess.Popen([__file__, *sys.argv[1:],symbol],stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                         start_new_session=True)
    elif symbol:
        subprocess.run(['xclip','-selection','clipboard','-in'],input=symbol.encode(),check=True)
        print(symbol,'disalin ke clipboard')
