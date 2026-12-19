use std::collections::HashMap;
use std::fs;
use std::io;
use std::os::fd::{AsRawFd, FromRawFd, OwnedFd};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::MetadataExt;
use std::path::Path;

unsafe extern "C" {
    fn getuid() -> u32;
    fn pidfd_open(pid: i32, flags: u32) -> i32;
    fn pidfd_send_signal(fd: i32, sig: i32, info: *const std::ffi::c_void, flags: u32) -> i32;
}

#[derive(Clone, Copy)]
pub struct Process {
    pub(crate) pid: i32,
    pub(crate) started: u64,
    pub can_stop: bool,
}

pub struct App {
    pub name: String,
    pub pss: u64,
    pub processes: Vec<Process>,
}

pub(crate) fn field(input: &str, key: &str) -> Option<u64> {
    input
        .lines()
        .find_map(|line| line.strip_prefix(key))?
        .split_whitespace()
        .next()?
        .parse()
        .ok()
}

pub(crate) struct Stat {
    pub start: u64,
    pub state: u8,
    pub parent: i32,
    pub kernel_thread: bool,
    pub ticks: u64,
    pub threads: u64,
    pub name: String,
}

pub(crate) fn proc_stat(dir: &Path) -> Option<Stat> {
    parse_stat(&fs::read(dir.join("stat")).ok()?)
}

fn parse_stat(data: &[u8]) -> Option<Stat> {
    // comm can contain spaces, parentheses and non-UTF8 bytes.
    let end = data.iter().rposition(|&c| c == b')')?;
    let rest = &data[end + 1..];
    let mut fields = std::str::from_utf8(rest).ok()?.split_whitespace();
    let state = fields.next()?.as_bytes()[0];
    let parent = fields.next()?.parse().ok()?;
    // Field 9 is flags. Field 10 (minflt) can have the same bit set.
    let flags: u64 = fields.nth(4)?.parse().ok()?;
    let user: u64 = fields.nth(4)?.parse().ok()?;
    let sys: u64 = fields.next()?.parse().ok()?;
    let threads = fields.nth(4)?.parse().ok()?; // field 20, num_threads
    let start = fields.nth(1)?.parse().ok()?;
    let name = data
        .iter()
        .position(|&c| c == b'(')
        .filter(|&open| open < end)
        .map(|open| String::from_utf8_lossy(&data[open + 1..end]).into_owned())
        .unwrap_or_default();
    Some(Stat {
        start,
        state,
        parent,
        kernel_thread: flags & 0x0020_0000 != 0,
        ticks: user + sys,
        threads,
        name,
    })
}

pub(crate) fn identity(dir: &Path) -> Option<(u64, u8, i32)> {
    // The compact popup needs only identity, not the full set of counters.
    let data = fs::read(dir.join("stat")).ok()?;
    let rest = data.rsplitn(2, |&c| c == b')').next()?;
    let mut fields = std::str::from_utf8(rest).ok()?.split_whitespace();
    let state = fields.next()?.as_bytes()[0];
    let parent = fields.next()?.parse().ok()?;
    Some((fields.nth(17)?.parse().ok()?, state, parent))
}

const LADYBIRD: &str = "/opt/ladybird/bin/ladybird";

fn is_ladybird(exe: &Path) -> bool {
    exe == Path::new(LADYBIRD)
        || (exe.parent() == Some(Path::new("/opt/ladybird/libexec"))
            && exe
                .file_name()
                .is_some_and(|name| name.as_encoded_bytes().starts_with(b"ladybird-")))
}

fn alpaca_profile(cmdline: &[u8]) -> bool {
    let mut args = cmdline.split(|&b| b == 0);
    while let Some(arg) = args.next() {
        let path = if arg == b"--profile-path" {
            args.next()
        } else {
            arg.strip_prefix(b"--profile-path=")
        };
        if let Some(bytes) = path {
            let path = Path::new(std::ffi::OsStr::from_bytes(bytes));
            return path.is_absolute() && path.ends_with("alpacagpt/profile");
        }
    }
    false
}

// Follow only Ladybird processes. The UI owns the profile, even when
// multiple instances were launched from the same terminal or systemd scope.
fn browser_name(dir: &Path, exe: &Path, mut parent: i32) -> &'static str {
    let mut current = dir.to_owned();
    let mut ui = exe == Path::new(LADYBIRD);
    for _ in 0..8 {
        if ui {
            if fs::read(current.join("cmdline")).is_ok_and(|args| alpaca_profile(&args)) {
                return "AlpacaGPT";
            }
            break;
        }
        if parent <= 1 {
            break;
        }
        current.set_file_name(parent.to_string());
        let Ok(path) = fs::read_link(current.join("exe")) else { break };
        if !is_ladybird(&path) {
            break;
        }
        ui = path == Path::new(LADYBIRD);
        let Some((_, _, next)) = identity(&current) else { break };
        parent = next;
    }
    "Ladybird"
}

fn application(exe: &Path, group: &str) -> Option<String> {
    let raw = exe.file_name()?.to_string_lossy();
    let name = match raw.to_ascii_lowercase().as_str() {
        name if name.starts_with("codex") => {
            if exe.iter().any(|part| part == ".codex-business") {
                "Codex Business"
            } else {
                "Codex"
            }
        }
        "firefox" => "Firefox",
        "ghostty" => "Ghostty",
        "gnome-shell" => "GNOME Shell",
        "gnome-software" => "Ubuntu Software",
        "localsearch-3" => "LocalSearch",
        "yapfast" | "yapfast.appimage" => "Yapfast",
        "zapfast" => "ZapFast",
        _ if group.contains("io.github.nolight132.sonora") => "Sonora",
        _ => return Some(raw.into_owned()),
    };
    Some(name.to_owned())
}

fn inspect(dir: &Path, pid: i32, uid: u32) -> Option<(String, u64, Process)> {
    if pid == std::process::id() as i32 || dir.metadata().ok()?.uid() != uid {
        return None;
    }
    let (started, _, parent) = identity(dir)?;
    let exe = fs::read_link(dir.join("exe")).ok()?;
    let group = fs::read_to_string(dir.join("cgroup")).ok()?;
    let pss = field(&fs::read_to_string(dir.join("smaps_rollup")).ok()?, "Pss:")?;
    if pss == 0 || identity(dir)?.0 != started {
        return None;
    }
    let browser = is_ladybird(&exe);
    let name = if browser {
        browser_name(dir, &exe, parent).to_owned()
    } else {
        application(&exe, &group)?
    };
    let scope = group.trim().rsplit('/').next()?;
    // Count helper memory, but let only the browser UI manage its children.
    let can_stop = if browser {
        exe == Path::new(LADYBIRD)
    } else {
        matches!(
            name.as_str(),
            "Codex"
                | "Codex Business"
                | "Firefox"
                | "Ghostty"
                | "Sonora"
                | "Ubuntu Software"
                | "Yapfast"
                | "ZapFast"
        ) || (scope.ends_with(".scope")
            && ["app-gnome-", "app-flatpak-", "snap."]
                .iter()
                .any(|prefix| scope.starts_with(prefix)))
    };
    Some((
        name,
        pss,
        Process {
            pid,
            started,
            can_stop,
        },
    ))
}

pub fn browser_usage(target: &str) -> io::Result<(u64, usize)> {
    let uid = unsafe { getuid() };
    let (mut pss, mut count) = (0, 0);
    for entry in fs::read_dir("/proc")?.flatten() {
        let Ok(pid) = entry.file_name().to_string_lossy().parse() else {
            continue;
        };
        let path = entry.path();
        if !fs::read_link(path.join("exe")).is_ok_and(|exe| is_ladybird(&exe)) {
            continue;
        }
        if let Some((name, kib, _)) = inspect(&path, pid, uid) {
            if name == target {
                pss += kib;
                count += 1;
            }
        }
    }
    Ok((pss, count))
}

pub fn snapshot() -> io::Result<(u64, u64, Vec<App>)> {
    let info = fs::read_to_string("/proc/meminfo")?;
    let total = field(&info, "MemTotal:").ok_or(io::ErrorKind::InvalidData)?;
    let available = field(&info, "MemAvailable:").ok_or(io::ErrorKind::InvalidData)?;
    let uid = unsafe { getuid() };
    let mut indices = HashMap::new();
    let mut apps: Vec<App> = Vec::new();
    for entry in fs::read_dir("/proc")?.flatten() {
        let Ok(pid) = entry.file_name().to_string_lossy().parse() else {
            continue;
        };
        let Some((name, pss, process)) = inspect(&entry.path(), pid, uid) else {
            continue;
        };
        let index = *indices.entry(name.clone()).or_insert_with(|| {
            apps.push(App {
                name,
                pss: 0,
                processes: Vec::new(),
            });
            apps.len() - 1
        });
        apps[index].pss += pss;
        apps[index].processes.push(process);
    }
    apps.sort_by_key(|app| std::cmp::Reverse(app.pss));
    apps.truncate(5);
    Ok((total, available, apps))
}

pub fn memory(kib: u64) -> String {
    if kib >= 1 << 20 {
        format!("{:.1} GiB", kib as f64 / 1048576.).replace('.', ",")
    } else {
        format!("{:.0} MiB", kib as f64 / 1024.)
    }
}

impl Process {
    pub fn running(&self) -> bool {
        identity(Path::new(&format!("/proc/{}", self.pid)))
            .is_some_and(|(start, state, _)| start == self.started && !matches!(state, b'Z' | b'X'))
    }

    fn terminate(&self) -> io::Result<bool> {
        if !self.can_stop || self.pid <= 1 || self.pid == std::process::id() as i32 {
            return Ok(false);
        }
        // Pin the task before rechecking ownership and start time. Never signal
        // a new owner of a recycled numeric PID.
        let raw = unsafe { pidfd_open(self.pid, 0) };
        if raw < 0 {
            return Err(io::Error::last_os_error());
        }
        let fd = unsafe { OwnedFd::from_raw_fd(raw) };
        let path = format!("/proc/{}", self.pid);
        if fs::metadata(path)?.uid() != unsafe { getuid() } || !self.running() {
            return Ok(false);
        }
        if unsafe { pidfd_send_signal(fd.as_raw_fd(), 15, std::ptr::null(), 0) } < 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(true)
    }
}

pub fn stop(processes: &mut Vec<Process>) -> bool {
    let mut failed = false;
    processes.sort_unstable_by_key(|p| p.pid);
    processes.retain(|p| match p.terminate() {
        Ok(sent) => sent,
        Err(error) => {
            failed |= !matches!(error.raw_os_error(), Some(2 | 3));
            false
        }
    });
    failed
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::symlink;

    #[test]
    fn kernel_thread_flag_is_independent_of_minor_fault_count() {
        for (flags, faults, kernel) in [(0, 2097152, false), (2097152, 0, true)] {
            let line = format!(
                "99 (name) with space) S 42 1 2 3 4 {flags} {faults} 0 0 0 51 8 0 0 20 0 3 0 1234"
            );
            let stat = parse_stat(line.as_bytes()).unwrap();
            assert_eq!(stat.kernel_thread, kernel);
            assert_eq!(stat.name, "name) with space");
            assert_eq!(
                (stat.parent, stat.ticks, stat.threads, stat.start),
                (42, 59, 3, 1234)
            );
        }
    }

    #[test]
    fn profile_must_be_an_argument_not_a_url() {
        assert!(alpaca_profile(b"ladybird\0--profile-path=/tmp/xdg/alpacagpt/profile\0"));
        assert!(!alpaca_profile(b"ladybird\0https://example.org/alpacagpt/profile\0"));
        assert!(!alpaca_profile(b"ladybird\0--profile-path\0/tmp/notalpacagpt/profile\0"));
    }

    #[test]
    fn shared_scope_keeps_distinct_trees_and_only_ui_can_stop() {
        let root = std::env::temp_dir().join(format!("ramtop-test-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        for (base, expected, args) in [
            (10000001, "Ladybird", "ladybird\0--profile\0default\0"),
            (10000011, "AlpacaGPT", "ladybird\0--profile-path\0/tmp/my data/alpacagpt/profile\0"),
        ] {
            for (offset, exe) in [
                (0, LADYBIRD),
                (1, "/opt/ladybird/libexec/ladybird-hub"),
                (2, "/opt/ladybird/libexec/ladybird-render"),
                (3, "/opt/ladybird/libexec/ladybird-media"),
            ] {
                let pid = base + offset;
                let dir = root.join(pid.to_string());
                fs::create_dir(&dir).unwrap();
                symlink(exe, dir.join("exe")).unwrap();
                if offset == 0 {
                    fs::write(dir.join("cmdline"), args).unwrap();
                }
                let stat = format!("{pid} (browser) S {} {}123", pid - 1, "0 ".repeat(17));
                fs::write(dir.join("stat"), stat).unwrap();
                fs::write(dir.join("cgroup"), "0::/app-gnome-terminal.scope").unwrap();
                fs::write(dir.join("smaps_rollup"), "Pss: 42 kB\n").unwrap();
                let (name, pss, process) = inspect(&dir, pid, unsafe { getuid() }).unwrap();
                assert_eq!(name, expected);
                assert_eq!(pss, 42);
                assert_eq!(process.started, 123);
                assert_eq!(process.can_stop, offset == 0);
            }
        }
        fs::remove_dir_all(root).unwrap();
    }
}
