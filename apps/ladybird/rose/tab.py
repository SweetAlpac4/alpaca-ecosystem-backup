"""Reply to one systemd socket request with the prebuilt page, then exit."""
import sys

def serve():
    source = sys.stdin.buffer
    request = source.readline(1024).split()
    valid_host = False
    for _ in range(64):
        line = source.readline(4096)
        if line == b'\r\n':
            break
        if not line.endswith(b'\r\n'):
            return
        if line.lower().strip() == b'host: 127.0.0.1:27461':
            valid_host = True
    else:
        return
    if valid_host and request[:2] == [b'GET', b'/']:
        with open(__file__.rsplit('/', 1)[0] + '/tab.html', 'rb') as page:
            body = page.read()
        status = b'200 OK'
    else:
        body = b''
        status = b'404 Not Found'
    sys.stdout.buffer.write(
        b'HTTP/1.1 ' + status + b'\r\nContent-Type: text/html; charset=utf-8\r\n'
        b'Cache-Control: no-store\r\nReferrer-Policy: no-referrer\r\n'
        b'X-Frame-Options: DENY\r\nX-Content-Type-Options: nosniff\r\n'
        b'Connection: close\r\nContent-Length: ' + str(len(body)).encode() + b'\r\n\r\n' + body)
    sys.stdout.buffer.flush()

if __name__ == '__main__':
    try:
        serve()
    except (BrokenPipeError, ConnectionResetError):
        pass
