// Jump to Play Bot on a private PTY. The parent only forwards bytes and resizes.
// Build with cc -O2 -Wall -Wextra bot-setup.c -o bot-setup -lutil
#define _DEFAULT_SOURCE
#include <errno.h>
#include <poll.h>
#include <pty.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t stopping, resized;
static void changed(int sig) {
    if (sig == SIGWINCH) resized = 1;
    else stopping = 1;
}

static int copy_to(int fd, const char *bytes, size_t count) {
    while (count) {
        ssize_t n = write(fd, bytes, count);
        if (n < 0 && errno == EINTR && !stopping) continue;
        if (n <= 0) return -1;
        bytes += n;
        count -= n;
    }
    return 0;
}

// Match text across read boundaries. Stop navigating on any user input.
static int navigate(int fd, const char *bytes, size_t count) {
    static const char *labels[] = {"Play Game", "Game setup"};
    static const char *keys[] = {"\r", "jj\r"};
    static size_t stage, at;
    for (size_t i = 0; i < count; i++) {
        const char *label = labels[stage];
        at = (bytes[i] == label[at]) ? at + 1 : (size_t)(bytes[i] == label[0]);
        if (!label[at]) {
            if (copy_to(fd, keys[stage], strlen(keys[stage])) < 0) return 0;
            at = 0;
            return ++stage < 2;
        }
    }
    return 1;
}

int main(int argc, char **argv) {
    int master, status = 0;
    struct winsize size;
    struct termios original, raw;
    if (argc != 3 || tcgetattr(0, &original) || ioctl(0, TIOCGWINSZ, &size)) return 1;
    pid_t child = forkpty(&master, NULL, &original, &size);
    if (child < 0) { perror("forkpty"); return 1; }
    if (child == 0) {
        // The app starts a fresh engine for every move and never waits for it.
        signal(SIGCHLD, SIG_IGN);
        execl(argv[1], argv[1], "--engine-path", argv[2], (char *)NULL);
        perror("chess-tui");
        _exit(127);
    }
    struct sigaction action = {.sa_handler = changed};
    sigemptyset(&action.sa_mask);
    sigaction(SIGWINCH, &action, NULL);
    sigaction(SIGTERM, &action, NULL);
    sigaction(SIGHUP, &action, NULL);
    sigaction(SIGINT, &action, NULL);
    raw = original;
    cfmakeraw(&raw);
    if (tcsetattr(0, TCSANOW, &raw)) stopping = 1;
    struct pollfd fds[] = {{0, POLLIN, 0}, {master, POLLIN, 0}};
    int startup = 1;
    time_t deadline = time(NULL) + 2;
    char buf[16384];
    while (!stopping) {
        if (resized) {
            resized = 0;
            if (!ioctl(0, TIOCGWINSZ, &size)) ioctl(master, TIOCSWINSZ, &size);
        }
        if (poll(fds, 2, -1) < 0) {
            if (errno == EINTR) continue;
            break;
        }
        if (fds[0].revents) {
            ssize_t n = read(0, buf, sizeof buf);
            if (n <= 0 || copy_to(master, buf, n)) break;
            startup = 0;
        }
        if (fds[1].revents) {
            ssize_t n = read(master, buf, sizeof buf);
            if (n <= 0 || copy_to(1, buf, n)) break;
            if (startup) startup = time(NULL) <= deadline && navigate(master, buf, n);
        }
    }
    close(master);
    tcsetattr(0, TCSANOW, &original);
    if (stopping) {
        kill(child, SIGHUP);
        const char reset[] = "\033[?1000l\033[?1002l\033[?1003l\033[?1006l\033[?2004l\033[?25h\033[?1049l";
        copy_to(1, reset, sizeof reset - 1);
    }
    while (waitpid(child, &status, 0) < 0 && errno == EINTR) {}
    return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}
