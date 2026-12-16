use crate::ffi::{self, EntitySnapshot, MAX_ENTITIES};
use std::time::Instant;

const PLAYER: usize = 16;
const DT: f64 = 1.0 / 60.0;
const MAX_CATCHUP: usize = 5;
const PLATFORM: u32 = 10;
const VERTICES: usize = MAX_ENTITIES * 6;

#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
struct Vertex {
    pos: [f32; 2],
    color: [f32; 3],
}

pub struct World {
    current: [EntitySnapshot; MAX_ENTITIES],
    previous: [EntitySnapshot; MAX_ENTITIES],
    count: usize,
    clock: Option<Instant>,
    accumulator: f64,
    input: u32,
    pending_jump: bool,
    ticks: u64,
    dropped: u64,
    pipeline: wgpu::RenderPipeline,
    buffer: wgpu::Buffer,
    vertices: Vec<Vertex>,
    smoke: bool,
    initial: EntitySnapshot,
    min_y: f32,
}

impl World {
    pub fn new(device: &wgpu::Device, format: wgpu::TextureFormat, smoke: bool) -> Self {
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("convergence_shader"),
            source: wgpu::ShaderSource::Wgsl(include_str!("convergence.wgsl").into()),
        });
        let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("convergence_pipeline"),
            layout: None,
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: "vs_main",
                buffers: &[wgpu::VertexBufferLayout {
                    array_stride: std::mem::size_of::<Vertex>() as u64,
                    step_mode: wgpu::VertexStepMode::Vertex,
                    attributes: &wgpu::vertex_attr_array![0 => Float32x2, 1 => Float32x3],
                }],
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: "fs_main",
                targets: &[Some(wgpu::ColorTargetState {
                    format,
                    blend: None,
                    write_mask: wgpu::ColorWrites::ALL,
                })],
            }),
            primitive: wgpu::PrimitiveState::default(),
            depth_stencil: None,
            multisample: wgpu::MultisampleState::default(),
            multiview: None,
        });
        let buffer = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("convergence_vertices"),
            size: (VERTICES * std::mem::size_of::<Vertex>()) as u64,
            usage: wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let mut current = [EntitySnapshot::default(); MAX_ENTITIES];
        // Single owner, single event-loop thread; the C ABI writes only into this array.
        unsafe {
            ffi::SimInit();
        }
        let count = Self::step(0, &mut current);
        let initial = current[PLAYER];
        eprintln!(
            "CONVERGENCE_INIT entities={count} player_index={PLAYER} x={} y={} dt_hz=60",
            initial.x, initial.y
        );
        Self {
            current,
            previous: current,
            count,
            clock: None,
            accumulator: 0.,
            input: 0,
            pending_jump: false,
            ticks: 1,
            dropped: 0,
            pipeline,
            buffer,
            vertices: Vec::with_capacity(VERTICES),
            smoke,
            initial,
            min_y: initial.y,
        }
    }
    fn step(mask: u32, dst: &mut [EntitySnapshot; MAX_ENTITIES]) -> usize {
        let n = unsafe { ffi::SimStep(mask, DT as f32, dst.as_mut_ptr(), MAX_ENTITIES as i32) };
        assert!(
            n > PLAYER as i32 && n <= MAX_ENTITIES as i32,
            "CONVERGENCE_INVALID_COUNT {n}"
        );
        let n = n as usize;
        assert!(
            dst[..n]
                .iter()
                .all(|s| [s.x, s.y, s.z, s.vx, s.vy].iter().all(|x| x.is_finite())),
            "CONVERGENCE_NONFINITE"
        );
        n
    }
    pub fn key(&mut self, bit: u32, down: bool) {
        if down {
            if bit == ffi::INPUT_JUMP && self.input & bit == 0 {
                self.pending_jump = true;
            }
            self.input |= bit;
        } else {
            self.input &= !bit;
        }
    }
    pub fn clear_input(&mut self) {
        self.input = 0;
        self.pending_jump = false;
    }
    pub fn update(&mut self, queue: &wgpu::Queue, now: Instant, aspect: f32) {
        if let Some(last) = self.clock.replace(now) {
            self.accumulator += now.saturating_duration_since(last).as_secs_f64();
        }
        let mut steps = 0;
        while self.accumulator >= DT && steps < MAX_CATCHUP && (!self.smoke || self.ticks < 120) {
            let mask = if self.smoke {
                if self.ticks < 30 {
                    ffi::INPUT_RIGHT
                } else if self.ticks == 30 {
                    ffi::INPUT_JUMP
                } else {
                    0
                }
            } else {
                self.input
                    | if self.pending_jump {
                        ffi::INPUT_JUMP
                    } else {
                        0
                    }
            };
            self.pending_jump = false;
            self.previous = self.current;
            let n = Self::step(mask, &mut self.current);
            assert_eq!(n, self.count, "CONVERGENCE_COUNT_CHANGED");
            self.ticks += 1;
            self.min_y = self.min_y.min(self.current[PLAYER].y);
            self.accumulator -= DT;
            steps += 1;
            if self.ticks.checked_rem(60) == Some(0) {
                let p = self.current[PLAYER];
                eprintln!(
                    "CONVERGENCE_TICK sim_ticks={} entities={} x={:.3} y={:.3} state={} dropped={}",
                    self.ticks, self.count, p.x, p.y, p.state, self.dropped
                );
            }
        }
        if self.accumulator >= DT {
            let lost = (self.accumulator / DT).floor() as u64;
            self.dropped += lost;
            self.accumulator %= DT;
        }
        let alpha = (self.accumulator / DT) as f32;
        let p = self.current[PLAYER];
        let px = self.previous[PLAYER].x + (p.x - self.previous[PLAYER].x) * alpha;
        let py = self.previous[PLAYER].y + (p.y - self.previous[PLAYER].y) * alpha;
        let width = 720. * aspect;
        let camera = (px - width * 0.4).clamp(0., (6400. - width).max(0.));
        self.vertices.clear();
        for s in &self.current[..self.count] {
            if s.flags & ffi::FLAG_ACTIVE != 0 && s.state == PLATFORM {
                Self::rect(
                    &mut self.vertices,
                    [s.x, s.y, s.vx, s.vy],
                    camera,
                    width,
                    [0.12, 0.20, 0.18],
                );
            }
        }
        for (i, s) in self.current[..self.count].iter().enumerate() {
            if i != PLAYER
                && s.flags & (ffi::FLAG_ACTIVE | ffi::FLAG_IS_ENEMY)
                    == (ffi::FLAG_ACTIVE | ffi::FLAG_IS_ENEMY)
            {
                Self::rect(
                    &mut self.vertices,
                    [s.x, s.y, 34., 54.],
                    camera,
                    width,
                    [0.65, 0.16, 0.12],
                );
            }
        }
        Self::rect(
            &mut self.vertices,
            [px, py, 28., 48.],
            camera,
            width,
            [0.1, 0.85, 0.65],
        );
        queue.write_buffer(&self.buffer, 0, bytemuck::cast_slice(&self.vertices));
    }
    fn rect(out: &mut Vec<Vertex>, r: [f32; 4], camera: f32, width: f32, color: [f32; 3]) {
        let [x, y, w, h] = r;
        let l = (x - camera) * 2. / width - 1.;
        let r = (x + w - camera) * 2. / width - 1.;
        let t = 1. - y * 2. / 720.;
        let b = 1. - (y + h) * 2. / 720.;
        for pos in [[l, t], [l, b], [r, t], [r, t], [l, b], [r, b]] {
            out.push(Vertex { pos, color });
        }
    }
    pub fn draw<'a>(&'a self, pass: &mut wgpu::RenderPass<'a>) {
        pass.set_pipeline(&self.pipeline);
        pass.set_vertex_buffer(0, self.buffer.slice(..));
        pass.draw(0..self.vertices.len() as u32, 0..1);
    }
    pub fn smoke_done(&self) -> bool {
        if !self.smoke || self.ticks < 120 {
            return false;
        }
        let p = self.current[PLAYER];
        assert!(
            p.x > self.initial.x + 10.,
            "CONVERGENCE_NO_HORIZONTAL_MOVEMENT"
        );
        assert!(self.min_y < self.initial.y - 10., "CONVERGENCE_NO_JUMP");
        assert_eq!(self.dropped, 0, "CONVERGENCE_SMOKE_DROPPED_TICKS");
        eprintln!("CONVERGENCE_SMOKE_PASS sim_ticks={} initial_x={} final_x={} initial_y={} min_y={} vertices={} dropped={}",self.ticks,self.initial.x,p.x,self.initial.y,self.min_y,self.vertices.len(),self.dropped);
        true
    }
}
