use std::collections::HashMap;
use std::fs;
use std::io;
use std::os::fd::{AsRawFd, FromRawFd, OwnedFd};
use std::os::unix::fs::MetadataExt;
use std::path::Path;

unsafe extern "C" {
    fn getuid() -> u32;
    fn pidfd_open(pid: i32, flags: u32) -> i32;
    fn pidfd_send_signal(fd: i32, sig: i32, info: *const std::ffi::c_void, flags: u32) -> i32;
}

#[derive(Clone, Copy)]
pub struct Process {
    pid: i32,
    started: u64,
    pub can_stop: bool,
}

pub struct App {
    pub name: String,
    pub pss: u64,
    pub processes: Vec<Process>,
}

fn field(input: &str, key: &str) -> Option<u64> {
    input
        .lines()
        .find_map(|line| line.strip_prefix(key))?
        .split_whitespace()
        .next()?
        .parse()
        .ok()
}

fn identity(dir: &Path) -> Option<(u64, u8)> {
    // comm can contain spaces, parentheses and non-UTF8 bytes.
    let data = fs::read(dir.join("stat")).ok()?;
    let rest = data.rsplitn(2, |&c| c == b')').next()?;
    let mut fields = std::str::from_utf8(rest).ok()?.split_whitespace();
    let status = fields.next()?.as_bytes()[0];
    Some((fields.nth(18)?.parse().ok()?, status))
}

const LADYBIRD: &str = "/opt/ladybird/bin/ladybird";

fn is_ladybird(exe: &Path) -> bool {
    exe == Path::new(LADYBIRD)
        || (exe.parent() == Some(Path::new("/opt/ladybird/libexec"))
            && exe
                .file_name()
                .is_some_and(|name| name.as_encoded_bytes().starts_with(b"ladybird-")))
}

fn application(exe: &Path, group: &str) -> Option<String> {
    if is_ladybird(exe) {
        return Some("Ladybird".into());
    }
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
    let (started, _) = identity(dir)?;
    let exe = fs::read_link(dir.join("exe")).ok()?;
    let group = fs::read_to_string(dir.join("cgroup")).ok()?;
    let pss = field(&fs::read_to_string(dir.join("smaps_rollup")).ok()?, "Pss:")?;
    if pss == 0 || identity(dir)?.0 != started {
        return None;
    }
    let name = application(&exe, &group)?;
    let scope = group.trim().rsplit('/').next()?;
    // Count helper memory, but let only the browser UI manage its children.
    let can_stop = if name == "Ladybird" {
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

pub fn ladybird_usage() -> io::Result<(u64, usize)> {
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
            if name == "Ladybird" {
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
            .is_some_and(|(start, state)| start == self.started && !matches!(state, b'Z' | b'X'))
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
