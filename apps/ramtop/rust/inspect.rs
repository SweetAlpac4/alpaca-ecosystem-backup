use crate::ffi::*;
use crate::monitor::{field, identity, proc_stat, Process, Stat};
use std::collections::{BTreeMap, HashMap, HashSet, VecDeque};
use std::ffi::CString;
use std::fmt::Write;
use std::fs::{self, File};
use std::io::{self, BufRead, BufReader, Read};
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};
use std::time::Instant;

unsafe extern "C" {
    fn getuid() -> u32;
    fn sysconf(name: std::ffi::c_int) -> std::ffi::c_long;
}

type Fields<'a> = HashMap<&'a str, u64>;

fn fields(input: &str) -> Fields<'_> {
    input
        .lines()
        .filter_map(|line| {
            let mut words = line.split_whitespace();
            Some((
                words.next()?.trim_end_matches(':'),
                words.next()?.parse().ok()?,
            ))
        })
        .collect()
}

fn read(path: impl AsRef<Path>) -> String {
    fs::read_to_string(path).unwrap_or_default()
}

pub fn amount(kib: Option<u64>) -> String {
    match kib {
        Some(n) if n < 1024 => format!("{n} KiB"),
        Some(n) if n < 1024 * 1024 => format!("{:.1} MiB", n as f64 / 1024.).replace('.', ","),
        Some(n) => format!("{:.2} GiB", n as f64 / 1048576.).replace('.', ","),
        None => "Tidak tersedia".to_owned(),
    }
}

fn line(out: &mut String, name: &str, value: Option<u64>) {
    let _ = writeln!(out, "{name}   {}", amount(value));
}

fn difference(a: Option<u64>, b: Option<u64>) -> Option<u64> {
    a?.checked_sub(b?)
}

fn sum(values: impl IntoIterator<Item = Option<u64>>) -> Option<u64> {
    values
        .into_iter()
        .try_fold(0u64, |acc, value| acc.checked_add(value?))
}

fn pids() -> io::Result<impl Iterator<Item = (i32, PathBuf)>> {
    Ok(fs::read_dir("/proc")?
        .flatten()
        .filter_map(|entry| Some((entry.file_name().to_str()?.parse().ok()?, entry.path()))))
}

#[derive(Clone, Copy, Default)]
struct Memory([Option<u64>; 9]);

pub const METRICS: [&str; 9] = [
    "RSS",
    "PSS",
    "USS (privat)",
    "RSS bersama",
    "Swap",
    "Swap PSS",
    "PSS anonim",
    "PSS file",
    "PSS shmem",
];

impl Memory {
    fn rollup(path: &Path) -> Option<Self> {
        let input = fs::read_to_string(path.join("smaps_rollup")).ok()?;
        let f = fields(&input);
        let get = |key| f.get(key).copied();
        let rss = get("Rss");
        let uss = sum([get("Private_Clean"), get("Private_Dirty")]);
        Some(Self([
            rss,
            get("Pss"),
            uss,
            difference(rss, uss),
            get("Swap"),
            get("SwapPss"),
            get("Pss_Anon"),
            get("Pss_File"),
            get("Pss_Shmem"),
        ]))
    }
}

#[derive(Default)]
pub struct Aggregate {
    pub totals: [u64; 9],
    pub coverage: [usize; 9],
    pub processes: usize,
}

impl Aggregate {
    fn add(&mut self, memory: Memory) {
        self.processes += 1;
        for (i, value) in memory.0.into_iter().enumerate() {
            if let Some(value) = value {
                self.totals[i] += value;
                self.coverage[i] += 1;
            }
        }
    }

    fn complete(&self, i: usize) -> Option<u64> {
        (self.processes > 0 && self.coverage[i] == self.processes).then_some(self.totals[i])
    }

    pub fn value(&self, i: usize) -> Option<u64> {
        (self.coverage[i] > 0).then_some(self.totals[i])
    }
}

struct Contributor {
    name: Box<str>,
    pid: i32,
    kib: [u64; 4],
}

// Process counters explain part of the chart, never add to the meminfo totals.
// In chart order: Pss_Anon, Pss_File, Pss_Shmem, then VmPTE (page tables only).
#[derive(Default)]
pub struct Attribution {
    contributors: Vec<Contributor>,
    totals: [u64; 4],
    coverage: [usize; 4],
}

impl Attribution {
    fn add(&mut self, pid: i32, name: &str, memory: Memory, pte: Option<u64>) {
        let values = [memory.0[6], memory.0[7], memory.0[8], pte];
        let mut kib = [0; 4];
        for (part, value) in values.into_iter().enumerate() {
            if let Some(value) = value {
                self.coverage[part] += 1;
                self.totals[part] += value;
                kib[part] = value;
            }
        }
        // Zero affects coverage, but only positive values need a row on click.
        if kib != [0; 4] {
            self.contributors.push(Contributor {
                name: clean(name).into_boxed_str(),
                pid,
                kib,
            });
        }
    }

    pub fn ranked(&self, part: usize) -> Vec<(&str, i32, u64)> {
        if self.coverage(part) == 0 {
            return Vec::new();
        }
        let mut rows: Vec<_> = self
            .contributors
            .iter()
            .filter(|p| p.kib[part] > 0)
            .map(|p| (p.name.as_ref(), p.pid, p.kib[part]))
            .collect();
        rows.sort_unstable_by_key(|&(_, pid, kib)| (std::cmp::Reverse(kib), pid));
        rows
    }

    pub fn total(&self, part: usize) -> Option<u64> {
        (self.coverage(part) > 0).then(|| self.totals[part])
    }

    pub fn coverage(&self, part: usize) -> usize {
        self.coverage.get(part).copied().unwrap_or_default()
    }
}

#[derive(Default)]
pub struct SystemSample {
    pub total: Option<u64>,
    pub used: Option<u64>,
    pub available: Option<u64>,
    pub free: Option<u64>,
    pub occupied: Option<u64>,
    // KiB in chart order: anonymous, file cache, shmem, kernel, buffers, residual, free.
    pub parts: [Option<u64>; 7],
    pub deficit: Option<u64>,
    pub swap_total: Option<u64>,
    pub swap_used: Option<u64>,
    pub swap_free: Option<u64>,
    pub kernel: Vec<(String, String)>,
    pub tmpfs: Vec<(String, String)>,
    pub swap: Vec<(String, String)>,
    pub gpu: Vec<(String, String)>,
    // PSI some/full, with 10, 60 and 300 second averages and cumulative stall time in µs.
    pub psi: [[Option<f64>; 3]; 2],
    pub psi_total: [Option<u64>; 2],
    pub processes: Aggregate,
    pub attribution: Attribution,
}

fn metric(name: &str, kib: Option<u64>) -> (String, String) {
    (name.to_owned(), amount(kib))
}

fn meminfo_sample(f: &Fields<'_>) -> SystemSample {
    let get = |key| f.get(key).copied();
    let total = get("MemTotal");
    let free = get("MemFree");
    let available = get("MemAvailable");
    let occupied = difference(total, free);
    let file = difference(get("Cached"), get("Shmem"));
    let extra_reclaim = difference(get("KReclaimable"), get("SReclaimable"));
    // Older kernels omit KReclaimable. Count only the known kernel subtotal then.
    let kernel_used = sum([
        get("Slab"),
        get("PageTables"),
        get("KernelStack"),
        if f.contains_key("KReclaimable") {
            extra_reclaim
        } else {
            Some(0)
        },
    ]);
    let mut parts = [
        get("AnonPages"),
        file,
        get("Shmem"),
        kernel_used,
        get("Buffers"),
        None,
        free,
    ];
    let accounted = sum(parts[..5].iter().copied());
    parts[5] = difference(occupied, accounted);
    let deficit = difference(accounted, occupied).filter(|&n| n > 0);

    let mut swap = vec![metric("Cache swap di RAM", get("SwapCached"))];
    if f.contains_key("Zswap") {
        swap.push(metric("zswap · RAM kompresi", get("Zswap")));
        swap.push(metric("zswap · Data asli", get("Zswapped")));
    }
    SystemSample {
        total,
        used: difference(total, available),
        available,
        free,
        occupied,
        parts,
        deficit,
        swap_total: get("SwapTotal"),
        swap_used: difference(get("SwapTotal"), get("SwapFree")),
        swap_free: get("SwapFree"),
        kernel: vec![
            metric("Slab", get("Slab")),
            metric("Slab reclaimable", get("SReclaimable")),
            metric("Slab unreclaimable", get("SUnreclaim")),
            metric("Page tables", get("PageTables")),
            metric("Kernel stacks", get("KernelStack")),
            metric("Reclaimable di luar slab", extra_reclaim),
            metric("Reclaimable termasuk slab", get("KReclaimable")),
            metric("Unevictable", get("Unevictable")),
        ],
        swap,
        gpu: vec![
            metric("GPUActive", get("GPUActive")),
            metric("GPUReclaim", get("GPUReclaim")),
        ],
        ..SystemSample::default()
    }
}

fn pressure(sample: &mut SystemSample, input: &str) {
    for line in input.lines() {
        let mut fields = line.split_whitespace();
        let row = match fields.next() {
            Some("some") => 0,
            Some("full") => 1,
            _ => continue,
        };
        for field in fields {
            let Some((name, value)) = field.split_once('=') else {
                continue;
            };
            let column = match name {
                "avg10" => 0,
                "avg60" => 1,
                "avg300" => 2,
                "total" => {
                    sample.psi_total[row] = value.parse().ok();
                    continue;
                }
                _ => continue,
            };
            sample.psi[row][column] = value.parse().ok().filter(|p| (0.0..=100.0).contains(p));
        }
    }
}

fn gpu_devices(rows: &mut Vec<(String, String)>) {
    if let Ok(cards) = fs::read_dir("/sys/class/drm") {
        for card in cards.flatten() {
            let name = card.file_name().to_string_lossy().into_owned();
            if name
                .strip_prefix("card")
                .is_some_and(|n| n.parse::<u32>().is_ok())
            {
                if let Some(bytes) = number(card.path().join("device/mem_info_gtt_used")) {
                    rows.push(metric(&format!("{name} GTT"), Some(bytes / 1024)));
                }
            }
        }
    }
    match fs::read_dir("/sys/kernel/dma-buf/buffers") {
        Ok(entries) => {
            let mut bytes = 0;
            let mut count = 0;
            let mut missing = 0;
            for entry in entries.flatten() {
                match number(entry.path().join("size")) {
                    Some(size) => {
                        bytes += size;
                        count += 1;
                    }
                    None => missing += 1,
                }
            }
            rows.push(metric(
                &format!("DMA-BUF ({count} terbaca, {missing} hilang)"),
                (count > 0 || missing == 0).then_some(bytes / 1024),
            ));
        }
        Err(_) => rows.push(metric("DMA-BUF", None)),
    }
}

pub fn system_report() -> io::Result<SystemSample> {
    let input = fs::read_to_string("/proc/meminfo")?;
    let mut sample = meminfo_sample(&fields(&input));
    sample.tmpfs = tmpfs_report(&read("/proc/self/mountinfo"));
    swap_devices(&mut sample.swap);
    pressure(&mut sample, &read("/proc/pressure/memory"));
    gpu_devices(&mut sample.gpu);
    for (pid, dir) in pids()? {
        let Some(stat) = proc_stat(&dir) else {
            continue;
        };
        if stat.kernel_thread || matches!(stat.state, b'Z' | b'X') {
            continue;
        }
        let memory = Memory::rollup(&dir).unwrap_or_default();
        // VmPTE can be readable even when smaps_rollup is restricted.
        let pte = fs::read(dir.join("status"))
            .ok()
            .and_then(|data| field(&String::from_utf8_lossy(&data), "VmPTE:"));
        if !identity(&dir)
            .is_some_and(|(start, state, _)| start == stat.start && !matches!(state, b'Z' | b'X'))
        {
            sample.processes.add(Memory::default());
            continue;
        }
        sample.processes.add(memory);
        sample.attribution.add(pid, &stat.name, memory, pte);
    }
    Ok(sample)
}

fn number(path: impl AsRef<Path>) -> Option<u64> {
    read(path).trim().parse().ok()
}

fn swap_devices(rows: &mut Vec<(String, String)>) {
    let swaps = read("/proc/swaps");
    if swaps.is_empty() {
        rows.push(metric("Perangkat swap", None));
    }
    for entry in swaps.lines().skip(1) {
        let columns: Vec<_> = entry.split_whitespace().collect();
        if let [path, _, size, used, _] = columns.as_slice() {
            rows.push((
                clean(&unescape(path)),
                format!(
                    "{} / {}",
                    amount(used.parse().ok()),
                    amount(size.parse().ok())
                ),
            ));
            let Some(device) = Path::new(path).file_name().and_then(|n| n.to_str()) else {
                continue;
            };
            if device
                .strip_prefix("zram")
                .is_some_and(|n| n.parse::<u32>().is_ok())
            {
                let mm = read(Path::new("/sys/class/block").join(device).join("mm_stat"));
                let values: Vec<_> = mm
                    .split_whitespace()
                    .take(3)
                    .map(|n| n.parse::<u64>().ok().map(|n| n / 1024))
                    .collect();
                for (index, name) in ["Data asli", "Data kompresi", "RAM dan overhead"]
                    .iter()
                    .enumerate()
                {
                    rows.push(metric(
                        &format!("{device} · {name}"),
                        values.get(index).copied().flatten(),
                    ));
                }
            }
        }
    }
}

struct Mount<'a> {
    device: &'a str,
    root: &'a str,
    point: &'a str,
    kind: &'a str,
}

fn mounts(input: &str) -> impl Iterator<Item = Mount<'_>> {
    input.lines().filter_map(|line| {
        let (head, rest) = line.split_once(" - ")?;
        let mut cols = head.split_whitespace();
        Some(Mount {
            device: cols.nth(2)?,
            root: cols.next()?,
            point: cols.next()?,
            kind: rest.split_whitespace().next()?,
        })
    })
}

fn tmpfs_report(mountinfo: &str) -> Vec<(String, String)> {
    let mut filesystems = BTreeMap::new();
    for mount in mounts(mountinfo).filter(|m| m.kind == "tmpfs") {
        let point = unescape(mount.point);
        // Prefer the root mount to a bind mount of a subdirectory.
        let current = filesystems
            .entry(mount.device)
            .or_insert((mount.root, point.clone()));
        if current.0 != "/" && mount.root == "/" {
            *current = (mount.root, point);
        }
    }
    let mut usage: Vec<_> = filesystems
        .into_values()
        .map(|(_, point)| {
            let bytes = filesystem_used(&point);
            (bytes, point)
        })
        .collect();
    usage.sort_unstable_by(|a, b| b.0.cmp(&a.0).then_with(|| a.1.cmp(&b.1)));
    usage
        .into_iter()
        .map(|(bytes, point)| (clean(&point), amount(bytes.map(|n| n / 1024))))
        .collect()
}

fn filesystem_used(path: &str) -> Option<u64> {
    let path = CString::new(path).ok()?;
    let attr = c"filesystem::used".as_ptr();
    unsafe {
        let file = g_file_new_for_path(path.as_ptr());
        let null = std::ptr::null_mut();
        let info = g_file_query_filesystem_info(file, attr, null, null);
        g_object_unref(file);
        if info.is_null() {
            return None;
        }
        let used = (g_file_info_has_attribute(info, attr) != 0)
            .then(|| g_file_info_get_attribute_uint64(info, attr));
        g_object_unref(info);
        used
    }
}

fn unescape(s: &str) -> String {
    // mountinfo and /proc/swaps escape these characters as octal.
    s.replace("\\040", " ")
        .replace("\\011", "\t")
        .replace("\\012", "\n")
        .replace("\\134", "\\")
}

fn clean(s: &str) -> String {
    let mut out = String::new();
    for c in s.chars() {
        if c.is_control() {
            out.extend(c.escape_default());
        } else {
            out.push(c);
        }
    }
    out
}

fn cgroup_report(out: &mut String, group: &str, mountinfo: &str) {
    let _ = writeln!(out, "{}", clean(group));
    let path = mounts(mountinfo)
        .filter(|m| m.kind == "cgroup2")
        .find_map(|m| {
            let root = unescape(m.root);
            let relative = Path::new(group).strip_prefix(&root).ok()?;
            if !relative
                .components()
                .all(|c| matches!(c, std::path::Component::Normal(_)))
            {
                return None;
            }
            let path = PathBuf::from(unescape(m.point)).join(relative);
            path.join("memory.stat").exists().then_some(path)
        });
    let Some(path) = path else {
        out.push_str("  Counter cgroup tidak tersedia.\n");
        return;
    };
    let bytes = |file| number(path.join(file)).map(|n| n / 1024);
    let input = read(path.join("memory.stat"));
    let f = fields(&input);
    line(
        out,
        "  memory.current (termasuk sub-cgroup)",
        bytes("memory.current"),
    );
    line(out, "  memory.swap.current", bytes("memory.swap.current"));
    for (key, name) in [
        ("anon", "  Anonim"),
        ("file", "  Cache file termasuk shmem"),
        ("shmem", "    Shmem dalam cache file"),
        ("kernel", "  Kernel"),
        ("slab_reclaimable", "    Slab reclaimable"),
        ("slab_unreclaimable", "    Slab unreclaimable"),
    ] {
        line(out, name, f.get(key).map(|n| n / 1024));
    }
}

pub type Task = (i32, u64);

pub struct Member {
    pub key: Task,
    pub label: String,
    info: String,
    pub details: String,
    memory: Memory,
    ticks: u64,
}

impl Member {
    pub fn metrics(&self) -> Aggregate {
        let mut metrics = Aggregate::default();
        metrics.add(self.memory);
        metrics
    }
}

pub struct AppSample {
    pub members: Vec<Member>,
    pub group_details: String,
    pub aggregate: Aggregate,
    time: Instant,
    hz: f64,
}

fn bounded(path: &Path) -> Option<Vec<u8>> {
    let mut buf = Vec::new();
    File::open(path)
        .ok()?
        .take(8193)
        .read_to_end(&mut buf)
        .ok()?;
    Some(buf)
}

fn process_report(
    dir: &Path,
    stat: &Stat,
    pid: i32,
    uptime: Option<f64>,
    hz: f64,
    depth: usize,
    app_member: bool,
) -> Option<(Member, Option<String>)> {
    let rollup = Memory::rollup(dir);
    let status = if rollup.is_none() {
        read(dir.join("status"))
    } else {
        String::new()
    };
    let memory = rollup.unwrap_or_default();
    let exe = fs::read_link(dir.join("exe")).ok();
    let args = bounded(&dir.join("cmdline"))
        .filter(|data| !data.is_empty())
        .map(|data| {
            let end = data.len().min(8192);
            let mut output = data[..end]
                .split(|&b| b == 0)
                .filter(|arg| !arg.is_empty())
                .map(|arg| {
                    format!(
                        "\"{}\"",
                        clean(&String::from_utf8_lossy(arg)).replace('"', "\\\"")
                    )
                })
                .collect::<Vec<_>>()
                .join(" ");
            if data.len() > end {
                output.push('…');
            }
            output
        });
    let group = read(dir.join("cgroup"));
    let group_v2 = group
        .lines()
        .find_map(|line| line.strip_prefix("0::"))
        .map(str::to_owned);
    if identity(dir)?.0 != stat.start {
        return None;
    }

    let name = clean(&stat.name);
    let label = format!(
        "{}{}  {name} · {pid}",
        "  ".repeat(depth.min(12)),
        if depth == 0 { "•" } else { "↳" }
    );
    let mut info = format!(
        "PID {pid}  ·  PPID {}  ·  {} thread\n",
        stat.parent, stat.threads
    );
    let _ = writeln!(
        info,
        "{}",
        if app_member {
            "Anggota kelompok aplikasi"
        } else {
            "Proses turunan"
        }
    );
    if let Some(uptime) = uptime.filter(|_| hz > 0.) {
        let seconds = (uptime - stat.start as f64 / hz).max(0.) as u64;
        let _ = writeln!(
            info,
            "Uptime   {}j {}m {}d",
            seconds / 3600,
            (seconds / 60) % 60,
            seconds % 60
        );
    }
    let mut details = String::new();
    let _ = writeln!(
        details,
        "Executable   {}",
        exe.as_ref()
            .map(|p| clean(&p.to_string_lossy()))
            .as_deref()
            .unwrap_or("Tidak tersedia")
    );
    let _ = writeln!(
        details,
        "Command line   {}",
        args.as_deref().unwrap_or("Tidak tersedia")
    );
    let _ = writeln!(
        details,
        "Cgroup   {}",
        if group.is_empty() {
            "Tidak tersedia".to_owned()
        } else {
            clean(group.trim())
        }
    );
    if rollup.is_none() {
        line(
            &mut details,
            "RSS (estimasi status)",
            field(&status, "VmRSS:"),
        );
        line(
            &mut details,
            "Shmem RSS (estimasi status)",
            field(&status, "RssShmem:"),
        );
        line(
            &mut details,
            "Swap privat (status)",
            field(&status, "VmSwap:"),
        );
    }
    Some((
        Member {
            key: (pid, stat.start),
            label,
            info,
            details,
            memory,
            ticks: stat.ticks,
        },
        group_v2,
    ))
}

fn memfd_mappings(dir: &Path, task: Task) -> Option<usize> {
    let maps = BufReader::new(File::open(dir.join("maps")).ok()?);
    let mut count = 0;
    for record in maps.split(b'\n') {
        let record = record.ok()?;
        let name = record
            .split(|b| b.is_ascii_whitespace())
            .filter(|w| !w.is_empty())
            .nth(5);
        if name.is_some_and(|n| n.starts_with(b"/memfd:")) {
            count += 1;
        }
    }
    (identity(dir)?.0 == task.1).then_some(count)
}

pub fn app_sample(seeds: &[Process], detail: Option<Task>) -> io::Result<AppSample> {
    let uid = unsafe { getuid() };
    let hz = unsafe { sysconf(2) } as f64; // _SC_CLK_TCK on Linux/glibc
    let uptime = read("/proc/uptime")
        .split_whitespace()
        .next()
        .and_then(|s| s.parse().ok());
    let mut stats = BTreeMap::new();
    for (pid, dir) in pids()? {
        if let Some(stat) =
            proc_stat(&dir).filter(|s| !s.kernel_thread && !matches!(s.state, b'Z' | b'X'))
        {
            stats.insert(pid, (dir, stat));
        }
    }
    let seeds: HashSet<_> = seeds.iter().map(|p| (p.pid, p.started)).collect();
    let mut children: HashMap<i32, Vec<i32>> = HashMap::new();
    for (&pid, (_, stat)) in &stats {
        if let Some((_, parent)) = stats.get(&stat.parent) {
            if parent.start <= stat.start && pid != stat.parent {
                children.entry(stat.parent).or_default().push(pid);
            }
        }
    }
    let mut included = HashSet::new();
    let mut todo: Vec<_> = stats
        .iter()
        .filter_map(|(&pid, (_, stat))| seeds.contains(&(pid, stat.start)).then_some(pid))
        .collect();
    while let Some(pid) = todo.pop() {
        if !included.insert(pid) {
            continue;
        }
        if let Some(child) = children.get(&pid) {
            todo.extend(child);
        }
    }
    let mut tree = Vec::new();
    for (&pid, (_, stat)) in stats.iter().rev() {
        if included.contains(&pid)
            && !children.get(&stat.parent).is_some_and(|child| {
                included.contains(&stat.parent) && child.binary_search(&pid).is_ok()
            })
        {
            tree.push((pid, 0));
        }
    }
    let mut members = Vec::new();
    let mut aggregate = Aggregate::default();
    let mut groups = std::collections::BTreeSet::new();
    let mut seen = HashSet::new();
    let mut inaccessible = 0;
    while let Some((pid, depth)) = tree.pop() {
        if !seen.insert(pid) {
            continue;
        }
        let (dir, stat) = &stats[&pid];
        let owned = dir.metadata().is_ok_and(|meta| meta.uid() == uid);
        let Some((mut member, group)) = owned
            .then(|| {
                process_report(
                    dir,
                    stat,
                    pid,
                    uptime,
                    hz,
                    depth,
                    seeds.contains(&(pid, stat.start)),
                )
            })
            .flatten()
        else {
            inaccessible += 1;
            continue;
        };
        if let Some(child) = children.get(&pid) {
            tree.extend(child.iter().rev().map(|&c| (c, depth + 1)));
        }
        if detail == Some(member.key) {
            let value = memfd_mappings(dir, member.key)
                .map_or_else(|| "Tidak tersedia".to_owned(), |value| value.to_string());
            let _ = writeln!(member.details, "Pemetaan memfd (/proc/PID/maps)   {value}");
        }
        aggregate.add(member.memory);
        members.push(member);
        groups.extend(group);
    }

    aggregate.processes += inaccessible;
    let mut group_details = String::new();
    if members.is_empty() {
        group_details.push_str("Proses yang dipilih sudah keluar atau tidak dapat dibaca.\n");
    }
    if inaccessible > 0 {
        let _ = writeln!(
            group_details,
            "{inaccessible} cabang proses keluar atau tidak dapat dibaca."
        );
    }
    if !members.is_empty() {
        group_details.push_str("Cgroup v2 dapat mencakup aplikasi lain.\n");
        if groups.is_empty() {
            group_details.push_str("Tidak tersedia.\n");
        } else {
            let mountinfo = read("/proc/self/mountinfo");
            for group in groups {
                cgroup_report(&mut group_details, &group, &mountinfo);
            }
        }
    }
    Ok(AppSample {
        members,
        group_details,
        aggregate,
        time: Instant::now(),
        hz,
    })
}

#[derive(Default)]
pub struct History {
    previous: HashMap<Task, u64>,
    cpu: HashMap<Task, f64>,
    time: Option<Instant>,
    pub points: VecDeque<(Instant, u64, u64)>,
}

impl History {
    pub fn record(&mut self, sample: &AppSample) {
        let current: HashMap<_, _> = sample.members.iter().map(|m| (m.key, m.ticks)).collect();
        let stable = current.len() == self.previous.len()
            && current.keys().all(|key| self.previous.contains_key(key));
        if !stable
            || sample.aggregate.complete(1).is_none()
            || sample.aggregate.complete(6).is_none()
        {
            self.points.clear();
        }
        self.cpu.clear();
        if let Some(elapsed) = self
            .time
            .map(|time| sample.time.duration_since(time).as_secs_f64())
        {
            if sample.hz > 0. && elapsed >= 0.25 {
                for (&key, &ticks) in &current {
                    if let Some(delta) = self
                        .previous
                        .get(&key)
                        .and_then(|old| ticks.checked_sub(*old))
                    {
                        self.cpu
                            .insert(key, delta as f64 * 100. / (sample.hz * elapsed));
                    }
                }
            }
        }
        if let Some((pss, anon)) = sample
            .aggregate
            .complete(1)
            .zip(sample.aggregate.complete(6))
        {
            if self
                .points
                .back()
                .is_none_or(|(time, _, _)| sample.time.duration_since(*time).as_secs() >= 10)
            {
                if self.points.len() == 80 {
                    self.points.pop_front();
                }
                self.points.push_back((sample.time, pss, anon));
            }
        }
        self.previous = current;
        self.time = Some(sample.time);
    }

    pub fn process(&self, member: &Member) -> String {
        let cpu = self
            .cpu
            .get(&member.key)
            .map(|value| format!("{value:.1}% dari satu inti").replace('.', ","))
            .unwrap_or_else(|| "Menunggu sampel berikutnya".to_owned());
        format!("CPU   {cpu}\n{}", member.info.trim_end())
    }

    pub fn assessment(&self) -> String {
        let Some(&(start, _, first)) = self.points.front() else {
            return "Menunggu sampel PSS lengkap.".to_owned();
        };
        let &(end, _, last) = self.points.back().unwrap();
        if end.duration_since(start).as_secs() < 120 || self.points.len() < 9 {
            return "Deteksi dimulai setelah 2 menit dan 9 sampel stabil.".to_owned();
        }
        let change = format!("{:+.1} MiB", (last as f64 - first as f64) / 1024.).replace('.', ",");
        if possible_leak(&self.points) {
            format!("Indikasi kebocoran. PSS anonim terus naik ({change} sejak awal). Peningkatan beban kerja juga bisa memicu pola ini.")
        } else {
            format!("Belum ada pola kenaikan berkelanjutan. PSS anonim {change} sejak awal.")
        }
    }
}

fn possible_leak(points: &VecDeque<(Instant, u64, u64)>) -> bool {
    let len = points.len();
    let tail = points.iter().skip(len.saturating_sub(9)).map(|p| p.2);
    let growth = tail
        .clone()
        .zip(tail.skip(1))
        .filter(|(a, b)| b > a)
        .count();
    let baseline = points[len - 9].2;
    let latest = points[len - 1].2;
    growth >= 6 && latest.saturating_sub(baseline) >= (16 * 1024).max(baseline / 10)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;

    #[test]
    fn breakdown_subtracts_shmem_and_reclaimable_slab_once() {
        let data = "MemTotal: 1000 kB\nMemFree: 100 kB\nMemAvailable: 300 kB\n\
                    AnonPages: 300 kB\nCached: 200 kB\nShmem: 50 kB\nBuffers: 20 kB\n\
                    Slab: 50 kB\nSReclaimable: 30 kB\nSUnreclaim: 20 kB\n\
                    KReclaimable: 40 kB\nPageTables: 20 kB\nKernelStack: 10 kB\n\
                    SwapCached: 60 kB\nMapped: 150 kB\nUnevictable: 200 kB\n";
        let sample = meminfo_sample(&fields(data));
        assert_eq!(sample.used, Some(700));
        assert_eq!(sample.occupied, Some(900));
        assert_eq!(sample.parts, [300, 150, 50, 90, 20, 290, 100].map(Some));
        assert_eq!(sum(sample.parts), sample.total);
        assert_eq!(sample.deficit, None);

        let negative = meminfo_sample(&fields(&data.replace("MemFree: 100", "MemFree: 500")));
        assert_eq!(negative.deficit, Some(110));
        assert_eq!(negative.parts[5], None);

        let missing = meminfo_sample(&fields(&data.replace("Shmem:", "Unavailable:")));
        assert_eq!(missing.parts[1], None);
        assert_eq!(missing.parts[5], None);
        assert_eq!(missing.deficit, None);
    }

    #[test]
    fn psi_preserves_missing_values_and_distinguishes_idle_from_unknown() {
        let mut sample = SystemSample::default();
        pressure(
            &mut sample,
            "full avg60=0.00 avg10=NaN total=0\n\
                              some avg300=0.25 total=512000 avg10=12.5 avg60=102.0\n",
        );
        assert_eq!(sample.psi[0], [Some(12.5), None, Some(0.25)]);
        assert_eq!(sample.psi[1], [None, Some(0.0), None]);
        assert_eq!(sample.psi_total, [Some(512000), Some(0)]);
    }

    #[test]
    fn disabled_swap_is_distinct_from_missing_swap_counters() {
        let sample = meminfo_sample(&fields("SwapTotal: 0 kB\nSwapFree: 0 kB"));
        assert_eq!(sample.swap_used, Some(0));
        let sample = meminfo_sample(&fields("SwapTotal: 1024 kB"));
        assert_eq!(sample.swap_used, None);
    }

    #[test]
    fn inaccessible_rollups_keep_partial_coverage() {
        let mut totals = Aggregate::default();
        let mut memory = Memory::default();
        memory.0[1] = Some(42);
        totals.add(memory);
        totals.add(Memory::default());
        assert_eq!(totals.complete(1), None);
        assert_eq!(totals.value(1), Some(42));
        assert_eq!((totals.coverage[1], totals.processes), (1, 2));
        assert_eq!(totals.value(2), None);
    }

    #[test]
    fn attribution_counts_readable_zeros_and_ranks_positive_contributors() {
        let mut data = Attribution::default();
        let mut memory = Memory::default();
        memory.0[6..].copy_from_slice(&[Some(32), Some(8), Some(0)]);
        data.add(22, "same", memory, None);
        memory.0[7] = None;
        data.add(11, "same", memory, Some(4));
        memory.0[6] = Some(64);
        data.add(33, "worker\n1", memory, Some(0));
        data.add(44, "status only", Memory::default(), Some(12));
        data.add(55, "missing", Memory::default(), None);

        assert_eq!(
            data.ranked(0),
            [("worker\\n1", 33, 64), ("same", 11, 32), ("same", 22, 32)]
        );
        assert_eq!(data.ranked(1), [("same", 22, 8)]);
        assert!(data.ranked(2).is_empty());
        assert_eq!(data.ranked(3), [("status only", 44, 12), ("same", 11, 4)]);
        for (part, total, count) in [(0, 128, 3), (1, 8, 1), (2, 0, 3), (3, 16, 3)] {
            assert_eq!(data.total(part), Some(total));
            assert_eq!(data.coverage(part), count);
        }
    }

    #[test]
    fn attribution_distinguishes_missing_and_unsupported_counters_from_zero() {
        let mut data = Attribution::default();
        data.add(1, "idle", Memory::default(), Some(0));
        assert_eq!(data.total(3), Some(0));
        assert_eq!(data.coverage(3), 1);
        assert!(data.ranked(3).is_empty());
        for part in [0, 1, 2, 4, usize::MAX] {
            assert_eq!(data.total(part), None);
            assert_eq!(data.coverage(part), 0);
            assert!(data.ranked(part).is_empty());
        }
    }

    #[test]
    fn leak_heuristic_distinguishes_sustained_growth_from_a_step_or_plateau() {
        let start = Instant::now();
        for (values, expected) in [
            ([64, 68, 72, 76, 80, 84, 88, 92, 96], true),
            ([64, 99, 99, 99, 99, 99, 99, 99, 99], false),
            ([64, 76, 72, 84, 76, 84, 80, 84, 88], false),
            ([64, 65, 66, 67, 68, 69, 70, 71, 72], false),
        ] {
            let points = values
                .into_iter()
                .enumerate()
                .map(|(i, n)| {
                    (
                        start + Duration::from_secs(i as u64 * 15),
                        n * 1024,
                        n * 1024,
                    )
                })
                .collect();
            assert_eq!(possible_leak(&points), expected);
        }
    }

    #[test]
    fn leak_history_restarts_after_pid_reuse_or_partial_read() {
        let mut history = History::default();
        let mut sample = AppSample {
            members: vec![Member {
                key: (42, 10),
                label: String::new(),
                info: String::new(),
                details: String::new(),
                memory: Memory::default(),
                ticks: 0,
            }],
            group_details: String::new(),
            aggregate: Aggregate::default(),
            time: Instant::now(),
            hz: 100.,
        };
        for n in 0..9 {
            let mut memory = Memory::default();
            memory.0[1] = Some(128 * 1024 + n * 4096);
            memory.0[6] = Some(64 * 1024 + n * 4096);
            sample.aggregate = Aggregate::default();
            sample.aggregate.add(memory);
            history.record(&sample);
            sample.time += Duration::from_secs(15);
        }
        assert!(history.assessment().contains("Indikasi kebocoran"));
        sample.members[0].key.1 += 1;
        history.record(&sample);
        assert_eq!(history.points.len(), 1);
        assert!(history.cpu.is_empty());
        sample.aggregate.add(Memory::default());
        history.record(&sample);
        assert!(history.points.is_empty());
    }

    #[test]
    fn live_snapshot_sees_the_current_process_and_reports_cpu_between_samples() {
        let pid = std::process::id() as i32;
        let dir = Path::new("/proc").join(pid.to_string());
        let started = proc_stat(&dir).unwrap().start;
        let sample = app_sample(
            &[Process {
                pid,
                started,
                can_stop: false,
            }],
            Some((pid, started)),
        )
        .unwrap();
        let member = sample
            .members
            .iter()
            .find(|member| member.key == (pid, started))
            .unwrap();
        assert!(member.details.contains("Pemetaan memfd"));
        assert!(sample.group_details.contains("Cgroup v2"));
        let mut history = History::default();
        history.record(&sample);
        assert!(history
            .process(member)
            .contains("Menunggu sampel berikutnya"));
        let mut later = sample;
        later.time += Duration::from_secs(15);
        history.record(&later);
        assert!(!history.cpu.is_empty());
        let system = system_report().unwrap();
        assert!(system.total.is_some_and(|value| value > 0));
        assert!(system.processes.processes > 0);
        for part in 0..3 {
            assert_eq!(
                system.attribution.total(part),
                system.processes.value(6 + part)
            );
            assert_eq!(
                system.attribution.coverage(part),
                system.processes.coverage[6 + part]
            );
        }
        if field(&read(dir.join("status")), "VmPTE:").is_some_and(|n| n > 0) {
            assert!(system.attribution.ranked(3).iter().any(|p| p.1 == pid));
        }
    }
}
