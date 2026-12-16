use std::fmt::Write;
use std::path::PathBuf;
use std::time::Instant;

const WARMUP: f64 = 10.0;
const DURATION: f64 = 60.0;

pub struct Argus {
    pub case: u8,
    output: PathBuf,
    start: Option<Instant>,
    previous: Option<Instant>,
    size: Option<(u32, u32)>,
    samples: Vec<[f64; 4]>,
}

impl Argus {
    pub fn sample_count(&self) -> usize {
        self.samples.len()
    }
    pub fn new() -> Option<Self> {
        let case: u8 = std::env::var("ARGUS_CASE")
            .ok()?
            .parse()
            .expect("Invalid ARGUS_CASE");

        assert!(case <= 3);

        let output = PathBuf::from(std::env::var("ARGUS_OUT").expect("Missing ARGUS_OUT"));

        eprintln!("ARGUS_START case={case}");

        Some(Self {
            case,
            output,
            start: None,
            previous: None,
            size: None,
            samples: Vec::with_capacity(32768),
        })
    }

    pub fn record(
        &mut self,
        begin: Instant,
        acquired: Instant,
        submitted: Instant,
        presented: Instant,
        size: (u32, u32),
        flags: (bool, bool, bool),
    ) -> bool {
        let expected = (self.case & 1 != 0, self.case & 2 != 0, true);

        assert_eq!(flags, expected, "ARGUS: experimental condition changed");

        let initial_size = *self.size.get_or_insert(size);

        assert_eq!(size, initial_size, "ARGUS: resolution changed");

        let base = *self.start.get_or_insert(presented);

        let elapsed = presented.duration_since(base).as_secs_f64();

        let previous = self.previous.replace(presented);

        if let Some(last) = previous {
            let old_bucket = (last.duration_since(base).as_secs_f64() / 5.0) as u64;

            let new_bucket = (elapsed / 5.0) as u64;

            if new_bucket > old_bucket {
                eprintln!(
                    "ARGUS_HEARTBEAT case={} elapsed={:.1}s samples={}",
                    self.case,
                    elapsed,
                    self.samples.len()
                );
            }
        }

        if let Some(last) = previous {
            if last.duration_since(base).as_secs_f64() >= WARMUP {
                self.samples.push([
                    presented.duration_since(last).as_secs_f64() * 1000.0,
                    acquired.duration_since(begin).as_secs_f64() * 1000.0,
                    submitted.duration_since(acquired).as_secs_f64() * 1000.0,
                    presented.duration_since(submitted).as_secs_f64() * 1000.0,
                ]);
            }
        }

        if elapsed < WARMUP + DURATION {
            return false;
        }

        let mut csv = String::from("frame,interval_ms,acquire_ms,cpu_submit_ms,present_ms\n");

        for (i, s) in self.samples.iter().enumerate() {
            writeln!(csv, "{},{:.6},{:.6},{:.6},{:.6}", i, s[0], s[1], s[2], s[3]).unwrap();
        }

        std::fs::write(&self.output, csv).expect("ARGUS CSV write failed");

        eprintln!(
            "ARGUS_COMPLETE case={} frames={} resolution={}x{} file={}",
            self.case,
            self.samples.len(),
            size.0,
            size.1,
            self.output.display()
        );

        true
    }
}
