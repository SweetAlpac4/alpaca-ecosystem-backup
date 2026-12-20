//! Optional spectrum worker. Its only input is a selected playback monitor.
use pipewire as pw;
use pw::spa::{self, pod::Pod};
use rustfft::{num_complex::Complex, Fft, FftPlanner};
use std::{
    cell::{Cell, RefCell},
    collections::HashMap,
    error::Error,
    io::{self, Cursor},
    os::{fd::FromRawFd, unix::net::UnixDatagram},
    rc::Rc,
    sync::Arc,
};

const RATE: u32 = 16_000;
const FRAMES: usize = 2048;
const BINS: usize = FRAMES / 2 + 1;

struct Spectrum {
    samples: [[i16; 2]; FRAMES],
    write: usize,
    filled: usize,
    fresh: bool,
    window: [f64; FRAMES],
    input: [Complex<f64>; FRAMES],
    power: [f64; BINS],
    fft: Arc<dyn Fft<f64>>,
    scratch: Vec<Complex<f64>>,
    packet: [u8; BINS * 8],
}

impl Spectrum {
    fn new() -> Self {
        let fft = FftPlanner::new().plan_fft_forward(FRAMES);
        let scratch = vec![Complex::default(); fft.get_inplace_scratch_len()];
        Self {
            samples: [[0; 2]; FRAMES],
            write: 0,
            filled: 0,
            fresh: false,
            window: std::array::from_fn(|i| {
                let angle = std::f64::consts::TAU * i as f64 / (FRAMES - 1) as f64;
                (1.0 - angle.cos()) / (32768.0 * FRAMES as f64)
            }),
            input: [Complex::default(); FRAMES],
            power: [0.0; BINS],
            fft,
            scratch,
            packet: [0; BINS * 8],
        }
    }

    fn push(&mut self, pcm: &[u8]) {
        for frame in pcm.chunks_exact(4) {
            self.samples[self.write] = [
                i16::from_le_bytes([frame[0], frame[1]]),
                i16::from_le_bytes([frame[2], frame[3]]),
            ];
            self.write = (self.write + 1) % FRAMES;
            self.filled = (self.filled + 1).min(FRAMES);
            self.fresh = true;
        }
    }

    fn latest(&mut self) -> Option<&[u8]> {
        if self.filled != FRAMES || !self.fresh {
            return None;
        }
        self.fresh = false;
        for channel in 0..2 {
            for (i, (dst, window)) in self.input.iter_mut().zip(self.window.iter()).enumerate() {
                let value = self.samples[(self.write + i) % FRAMES][channel];
                *dst = Complex::new(f64::from(value) * window, 0.0);
            }
            self.fft
                .process_with_scratch(&mut self.input, &mut self.scratch);
            for (out, bin) in self.power.iter_mut().zip(self.input.iter()) {
                let power = bin.norm_sqr();
                *out = if channel == 0 { power } else { *out + power };
            }
        }
        let mut sum = 0.0;
        for (power, bytes) in self.power.iter().zip(self.packet.chunks_exact_mut(8)) {
            sum += power;
            bytes.copy_from_slice(&sum.to_le_bytes());
        }
        Some(&self.packet)
    }
}

enum Target {
    Local(String),
    Spotify(String),
    Desktop,
}

impl Target {
    fn matches(&self, props: &spa::utils::dict::DictRef) -> bool {
        let app = props.get("application.name").unwrap_or_default();
        let binary = props.get("application.process.binary").unwrap_or_default();
        let name = props.get("node.name").unwrap_or_default();
        let pid = props.get("application.process.id");
        match self {
            Self::Local(id) => app.eq_ignore_ascii_case("alpaca sonora") && pid == Some(id),
            Self::Spotify(id) => binary.eq_ignore_ascii_case("soloist") && pid == Some(id),
            Self::Desktop => {
                [app, binary, name]
                    .iter()
                    .any(|v| v.eq_ignore_ascii_case("sonora"))
                    || (app.eq_ignore_ascii_case("spotify")
                        && name.eq_ignore_ascii_case("spotify")
                        && binary.eq_ignore_ascii_case("soloist"))
            }
        }
    }
}

fn run(target: Target, socket: UnixDatagram) -> Result<(), Box<dyn Error>> {
    pw::init();
    let mainloop = pw::main_loop::MainLoopRc::new(None)?;
    let context = pw::context::ContextRc::new(&mainloop, None)?;
    let core = context.connect_rc(None)?;
    let loop_ = mainloop.loop_();
    let _errors = core
        .add_listener_local()
        .error({
            let mainloop = mainloop.clone();
            move |id, _, _, _| {
                if id == pw::core::PW_ID_CORE {
                    mainloop.quit();
                }
            }
        })
        .register();

    let registry = Rc::new(core.get_registry_rc()?);
    let nodes = Rc::new(RefCell::new(HashMap::new()));
    let selected = Rc::new(Cell::new(None));
    let _registry = registry
        .add_listener_local()
        .global({
            let nodes = nodes.clone();
            let selected = selected.clone();
            let mainloop = mainloop.clone();
            let registry = Rc::downgrade(&registry);
            let target = Rc::new(target);
            move |global| {
                if global.type_ != pw::types::ObjectType::Node
                    || global.props.as_ref().and_then(|p| p.get("media.class"))
                        != Some("Stream/Output/Audio")
                {
                    return;
                }
                let Some(registry) = registry.upgrade() else {
                    return;
                };
                let Ok(node) = registry.bind::<pw::node::Node, _>(global) else {
                    return;
                };
                let id = global.id;
                let listener = node
                    .add_listener_local()
                    .info({
                        let mainloop = mainloop.clone();
                        let selected = selected.clone();
                        let target = target.clone();
                        move |info| {
                            if selected.get().is_some()
                                || !matches!(info.state(), pw::node::NodeState::Running)
                            {
                                return;
                            }
                            let Some(props) = info.props() else {
                                return;
                            };
                            if target.matches(props) {
                                if let Some(serial) = props
                                    .get("object.serial")
                                    .and_then(|s| s.parse::<u64>().ok())
                                    .filter(|s| *s > 0)
                                {
                                    selected.set(Some((id, serial)));
                                    mainloop.quit();
                                }
                            }
                        }
                    })
                    .register();
                nodes.borrow_mut().insert(id, (listener, node));
            }
        })
        .global_remove({
            let nodes = nodes.clone();
            let selected = selected.clone();
            let mainloop = mainloop.clone();
            move |id| {
                nodes.borrow_mut().remove(&id);
                if selected.get().is_some_and(|(target, _)| target == id) {
                    mainloop.quit();
                }
            }
        })
        .register();

    // Wait for a matching running node, with the Python owner enforcing a timeout.
    mainloop.run();
    let (_, serial) = selected.get().ok_or("no matching playback node")?;
    let stream = pw::stream::StreamBox::new(
        &core,
        "Sonora spectrum",
        pw::properties::properties! {
            "media.type" => "Audio",
            "media.category" => "Capture",
            "media.role" => "Music",
            "target.object" => serial.to_string(),
            "node.dont-fallback" => "true",
            "node.dont-reconnect" => "true",
            "node.dont-move" => "true",
            "node.passive" => "true",
            "node.latency" => "640/16000",
        },
    )?;
    let spectrum = Rc::new(RefCell::new(Spectrum::new()));
    let _capture = stream
        .add_local_listener::<()>()
        .process({
            let spectrum = spectrum.clone();
            move |stream, _| {
                while let Some(mut buffer) = stream.dequeue_buffer() {
                    let Some(data) = buffer.datas_mut().first_mut() else {
                        continue;
                    };
                    let offset = data.chunk().offset() as usize;
                    let size = data.chunk().size() as usize;
                    if let Some(samples) = data
                        .data()
                        .and_then(|bytes| bytes.get(offset..offset.saturating_add(size)))
                    {
                        spectrum.borrow_mut().push(samples);
                    }
                }
            }
        })
        .state_changed({
            let mainloop = mainloop.clone();
            move |_, _, old, new| {
                if matches!(new, pw::stream::StreamState::Error(_))
                    || (new == pw::stream::StreamState::Unconnected && old != new)
                {
                    mainloop.quit();
                }
            }
        })
        .register()?;

    let mut info = spa::param::audio::AudioInfoRaw::new();
    info.set_format(spa::param::audio::AudioFormat::S16LE);
    info.set_rate(RATE);
    info.set_channels(2);
    let mut positions = [0; 64];
    positions[..2].copy_from_slice(&[
        spa::sys::SPA_AUDIO_CHANNEL_FL,
        spa::sys::SPA_AUDIO_CHANNEL_FR,
    ]);
    info.set_position(positions);
    let format = spa::pod::Object {
        type_: spa::utils::SpaTypes::ObjectParamFormat.as_raw(),
        id: spa::param::ParamType::EnumFormat.as_raw(),
        properties: info.into(),
    };
    let (bytes, _) = spa::pod::serialize::PodSerializer::serialize(
        Cursor::new(Vec::new()),
        &spa::pod::Value::Object(format),
    )?;
    stream.connect(
        spa::utils::Direction::Input,
        None,
        pw::stream::StreamFlags::AUTOCONNECT | pw::stream::StreamFlags::MAP_BUFFERS,
        &mut [Pod::from_bytes(bytes.get_ref()).ok_or("invalid PCM format")?],
    )?;

    socket.set_nonblocking(true)?;
    let _commands = loop_.add_io(socket, spa::support::system::IoFlags::IN, {
        let mainloop = mainloop.clone();
        move |socket| {
            let mut request = [0u8; 1];
            match socket.recv(&mut request) {
                Ok(1) => {
                    // Coalesce queued pulls and send the most recent window once.
                    while matches!(socket.recv(&mut request), Ok(1)) {}
                    match spectrum
                        .borrow_mut()
                        .latest()
                        .map(|frame| socket.send(frame))
                    {
                        Some(Err(err)) if err.kind() != io::ErrorKind::WouldBlock => {
                            mainloop.quit()
                        }
                        _ => {}
                    }
                }
                Err(err) if err.kind() == io::ErrorKind::WouldBlock => {}
                _ => mainloop.quit(),
            }
        }
    });
    mainloop.run();
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args().skip(1);
    let target = match args.next().as_deref() {
        Some("local") => Target::Local(args.next().ok_or("missing daemon PID")?),
        Some("spotify") => Target::Spotify(args.next().ok_or("missing Soloist PID")?),
        Some("desktop") => Target::Desktop,
        _ => return Err("expected local <pid>, spotify <pid>, or desktop".into()),
    };
    // The launcher attaches one end of a private Unix SOCK_SEQPACKET socket to fd 0.
    let socket = unsafe { UnixDatagram::from_raw_fd(0) };
    run(target, socket)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stereo_ring_preserves_power_and_frequency() {
        let mut fft = Spectrum::new();
        // Write more than one wrap and use opposite polarity in each channel.
        let bin = 56;
        let mut pcm = Vec::new();
        for i in 0..FRAMES + 321 {
            let angle = std::f64::consts::TAU * (i * bin) as f64 / FRAMES as f64;
            let value = (8192.0 * angle.sin()).round() as i16;
            pcm.extend_from_slice(&value.to_le_bytes());
            pcm.extend_from_slice(&(-value).to_le_bytes());
        }
        fft.push(&pcm[..4096]);
        assert!(fft.latest().is_none());
        fft.push(&pcm[4096..]);
        let power: Vec<_> = fft
            .latest()
            .unwrap()
            .chunks_exact(8)
            .map(|b| f64::from_le_bytes(b.try_into().unwrap()))
            .collect();
        let peak = (1..BINS)
            .max_by(|&a, &b| (power[a] - power[a - 1]).total_cmp(&(power[b] - power[b - 1])));
        assert_eq!(peak, Some(bin));
        let expected = 2.0 * (8192.0 / 32768.0 * (FRAMES - 1) as f64 / (2 * FRAMES) as f64).powi(2);
        assert!((power[bin] - power[bin - 1] - expected).abs() < 1e-6);
        assert!(fft.latest().is_none());
    }
}
