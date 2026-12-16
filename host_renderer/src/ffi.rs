use bytemuck::{Pod, Zeroable};
use std::mem::{align_of, size_of};

pub const MAX_ENTITIES: usize = 256;

pub const INPUT_LEFT: u32 = 1 << 0;
pub const INPUT_RIGHT: u32 = 1 << 1;
pub const INPUT_JUMP: u32 = 1 << 2;
pub const INPUT_PARRY: u32 = 1 << 3;
pub const INPUT_ASCEND: u32 = 1 << 4;
pub const INPUT_ATTACK: u32 = 1 << 5;

pub const FLAG_ACTIVE: u32 = 1 << 2;
pub const FLAG_IS_ENEMY: u32 = 1 << 3;

#[repr(C)]
#[derive(Copy, Clone, Default, Debug, Pod, Zeroable)]
pub struct EntitySnapshot {
    pub x: f32,
    pub y: f32,
    pub z: f32,
    pub vx: f32,
    pub vy: f32,
    pub state: u32,
    pub flags: u32,
    pub hp: i32,
}

const _: () = assert!(size_of::<EntitySnapshot>() == 32);
const _: () = assert!(align_of::<EntitySnapshot>() == 4);

impl EntitySnapshot {
    pub fn desc() -> wgpu::VertexBufferLayout<'static> {
        wgpu::VertexBufferLayout {
            array_stride: size_of::<EntitySnapshot>() as wgpu::BufferAddress,
            step_mode: wgpu::VertexStepMode::Instance,
            attributes: &[
                wgpu::VertexAttribute {
                    offset: 0,
                    shader_location: 2,
                    format: wgpu::VertexFormat::Float32x3,
                },
                wgpu::VertexAttribute {
                    offset: 12,
                    shader_location: 3,
                    format: wgpu::VertexFormat::Float32x2,
                },
                wgpu::VertexAttribute {
                    offset: 20,
                    shader_location: 4,
                    format: wgpu::VertexFormat::Uint32,
                },
                wgpu::VertexAttribute {
                    offset: 24,
                    shader_location: 5,
                    format: wgpu::VertexFormat::Uint32,
                },
                wgpu::VertexAttribute {
                    offset: 28,
                    shader_location: 6,
                    format: wgpu::VertexFormat::Sint32,
                },
            ],
        }
    }
}

#[link(name = "simcore")]
extern "C" {
    pub fn SimInit();
    pub fn SimStep(input_mask: u32, dt: f32, out_buf: *mut EntitySnapshot, max_count: i32) -> i32;
}
