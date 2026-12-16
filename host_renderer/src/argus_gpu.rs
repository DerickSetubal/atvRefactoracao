use std::{fmt::Write, path::PathBuf};
const LIMIT: usize = 16384;
const STRIDE: u64 = 16;
pub struct GpuProbe {
    queries: wgpu::QuerySet,
    resolve: wgpu::Buffer,
    readback: wgpu::Buffer,
    period: f64,
    count: usize,
    kept: Vec<usize>,
    output: PathBuf,
}
impl GpuProbe {
    pub fn new(device: &wgpu::Device, queue: &wgpu::Queue) -> Option<Self> {
        let output = PathBuf::from(std::env::var_os("ARGUS_GPU_OUT")?);
        let period = f64::from(queue.get_timestamp_period());
        assert!(period.is_finite() && period > 0.0);
        let queries = device.create_query_set(&wgpu::QuerySetDescriptor {
            label: Some("argus_gpu_queries"),
            ty: wgpu::QueryType::Timestamp,
            count: 2,
        });
        let resolve = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("argus_gpu_resolve"),
            size: 256,
            usage: wgpu::BufferUsages::QUERY_RESOLVE | wgpu::BufferUsages::COPY_SRC,
            mapped_at_creation: false,
        });
        let readback = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("argus_gpu_readback"),
            size: LIMIT as u64 * STRIDE,
            usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
            mapped_at_creation: false,
        });
        eprintln!("ARGUS_GPU_START period_ns={period} capacity={LIMIT}");
        Some(Self {
            queries,
            resolve,
            readback,
            period,
            count: 0,
            kept: Vec::with_capacity(LIMIT),
            output,
        })
    }
    pub fn timestamps(&self) -> wgpu::RenderPassTimestampWrites<'_> {
        wgpu::RenderPassTimestampWrites {
            query_set: &self.queries,
            beginning_of_pass_write_index: Some(0),
            end_of_pass_write_index: Some(1),
        }
    }
    pub fn capture(&mut self, encoder: &mut wgpu::CommandEncoder) {
        assert!(self.count < LIMIT, "ARGUS_GPU_CAPACITY_EXCEEDED");
        encoder.resolve_query_set(&self.queries, 0..2, &self.resolve, 0);
        encoder.copy_buffer_to_buffer(
            &self.resolve,
            0,
            &self.readback,
            self.count as u64 * STRIDE,
            STRIDE,
        );
        self.count += 1;
    }
    pub fn keep_latest(&mut self) {
        self.kept.push(self.count - 1);
    }
    pub fn finish(&self, device: &wgpu::Device) {
        assert!(!self.kept.is_empty());
        let slice = self.readback.slice(..self.count as u64 * STRIDE);
        let (tx, rx) = std::sync::mpsc::channel();
        slice.map_async(wgpu::MapMode::Read, move |result| {
            let _ = tx.send(result);
        });
        let _ = device.poll(wgpu::Maintain::Wait);
        rx.recv()
            .expect("GPU map callback")
            .expect("GPU map failed");
        let bytes = slice.get_mapped_range();
        let mut csv = String::from("frame,gpu_pass_ms\n");
        for (frame, &idx) in self.kept.iter().enumerate() {
            let i = idx * STRIDE as usize;
            let start = u64::from_ne_bytes(bytes[i..i + 8].try_into().unwrap());
            let end = u64::from_ne_bytes(bytes[i + 8..i + 16].try_into().unwrap());
            let delta = end.checked_sub(start).expect("GPU timestamp reversed");
            assert!(delta > 0, "GPU timestamp zero duration");
            writeln!(
                csv,
                "{frame},{:.9}",
                delta as f64 * self.period / 1_000_000.0
            )
            .unwrap();
        }
        drop(bytes);
        self.readback.unmap();
        std::fs::write(&self.output, csv).expect("GPU CSV write failed");
        eprintln!(
            "ARGUS_GPU_COMPLETE frames={} file={}",
            self.kept.len(),
            self.output.display()
        );
    }
}
